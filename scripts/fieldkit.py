#!/usr/bin/env python3
"""code-safari Field Kit - a read-only expedition engine for codebases.

Maps a repository into "field data" for nature-documentary narration:
habitats (directories), specimens (files) with traits, diets (imports),
a food web (local import graph), invasive species (declared dependencies),
lineage (git history, optional) and a Red List of at-risk code.

Design constraints (see SECURITY.md):
  * Read-only with respect to the analyzed repository.
  * Stdlib only; zero third-party dependencies.
  * No network access of any kind.
  * All file content is untrusted DATA: strings lifted from files are
    sanitized (control characters stripped, length capped) before they
    are stored, and are never executed or obeyed.
  * Resource caps: file count, file size, directory depth, git timeout.
  * The only subprocess used is an optional, fixed-argv, time-boxed
    read-only `git log` for lineage data.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "code-safari/field-data@1"

# ---------------------------------------------------------------- limits ----
MAX_FILES_DEFAULT = 2000          # hard cap on files scanned per expedition
MAX_FILE_BYTES = 1_000_000        # skip files larger than this
MAX_DEPTH = 8                     # directory depth cap (root == depth 0)
MAX_TODOS_SAMPLED = 10            # per-file TODO samples kept in field data
MAX_NOTES = 40                    # cap on expedition notes
MAX_GIT_OUTPUT_BYTES = 5_000_000  # bail out of git parsing beyond this
GIT_TIMEOUT_SECONDS = 10
MAX_RENDER_WIDTH = 100            # report line truncation width

DEFAULT_DIR_EXCLUDES = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", ".tox",
    ".mypy_cache", ".pytest_cache", ".idea", ".vscode", ".hg", ".svn",
    "dist", "build", "target", "vendor", "site-packages", ".eggs",
    ".terraform", "coverage", ".next", ".cache",
}
DEFAULT_FILE_EXCLUDES = {
    ".DS_Store", "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "poetry.lock", "Pipfile.lock", "Cargo.lock", "composer.lock",
}

LANG_BY_SUFFIX = {
    ".py": "python", ".js": "javascript", ".mjs": "javascript",
    ".cjs": "javascript", ".jsx": "javascript", ".ts": "typescript",
    ".tsx": "typescript", ".go": "go", ".rs": "rust", ".java": "java",
    ".rb": "ruby", ".c": "c", ".h": "c", ".cc": "cpp", ".cpp": "cpp",
    ".hpp": "cpp", ".cs": "csharp", ".php": "php", ".swift": "swift",
    ".kt": "kotlin", ".scala": "scala", ".sh": "shell", ".bash": "shell",
    ".zsh": "shell", ".sql": "sql", ".md": "markdown", ".rst": "markdown",
    ".txt": "text", ".json": "json", ".yaml": "yaml", ".yml": "yaml",
    ".toml": "toml", ".ini": "ini", ".cfg": "ini", ".html": "html",
    ".css": "css", ".scss": "css",
}

SOURCE_LANGS = {
    "python", "javascript", "typescript", "go", "rust", "java", "ruby",
    "c", "cpp", "csharp", "php", "swift", "kotlin", "scala", "shell",
}

TODO_RE = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b[^\n]{0,120}")
# Strips C0 controls, DEL, and CSI escape sequences (ANSI) from untrusted text.
CONTROL_RE = re.compile(
    r"\x1b\[[0-9;?]*[ -/]*[@-~]"      # ANSI escape sequences
    r"|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]"  # C0 controls + DEL
)
JS_IMPORT_RE = re.compile(
    r"""(?:import\s+(?:[\w*\s{},]+\s+from\s+)?["']([^"']+)["']"""
    r"""|require\s*\(\s*["']([^"']+)["']\s*\))"""
)


def sanitize(text: str, limit: int = 160) -> str:
    """Make untrusted file content safe to store and later render.

    Strips ANSI/control characters, collapses whitespace to a single line
    and caps length. This is the prompt-injection / terminal-escape defense:
    everything from file content becomes inert, printable text.
    """
    if not text:
        return ""
    cleaned = CONTROL_RE.sub("", text)
    cleaned = " ".join(cleaned.split())
    if len(cleaned) > limit:
        cleaned = cleaned[: limit - 1].rstrip() + "\u2026"
    return cleaned


def line_count(text: str) -> int:
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def detect_language(path: Path) -> str:
    return LANG_BY_SUFFIX.get(path.suffix.lower(), "other")


def is_test_file(relpath: str) -> bool:
    lowered = relpath.lower()
    name = lowered.rsplit("/", 1)[-1]
    parts = lowered.split("/")
    return (
        "test" in parts
        or "__tests__" in parts
        or "__test__" in parts
        or "spec" in parts
        or name.startswith("test_")
        or name.startswith("conftest")
        or name.endswith("_test.py")
        or name.endswith("_test.go")
        or name.endswith(".test.js")
        or name.endswith(".test.ts")
        or name.endswith(".test.tsx")
        or name.endswith(".spec.js")
        or name.endswith(".spec.ts")
    )


def read_text_capped(path: Path) -> tuple[str | None, str | None]:
    """Read up to MAX_FILE_BYTES; (text, None) on success, (None, reason) if skipped."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_FILE_BYTES + 1)
    except PermissionError:
        return None, "unreadable"
    except OSError:
        return None, "unreadable"
    if len(raw) > MAX_FILE_BYTES:
        return None, "oversize"
    if b"\x00" in raw[:8192]:
        return None, "binary"
    text = raw.decode("utf-8", errors="replace")
    if text.count("\ufffd") > 100:
        return None, "binary"  # mostly non-UTF-8
    return text, None


