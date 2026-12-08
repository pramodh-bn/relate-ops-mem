"""M5 integration: `python -m opsmem demo` (and bundle checks for `seed`) in subprocesses.

Requirements 3.1-3.4, 3.7, 3.9-3.11, 11.2, 11.3, 11.6. Real Relate store, no mocks.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
CATALOG = REPO / "fixtures" / "m4" / "demo" / "scenarios.json"
# Directories the demo needs (read from common.find_root, catalog_paths and bundle).
LAYOUT_DIRS = ("fixtures/m4/demo", "fixtures/m4/contracts", "fixtures/m5/demo_bundle")


def _run(args, cwd, root=None):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [sys.executable, "-m", "opsmem", *args]
    if root is not None:
        cmd += ["--root", str(root)]
    return subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, timeout=300)


def _tree_hashes(base: Path) -> dict[str, str]:
    out = {}
    for p in sorted(base.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            out[p.relative_to(base).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _copy_layout(dest: Path) -> Path:
    for rel in LAYOUT_DIRS:
        shutil.copytree(REPO / rel, dest / rel)
    return dest


@pytest.fixture(scope="module")
def catalog():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def demo_text():
    r = _run(["demo"], REPO)
    return r


def test_demo_text_all_runs_match(demo_text, catalog):
    assert demo_text.returncode == 0, demo_text.stderr
    out = demo_text.stdout.decode("utf-8")
    assert b"\r" not in demo_text.stdout
    assert out.startswith("OpsMem is advisory procedure-specific familiarity.")
    assert len(catalog["scenarios"]) == 9
    assert sum(len(s["runs"]) for s in catalog["scenarios"]) == 13
    assert "matching runs: 13/13" in out
    assert "match no" not in out
    for sc in catalog["scenarios"]:
        assert f"SCENARIO {sc['scenario_id']}" in out
        assert sc["statement"] in out


def test_demo_json_summary_and_runs(catalog):
    r = _run(["demo", "--json"], REPO)
    assert r.returncode == 0, r.stderr
    doc = json.loads(r.stdout)
    assert doc["summary"] == {"scenarios": 9, "runs": 13, "matching_runs": 13}
    runs = [run for sc in doc["scenarios"] for run in sc["runs"]]
    assert len(runs) == 13 and all(run["matches_expected"] for run in runs)
    assert [sc["scenario_id"] for sc in doc["scenarios"]] == [s["scenario_id"] for s in catalog["scenarios"]]
    assert doc["claim_notice"].startswith("OpsMem is advisory")


def test_demo_json_byte_identical_across_processes():
    a = _run(["demo", "--json"], REPO)
    b = _run(["demo", "--json"], REPO)
    assert a.returncode == b.returncode == 0
    assert a.stdout == b.stdout and a.stdout
    assert hashlib.sha256(a.stdout).hexdigest() == hashlib.sha256(b.stdout).hexdigest()


def test_select_scenario_and_revision():
    r = _run(["demo", "--scenario", "unfamiliar_harm", "--revision", "2"], REPO)
    assert r.returncode == 0, r.stderr
    out = r.stdout.decode("utf-8")
    assert "SCENARIO unfamiliar_harm" in out
    assert "revision 2: expected REJECT, actual REJECT, match yes" in out
    assert "matching runs: 1/1" in out
    assert "revision 1:" not in out and "SCENARIO familiar_success" not in out


def test_select_scenario_all_revisions_json():
    r = _run(["demo", "--scenario", "unfamiliar_harm", "--json"], REPO)
    assert r.returncode == 0, r.stderr
    doc = json.loads(r.stdout)
    assert doc["summary"] == {"scenarios": 1, "runs": 2, "matching_runs": 2}


def test_unknown_scenario_exit_2():
    r = _run(["demo", "--scenario", "no_such_scenario"], REPO)
    assert r.returncode == 2
    assert r.stdout == b""
    assert b"no_such_scenario" in r.stderr


def test_revision_without_runs_exit_2():
    r = _run(["demo", "--scenario", "familiar_success", "--revision", "1"], REPO)
    assert r.returncode == 2 and r.stdout == b""


def test_layout_copy_without_m1_exits_0(tmp_path):
    root = _copy_layout(tmp_path / "layout")
    assert not (root / "fixtures" / "m1").exists()
    r = _run(["demo", "--json"], tmp_path, root=root)
    assert r.returncode == 0, r.stderr
    doc = json.loads(r.stdout)
    assert doc["summary"]["matching_runs"] == 13
    # same bytes as the run from the repository
    assert r.stdout == _run(["demo", "--json"], REPO).stdout


def test_layout_copy_found_from_cwd_without_root(tmp_path):
    root = _copy_layout(tmp_path / "layout")
    r = _run(["demo"], root)
    assert r.returncode == 0, r.stderr


def test_missing_catalog_file_exit_4_creates_nothing(tmp_path):
    root = _copy_layout(tmp_path / "layout")
    (root / "fixtures/m4/demo/states/familiar_success.json").unlink()
    before = _tree_hashes(tmp_path)
    r = _run(["demo"], tmp_path, root=root)
    assert r.returncode == 4
    assert r.stdout == b""
    assert b"familiar_success.json" in r.stderr
    assert _tree_hashes(tmp_path) == before


def test_missing_contract_file_exit_4(tmp_path):
    root = _copy_layout(tmp_path / "layout")
    (root / "fixtures/m4/contracts/t4101-procedure_1-v1.contract_r2.json").unlink()
    before = _tree_hashes(tmp_path)
    r = _run(["demo", "--json"], tmp_path, root=root)
    assert r.returncode == 4 and r.stdout == b""
    assert _tree_hashes(tmp_path) == before


@pytest.mark.parametrize("command", ["demo", "seed"])
def test_changed_bundle_byte_exit_3_empty_stdout(tmp_path, command):
    root = _copy_layout(tmp_path / "layout")
    target = root / "fixtures/m5/demo_bundle/t4101/topology_view_2.json"
    data = bytearray(target.read_bytes())
    data[len(data) // 2] ^= 0x01
    target.write_bytes(bytes(data))
    args = [command]
    if command == "seed":
        args += ["--out", str(tmp_path / "store")]
    before = _tree_hashes(tmp_path)
    r = _run(args, tmp_path, root=root)
    assert r.returncode == 3, r.stderr
    assert r.stdout == b""
    assert r.stderr
    assert not (tmp_path / "store").exists()
    assert _tree_hashes(tmp_path) == before


def test_repository_files_unchanged_by_demo():
    before = _tree_hashes(REPO / "fixtures")
    for args in (["demo"], ["demo", "--json"], ["demo", "--scenario", "unfamiliar_harm"]):
        assert _run(args, REPO).returncode == 0
    assert _tree_hashes(REPO / "fixtures") == before
    status = subprocess.run(
        ["git", "status", "--porcelain", "--", "fixtures"], cwd=str(REPO), capture_output=True, text=True
    )
    if status.returncode == 0:
        # untracked M5 bundle files may be present before commit; no tracked fixture is modified
        assert not [ln for ln in status.stdout.splitlines() if ln.startswith((" M", "M ", " D", "D "))]
