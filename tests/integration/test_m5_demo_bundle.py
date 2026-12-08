"""M5 task 5.3: bundle equals fixtures/m1 sources; demo through the bundle equals M4 expectations.

Validates: Requirements 13.5, 13.7
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from opsmem.cli.bundle import BUNDLE_DIR, MANIFEST_NAME, PATH_MAP
from opsmem.gateway.demo import run_all

ROOT = Path(__file__).resolve().parents[2]
CATALOG_DIR = ROOT / "fixtures" / "m4" / "demo"
HAVE_M1 = (ROOT / "fixtures" / "m1" / "t4101").is_dir()
NO_M1 = "fixtures/m1 not present (clean clone)"


@pytest.mark.skipif(not HAVE_M1, reason=NO_M1)
def test_bundle_files_equal_fixtures_m1_sources():
    manifest = json.loads((ROOT / BUNDLE_DIR / MANIFEST_NAME).read_bytes())
    assert len(manifest["files"]) == 6
    for e in manifest["files"]:
        src = ROOT / e["source"]
        assert src.read_bytes() == (ROOT / BUNDLE_DIR / e["name"]).read_bytes(), e["name"]


@pytest.mark.skipif(not HAVE_M1, reason=NO_M1)
def test_build_script_check_reproduces_manifest():
    import os

    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    proc = subprocess.run(
        [sys.executable, "-m", "opsmem.evaluation.demo_bundle", "check", "--root", str(ROOT)],
        capture_output=True, text=True, env=env, cwd=ROOT, timeout=300,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "bundle check: OK" in proc.stdout


def _expected_from_catalog():
    doc = json.loads((CATALOG_DIR / "scenarios.json").read_bytes())
    return [
        (s["scenario_id"], [(r["contract_revision"], r["expected_disposition"]) for r in s["runs"]])
        for s in doc["scenarios"]
    ]


def test_run_all_through_bundle_matches_recorded_m4_expectations():
    results = run_all(CATALOG_DIR, path_map=PATH_MAP)
    expected = _expected_from_catalog()
    assert len(results) == 9 and len(expected) == 9
    assert sum(len(r["runs"]) for r in results) == 13
    actual = [
        (r["scenario_id"], [(x["contract_revision"], x["actual_disposition"]) for x in r["runs"]])
        for r in results
    ]
    assert actual == expected
    for r in results:
        assert r["all_match_expected"] is True
        assert all(x["matches_expected"] for x in r["runs"])


@pytest.mark.skipif(not HAVE_M1, reason=NO_M1)
def test_run_all_through_bundle_equals_run_all_on_fixtures_m1():
    via_bundle = run_all(CATALOG_DIR, path_map=PATH_MAP)
    direct = run_all(CATALOG_DIR)
    assert via_bundle == direct
