"""End-to-end detector test on the detector-visible fixtures/m1/t4101 fixture.

Loads the real topology view and history JSON into a temporary Relate store and
runs the real FamiliarityDetector. Expected values (closure ids, ranges, ages) are
computed from the same visible JSON by independent Python code, not from the store.
The version-separation test uses a tiny hand-built fixture because the M1 data has a
single version per procedure. No private labels are read here.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import timedelta
from pathlib import Path

import pytest

from opsmem.detector.config import DETECTOR_VERSION, DetectorConfig
from opsmem.detector.detector import FamiliarityDetector
from opsmem.detector.types import CurrentObservation, DetectionRequest, ReasonCode, Status
from opsmem.repository.store import OpsMemRepository
from tests.helpers import parse_ts, request_from_state

FIX = Path(__file__).resolve().parents[2] / "fixtures" / "m1" / "t4101"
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


def _closure_ids_from_json(version: str, view: str = "topology_view_1.json") -> list[str]:
    """Independent closure: breadth-first reach from the target over the observed graph
    (target included), then every property owned by a reached component. Read from JSON."""
    topo = _load(view)
    target = next(
        t["target_component_id"] for t in topo["procedure_targets"] if t["version"] == version
    )
    out_edges: dict[str, list[str]] = {}
    for e in topo["observed_graph"]:
        out_edges.setdefault(e["from_id"], []).append(e["to_id"])
    reached, frontier = {target}, [target]
    while frontier:
        nxt = []
        for c in frontier:
            for d in out_edges.get(c, []):
                if d not in reached:
                    reached.add(d)
                    nxt.append(d)
        frontier = nxt
    return sorted(
        p["property_id"] for p in topo["property_ownership"] if p["component_id"] in reached
    )


def _states_for(states, pv):
    return [s for s in states if s["procedure_version_id"] == pv]


def _familiar_base_state(states, stats):
    """First procedure_1 state whose every closure value is fresh, present and in range."""
    closure_ids = set(_closure_ids_from_json(PV1))
    for state in _states_for(states, PV1):
        by_prop = {}
        for o in state["observations"]:
            by_prop.setdefault(o["property_id"], []).append(o)
        if all(
            len(by_prop.get(pid, [])) == 1
            and not by_prop[pid][0]["masked"]
            and by_prop[pid][0]["value"] is not None
            and _fresh(state, by_prop[pid][0])
            and _in_history_range(stats, by_prop[pid][0])
            for pid in closure_ids
        ):
            return state
    raise AssertionError("no state of the fixture has every closure value in range")


# ---------------------------------------------------------------- structure


def test_structure_over_all_procedure_1_states(full_repo, states):
    det = FamiliarityDetector(full_repo, DetectorConfig())
    closure_ids = _closure_ids_from_json(PV1)
    assert closure_ids
    # The Relate closure agrees with the JSON-derived one.
    assert sorted(e.property_id for e in full_repo.closure(PV1)) == closure_ids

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
    closure_ids = set(_closure_ids_from_json(PV1))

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
    target = _closure_ids_from_json(PV1)[0]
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


def test_unfamiliar_numeric_and_category_from_json_ranges(full_repo, states):
    """Push one value just outside the JSON-computed range, and one category unseen."""
    det = FamiliarityDetector(full_repo, DetectorConfig())
    stats = _ranges("history_procedure_1.json")
    base = _familiar_base_state(states, stats)
    req = request_from_state(base)
    in_closure = set(_closure_ids_from_json(PV1))
    closure_types = {
        p["property_id"]: p["type"]
        for p in _load("topology_view_1.json")["property_ownership"]
        if p["property_id"] in in_closure
    }

    floats = [o for o in req.observations if closure_types.get(o.property_id) == "float"]
    assert floats, "closure has no float property"
    target = floats[0]
    g = stats[(target.property_id, target.type, target.unit)]
    hi, lo = max(g["vals"]), min(g["vals"])

    # Just above the maximum, and just below the minimum.
    for new_value, bound in ((hi + 1, "upper"), (lo - 1, "lower")):
        obs = tuple(
            dataclasses.replace(o, value=new_value) if o is target else o
            for o in req.observations
        )
        res = det.check(dataclasses.replace(req, observations=obs))
        by_id = {p.property_id: p for p in res.properties}
        bad = by_id[target.property_id]
        assert (bad.status, bad.reason) == (Status.UNFAMILIAR, ReasonCode.OUTSIDE_BOUNDS), bound
        assert (bad.lower, bad.upper) == (float(lo), float(hi))
        assert bad.n == len(g["ex"]) and bad.n >= 20
        others = [p for p in res.properties if p.property_id != target.property_id]
        assert all(p.status is Status.FAMILIAR for p in others)
        assert res.summary is Status.UNFAMILIAR
        assert res.novelty_flag and not res.uncertainty_flag

    # Boundary values themselves stay FAMILIAR (bounds are inclusive).
    for edge in (hi, lo):
        obs = tuple(
            dataclasses.replace(o, value=edge) if o is target else o for o in req.observations
        )
        assert FamiliarityDetector(full_repo).check(
            dataclasses.replace(req, observations=obs)
        ).summary is Status.FAMILIAR

    cats = [o for o in req.observations if closure_types.get(o.property_id) == "category"]
    assert cats, "closure has no category property"
    cat = cats[0]
    seen = {s for s in stats[(cat.property_id, cat.type, cat.unit)]["vals"]}
    assert "never-seen-category" not in seen
    obs = tuple(
        dataclasses.replace(o, value="never-seen-category") if o is cat else o
        for o in req.observations
    )
    res = det.check(dataclasses.replace(req, observations=obs))
    bad = {p.property_id: p for p in res.properties}[cat.property_id]
    assert (bad.status, bad.reason) == (Status.UNFAMILIAR, ReasonCode.UNSEEN_CATEGORY)
    assert set(bad.seen) == seen
    assert res.summary is Status.UNFAMILIAR and res.novelty_flag


def test_stale_observation_age_61_is_unknown_and_age_60_is_not(full_repo, states):
    det = FamiliarityDetector(full_repo, DetectorConfig())
    base = _familiar_base_state(states, _ranges("history_procedure_1.json"))
    req = request_from_state(base)
    target = req.observations[0]

    def with_age(seconds):
        obs = tuple(
            dataclasses.replace(o, observed_at=req.decision_time - timedelta(seconds=seconds))
            if o is target else o
            for o in req.observations
        )
        return det.check(dataclasses.replace(req, observations=obs))

    stale = with_age(61)
    bad = {p.property_id: p for p in stale.properties}[target.property_id]
    assert (bad.status, bad.reason) == (Status.UNKNOWN, ReasonCode.STALE)
    assert all(p.status is Status.FAMILIAR for p in stale.properties if p is not bad)
    assert stale.summary is Status.UNKNOWN
    assert stale.uncertainty_flag and not stale.novelty_flag

    edge = with_age(60)  # the window is inclusive
    assert edge.summary is Status.FAMILIAR
    assert all(p.reason is ReasonCode.OK for p in edge.properties)


# ------------------------------------------------- two versions of one procedure


def _hand_fixture(tmp_path: Path):
    """One component, one float property, procedure 'proc' with versions v1, v2 and v3.

    v1 history: values 1..20. v2 history: values 101..120. v3: no history at all.
    Each observation is 5 s before its action; actions are 120 s apart.
    """
    topo = {
        "fixture_id": "hand-versions",
        "components": [{"component_id": "C", "kind": "k"}],
        "observed_graph": [],
        "procedure_targets": [
            {"procedure_id": "proc", "target_component_id": "C", "version": v}
            for v in ("v1", "v2", "v3")
        ],
        "property_ownership": [
            {"component_id": "C", "property_id": "pf", "type": "float", "unit": "W"}
        ],
    }
    origin = parse_ts("2026-01-01T00:00:00Z")
    execs = []
    for version, base in (("v1", 0), ("v2", 100)):
        for i in range(20):
            action = origin + timedelta(seconds=120 * i)
            execs.append(
                {
                    "execution_id": f"{version}-x{i:02d}",
                    "procedure_version_id": version,
                    "outcome": "SUCCESS",
                    "action_time": action.isoformat().replace("+00:00", "Z"),
                    "observations": [
                        {
                            "property_id": "pf", "type": "float", "unit": "W",
                            "value": base + 1 + i, "conflict": False,
                            "observed_at": (action - timedelta(seconds=5))
                            .isoformat().replace("+00:00", "Z"),
                        }
                    ],
                }
            )
    (tmp_path / "topo.json").write_text(json.dumps(topo), encoding="utf-8")
    (tmp_path / "hist.json").write_text(json.dumps({"executions": execs}), encoding="utf-8")
    return tmp_path / "topo.json", tmp_path / "hist.json"


def test_two_versions_of_the_same_procedure_do_not_share_history(tmp_path):
    topo_path, hist_path = _hand_fixture(tmp_path)
    decision = parse_ts("2026-01-02T00:00:00Z")

    def request(version, value):
        return DetectionRequest(
            version, decision,
            (CurrentObservation("pf", value, "float", "W", decision - timedelta(seconds=5)),),
        )

    with OpsMemRepository(tmp_path / "store") as repo:
        repo.load_topology_view(topo_path)
        repo.load_history(hist_path)
        det = FamiliarityDetector(repo, DetectorConfig())

        def one(version, value):
            res = det.check(request(version, value))
            assert res.procedure_version_id == version
            assert len(res.properties) == 1
            return res, res.properties[0]

        # v1 knows 1..20 only. 10 is in range; 110 belongs to v2's history, not v1's.
        res, p = one("v1", 10)
        assert (p.status, p.n, p.lower, p.upper) == (Status.FAMILIAR, 20, 1.0, 20.0)
        assert p.evidence_ids == tuple(f"v1-x{i:02d}" for i in range(20))
        res, p = one("v1", 110)
        assert (p.status, p.reason) == (Status.UNFAMILIAR, ReasonCode.OUTSIDE_BOUNDS)

        # v2 knows 101..120 only: the reverse.
        res, p = one("v2", 110)
        assert (p.status, p.n, p.lower, p.upper) == (Status.FAMILIAR, 20, 101.0, 120.0)
        assert p.evidence_ids == tuple(f"v2-x{i:02d}" for i in range(20))
        res, p = one("v2", 10)
        assert (p.status, p.reason) == (Status.UNFAMILIAR, ReasonCode.OUTSIDE_BOUNDS)

        # v3 is a new version of the same procedure: it inherits nothing, even though
        # 40 executions exist under the same procedure id.
        res, p = one("v3", 10)
        assert (p.status, p.reason, p.n) == (Status.INSUFFICIENT, ReasonCode.SPARSE, 0)
        assert p.evidence_ids == ()
        assert res.summary is Status.INSUFFICIENT
