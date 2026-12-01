"""Functional tests for the Field Kit analysis engine."""

from __future__ import annotations

import json

import pytest

from conftest import (
    fresh_repo,
    make_demo_repo,
    write,
    git_repo_with_history,
    load,
    run_fieldkit,
    strip_volatile,
)


@pytest.fixture()
def demo(tmp_path):
    return make_demo_repo(tmp_path / "wetlands")


@pytest.fixture()
def demo_data(demo, tmp_path):
    out = tmp_path / "field_data.json"
    proc = run_fieldkit("map", str(demo), "--no-git", "-o", str(out))
    assert proc.returncode == 0, proc.stderr
    return load(out)


class TestEcosystemFacts:
    def test_totals(self, demo_data):
        eco = demo_data["ecosystem"]
        assert demo_data["expedition"]["files_scanned"] == 6
        assert eco["specimens"] == 6
        assert eco["habitats"] == 3  # src, tests, (root)
        assert eco["languages"]["python"] == 4
        assert eco["total_lines"] > 0

    def test_habitat_climate_test_ratio(self, demo_data):
        habitats = {h["relpath"]: h for h in demo_data["habitats"]}
        src = habitats["src"]
        assert src["source_files"] == 4  # 3 python + 1 javascript
        assert src["climate"]["test_ratio"] == 0.0  # tests live elsewhere

    def test_invasive_species_from_requirements(self, demo_data):
        names = {i["name"] for i in demo_data["invasive_species"]}
        assert {"requests", "pandas"}.issubset(names)

    def test_invasive_species_from_package_json(self, tmp_path):
        repo = fresh_repo(tmp_path)
        write(repo / "app.js", "console.log('x');\n")
        write(repo / "package.json", json.dumps(
            {"dependencies": {"left-pad": "^1.0.0"},
             "devDependencies": {"jest": "^29.0.0"}}
        ))
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        names = {(i["name"], i["via"]) for i in load(out)["invasive_species"]}
        assert ("left-pad", "package.json (dependencies)") in names
        assert ("jest", "package.json (devDependencies)") in names


class TestSpecimens:
    def test_python_metrics(self, demo_data):
        by_path = {s["relpath"]: s for s in demo_data["specimens"]}
        big = by_path["src/big.py"]
        assert big["functions"] == 2
        assert big["classes"] == 0
        assert big["doc_words"] > 0  # has docstrings
        old = by_path["src/old.py"]
        assert old["traits"].count("elusive") == 1  # no docs

    def test_traits(self, demo_data):
        by_path = {s["relpath"]: s for s in demo_data["specimens"]}
        assert "guardian" in by_path["tests/test_a.py"]["traits"]
        assert by_path["tests/test_a.py"]["red_list"]["status"] == "sanctuary"
        assert "irritable" in by_path["src/a.py"]["traits"]  # has TODO
        assert "diminutive" in by_path["requirements.txt"]["traits"]

    def test_todo_extraction(self, demo_data):
        by_path = {s["relpath"]: s for s in demo_data["specimens"]}
        a = by_path["src/a.py"]
        assert a["todos"] == 1
        sample = a["todo_samples"][0]
        assert sample["marker"] == "TODO"
        assert sample["line"] >= 1
        assert "cache" in sample["text"]
        assert by_path["src/old.py"]["todos"] == 1

    def test_colossal_trait(self, tmp_path):
        repo = fresh_repo(tmp_path)
        write(repo / "huge.py", "\n".join(["x = 1"] * 600) + "\n")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        s = load(out)["specimens"][0]
        assert "colossal" in s["traits"]

    def test_red_list_critical(self, tmp_path):
        repo = fresh_repo(tmp_path)
        body = "\n".join(
            ["# critically untested"] + [f"v{i} = {i}  # TODO fix {i}" for i in range(220)]
        )
        write(repo / "src" / "risky.py", body)
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        red = {r["relpath"]: r for r in load(out)["red_list"]}
        assert red["src/risky.py"]["status"] == "critically-untested"


