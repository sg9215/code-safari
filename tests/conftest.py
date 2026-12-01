"""Shared fixtures for the code-safari Field Kit test suite."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"
FIELDKIT = SCRIPTS / "fieldkit.py"
EXAMPLE_HABITAT = REPO_ROOT / "examples" / "habitat"
EXAMPLE_FIELD_DATA = REPO_ROOT / "examples" / "field_data.json"

sys.path.insert(0, str(SCRIPTS))

import fieldkit  # noqa: E402


@pytest.fixture()
def fieldkit_mod():
    return fieldkit


def write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def fresh_repo(tmp_path: Path, name: str = "repo") -> Path:
    """A fixture repo subdir; write outputs next to it, never inside."""
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    return root


def make_demo_repo(root: Path) -> Path:
    """A small deterministic ecosystem with known facts.

    Facts encoded here and asserted in tests:
      * 6 files scanned (a.py, big.py, old.py, helper.js, test_a.py, requirements.txt)
      * a.py imports big  (one food-web edge)
      * big.py: 2 functions, longest 1 line, TODO present
      * old.py: no docs -> elusive
      * test_a.py: sanctuary / guardian
      * requirements.txt: requests, pandas
      * helper.js requires './a' (external to python web)
    """
    write(root / "src" / "a.py", (
        '"""Alpha consumer."""\n'
        "import json\n"
        "from src.big import work\n"
        "\n"
        "def run():\n"
        "    # TODO: cache the result\n"
        "    return work()\n"
    ))
    write(root / "src" / "big.py", (
        '"""The provider."""\n'
        "def work():\n"
        "    return 42\n"
        "\n"
        "def spare():\n"
        "    return None\n"
    ))
    write(root / "src" / "old.py", (
        "def legacy():\n"
        "    # FIXME: retire this\n"
        "    return 1\n"
    ))
    write(root / "src" / "helper.js", (
        "// js helper\n"
        "const a = require('./a');\n"
        "module.exports = { a };\n"
    ))
    write(root / "tests" / "test_a.py", "def test_run():\n    assert True\n")
    write(root / "requirements.txt", "requests\npandas>=2.0\n")
    return root


def run_fieldkit(*args: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(FIELDKIT), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def load(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def strip_volatile(data: dict) -> dict:
    """Remove fields that legitimately vary between runs (timestamp, root path)."""
    import copy

    clone = copy.deepcopy(data)
    clone.pop("generated", None)
    clone.get("root", {}).pop("path", None)
    return clone


def git_repo_with_history(root: Path) -> Path:
    """Init a git repo with two commits at fixed ancient dates."""
    env = dict(
        os.environ,
        GIT_AUTHOR_NAME="Tester",
        GIT_AUTHOR_EMAIL="t@example.com",
        GIT_COMMITTER_NAME="Tester",
        GIT_COMMITTER_EMAIL="t@example.com",
        GIT_AUTHOR_DATE="2020-01-01T00:00:00+00:00",
        GIT_COMMITTER_DATE="2020-01-01T00:00:00+00:00",
    )
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, env=env)
    write(root / "ancient.py", '"""Old growth."""\nprint("hello")\n')
    subprocess.run(["git", "add", "."], cwd=root, check=True, env=env)
    subprocess.run(
        ["git", "commit", "-qm", "first", "--no-verify", "--no-gpg-sign"],
        cwd=root, check=True, env=env,
    )
    env["GIT_AUTHOR_DATE"] = "2021-06-01T00:00:00+00:00"
    env["GIT_COMMITTER_DATE"] = "2021-06-01T00:00:00+00:00"
    write(root / "fresh.py", '"""New growth."""\nprint("new")\n')
    subprocess.run(["git", "add", "."], cwd=root, check=True, env=env)
    subprocess.run(
        ["git", "commit", "-qm", "second", "--no-verify", "--no-gpg-sign"],
        cwd=root, check=True, env=env,
    )
    return root
