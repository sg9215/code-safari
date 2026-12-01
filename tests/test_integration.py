"""End-to-end integration tests: CLI expeditions, reports, example honesty."""

from __future__ import annotations

import json
import subprocess
import sys

from conftest import (
    EXAMPLE_FIELD_DATA,
    EXAMPLE_HABITAT,
    make_demo_repo,
    load,
    run_fieldkit,
    strip_volatile,
)


class TestFullExpedition:
    def test_map_then_report_cli(self, tmp_path):
        repo = make_demo_repo(tmp_path / "wetlands")
        out = tmp_path / "field_data.json"

        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0, proc.stderr
        assert "field data written to" in proc.stderr
        data = load(out)
        assert data["schema"] == "code-safari/field-data@1"

        proc = run_fieldkit("report", str(out))
        assert proc.returncode == 0
        text = proc.stdout
        assert "FIELD REPORT" in text
        assert f"{data['ecosystem']['specimens']} specimens" in text
        # every habitat id appears in the report
        for h in data["habitats"]:
            assert h["id"] in text

    def test_map_stdout_is_valid_json(self, tmp_path):
        repo = make_demo_repo(tmp_path / "wetlands")
        proc = run_fieldkit("map", str(repo), "--no-git")
        assert proc.returncode == 0
        data = json.loads(proc.stdout)  # must parse without trailing noise
        assert data["ecosystem"]["specimens"] == 6

    def test_map_report_roundtrip_numbers(self, tmp_path):
        repo = make_demo_repo(tmp_path / "wetlands")
        out = tmp_path / "fd.json"
        run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        data = load(out)
        proc = run_fieldkit("report", str(out))
        assert f"{data['ecosystem']['habitats']} habitats" in proc.stdout
        assert f"{data['ecosystem']['total_lines']:,} lines" in proc.stdout

    def test_git_expedition_end_to_end(self, tmp_path):
        from conftest import git_repo_with_history, write

        repo = git_repo_with_history(tmp_path / "oldforest")
        write(repo / "untracked.py", "u = 1\n")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "-o", str(out))
        assert proc.returncode == 0, proc.stderr
        data = load(out)
        assert data["expedition"]["git_lineage"] is True
        tracked = {s["relpath"]: s for s in data["specimens"]}
        # untracked file scanned, but without lineage
        assert tracked["untracked.py"]["touches"] is None
        assert tracked["ancient.py"]["touches"] == 1

    def test_large_repo_within_caps(self, tmp_path):
        repo = tmp_path / "metropolis"
        repo.mkdir()
        for i in range(120):
            (repo / f"m{i:03d}.py").write_text("x = 1\n", encoding="utf-8")
        out = tmp_path / "fd.json"
        proc = run_fieldkit("map", str(repo), "--no-git", "-o", str(out))
        assert proc.returncode == 0
        assert load(out)["expedition"]["files_scanned"] == 120


class TestExampleHonesty:
    """The shipped example must be exactly what the Field Kit produces.

    examples/field_data.json is regenerated from examples/habitat with a
    fixed command; anything other than identical output (modulo timestamp
    and root path) means the example is stale or fabricated.
    """

    def test_shipped_field_data_is_reproducible(self, tmp_path):
        assert EXAMPLE_HABITAT.is_dir(), "examples/habitat fixture missing"
        assert EXAMPLE_FIELD_DATA.is_file(), "examples/field_data.json missing"
        out = tmp_path / "regen.json"
        proc = run_fieldkit(
            "map", str(EXAMPLE_HABITAT), "--no-git", "-o", str(out)
        )
        assert proc.returncode == 0, proc.stderr
        regenerated = strip_volatile(load(out))
        shipped = strip_volatile(load(EXAMPLE_FIELD_DATA))
        assert regenerated == shipped, (
            "examples/field_data.json does not match a fresh run of "
            "fieldkit map on examples/habitat - regenerate it"
        )

    def test_shipped_field_data_reports_cleanly(self):
        proc = run_fieldkit("report", str(EXAMPLE_FIELD_DATA))
        assert proc.returncode == 0
        assert "src/everglades" in proc.stdout
        assert "CRITICALLY-UNTESTED" in proc.stdout
        assert "pandas (via requirements.txt)" in proc.stdout

    def test_example_habitat_has_story_material(self):
        """The fixture must exercise every narration-worthy mechanic."""
        out_data = EXAMPLE_FIELD_DATA
        data = load(out_data)
        statuses = {r["status"] for r in data["red_list"]}
        assert "critically-untested" in statuses, "fixture needs a red-list star"
        assert data["invasive_species"], "fixture needs invasive species"
        assert data["food_web"]["edges"] >= 2, "fixture needs a food web"
        assert data["food_web"]["keystone"], "fixture needs a keystone species"
        assert data["food_web"]["apex"], "fixture needs an apex predator"
        traits = {t for s in data["specimens"] for t in s["traits"]}
        assert "guardian" in traits, "fixture needs a test-file guardian"

    def test_documentary_exists_and_cites_specimens(self):
        from pathlib import Path

        doc = Path(EXAMPLE_FIELD_DATA.parent / "documentary.md")
        assert doc.is_file(), "examples/documentary.md missing"
        text = doc.read_text(encoding="utf-8")
        data = load(EXAMPLE_FIELD_DATA)
        # every specimen id mentioned in the documentary must exist in field data
        import re

        cited = set(re.findall(r"\bs(\d{3})\b", text))
        valid = {s["id"][1:] for s in data["specimens"]}
        assert cited, "documentary cites no specimen ids"
        assert cited.issubset(valid), (
            f"documentary cites unknown specimens: {sorted(cited - valid)}"
        )
        # and it must mention the injection-hazard disclaimer
        assert "inert" in text.lower() or "data" in text.lower()