class TestFoodWeb:
    def test_local_edge_direction(self, demo_data):
        by_path = {s["relpath"]: s for s in demo_data["specimens"]}
        assert by_path["src/a.py"]["diet_local"] == ["src/big.py"]
        assert by_path["src/big.py"]["preyed_on_by"] == ["src/a.py"]
        assert demo_data["food_web"]["edges"] == 1

    def test_keystone_requires_multiple_dependents(self, tmp_path):
        repo = fresh_repo(tmp_path)
        write(repo / "src" / "core.py", '"""Core."""\n')
        for i in range(3):
            write(repo / "src" / f"m{i}.py", f"from src.core import x{i}\n")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        data = load(out)
        by_path = {s["relpath"]: s for s in data["specimens"]}
        assert by_path["src/core.py"]["preyed_on_by"] == [
            "src/m0.py", "src/m1.py", "src/m2.py"
        ]
        core_id = by_path["src/core.py"]["id"]
        assert core_id in data["food_web"]["keystone"]
        # keystone trait needs >= 3 dependents
        assert "keystone" in by_path["src/core.py"]["traits"]

    def test_js_imports_recorded(self, demo_data):
        by_path = {s["relpath"]: s for s in demo_data["specimens"]}
        js = by_path["src/helper.js"]
        assert "./a" in js["diet_external"]

    def test_relative_import_resolves(self, tmp_path):
        repo = fresh_repo(tmp_path)
        write(repo / "pkg" / "__init__.py", "")
        write(repo / "pkg" / "leaf.py", '"""Leaf."""\n')
        write(repo / "pkg" / "stem.py", "from . import leaf\n")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        by_path = {s["relpath"]: s for s in load(out)["specimens"]}
        assert by_path["pkg/stem.py"]["diet_local"] == ["pkg/leaf.py"]


class TestLineage:
    def test_git_history_collected(self, tmp_path):
        repo = git_repo_with_history(tmp_path / "oldforest")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "-o", str(out))
        assert proc.returncode == 0, proc.stderr
        data = load(out)
        assert data["expedition"]["git_lineage"] is True
        by_path = {s["relpath"]: s for s in data["specimens"]}
        ancient = by_path["ancient.py"]
        assert ancient["touches"] == 1
        assert ancient["first_seen"].startswith("2020-01-01")
        assert ancient["age_days"] is not None and ancient["age_days"] > 1000
        assert "ancient-lineage" in ancient["traits"]

    def test_no_git_degrades_gracefully(self, demo, tmp_path):
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(demo), "-o", str(out))  # not a git repo
        assert proc.returncode == 0
        data = load(out)
        assert data["expedition"]["git_lineage"] is False
        assert any("lineage data unavailable" in n
                   for n in data["expedition"]["notes"])


class TestSkippingAndCaps:
    def test_excluded_dirs(self, tmp_path):
        repo = fresh_repo(tmp_path)
        write(repo / "node_modules" / "x.js", "var x;\n")
        write(repo / ".git" / "config", "[core]\n")
        write(repo / "keep.py", "keep = 1\n")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        data = load(out)
        paths = {s["relpath"] for s in data["specimens"]}
        assert paths == {"keep.py"}
        assert data["expedition"]["skipped"]["excluded_dirs"] >= 2

    def test_lockfile_excluded(self, tmp_path):
        repo = fresh_repo(tmp_path)
        write(repo / "package-lock.json", "{}")
        write(repo / "app.py", "x = 1\n")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        paths = {s["relpath"] for s in load(out)["specimens"]}
        assert "package-lock.json" not in paths

    def test_oversize_skipped(self, tmp_path):
        repo = fresh_repo(tmp_path)
        write(repo / "big.bin", "x\0y" * 7000)  # real null bytes
        write(repo / "ok.py", "x = 1\n")
        # a >1MB text file too
        write(repo / "huge.py", "y = 1\n" * 400_000)
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        data = load(out)
        paths = {s["relpath"] for s in data["specimens"]}
        assert paths == {"ok.py"}
        assert data["expedition"]["skipped"]["oversize"] == 1

    def test_max_files_cap(self, tmp_path):
        repo = fresh_repo(tmp_path)
        for i in range(5):
            write(repo / f"f{i}.py", "x = 1\n")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git",
                            "--max-files", "3", "-o", str(out))
        assert proc.returncode == 0
        assert load(out)["expedition"]["files_scanned"] == 3

    def test_depth_cap(self, tmp_path):
        repo = fresh_repo(tmp_path)
        deep = repo
        for i in range(8):  # d7 sits at directory-depth 8 (MAX_DEPTH)
            deep = deep / f"d{i}"
        # file at directory-depth 7 (kept) and one at depth 8 (too deep)
        kept_dir = repo
        for i in range(7):
            kept_dir = kept_dir / f"d{i}"
        write(kept_dir / "reachable.py", "x = 1\n")
        write(deep / "buried.py", "x = 1\n")
        write(repo / "top.py", "x = 1\n")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        data = load(out)
        paths = {s["relpath"] for s in data["specimens"]}
        assert "top.py" in paths
        assert any(p.endswith("reachable.py") for p in paths)
        assert all("buried" not in p for p in paths)
        assert data["expedition"]["skipped"]["too_deep"] >= 1

    def test_empty_repo(self, tmp_path):
        repo = fresh_repo(tmp_path)
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        data = load(out)
        assert data["expedition"]["files_scanned"] == 0
        assert data["ecosystem"]["specimens"] == 0

    def test_extra_excludes(self, tmp_path):
        repo = fresh_repo(tmp_path)
        write(repo / "vendor" / "a.py", "x = 1\n")
        write(repo / "keep.py", "x = 1\n")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git",
                            "--exclude", "vendor", "-o", str(out))
        assert proc.returncode == 0
        paths = {s["relpath"] for s in load(out)["specimens"]}
        assert "keep.py" in paths and "vendor/a.py" not in paths


