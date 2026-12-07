"""Tests for FamiliarityDetector.check_in_scope (M3 task 2.2, Requirement 2).

Hand-built tiny stores only. Graph: T -> M (target T reaches M); X is unreachable.
Closure of v1 = {pT, pM}. Property pX (owned by X) exists in the store but is outside
the closure. v1 has 20 SUCCESS executions (values 1..20 for every property) plus one
execution with a conflicting pair of pM observations; v2 is a registered version with no history.
No private labels are read.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import timedelta

import pytest
from hypothesis import given, settings, strategies as st

from opsmem.detector.config import DetectorConfig
from opsmem.detector.detector import FamiliarityDetector
from opsmem.detector.rules import summarize, summary_reason
from opsmem.detector.types import CurrentObservation, DetectionRequest, ReasonCode, Status
from opsmem.repository.errors import UnknownIdError
from opsmem.repository.store import OpsMemRepository
from tests.helpers import parse_ts

V1, V2 = "proc-v1", "proc-v2"
CLOSURE = ["pM", "pT"]
OUTSIDE = "pX"
ALL_PROPS = ["pM", "pT", "pX"]
DECISION = parse_ts("2026-01-02T00:00:00Z")


def _iso(dt):
    return dt.isoformat().replace("+00:00", "Z")


def _write_fixture(tmp_path):
    topo = {
        "fixture_id": "hand-scope",
        "components": [{"component_id": c, "kind": "k"} for c in ("T", "M", "X")],
        "observed_graph": [{"from_id": "T", "to_id": "M"}],
        "procedure_targets": [
            {"procedure_id": "proc", "target_component_id": "T", "version": v} for v in (V1, V2)
        ],
        "property_ownership": [
            {"component_id": "T", "property_id": "pT", "type": "float", "unit": "W"},
            {"component_id": "M", "property_id": "pM", "type": "float", "unit": "W"},
            {"component_id": "X", "property_id": "pX", "type": "float", "unit": "W"},
        ],
    }
    origin = parse_ts("2026-01-01T00:00:00Z")
    execs = []
    for i in range(21):
        action = origin + timedelta(seconds=120 * i)
        obs = []
        for pid in ALL_PROPS:
            # x20 reports pM twice with different values: a conflicting pair that the
            # repository excludes and counts in excluded_conflicts.
            values = [500, 501] if (pid == "pM" and i == 20) else [1 + i if i < 20 else 500]
            for value in values:
                obs.append(
                    {
                        "property_id": pid, "type": "float", "unit": "W",
                        "value": value, "conflict": (pid == "pM" and i == 20),
                        "observed_at": _iso(action - timedelta(seconds=5)),
                    }
                )
        execs.append(
            {
                "execution_id": f"x{i:02d}",
                "procedure_version_id": V1,
                "outcome": "SUCCESS",
                "action_time": _iso(action),
                "observations": obs,
            }
        )
    (tmp_path / "topo.json").write_text(json.dumps(topo), encoding="utf-8")
    (tmp_path / "hist.json").write_text(json.dumps({"executions": execs}), encoding="utf-8")
    return tmp_path / "topo.json", tmp_path / "hist.json"


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    d = tmp_path_factory.mktemp("scoped")
    topo, hist = _write_fixture(d)
    with OpsMemRepository(d / "store") as r:
        r.load_topology_view(topo)
        r.load_history(hist)
        yield r


@pytest.fixture(scope="module")
def det(repo):
    return FamiliarityDetector(repo, DetectorConfig())


def _obs(pid, kind):
    fresh = DECISION - timedelta(seconds=5)
    if kind == "in":
        return CurrentObservation(pid, 10.0, "float", "W", fresh)
    if kind == "out":
        return CurrentObservation(pid, 9999.0, "float", "W", fresh)
    if kind == "masked":
        return CurrentObservation(pid, 10.0, "float", "W", fresh, masked=True)
    if kind == "stale":
        return CurrentObservation(pid, 10.0, "float", "W", DECISION - timedelta(seconds=61))
    return None  # absent


def _request(kinds: dict, version=V1):
    obs = tuple(o for pid, k in sorted(kinds.items()) if (o := _obs(pid, k)) is not None)
    return DetectionRequest(version, DECISION, obs)


def _strip_paths(props):
    return tuple(dataclasses.replace(p, path_nodes=(), path_rels=()) for p in props)


# ------------------------------------------------------------ sanity of the fixture


def test_fixture_closure_is_as_designed(repo):
    assert sorted(e.property_id for e in repo.closure(V1)) == CLOSURE


# ---------------------------------------------------------------- specified cases


def test_full_closure_scope_with_paths_equals_check(det):
    req = _request({"pT": "in", "pM": "out", "pX": "in"})
    assert det.check_in_scope(req, CLOSURE, closure_paths=True) == det.check(req)
    assert (
        det.check_in_scope(req, CLOSURE, closure_paths=True).to_dict() == det.check(req).to_dict()
    )


def test_full_closure_scope_without_paths_equals_check_except_paths(det):
    req = _request({"pT": "in", "pM": "out"})
    scoped = det.check_in_scope(req, CLOSURE)
    full = det.check(req)
    assert all(p.path_nodes == () and p.path_rels == () for p in scoped.properties)
    assert any(p.path_nodes for p in full.properties)  # the paths really differ
    assert _strip_paths(full.properties) == scoped.properties
    assert dataclasses.replace(full, properties=scoped.properties) == scoped


def test_scope_order_and_duplicates_do_not_matter(det):
    req = _request({"pT": "in", "pM": "in"})
    a = det.check_in_scope(req, ["pT", "pM", "pT"], closure_paths=True)
    assert a == det.check_in_scope(req, ["pM", "pT"], closure_paths=True)
    assert [p.property_id for p in a.properties] == CLOSURE


def test_closure_paths_true_gives_closure_explanation_paths(repo, det):
    req = _request({"pT": "in", "pM": "in"})
    res = det.check_in_scope(req, ["pM"], closure_paths=True)
    entry = next(e for e in repo.closure(V1) if e.property_id == "pM")
    (p,) = res.properties
    assert p.path_nodes == tuple(entry.path_nodes) and p.path_nodes
    assert p.path_rels == tuple(entry.path_rels) and p.path_rels


def test_closure_paths_false_gives_empty_paths_and_allows_ids_outside_closure(det):
    req = _request({"pT": "in", "pX": "out"})
    res = det.check_in_scope(req, [OUTSIDE, "pT"])
    by_id = {p.property_id: p for p in res.properties}
    assert set(by_id) == {OUTSIDE, "pT"}
    assert all(p.path_nodes == () and p.path_rels == () for p in res.properties)
    assert by_id[OUTSIDE].status is Status.UNFAMILIAR
    assert by_id[OUTSIDE].reason is ReasonCode.OUTSIDE_BOUNDS
    assert by_id["pT"].status is Status.FAMILIAR
    assert res.summary is Status.UNFAMILIAR and res.novelty_flag


def test_empty_scope_is_empty_closure_result(det):
    req = _request({"pT": "in"})
    for cp in (False, True):
        res = det.check_in_scope(req, [], closure_paths=cp)
        assert res.summary is Status.UNKNOWN
        assert res.summary_reason is ReasonCode.EMPTY_CLOSURE
        assert res.properties == ()
        assert res.uncertainty_flag and not res.novelty_flag
        assert res.excluded_conflicts == {}
        assert res.procedure_version_id == V1 and res.decision_time == DECISION


def test_unknown_version_gives_unknown_even_with_bad_ids(det):
    req = _request({"pT": "in"}, version="proc-v999")
    for ids, cp in (([], False), (["pT"], True), (["nope"], False), (["nope"], True)):
        res = det.check_in_scope(req, ids, closure_paths=cp)
        assert res.summary is Status.UNKNOWN
        assert res.summary_reason is ReasonCode.UNKNOWN_PROCEDURE_VERSION
        assert res.properties == ()


@pytest.mark.parametrize("closure_paths", [False, True])
def test_unknown_id_raises_unknown_id_error_naming_the_id(det, closure_paths):
    req = _request({"pT": "in"})
    with pytest.raises(UnknownIdError, match="no-such-prop"):
        det.check_in_scope(req, ["pT", "no-such-prop"], closure_paths=closure_paths)


def test_id_outside_closure_with_closure_paths_raises_value_error_naming_the_id(det):
    req = _request({"pT": "in", "pX": "in"})
    with pytest.raises(ValueError, match=OUTSIDE):
        det.check_in_scope(req, ["pT", OUTSIDE], closure_paths=True)


def test_registered_version_without_history_is_insufficient(det):
    req = _request({"pT": "in", "pM": "in"}, version=V2)
    res = det.check_in_scope(req, ["pT"], closure_paths=True)
    (p,) = res.properties
    assert (p.status, p.reason, p.n) == (Status.INSUFFICIENT, ReasonCode.SPARSE, 0)
    assert res.summary is Status.INSUFFICIENT


def test_excluded_conflicts_follow_scope(det):
    req = _request({"pT": "in", "pM": "in"})
    in_scope = det.check_in_scope(req, ["pM"], closure_paths=True)
    out_scope = det.check_in_scope(req, ["pT"], closure_paths=True)
    assert in_scope.excluded_conflicts == {"pM": 1}
    assert out_scope.excluded_conflicts == {}
    assert det.check(req).excluded_conflicts == in_scope.excluded_conflicts


def test_config_is_applied_to_scoped_check(repo):
    cfg = DetectorConfig(n_min=25, freshness_seconds=120)
    res = FamiliarityDetector(repo, cfg).check_in_scope(
        _request({"pT": "in"}), ["pT"], closure_paths=True
    )
    assert res.config == cfg
    assert res.properties[0].status is Status.INSUFFICIENT  # 20 executions < n_min 25


# ------------------------------------------------- Property 1: identical rule applied

KINDS = st.sampled_from(["in", "out", "masked", "stale", "absent"])


@st.composite
def _case(draw):
    kinds = {pid: draw(KINDS) for pid in ALL_PROPS}
    scope = draw(st.lists(st.sampled_from(CLOSURE), unique=True, max_size=len(CLOSURE)))
    return kinds, scope


@settings(max_examples=150, deadline=None)
@given(_case())
def test_property_1_scoped_check_applies_the_identical_rule(det, case):
    """Feature: m3-evaluation, Property 1: Scoped check applies the identical rule.

    **Validates: Requirements 2.1, 2.2, 2.4, 2.9**
    """
    kinds, scope = case
    req = _request(kinds)
    full = det.check(req)
    by_id = {p.property_id: p for p in full.properties}
    expected_props = tuple(by_id[pid] for pid in sorted(scope))

    with_paths = det.check_in_scope(req, scope, closure_paths=True)
    no_paths = det.check_in_scope(req, scope, closure_paths=False)

    if not scope:
        for res in (with_paths, no_paths):
            assert res.summary is Status.UNKNOWN
            assert res.summary_reason is ReasonCode.EMPTY_CLOSURE
            assert res.properties == ()
        return

    # per-property results are exactly check()'s results for the same ids
    assert with_paths.properties == expected_props
    assert no_paths.properties == _strip_paths(expected_props)

    # summary, flags and reason are the unchanged rule applied to the scoped results
    summary, novelty, uncertainty = summarize(list(expected_props))
    for res in (with_paths, no_paths):
        assert res.summary is summary
        assert res.novelty_flag == novelty
        assert res.uncertainty_flag == uncertainty
        assert res.summary_reason is summary_reason(list(expected_props), summary)
        assert res.config == full.config and res.detector_version == full.detector_version
        assert res.procedure_version_id == full.procedure_version_id
        assert res.decision_time == full.decision_time

    # over exactly the closure, with paths, the whole result equals check()
    if sorted(scope) == CLOSURE:
        assert with_paths == full
        assert no_paths.to_dict()["summary"] == full.to_dict()["summary"]


# ------------------------------------- ReadThroughRepository equality (Req 16.7, A16)


@pytest.mark.parametrize(
    "kinds",
    [
        {"pT": "in", "pM": "in", "pX": "in"},
        {"pT": "in", "pM": "out", "pX": "masked"},
        {"pT": "stale", "pM": "absent", "pX": "out"},
    ],
)
@pytest.mark.parametrize("version", [V1, V2])
def test_read_through_repository_gives_identical_results(repo, kinds, version):
    from opsmem.evaluation.arms import ReadThroughRepository

    plain = FamiliarityDetector(repo, DetectorConfig())
    wrapped = FamiliarityDetector(ReadThroughRepository(repo), DetectorConfig())
    req = _request(kinds, version)
    for _ in range(2):  # second pass exercises the memoized path
        assert wrapped.check(req) == plain.check(req)
        for scope, paths in ((CLOSURE, True), (CLOSURE, False), ([OUTSIDE, "pT"], False)):
            assert wrapped.check_in_scope(req, scope, closure_paths=paths) == plain.check_in_scope(
                req, scope, closure_paths=paths
            )
