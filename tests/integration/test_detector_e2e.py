"""End-to-end detector test on the detector-visible t4101 demo fixture.

Loads the real topology view and history JSON into a temporary Relate store and
runs the real FamiliarityDetector. Expected values are computed from the same
visible JSON by independent Python code. No private labels are read here.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from opsmem.detector.config import DETECTOR_VERSION, DetectorConfig
from opsmem.detector.detector import FamiliarityDetector
from opsmem.detector.types import ReasonCode, Status
from opsmem.repository.store import OpsMemRepository
from tests.helpers import parse_ts, request_from_state

FIX = Path(__file__).resolve().parents[2] / "fixtures" / "m1_demo" / "t4101"
PV1 = "t4101-procedure_1-v1"
PV2 = "t4101-procedure_2-v1"
PRECEDENCE = [Status.UNKNOWN, Status.INSUFFICIENT, Status.UNFAMILIAR, Status.FAMILIAR]


def _load(name: str):
    return json.loads((FIX / name).read_text())


@pytest.fixture(scope="module")
def states():
    return _load("evaluation.json")["states"]


@pytest.fixture(scope="module")
def full_repo(tmp_path_factory):
    path = tmp_path_factory.mktemp("e2e_full") / "store"
    with OpsMemRepository(path) as repo:
        repo.load_topology_view(FIX / "topology_view_1.json")
        repo.load_history(FIX / "history_procedure_1.json")
        repo.load_history(FIX / "history_procedure_2.json")
        yield repo


@pytest.fixture(scope="module")
def sparse_repo(tmp_path_factory):
    path = tmp_path_factory.mktemp("e2e_sparse") / "store"
    with OpsMemRepository(path) as repo:
        repo.load_topology_view(FIX / "topology_view_1.json")
        repo.load_history(FIX / "history_procedure_1_sparse.json")
        yield repo


def _ranges(history_file: str):
    """Independent (type, unit)-keyed stats from visible JSON: SUCCESS, non-null,
    non-conflict observations only."""
    stats: dict = {}
    for ex in _load(history_file)["executions"]:
        if ex["outcome"] != "SUCCESS":
            continue
        for o in ex["observations"]:
            if o["conflict"] or o["value"] is None:
                continue
            g = stats.setdefault(
                (o["property_id"], o["type"], o["unit"]), {"ex": set(), "vals": []}
            )
            g["ex"].add(ex["execution_id"])
            g["vals"].append(o["value"])
    return stats


def _in_history_range(stats, obs) -> bool:
    g = stats.get((obs["property_id"], obs["type"], obs["unit"]))
    if g is None or len(g["ex"]) < DetectorConfig().n_min:
        return False
    v = obs["value"]
    if isinstance(v, bool) or isinstance(v, str):
        return any(type(s) is type(v) and s == v for s in g["vals"])
    return min(g["vals"]) <= v <= max(g["vals"])


def _fresh(state, obs) -> bool:
    age = (parse_ts(state["decision_time"]) - parse_ts(obs["observed_at"])).total_seconds()
    return 0 <= age <= DetectorConfig().freshness_seconds


def _states_for(states, pv):
    return [s for s in states if s["procedure_version_id"] == pv]


# ---------------------------------------------------------------- structure


def test_structure_over_all_procedure_1_states(full_repo, states):
    det = FamiliarityDetector(full_repo, DetectorConfig())
    closure_ids = sorted(e.property_id for e in full_repo.closure(PV1))
    assert closure_ids

    for state in _states_for(states, PV1):
        res = det.check(request_from_state(state))
        d = res.to_dict()

        assert [p.property_id for p in res.properties] == closure_ids
        statuses = {p.status for p in res.properties}
        expected = next(s for s in PRECEDENCE if s in statuses)
        assert res.summary is expected, state["state_id"]
        assert res.novelty_flag == (Status.UNFAMILIAR in statuses)
        assert res.uncertainty_flag == (
            Status.UNKNOWN in statuses or Status.INSUFFICIENT in statuses
        )
        assert d["config"] == {"n_min": 20, "freshness_seconds": 60}
        assert res.detector_version == DETECTOR_VERSION
        assert res.procedure_version_id == PV1

        # masked observation in the request always yields UNKNOWN for that property
        masked = {o["property_id"] for o in state["observations"] if o["masked"]}
        for p in res.properties:
            if p.property_id in masked:
                assert p.status is Status.UNKNOWN
                assert p.reason is ReasonCode.MASKED


def test_deterministic_across_two_runs(full_repo, states):
    det = FamiliarityDetector(full_repo, DetectorConfig())
    reqs = [request_from_state(s) for s in _states_for(states, PV1)[:25]]
    first = [json.dumps(det.check(r).to_dict(), sort_keys=True) for r in reqs]
    second = [json.dumps(det.check(r).to_dict(), sort_keys=True) for r in reqs]
    assert first == second


def test_custom_config_is_recorded(full_repo, states):
    cfg = DetectorConfig(n_min=5, freshness_seconds=120)
    res = FamiliarityDetector(full_repo, cfg).check(
        request_from_state(_states_for(states, PV1)[0])
    )
    assert res.config == cfg
    assert res.to_dict()["config"] == {"n_min": 5, "freshness_seconds": 120}


# ------------------------------------------------------------- known cases


def test_full_history_in_range_state_is_familiar(full_repo, states):
    det = FamiliarityDetector(full_repo, DetectorConfig())
    stats = _ranges("history_procedure_1.json")
    closure_ids = {e.property_id for e in full_repo.closure(PV1)}

    candidates = []
    for state in _states_for(states, PV1):
        by_prop = {}
        for o in state["observations"]:
            by_prop.setdefault(o["property_id"], []).append(o)
        ok = all(
            len(by_prop.get(pid, [])) == 1
            and not by_prop[pid][0]["masked"]
            and by_prop[pid][0]["value"] is not None
            and _fresh(state, by_prop[pid][0])
            and _in_history_range(stats, by_prop[pid][0])
            for pid in closure_ids
        )
        if ok:
            candidates.append(state)

    assert candidates, "no state of the fixture has every closure value in range"
    for state in candidates:
        res = det.check(request_from_state(state))
        assert res.summary is Status.FAMILIAR, state["state_id"]
        assert not res.novelty_flag and not res.uncertainty_flag
        assert all(p.status is Status.FAMILIAR and p.reason is ReasonCode.OK
                   for p in res.properties)


def test_masked_property_gives_unknown(full_repo, states):
    det = FamiliarityDetector(full_repo, DetectorConfig())
    base = _states_for(states, PV1)[0]
    req = request_from_state(base)
    closure_ids = sorted(e.property_id for e in full_repo.closure(PV1))
    target = closure_ids[0]
    masked_obs = tuple(
        dataclasses.replace(o, masked=True) if o.property_id == target else o
        for o in req.observations
    )
    res = det.check(dataclasses.replace(req, observations=masked_obs))
    by_id = {p.property_id: p for p in res.properties}
    assert by_id[target].status is Status.UNKNOWN
    assert by_id[target].reason is ReasonCode.MASKED
    assert res.summary is Status.UNKNOWN
    assert res.uncertainty_flag


def test_all_masked_gives_unknown_everywhere(full_repo, states):
    det = FamiliarityDetector(full_repo, DetectorConfig())
    req = request_from_state(_states_for(states, PV1)[0])
    req = dataclasses.replace(
        req, observations=tuple(dataclasses.replace(o, masked=True) for o in req.observations)
    )
    res = det.check(req)
    assert res.properties
    assert all(p.status is Status.UNKNOWN and p.reason is ReasonCode.MASKED
               for p in res.properties)
    assert res.summary is Status.UNKNOWN


def test_unknown_version_gives_unknown(full_repo, states):
    det = FamiliarityDetector(full_repo, DetectorConfig())
    req = dataclasses.replace(
        request_from_state(_states_for(states, PV1)[0]),
        procedure_version_id="t4101-procedure_1-v999",
    )
    res = det.check(req)
    assert res.summary is Status.UNKNOWN
    assert res.summary_reason is ReasonCode.UNKNOWN_PROCEDURE_VERSION
    assert res.properties == ()
    assert res.uncertainty_flag and not res.novelty_flag


def test_sparse_history_gives_insufficient_never_familiar(sparse_repo, states):
    det = FamiliarityDetector(sparse_repo, DetectorConfig())
    n_min = DetectorConfig().n_min
    sparse_execs = _load("history_procedure_1_sparse.json")["executions"]
    assert len({e["execution_id"] for e in sparse_execs}) < n_min

    saw_insufficient = False
    for state in _states_for(states, PV1):
        res = det.check(request_from_state(state))
        assert res.summary is not Status.FAMILIAR
        for p in res.properties:
            assert p.status is not Status.FAMILIAR
            if p.n is not None:
                assert p.n < n_min
            if p.status is Status.INSUFFICIENT:
                saw_insufficient = True
                assert p.reason is ReasonCode.SPARSE
    assert saw_insufficient


def test_versions_do_not_share_history(full_repo, states):
    det = FamiliarityDetector(full_repo, DetectorConfig())
    for pv, prefix in ((PV1, "t4101-procedure_1-"), (PV2, "t4101-procedure_2-")):
        res = det.check(request_from_state(_states_for(states, pv)[0]))
        assert res.procedure_version_id == pv
        for p in res.properties:
            assert all(ev.startswith(prefix) for ev in p.evidence_ids), p.property_id
