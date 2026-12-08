"""M5 task 9.4: store-backed CLI commands (seed, check, inspect) on a real Relate store.

Feature: m5-cli-demo.
Validates: Requirements 5.7, 6.6, 7.2, 7.6, 9.9
Tampering is test-only and applies to copies of a seeded store in tmp_path.
"""

from __future__ import annotations

import io
import json
import shutil
from pathlib import Path

import pytest

from opsmem.cli.bundle import BUNDLE_DIR, PATH_MAP
from opsmem.cli.main import main
from opsmem.gateway.demo import load_catalog, run_scenario
from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
CATALOG_DIR = ROOT / "fixtures" / "m4" / "demo"
PV = "t4101-procedure_1-v1"
SEED_VIEW = "fixtures/m1/t4101/topology_view_2.json"
SEED_HISTORY = "fixtures/m1/t4101/history_procedure_1.json"
EXPECTED_COUNTS = {
    "Component": 7, "ContractVersion": 2, "Execution": 41, "Observation": 1148,
    "Predicate": 7, "ProcedureVersion": 2, "Property": 28, "rel_total": 2389,
}


def cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(list(argv), stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


def counts_of(path: Path) -> dict:
    with OpsMemRepository(path, read_only=True) as repo:
        return {str(k): int(v) for k, v in repo.counts().items()}


@pytest.fixture(scope="module")
def seeded(tmp_path_factory) -> Path:
    store = tmp_path_factory.mktemp("m5store") / "store"
    code, out, err = cli("seed", "--out", str(store), "--root", str(ROOT))
    assert code == 0, err
    return store


@pytest.fixture()
def tampered(seeded, tmp_path) -> Path:
    """Copy of the seeded store whose revision-2 stored hash is replaced."""
    dst = tmp_path / "tampered"
    shutil.copytree(seeded, dst)
    repo = OpsMemRepository(dst)
    try:
        db = repo._require_writable()
        db.execute(
            "MATCH (c:ContractVersion {id: $cid}) SET c.content_hash = $h",
            {"cid": f"{PV}-contract-r2", "h": "0" * 64},
        )
    finally:
        repo.close()
    return dst


def state_path(scenario: dict) -> str:
    return str(ROOT / scenario["state_file"].replace("fixtures/m1/", f"{BUNDLE_DIR}/", 1))


def seed_store_runs() -> list[tuple[dict, dict]]:
    """Demo runs whose store equals the seeded one: same history file and topology view."""
    out = []
    for sc in load_catalog(CATALOG_DIR)["scenarios"]:
        if sc["history_files"] != [SEED_HISTORY]:
            continue
        for run in sc["runs"]:
            if run["topology_view"] == SEED_VIEW:
                out.append((sc, run))
    return out


# ------------------------------------------------------------------ seed


def test_seed_counts_and_determinism(seeded, tmp_path):
    assert {k: v for k, v in counts_of(seeded).items() if k in EXPECTED_COUNTS} == EXPECTED_COUNTS
    second = tmp_path / "second"
    code, out1, _ = cli("seed", "--out", str(second), "--root", str(ROOT), "--json")
    assert code == 0
    doc = json.loads(out1)
    assert doc["counts"] == counts_of(second) and doc["procedure_version_id"] == PV
    assert doc["contract_versions"] == 2
    again = tmp_path / "third"
    assert cli("seed", "--out", str(again), "--root", str(ROOT), "--json")[1] == out1
    assert counts_of(again) == counts_of(second)


def test_seed_refuses_existing_path_without_change(tmp_path):
    existing = tmp_path / "exists"
    existing.mkdir()
    (existing / "keep.txt").write_text("x")
    code, out, err = cli("seed", "--out", str(existing), "--root", str(ROOT))
    assert code == 4 and out == "" and err.startswith("error:")
    assert [p.name for p in existing.iterdir()] == ["keep.txt"]
    afile = tmp_path / "afile"
    afile.write_text("y")
    assert cli("seed", "--out", str(afile), "--root", str(ROOT))[0] == 4
    assert afile.read_text() == "y"


def _copy_root(tmp_path: Path) -> Path:
    root = tmp_path / "root"
    for sub in ("fixtures/m4", "fixtures/m5"):
        shutil.copytree(ROOT / sub, root / sub)
    return root


def test_seed_refuses_missing_and_altered_bundle(tmp_path):
    root = _copy_root(tmp_path)
    target = root / BUNDLE_DIR / "t4101" / "history_procedure_1.json"
    original = target.read_bytes()
    target.write_bytes(original + b" ")
    out1 = tmp_path / "o1"
    code, out, _ = cli("seed", "--out", str(out1), "--root", str(root))
    assert code == 3 and out == "" and not out1.exists()
    target.unlink()
    out2 = tmp_path / "o2"
    code, out, _ = cli("seed", "--out", str(out2), "--root", str(root))
    assert code == 4 and out == "" and not out2.exists()


# ------------------------------------------------------------------ check


def test_seed_store_runs_exist():
    runs = seed_store_runs()
    assert len(runs) >= 6, [(s["scenario_id"], r["contract_revision"]) for s, r in runs]


def test_check_equals_demo_assessment_and_leaves_counts(seeded):
    before = counts_of(seeded)
    for sc, run in seed_store_runs():
        demo = run_scenario(CATALOG_DIR, sc["scenario_id"], run["contract_revision"], path_map=PATH_MAP)
        demo_run = next(r for r in demo["runs"] if r["topology_view"] == run["topology_view"])
        args = ("check", "--store", str(seeded), "--state", state_path(sc),
                "--procedure-version", PV, "--contract-revision", str(run["contract_revision"]))
        code, out, err = cli(*args, "--json")
        assert code == 0, (sc["scenario_id"], err)
        assert json.loads(out)["assessment"] == demo_run["assessment"], sc["scenario_id"]
        code, text, _ = cli(*args)
        assert code == 0 and text == demo_run["text"], sc["scenario_id"]
    assert counts_of(seeded) == before


def test_check_usage_and_input_errors(seeded, tmp_path):
    sc, run = seed_store_runs()[0]
    st = state_path(sc)
    base = ("check", "--store", str(seeded), "--state", st)
    assert cli(*base, "--procedure-version", "other-pv", "--contract-revision", "2")[0] == 2
    assert cli(*base, "--procedure-version", PV, "--contract-revision", "9")[0] == 4
    assert cli(*base, "--procedure-version", PV, "--contract-revision", "2", "--index", "99")[0] == 4
    assert cli("check", "--store", str(tmp_path / "nope"), "--state", st,
               "--procedure-version", PV, "--contract-revision", "2")[0] == 4


def test_check_unknown_procedure_version_exit_4(seeded, tmp_path):
    sc, _ = seed_store_runs()[0]
    doc = json.loads(Path(state_path(sc)).read_text(encoding="utf-8"))
    doc["states"][0]["procedure_version_id"] = "no-such-pv"
    sp = tmp_path / "state.json"
    sp.write_text(json.dumps(doc), encoding="utf-8")
    code, out, err = cli("check", "--store", str(seeded), "--state", str(sp),
                         "--procedure-version", "no-such-pv", "--contract-revision", "1")
    assert code == 4 and out == "" and err.startswith("error:")


def test_check_tampered_contract_exit_3_with_error_assessment(tampered):
    sc = next(s for s, r in seed_store_runs() if r["contract_revision"] == 2)
    args = ("check", "--store", str(tampered), "--state", state_path(sc),
            "--procedure-version", PV, "--contract-revision", "2")
    code, out, _ = cli(*args, "--json")
    assert code == 3
    a = json.loads(out)["assessment"]
    assert a["error"] is not None and "ContractIntegrityError" in json.dumps(a["error"])
    assert a["disposition"] != "ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION"
    code, text, _ = cli(*args)
    assert code == 3 and "Assessment error" in text
    # revision 1 is untouched and still checks cleanly
    sc1 = next(s for s, r in seed_store_runs() if r["contract_revision"] == 1)
    assert cli("check", "--store", str(tampered), "--state", state_path(sc1),
               "--procedure-version", PV, "--contract-revision", "1")[0] == 0


# ------------------------------------------------------------------ inspect


def test_inspect_content_hash_verified_and_counts(seeded):
    before = counts_of(seeded)
    code, out, err = cli("inspect", "--store", str(seeded), "--procedure-version", PV, "--json")
    assert code == 0, err
    doc = json.loads(out)
    assert doc["procedure_version_id"] == PV
    assert doc["closure"] and doc["history"]
    assert [c["revision"] for c in doc["contracts"]] == [1, 2]
    assert all(c["hash_verified"] is True for c in doc["contracts"])
    assert [c["supersedes"] for c in doc["contracts"]][1] == doc["contracts"][0]["contract_version_id"]
    assert sum(len(c["predicates"]) for c in doc["contracts"]) == EXPECTED_COUNTS["Predicate"]
    for c in doc["contracts"]:
        assert c["unread"] == sorted(c["unread"])
    pids = [e["property_id"] for e in doc["closure"]]
    assert pids == sorted(pids)
    # deterministic, and text mode agrees on hash status
    assert cli("inspect", "--store", str(seeded), "--procedure-version", PV, "--json")[1] == out
    code, text, _ = cli("inspect", "--store", str(seeded), "--procedure-version", PV)
    assert code == 0 and text.count("hash_verified: true") == 2
    assert counts_of(seeded) == before


def test_inspect_unknown_procedure_version_exit_4(seeded, tmp_path):
    code, out, err = cli("inspect", "--store", str(seeded), "--procedure-version", "no-such-pv")
    assert code == 4 and out == "" and err.startswith("error:")
    assert cli("inspect", "--store", str(tmp_path / "nope"), "--procedure-version", PV)[0] == 4


def test_inspect_tampered_contract_hash_verified_false(tampered):
    code, out, _ = cli("inspect", "--store", str(tampered), "--procedure-version", PV, "--json")
    assert code == 0
    by_rev = {c["revision"]: c for c in json.loads(out)["contracts"]}
    assert by_rev[1]["hash_verified"] is True
    assert by_rev[2]["hash_verified"] is False
    assert by_rev[2]["content_hash"] == "0" * 64
    _, text, _ = cli("inspect", "--store", str(tampered), "--procedure-version", PV)
    assert "hash_verified: false" in text