def parse_python(text: str) -> dict | None:
    """Static facts about a Python module. None when unparsable."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    imports: list[str] = []
    function_count = 0
    longest_function = 0
    class_count = 0
    doc_lines = 0
    typed_functions = 0

    def _doc_len(node: ast.AST) -> int:
        doc = ast.get_docstring(node)
        return len(doc.split()) if doc else 0

    doc_lines += _doc_len(tree)
    module_doc = ast.get_docstring(tree) or ""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                base = "." * node.level + (node.module or "")
                imports.append(base)
                if not node.module:
                    # `from . import leaf` - names are submodule candidates
                    for alias in node.names:
                        imports.append("." * node.level + alias.name)
            elif node.module:
                imports.append(node.module)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_count += 1
            doc_lines += _doc_len(node)
            length = (getattr(node, "end_lineno", None) or node.lineno) - node.lineno + 1
            longest_function = max(longest_function, length)
            args = node.args
            has_annotations = bool(
                node.returns
                or args.args and any(a.annotation for a in args.args)
                or args.kwonlyargs and any(a.annotation for a in args.kwonlyargs)
            )
            if has_annotations:
                typed_functions += 1
        elif isinstance(node, ast.ClassDef):
            class_count += 1
            doc_lines += _doc_len(node)
    return {
        "imports": imports,
        "functions": function_count,
        "typed_functions": typed_functions,
        "longest_function": longest_function,
        "classes": class_count,
        "doc_words": doc_lines,
        "module_doc": module_doc,
    }


def scan_js_imports(text: str) -> list[str]:
    found: list[str] = []
    for match in JS_IMPORT_RE.finditer(text):
        name = match.group(1) or match.group(2) or ""
        if name:
            found.append(name)
    return found


def collect_todos(text: str) -> tuple[int, list[dict]]:
    total = 0
    samples: list[dict] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        match = TODO_RE.search(line)
        if not match:
            continue
        total += 1
        if len(samples) < MAX_TODOS_SAMPLED:
            samples.append(
                {"line": lineno, "marker": match.group(1),
                 "text": sanitize(match.group(0), 120)}
            )
    return total, samples


def commentish_lines(text: str, language: str) -> int:
    if language == "python":
        return sum(1 for ln in text.splitlines() if ln.lstrip().startswith("#"))
    if language in {"javascript", "typescript", "go", "rust", "java",
                    "c", "cpp", "csharp", "php", "swift", "kotlin", "scala", "css"}:
        return sum(
            1 for ln in text.splitlines()
            if ln.lstrip().startswith(("//", "*", "/*", "#"))
        )
    return 0


def parse_dependencies(root: Path) -> list[dict]:
    """Declared third-party dependencies = non-native species in trade."""
    invasive: list[dict] = []

    def add(name: str, via: str) -> None:
        name = sanitize(name, 60)
        if name and len(invasive) < 60 and not any(
            i["name"] == name and i["via"] == via for i in invasive
        ):
            invasive.append({"name": name, "via": via})

    def dep_text(path: Path) -> str:
        text, _reason = read_text_capped(path)
        return text or ""

    req = root / "requirements.txt"
    if req.is_file():
        for line in dep_text(req).splitlines()[:200]:
            line = line.strip()
            if line and not line.startswith("#"):
                add(re.split(r"[<>=!~\[; ]", line, 1)[0], "requirements.txt")

    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(dep_text(pkg) or "{}")
            for section in ("dependencies", "devDependencies"):
                for name in (data.get(section) or {}):
                    add(str(name), f"package.json ({section})")
        except json.JSONDecodeError:
            pass

    go_mod = root / "go.mod"
    if go_mod.is_file():
        for line in dep_text(go_mod).splitlines()[:300]:
            line = line.strip()
            if line.startswith("require "):
                parts = line.split()
                if len(parts) >= 2:
                    add(parts[1], "go.mod")
    return invasive


# ------------------------------------------------------------- git lineage ----

def collect_git_history(root: Path) -> dict[str, dict] | None:
    """Map relpath -> {first_seen, last_seen, touches} via read-only git log.

    Fixed argv, captured output, hard timeout. Any failure returns None so
    the expedition degrades gracefully without lineage data.
    """
    argv = [
        "git", "-C", str(root), "log",
        "--no-renames", "--name-only",
        "--format=%x01%cI",
    ]
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv list, no shell
            argv,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    if len(proc.stdout) > MAX_GIT_OUTPUT_BYTES:
        return None

    history: dict[str, dict] = {}
    current_date: str | None = None
    for line in proc.stdout.splitlines():
        if line.startswith("\x01"):
            current_date = line[1:].strip()
            continue
        name = line.strip()
        if not name or current_date is None:
            continue
        entry = history.setdefault(
            name, {"first_seen": current_date, "last_seen": current_date, "touches": 0}
        )
        entry["touches"] += 1
        if current_date < entry["first_seen"]:
            entry["first_seen"] = current_date
        if current_date > entry["last_seen"]:
            entry["last_seen"] = current_date
    return history or None


# ------------------------------------------------------------ the expedition ----

class Expedition:
    def __init__(self, root: Path, max_files: int, extra_excludes: set[str],
                 use_git: bool) -> None:
        self.root = root
        self.max_files = max_files
        self.dir_excludes = DEFAULT_DIR_EXCLUDES | extra_excludes
        self.use_git = use_git
        self.notes: list[str] = []
        self.files: list[dict] = []
        self.skipped = {
            "excluded_dirs": 0, "excluded_files": 0, "binary": 0,
            "oversize": 0, "unreadable": 0, "symlink": 0, "too_deep": 0,
        }

    def note(self, message: str) -> None:
        if len(self.notes) < MAX_NOTES:
            self.notes.append(sanitize(message, 160))

    def walk(self) -> list[Path]:
        """Collect candidate files, read-only, symlink-safe, depth-capped."""
        found: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(
            self.root, followlinks=False
        ):
            dirnames.sort()
            rel = Path(dirpath).relative_to(self.root)
            depth = 0 if str(rel) == "." else len(rel.parts)
            if depth >= MAX_DEPTH:
                self.skipped["too_deep"] += len(filenames)
                dirnames[:] = []
                continue
            keep: list[str] = []
            for d in dirnames:
                full = Path(dirpath) / d
                if d in self.dir_excludes:
                    self.skipped["excluded_dirs"] += 1
                    continue
                if full.is_symlink():
                    self.skipped["symlink"] += 1
                    continue
                keep.append(d)
            dirnames[:] = keep
            for fname in sorted(filenames):
                if fname in DEFAULT_FILE_EXCLUDES:
                    self.skipped["excluded_files"] += 1
                    continue
                full = Path(dirpath) / fname
                if full.is_symlink():
                    self.skipped["symlink"] += 1
                    continue
                if len(found) >= self.max_files:
                    return found
                found.append(full)
        return found


def module_aliases(relpath: str) -> set[str]:
    """Dotted import-name candidates for a Python file (approximation)."""
    no_ext = relpath[: -len(".py")] if relpath.endswith(".py") else relpath
    parts = no_ext.split("/")
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    if not parts:
        return set()
    aliases = set()
    for start in range(len(parts)):
        aliases.add(".".join(parts[start:]))
    return aliases


def resolve_import(name: str, alias_index: dict[str, list[str]],
                   prefer_habitat: str | None) -> str | None:
    """Resolve an import string to a local specimen relpath, else None."""
    if not name:
        return None
    name = name.lstrip(".")
    if not name:
        return None
    candidates: list[str] = []
    if name in alias_index:
        candidates = alias_index[name]
    else:
        for alias, paths in alias_index.items():
            if name.startswith(alias + "."):
                candidates = paths
                break
    if not candidates:
        return None
    if prefer_habitat:
        for path in candidates:
            habitat = path.rsplit("/", 1)[0] if "/" in path else ""
            if habitat == prefer_habitat:
                return path
    return sorted(candidates)[0]


def classify_traits(record: dict, imported_by: int) -> list[str]:
    traits: list[str] = []
    if record["lines"] >= 500:
        traits.append("colossal")
    if record["lines"] <= 15:
        traits.append("diminutive")
    if record.get("functions", 0) >= 15:
        traits.append("prolific")
    if record.get("longest_function", 0) >= 60:
        traits.append("territorial")
    if record["todos"] > 0:
        traits.append("irritable")
    if record.get("doc_words", 0) == 0 and record["language"] in SOURCE_LANGS:
        traits.append("elusive")
    if record.get("is_test"):
        traits.append("guardian")
    if record.get("age_days") is not None and record["age_days"] >= 365:
        traits.append("ancient-lineage")
    if record.get("touches") is not None and record["touches"] >= 20:
        traits.append("restless-migrator")
    if record.get("imports_count", 0) >= 10:
        traits.append("apex-tendencies")
    if imported_by >= 3:
        traits.append("keystone")
    return traits


def red_list_status(record: dict, habitat_test_ratio: float) -> tuple[str, str]:
    if record.get("is_test"):
        return "sanctuary", "protected: part of the test suite"
    big_and_untested = (
        record["lines"] >= 200
        and habitat_test_ratio < 0.2
        and record["language"] in SOURCE_LANGS
    )
    if big_and_untested:
        reasons = [
            f"{record['lines']} lines with only "
            f"{int(habitat_test_ratio * 100)}% test presence in habitat"
        ]
        if record["todos"] >= 3:
            reasons.append(f"{record['todos']} TODO/FIXME markers")
        return "critically-untested", "; ".join(reasons)
    if (record.get("age_days") is not None and record["age_days"] >= 365
            and record["lines"] >= 300
            and (record.get("touches") or 0) <= 2):
        return "endangered-legacy", (
            f"ancient ({record['age_days']} days), large "
            f"({record['lines']} lines), barely touched "
            f"({record.get('touches')} changes)"
        )
    if record["todos"] >= 5 or record.get("longest_function", 0) >= 100:
        return "vulnerable", (
            f"{record['todos']} TODO markers, longest function "
            f"{record.get('longest_function', 0)} lines"
        )
    return "least-concern", "no notable risk signals"


def build_lineage_index(git_history: dict[str, dict] | None) -> dict[str, dict]:
    """Index git history for relpath lookup, including subdirectory scans.

    `git log --name-only` reports paths relative to the repository root;
    when the expedition target is a subdirectory of a larger repository,
    history paths carry a prefix. Indexing every "/"-boundary suffix lets
    us match our relative paths anyway. Collisions resolve to the first
    sorted path - an accepted approximation, documented in the schema.
    """
    if not git_history:
        return {}
    index: dict[str, dict] = dict(git_history)
    for path in sorted(git_history):
        parts = path.split("/")
        for i in range(1, len(parts)):
            index.setdefault("/".join(parts[i:]), git_history[path])
    return index


def parse_git_date(raw: str) -> datetime | None:
    """Parse git ISO-8601 dates across git versions and Python 3.10.

    Newer git emits a trailing 'Z' for UTC; Python < 3.11's
    fromisoformat rejects 'Z', so normalize it to '+00:00' first.
    """
    if not raw:
        return None
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def run_expedition(root: Path, max_files: int, extra_excludes: set[str],
                   use_git: bool) -> dict:
    exp = Expedition(root, max_files, extra_excludes, use_git)
    candidates = exp.walk()

    git_history = collect_git_history(root) if use_git else None
    if use_git and git_history is None:
        exp.note("lineage data unavailable (git missing, not a repository, "
                 "or history too large); expedition proceeded without it")
    lineage_index = build_lineage_index(git_history)

    now = datetime.now(timezone.utc)
    raw_files: list[dict] = []
    for path in candidates:
        relpath = path.relative_to(root).as_posix()
        language = detect_language(path)
        text, skip_reason = read_text_capped(path)
        if text is None:
            exp.skipped[skip_reason] = exp.skipped.get(skip_reason, 0) + 1
            continue
        py_info = parse_python(text) if language == "python" else None
        if language == "python" and py_info is None:
            exp.note(f"python file unparsable, heuristics only: {relpath}")
        todos, todo_samples = collect_todos(text)
        lineage = lineage_index.get(relpath)
        age_days = None
        if lineage:
            last = parse_git_date(lineage["last_seen"])
            if last is None:
                lineage = None
            else:
                age_days = max(0, (now - last).days)
        doc_words = py_info["doc_words"] if py_info else 0
        if language != "python":
            doc_words = commentish_lines(text, language)
        first_note = ""
        if py_info is not None and py_info["module_doc"]:
            first_note = sanitize(py_info["module_doc"].splitlines()[0], 160)
        if not first_note:
            for line in text.splitlines()[:30]:
                stripped = line.strip()
                if stripped.startswith(("#", "//", "/*", "*")) and len(stripped) > 4:
                    first_note = sanitize(stripped, 160)
                    break
        imports = py_info["imports"] if py_info else (
            scan_js_imports(text) if language in ("javascript", "typescript") else []
        )
        raw_files.append({
            "relpath": relpath,
            "language": language,
            "is_test": is_test_file(relpath),
            "lines": line_count(text),
            "doc_words": doc_words,
            "todos": todos,
            "todo_samples": todo_samples,
            "first_note": first_note,
            "imports": imports,
            "functions": py_info["functions"] if py_info else None,
            "typed_functions": py_info["typed_functions"] if py_info else None,
            "longest_function": py_info["longest_function"] if py_info else None,
            "classes": py_info["classes"] if py_info else None,
            "first_seen": lineage["first_seen"] if lineage else None,
            "last_seen": lineage["last_seen"] if lineage else None,
            "touches": lineage["touches"] if lineage else None,
            "age_days": age_days,
        })

    raw_files.sort(key=lambda r: r["relpath"])

    # ---- habitats ----
    habitats: dict[str, dict] = {}
    for rec in raw_files:
        habitat = rec["relpath"].rsplit("/", 1)[0] if "/" in rec["relpath"] else ""
        habitats.setdefault(habitat, {
            "relpath": habitat, "residents": 0, "lines": 0,
            "doc_words": 0, "todos": 0, "test_files": 0, "source_files": 0,
            "languages": set(),
        })
        h = habitats[habitat]
        h["residents"] += 1
        h["lines"] += rec["lines"]
        h["doc_words"] += rec["doc_words"]
        h["todos"] += rec["todos"]
        h["languages"].add(rec["language"])
        if rec["is_test"]:
            h["test_files"] += 1
        elif rec["language"] in SOURCE_LANGS:
            h["source_files"] += 1

    habitat_records = []
    for idx, (key, h) in enumerate(
        sorted(habitats.items(), key=lambda kv: (kv[0] == "", kv[0]))
    , start=1):
        source = h["source_files"]
        test_ratio = (h["test_files"] / source) if source else 0.0
        todo_density = h["todos"] / h["lines"] if h["lines"] else 0.0
        habitat_records.append({
            "id": f"h{idx:03d}",
            "relpath": h["relpath"] or "(root)",
            "name": sanitize(h["relpath"].rsplit("/", 1)[-1] if h["relpath"]
                             else "the root canopy", 60),
            "residents": h["residents"],
            "lines": h["lines"],
            "doc_words": h["doc_words"],
            "todos": h["todos"],
            "climate": {
                "test_ratio": round(test_ratio, 3),
                "doc_richness": h["doc_words"],
                "todo_density": round(todo_density, 5),
            },
            "biodiversity": len(h["languages"]),
            "languages": sorted(h["languages"]),
            "test_files": h["test_files"],
            "source_files": source,
        })
    habitat_by_path = {h["relpath"]: h for h in habitat_records}

    # ---- food web ----
    alias_index: dict[str, list[str]] = {}
    for rec in raw_files:
        if rec["language"] == "python":
            for alias in module_aliases(rec["relpath"]):
                alias_index.setdefault(alias, []).append(rec["relpath"])
    for alias in alias_index:
        alias_index[alias].sort()

    diet_local: dict[str, list[str]] = {}
    diet_external: dict[str, set[str]] = {}
    prey_of: dict[str, list[str]] = {}
    edges = 0
    for rec in raw_files:
        if rec["language"] != "python":
            # JS/TS imports are recorded as an (unresolved) external diet;
            # local cross-file resolution is a Python-only approximation.
            if rec["language"] in ("javascript", "typescript") and rec["imports"]:
                diet_external[rec["relpath"]] = {
                    sanitize(name, 60) for name in rec["imports"]
                }
            continue
        habitat = rec["relpath"].rsplit("/", 1)[0] if "/" in rec["relpath"] else ""
        resolved: list[str] = []
        externals: set[str] = set()
        for name in rec["imports"]:
            target = resolve_import(name, alias_index, habitat)
            if target and target != rec["relpath"]:
                resolved.append(target)
            elif not target:
                externals.add(sanitize(name.lstrip("."), 60))
        for target in sorted(set(resolved)):
            diet_local.setdefault(rec["relpath"], []).append(target)
            prey_of.setdefault(target, []).append(rec["relpath"])
            edges += 1
        if externals:
            diet_external[rec["relpath"]] = externals

    # ---- specimens ----
    specimens = []
    for idx, rec in enumerate(raw_files, start=1):
        habitat_key = rec["relpath"].rsplit("/", 1)[0] if "/" in rec["relpath"] else "(root)"
        habitat_rec = habitat_by_path.get(habitat_key)
        test_ratio = habitat_rec["climate"]["test_ratio"] if habitat_rec else 0.0
        imported_by = len(prey_of.get(rec["relpath"], []))
        record = {
            "relpath": rec["relpath"],
            "language": rec["language"],
            "is_test": rec["is_test"],
            "lines": rec["lines"],
            "doc_words": rec["doc_words"],
            "todos": rec["todos"],
            "age_days": rec["age_days"],
            "touches": rec["touches"],
            "imports_count": len(rec["imports"]),
        }
        traits = classify_traits(record, imported_by)
        status, reason = red_list_status(record, test_ratio)
        diet = sorted(set(diet_local.get(rec["relpath"], [])))
        specimen = {
            "id": f"s{idx:03d}",
            "relpath": sanitize(rec["relpath"], 200),
            "name": sanitize(rec["relpath"].rsplit("/", 1)[-1], 60),
            "habitat_id": habitat_rec["id"] if habitat_rec else None,
            "habitat": habitat_key or "(root)",
            "language": rec["language"],
            "kind": "py-module" if rec["language"] == "python" else (
                "test" if rec["is_test"] else "file"
            ),
            "lines": rec["lines"],
            "doc_words": rec["doc_words"],
            "todos": rec["todos"],
            "todo_samples": rec["todo_samples"],
            "field_note": rec["first_note"],
            "traits": traits,
            "diet_local": diet,
            "diet_external": sorted(diet_external.get(rec["relpath"], []))[:30],
            "preyed_on_by": sorted(prey_of.get(rec["relpath"], []))[:30],
            "functions": rec["functions"],
            "typed_functions": rec["typed_functions"],
            "longest_function": rec["longest_function"],
            "classes": rec["classes"],
            "first_seen": rec["first_seen"],
            "last_seen": rec["last_seen"],
            "touches": rec["touches"],
            "age_days": rec["age_days"],
            "red_list": {"status": status, "reason": reason},
        }
        specimens.append(specimen)

    # ---- keystone / apex ----
    indegree = {s["relpath"]: len(s["preyed_on_by"]) for s in specimens}
    outdegree = {s["relpath"]: len(s["diet_local"]) for s in specimens}
    keystone = [
        s["id"] for s in specimens
        if indegree[s["relpath"]] >= 2
    ][:10]
    apex = [
        s["id"] for s in sorted(specimens, key=lambda s: (-outdegree[s["relpath"]], s["relpath"]))
        if outdegree[s["relpath"]] >= 3
    ][:10]

    red_list = [
        {"id": s["id"], "relpath": s["relpath"], "status": s["red_list"]["status"],
         "reason": s["red_list"]["reason"]}
        for s in specimens if s["red_list"]["status"] != "least-concern"
    ]

    languages: dict[str, int] = {}
    total_lines = 0
    for rec in raw_files:
        languages[rec["language"]] = languages.get(rec["language"], 0) + 1
        total_lines += rec["lines"]

    return {
        "schema": SCHEMA,
        "generated": now.isoformat(timespec="seconds"),
        "root": {
            "name": sanitize(root.resolve().name, 80) or "the ecosystem",
            "path": str(root),
        },
        "expedition": {
            "files_scanned": len(raw_files),
            "skipped": exp.skipped,
            "git_lineage": bool(git_history),
            "notes": exp.notes,
        },
        "ecosystem": {
            "total_lines": total_lines,
            "languages": dict(sorted(languages.items(), key=lambda kv: (-kv[1], kv[0]))),
            "biodiversity": len(languages),
            "habitats": len(habitat_records),
            "specimens": len(specimens),
            "food_web_edges": edges,
        },
        "habitats": habitat_records,
        "specimens": specimens,
        "food_web": {
            "edges": edges,
            "keystone": keystone,
            "apex": apex,
        },
        "invasive_species": parse_dependencies(root),
        "red_list": red_list,
    }


# ----------------------------------------------------------------- report ----

def truncate(text: str, width: int = MAX_RENDER_WIDTH) -> str:
    return text if len(text) <= width else text[: width - 1] + "\u2026"


def render_report(data: dict) -> str:
    out: list[str] = []
    eco = data["ecosystem"]
    exp = data["expedition"]
    root = data.get("root") or {"name": "unknown ecosystem"}
    invasive = data.get("invasive_species") or []
    web = data.get("food_web") or {"keystone": [], "apex": []}
    out.append("FIELD REPORT - code-safari expedition")
    out.append("(deterministic facts from the Field Kit; static heuristics, "
               "not authoritative analysis)")
    out.append("")
    out.append(f"Ecosystem   : {root['name']}")
    out.append(
        f"Scale       : {eco['specimens']} specimens across "
        f"{eco['habitats']} habitats, {eco['total_lines']:,} lines, "
        f"{eco['biodiversity']} languages"
    )
    langs = ", ".join(f"{k} ({v})" for k, v in list(eco["languages"].items())[:8])
    out.append(f"Life forms  : {langs or 'none'}")
    out.append(
        f"Lineage     : {'git history available' if exp['git_lineage'] else 'no git history (ages unknown)'}"
    )
    if exp["notes"]:
        out.append("Expedition notes:")
        for note in exp["notes"]:
            out.append(f"  - {truncate(note)}")
    out.append("")

    out.append("HABITATS (climate: test presence / documentation / TODO density)")
    for h in data["habitats"]:
        climate = h["climate"]
        out.append(
            truncate(
                f"  {h['id']} {h['relpath']:<28} residents={h['residents']:<4} "
                f"lines={h['lines']:<6} tests={climate['test_ratio']:.0%} "
                f"doc={climate['doc_richness']:<5} todos/kl={int(climate['todo_density'] * 1000)}"
            )
        )
    out.append("")

    by_id = {s["id"]: s for s in data["specimens"]}
    if web["keystone"]:
        out.append("KEYSTONE SPECIES (many depend on them)")
        for sid in web["keystone"][:6]:
            s = by_id.get(sid)
            if s:
                out.append(truncate(
                    f"  {sid} {s['relpath']} - preyed on by {len(s['preyed_on_by'])} others"
                ))
        out.append("")
    if web["apex"]:
        out.append("APEX PREDATORS (consume many others)")
        for sid in web["apex"][:6]:
            s = by_id.get(sid)
            if s:
                out.append(truncate(
                    f"  {sid} {s['relpath']} - diet spans {len(s['diet_local'])} locals"
                ))
        out.append("")

    if invasive:
        out.append("INVASIVE SPECIES (declared dependencies)")
        for inv in invasive[:12]:
            out.append(truncate(f"  {inv['name']} (via {inv['via']})"))
        if len(invasive) > 12:
            out.append(f"  ...and {len(invasive) - 12} more")
        out.append("")

    red = data["red_list"]
    if red:
        out.append("RED LIST (at-risk code; heuristics, verify before acting)")
        for item in red:
            out.append(truncate(f"  [{item['status'].upper()}] {item['id']} {item['relpath']}"))
            out.append(truncate(f"      {item['reason']}", MAX_RENDER_WIDTH - 6))
        out.append("")
    else:
        out.append("RED LIST: no at-risk specimens detected by heuristics")
        out.append("")

    out.append("Field Kit safety: read-only expedition, no network, "
               "file content rendered as inert data.")
    return "\n".join(out)


def load_field_data(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read field data: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError(f"not a {SCHEMA} document")
    for key in ("expedition", "ecosystem", "habitats", "specimens",
                "food_web", "red_list"):
        if key not in data:
            raise ValueError(f"missing required section: {key}")
    if not isinstance(data["specimens"], list):
        raise ValueError("specimens must be a list")
    return data


# -------------------------------------------------------------------- cli ----

def cmd_map(args: argparse.Namespace) -> int:
    root = Path(args.path)
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 2
    root_resolved = root.resolve()
    if args.output:
        out = Path(args.output)
        if out.is_dir():
            print(f"error: output path is a directory: {out}", file=sys.stderr)
            return 2
        out_resolved = out.resolve()
        try:
            out_resolved.relative_to(root_resolved)
            print(
                "error: refusing to write field data inside the analyzed "
                "repository; choose an output path outside it",
                file=sys.stderr,
            )
            return 2
        except ValueError:
            pass
        if not out_resolved.parent.is_dir():
            print(f"error: output directory does not exist: {out_resolved.parent}",
                  file=sys.stderr)
            return 2

    data = run_expedition(
        root_resolved,
        max_files=args.max_files,
        extra_excludes=set(args.exclude or []),
        use_git=not args.no_git,
    )
    payload = json.dumps(data, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(payload + "\n", encoding="utf-8")
        print(f"field data written to {args.output}", file=sys.stderr)
    else:
        print(payload)
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    try:
        data = load_field_data(Path(args.field_data))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render_report(data))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fieldkit",
        description="code-safari Field Kit: map a codebase into "
                    "nature-documentary field data (read-only, no network).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_map = sub.add_parser("map", help="scan a repository into field data")
    p_map.add_argument("path", help="repository root to scan")
    p_map.add_argument("-o", "--output", default=None,
                       help="write JSON here (default: stdout); must be "
                            "outside the scanned repository")
    p_map.add_argument("--max-files", type=int, default=MAX_FILES_DEFAULT,
                       help=f"cap on files scanned (default {MAX_FILES_DEFAULT})")
    p_map.add_argument("--exclude", action="append", default=[],
                       help="additional directory name to skip (repeatable)")
    p_map.add_argument("--no-git", action="store_true",
                       help="skip git lineage collection")
    p_map.set_defaults(func=cmd_map)

    p_rep = sub.add_parser("report", help="render a facts-only field report")
    p_rep.add_argument("field_data", help="path to field_data.json")
    p_rep.set_defaults(func=cmd_report)

    args = parser.parse_args(argv)
    if args.command == "map" and args.max_files < 1:
        print("error: --max-files must be >= 1", file=sys.stderr)
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
