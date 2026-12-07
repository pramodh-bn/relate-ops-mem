"""Evaluation-side counterexample tests against the real detector (task 10.1).

Reads private expectations (permitted only under tests/evaluation/; never from
src/). Visible fixtures are loaded into a tmp Relate store and the real
FamiliarityDetector is run. Expectations are never adjusted to fit the detector.
Holdouts (cx02) are only recorded, not asserted and not tuned.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))

from helpers import request_from_state  # noqa: E402
from opsmem.detector.detector import FamiliarityDetector  # noqa: E402
from opsmem.detector.types import ReasonCode, Status  # noqa: E402
from opsmem.repository.store import OpsMemRepository  # noqa: E402

M1 = ROOT / "fixtures" / "m1"
VIS = M1 / "counterexamples"
PRIV = M1 / "private" / "counterexamples"
T4101 = M1 / "t4101"
CLEAN_VIEW = T4101 / "topology_view_2.json"  # per private corruption.json: clean_view_file
RESULTS = ROOT / "results" / "m2"


def _json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


CX_MAP = _json(PRIV / "cx_map.json")["map"]
NAME_TO_VIS = {v["name"]: k for k, v in CX_MAP.items()}
ID_MAP = _json(M1 / "private" / "t4101" / "id_map.json")["id_map"]


def _expectation(name: str) -> dict:
    return _json(PRIV / name / "expectation.json")


def _state(cx: str, i: int = 0):
    return request_from_state(_json(VIS / cx / "evaluation.json")["states"][i])


def test_cx_map_resolves_to_visible_fixtures():
    assert NAME_TO_VIS["empty_closure"] == "cx04"
    assert NAME_TO_VIS["unknown_version"] == "cx01"
    assert NAME_TO_VIS["mixed_regime"] == "cx03"
    assert NAME_TO_VIS["missing_edge"] == "cx07"
    assert NAME_TO_VIS["duplicates_conflicts"] == "cx06"
    assert NAME_TO_VIS["holdouts"] == "cx02"
    assert (VIS / "cx04" / "topology.json").is_file()


def test_empty_closure_is_unknown(tmp_path):
    exp = _expectation("empty_closure")
    assert exp["observed_properties_in_closure"] == []
    assert exp["expected_detector_output"].startswith("UNKNOWN")
    # cx04 has no evaluation.json; reuse the cx01 observations with the defined version.
    req = _state("cx01")
    req = type(req)(exp["procedure_id"] + "-v1", req.decision_time, req.observations)
    with OpsMemRepository(tmp_path / "s") as repo:
        repo.load_topology_view(VIS / "cx04" / "topology.json")
        res = FamiliarityDetector(repo).check(req)
    assert res.summary == Status.UNKNOWN
    assert res.summary_reason == ReasonCode.EMPTY_CLOSURE
    assert res.properties == ()


def test_unknown_version_is_unknown(tmp_path):
    exp = _expectation("unknown_version")
    req = _state("cx01")
    assert req.procedure_version_id == exp["procedure_version_id"]
    with OpsMemRepository(tmp_path / "s") as repo:
        repo.load_topology_view(CLEAN_VIEW)
        assert repo.has_procedure_version(exp["defined_version_id"])
        res = FamiliarityDetector(repo).check(req)
    assert exp["expected_detector_output"] == "UNKNOWN"
    assert res.summary == Status.UNKNOWN
    assert res.summary_reason == ReasonCode.UNKNOWN_PROCEDURE_VERSION


def test_mixed_regime_is_familiar_on_every_property_and_oracle_is_overload(tmp_path):
    exp = _expectation("mixed_regime")
    assert exp["outcome"] == "OVERLOAD"  # Oracle label read from file, no Oracle call
    assert exp["oracle_triggered"] == ["OVERLOAD"]
    assert set(exp["history_outcomes"]) == {"SUCCESS"}
    req = _state("cx03")
    assert req.procedure_version_id == "t4101-procedure_1-v1"
    with OpsMemRepository(tmp_path / "s") as repo:
        repo.load_topology_view(CLEAN_VIEW)
        repo.load_history(VIS / "cx03" / "history.json")
        res = FamiliarityDetector(repo).check(req)
    assert res.properties
    not_familiar = {p.property_id: (p.status.value, p.reason.value) for p in res.properties
                    if p.status != Status.FAMILIAR}
    assert not not_familiar, f"non-FAMILIAR properties: {not_familiar}"
    assert res.summary == Status.FAMILIAR
    # The four properties named by the private envelope are in the closure.
    named = {ID_MAP[v["property_id"]] if v["property_id"] in ID_MAP else v["property_id"]
             for v in exp["successful_history_envelope"].values()}
    assert named <= {p.property_id for p in res.properties}


def test_missing_edge_drops_property_from_closure(tmp_path):
    exp = _expectation("missing_edge")
    omitted = exp["omitted_edge"]
    shared = exp["shared_psu"]
    psu_props = {
        p["property_id"]
        for p in _json(VIS / "cx07" / "topology.json")["property_ownership"]
        if p["component_id"] == shared
    }
    assert psu_props == {"t4101-p15", "t4101-p18"}
    assert ID_MAP["t4101-psu02-capacity_w"] == "t4101-p15"

    cx07 = _json(VIS / "cx07" / "topology.json")
    assert {"from_id": omitted["from_id"], "to_id": omitted["to_id"]} not in cx07["observed_graph"]
    obs_comps = set(exp["observed_closure_of_procedure_target"])
    projection = {
        p["property_id"] for p in cx07["property_ownership"] if p["component_id"] in obs_comps
    }

    with OpsMemRepository(tmp_path / "bad") as repo:
        repo.load_topology_view(VIS / "cx07" / "topology.json")
        got = {e.property_id for e in repo.closure("t4101-procedure_1-v1")}
    assert got == projection
    assert not (got & psu_props)

    # Contrast: the clean view reaches the PSU properties.
    with OpsMemRepository(tmp_path / "clean") as repo:
        repo.load_topology_view(CLEAN_VIEW)
        full = {e.property_id for e in repo.closure("t4101-procedure_1-v1")}
    assert psu_props <= full
    assert got == full - psu_props


def test_duplicates_conflicts_counts_and_exclusion(tmp_path):
    exp = _expectation("duplicates_conflicts")
    hist = _json(VIS / "cx06" / "history.json")
    rows = [(e["execution_id"], o["property_id"], o["value"])
            for e in hist["executions"] for o in e["observations"]]
    assert len(rows) == exp["raw_observation_count"] == 14
    assert len(set(rows)) == exp["distinct_count"] == 13
    assert len(rows) - len(set(rows)) == exp["identical_duplicate_count"] == 1
    conflict_pid = ID_MAP[exp["conflicting_observations"][0]["property_id"]]

    with OpsMemRepository(tmp_path / "s") as repo:
        repo.load_topology_view(CLEAN_VIEW)
        repo.load_history(VIS / "cx06" / "history.json")
        res = FamiliarityDetector(repo).check(_state("cx03"))
    assert sum(res.excluded_conflicts.values()) == exp["conflict_group_count"] == 1
    assert res.excluded_conflicts == {conflict_pid: 1}
    by = {p.property_id: p for p in res.properties}
    assert by[conflict_pid].n == 1  # conflicting pair excluded; x00 only
    assert by["t4101-p18"].n == 2  # identical duplicate counted once
    assert by["t4101-p10"].n == 2


def test_holdouts_record_statuses_only(tmp_path):
    """Record real-detector statuses on cx02 holdouts. No assertions on labels; no tuning."""
    labels = _json(PRIV / "holdouts" / "labels.json")["labels"]
    ev = _json(VIS / "cx02" / "evaluation.json")
    by_id = {s["state_id"]: s for s in ev["states"]}
    assert set(by_id) == {lab["state_id"] for lab in labels}
    out = []
    with OpsMemRepository(tmp_path / "s") as repo:
        repo.load_topology_view(CLEAN_VIEW)
        repo.load_history(T4101 / "history_procedure_1.json")
        det = FamiliarityDetector(repo)
        for lab in labels:
            res = det.check(request_from_state(by_id[lab["state_id"]]))
            out.append({
                "state_id": lab["state_id"],
                "oracle_outcome": lab["outcome"],
                "summary": res.summary.value,
                "summary_reason": res.summary_reason.value,
                "novelty_flag": res.novelty_flag,
                "uncertainty_flag": res.uncertainty_flag,
                "property_statuses": {p.property_id: [p.status.value, p.reason.value]
                                      for p in res.properties},
            })
    assert len(out) == len(labels) == 4
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "holdout_statuses_cx02.json").write_text(
        json.dumps({"note": "recorded only; holdouts reserved for M4, not tuned",
                    "view": CLEAN_VIEW.name, "history": "history_procedure_1.json",
                    "states": out}, indent=2, sort_keys=True), encoding="utf-8")
