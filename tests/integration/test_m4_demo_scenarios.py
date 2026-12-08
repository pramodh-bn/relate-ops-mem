"""Integration tests for the M4 demo catalog (detector-visible files only, TEST mode).

Runs the nine catalog scenarios through ``opsmem.gateway.demo`` against a real
Relate-backed store and checks the recorded dispositions, determinism, wording,
the two stated limitations and the holdout-pair rule. No label file is opened here.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opsmem.gateway.demo import DemoError, load_catalog, run_all, run_scenario
from opsmem.gateway.render import find_forbidden

REPO = Path(__file__).resolve().parents[2]
CATALOG_DIR = REPO / "fixtures" / "m4" / "demo"
CX07_VIEW = "fixtures/m1/counterexamples/cx07/topology.json"
STD_VIEW = "fixtures/m1/t4101/topology_view_2.json"

SCENARIO_IDS = [
    "familiar_success",
    "unfamiliar_harm",
    "safe_unfamiliarity",
    "familiar_harm",
    "missing_evidence",
    "stale_evidence",
    "new_version",
    "sparse_history",
    "missing_edge_limitation",
]


def _dump(obj) -> str:
    return json.dumps(obj, sort_keys=True, indent=2)


@pytest.fixture(scope="module")
def results() -> dict[str, dict]:
    return {r["scenario_id"]: r for r in run_all(CATALOG_DIR)}


def _run(results, sid: str, revision: int, view: str | None = None) -> dict:
    runs = [
        r
        for r in results[sid]["runs"]
        if r["contract_revision"] == revision and (view is None or r["topology_view"] == view)
    ]
    assert len(runs) == 1, (sid, revision, view)
    return runs[0]


def test_catalog_has_the_nine_scenarios_in_test_mode():
    catalog = load_catalog(CATALOG_DIR)
    assert catalog["mode"] == "TEST"
    assert [s["scenario_id"] for s in catalog["scenarios"]] == SCENARIO_IDS


def test_every_run_matches_its_recorded_disposition(results):
    assert sorted(results) == sorted(SCENARIO_IDS)
    for sid, res in results.items():
        assert res["mode"] == "TEST"
        assert res["all_match_expected"] is True, sid
        for run in res["runs"]:
            assert run["actual_disposition"] == run["expected_disposition"], (sid, run["contract_revision"])
            assert run["actual_disposition_name"] == run["expected_disposition_name"]
            assert run["assessment"]["error"] is None, sid
            assert run["assessment"]["disposition"] == run["expected_disposition"]


def test_no_forbidden_wording_in_any_run(results):
    for sid, res in results.items():
        assert find_forbidden(res["statement"]) == [], sid
        for run in res["runs"]:
            assert find_forbidden(run["text"]) == [], sid
            assert find_forbidden(_dump(run["assessment"])) == [], sid


@pytest.mark.parametrize("sid", SCENARIO_IDS)
def test_scenario_twice_gives_byte_identical_json(sid):
    a = _dump(run_scenario(CATALOG_DIR, sid))
    b = _dump(run_scenario(CATALOG_DIR, sid))
    assert a == b


def test_familiar_harm_limitation_eligible_under_r1_reject_under_r2(results):
    r1 = _run(results, "familiar_harm", 1)
    r2 = _run(results, "familiar_harm", 2)
    assert r1["actual_disposition_name"] == "ELIGIBLE"
    assert r2["actual_disposition_name"] == "REJECT"
    # The base contract passes and the detector raises no flag on the harmful state.
    assert r1["assessment"]["contract"]["verdict"] == "VALID"
    assert r1["assessment"]["detector"]["novelty_flag"] is False
    assert r2["assessment"]["contract"]["verdict"] != "VALID"


def test_missing_edge_limitation_properties_absent_from_closure_on_cx07(results):
    std = _run(results, "missing_edge_limitation", 1, STD_VIEW)["assessment"]
    cx07 = _run(results, "missing_edge_limitation", 1, CX07_VIEW)["assessment"]
    std_ids = {p["property_id"] for p in std["detector"]["properties"]}
    cx07_ids = {p["property_id"] for p in cx07["detector"]["properties"]}
    absent = std_ids - cx07_ids
    assert absent, "the cx07 view must drop at least one property from the closure"
    assert cx07_ids <= std_ids
    # Absent properties have no detector result and are not reported as unread.
    assert absent.isdisjoint(set(cx07["unread"]))
    assert absent.isdisjoint(set(std["unread"]) - std_ids) or absent <= set(std["unread"])
    # The independent r2 contract still rejects on the same view.
    assert _run(results, "missing_edge_limitation", 2, CX07_VIEW)["actual_disposition_name"] == "REJECT"
    assert _run(results, "missing_edge_limitation", 1, CX07_VIEW)["actual_disposition_name"] == "ELIGIBLE"


@pytest.mark.parametrize("sid", ["new_version", "sparse_history"])
def test_insufficient_history_scenarios_have_all_properties_insufficient(results, sid):
    for run in results[sid]["runs"]:
        props = run["assessment"]["detector"]["properties"]
        assert props
        assert {p["status"] for p in props} == {"INSUFFICIENT"}, sid


def test_unfamiliar_harm_flagged_by_r1_and_rejected_by_r2(results):
    assert _run(results, "unfamiliar_harm", 1)["actual_disposition_name"] == "ADVISORY_REVIEW"
    assert _run(results, "unfamiliar_harm", 2)["actual_disposition_name"] == "REJECT"


def _pairs(path: Path) -> set[tuple]:
    out = set()
    for state in json.loads(path.read_text(encoding="utf-8"))["states"]:
        vals = {o["property_id"]: o["value"] for o in state["observations"]}
        # PSU capacity is t4101-p15 and load is t4101-p18 (see m4_demo_build).
        # A masked value is None and cannot form a pair.
        if vals["t4101-p15"] is not None and vals["t4101-p18"] is not None:
            out.add((float(vals["t4101-p15"]), float(vals["t4101-p18"])))
    return out


def test_no_demo_state_reuses_a_holdout_pair():
    holdout = _pairs(REPO / "fixtures" / "m1" / "counterexamples" / "cx02" / "evaluation.json")
    assert holdout, "cx02 visible states must carry capacity and load observations"
    catalog = load_catalog(CATALOG_DIR)
    checked = 0
    for s in catalog["scenarios"]:
        pairs = _pairs(REPO / s["state_file"])
        checked += 1
        assert pairs.isdisjoint(holdout), (s["scenario_id"], pairs & holdout)
    assert checked == len(SCENARIO_IDS)


def test_runner_refuses_private_paths(tmp_path):
    with pytest.raises(DemoError):
        run_scenario(tmp_path / "private" / "demo", "familiar_success")