class TestDeterminism:
    def test_repeat_runs_identical(self, demo, tmp_path):
        out1 = tmp_path / "fd1.json"
        out2 = tmp_path / "fd2.json"
        for out in (out1, out2):
            proc = run_fieldkit("map", str(demo), "--no-git", "-o", str(out))
            assert proc.returncode == 0
        assert strip_volatile(load(out1)) == strip_volatile(load(out2))


class TestReport:
    def test_report_content_matches_data(self, demo, tmp_path):
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(demo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        proc = run_fieldkit("report", str(out))
        assert proc.returncode == 0
        text = proc.stdout
        assert "FIELD REPORT" in text
        assert "6 specimens" in text
        assert "requests (via requirements.txt)" in text
        assert "SANCTUARY" in text
        assert "not authoritative" in text  # honesty disclaimer

    def test_report_empty_ecosystem(self, tmp_path):
        repo = fresh_repo(tmp_path)
        out = tmp_path / "fd.json"
        run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        proc = run_fieldkit("report", str(out))
        assert proc.returncode == 0
        assert "0 specimens" in proc.stdout


class TestUnits:
    def test_parse_git_date_handles_both_git_formats(self, fieldkit_mod):
        """Regression: newer git emits 'Z' for UTC; Python 3.10's
        fromisoformat rejects it. The parser must normalize both."""
        assert fieldkit_mod.parse_git_date("2020-01-01T00:00:00+00:00") is not None
        assert fieldkit_mod.parse_git_date("2020-01-01T00:00:00Z") is not None
        assert fieldkit_mod.parse_git_date("2020-01-01T00:00:00+05:00") is not None
        assert fieldkit_mod.parse_git_date("not a date") is None
        assert fieldkit_mod.parse_git_date("") is None

    def test_module_aliases(self, fieldkit_mod):
        aliases = fieldkit_mod.module_aliases("src/everglades/ingest.py")
        assert aliases == {"ingest", "everglades.ingest", "src.everglades.ingest"}
        pkg = fieldkit_mod.module_aliases("pkg/__init__.py")
        assert pkg == {"pkg"}

    def test_sanitize_strips_controls(self, fieldkit_mod):
        nasty = "\x1b[31mred\x1b[0m\x00\x07 noise \x0b vertical\ttab\nnewline"
        cleaned = fieldkit_mod.sanitize(nasty)
        assert "\x1b" not in cleaned
        assert "\x00" not in cleaned
        assert "\n" not in cleaned
        assert "red" in cleaned and "noise" in cleaned

    def test_sanitize_caps_length(self, fieldkit_mod):
        assert len(fieldkit_mod.sanitize("a" * 500, 160)) <= 160

    def test_is_test_file(self, fieldkit_mod):
        assert fieldkit_mod.is_test_file("tests/test_a.py")
        assert fieldkit_mod.is_test_file("pkg/a_test.py")
        assert fieldkit_mod.is_test_file("src/app.test.ts")
        assert not fieldkit_mod.is_test_file("src/app.py")
        assert not fieldkit_mod.is_test_file("src/contest.py")
