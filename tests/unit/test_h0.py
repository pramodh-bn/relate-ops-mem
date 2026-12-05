"""H0 matching tests (M1 task 7.11).

Feature: m1-simulator-fixtures
Property 24: H0 matching produces equal, conflict-free, directionally-separate
matched histories
Validates: Requirements 9.3, 9.4, 8.21
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import pytest

from opsmem.fixtures.generator import generate_history
from opsmem.fixtures.h0 import MatchedHistories, match_h0_history
from opsmem.simulator.topology import TopologyGenerator

DIRECTIONS = [
    pytest.param(("procedure_1", "procedure_2"), id="p1_target_p2_foreign"),
    pytest.param(("procedure_2", "procedure_1"), id="p2_target_p1_foreign"),
]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _iso(minutes: int) -> str:
    return (T0 + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def obs(prop: str, value, conflict: bool = False) -> dict:
    return {
        "conflict": conflict,
        "observed_at": _iso(0),
        "property_id": prop,
        "type": "float",
        "unit": "W",
        "value": value,
    }


def ex(eid: str, minute: int, observations: list, outcome: str = "SUCCESS") -> dict:
    return {
        "action_time": _iso(minute),
        "execution_id": eid,
        "observations": observations,
        "outcome": outcome,
        "procedure_version_id": "v",
        "topology_id": "t",
    }


def hist(role: str, executions: list) -> dict:
    return {"procedure_id": role, "executions": executions}


def simple(prefix: str, minutes, prop="p1", value=1.0, outcome="SUCCESS") -> list:
    return [ex(f"{prefix}{m}", m, [obs(prop, value)], outcome) for m in minutes]


def run(direction, own_execs, foreign_execs, closure, **kw) -> MatchedHistories:
    return match_h0_history(
        hist(direction[0], own_execs), hist(direction[1], foreign_execs), closure, **kw
    )


@pytest.fixture(params=DIRECTIONS)
def direction(request):
    return request.param


def test_both_histories_returned_with_equal_counts(direction):
    own = simple("o", [1, 2, 3, 4, 5])
    foreign = simple("f", [1, 2, 3])
    r = run(direction, own, foreign, ["p1"])
    assert r.direction == direction
    assert r.shared_properties == ("p1",)
    assert len(r.own_matched["p1"]) == len(r.foreign_matched["p1"]) == 3
    assert r.n_per_property == {"p1": 3}
    assert r.coverage == 1.0


def test_foreign_smaller_or_larger_both_use_min(direction):
    r = run(direction, simple("o", [1, 2]), simple("f", range(1, 8)), ["p1"])
    assert r.n_per_property["p1"] == 2
    assert len(r.foreign_matched["p1"]) == 2


def test_conflicting_observations_excluded_both_sides(direction):
    own = [
        ex("o1", 1, [obs("p1", 1.0)]),
        ex("o2", 2, [obs("p1", 1.0), obs("p1", 2.0, conflict=True)]),
        ex("o3", 3, [obs("p1", 1.0)]),
    ]
    foreign = [
        ex("f1", 1, [obs("p1", 1.0, conflict=True), obs("p1", 3.0, conflict=True)]),
        ex("f2", 2, [obs("p1", 1.0)]),
        ex("f3", 3, [obs("p1", 1.0)]),
        ex("f4", 4, [obs("p1", 1.0)]),
    ]
    r = run(direction, own, foreign, ["p1"])
    assert r.own_matched["p1"] == ("o1", "o3")
    assert r.foreign_matched["p1"] == ("f2", "f3")
    assert "o2" not in r.own_matched["p1"] and "f1" not in r.foreign_matched["p1"]


def test_conflict_on_other_property_does_not_exclude(direction):
    own = [ex("o1", 1, [obs("p1", 1.0), obs("p2", 1.0, conflict=True)])]
    foreign = [ex("f1", 1, [obs("p1", 1.0), obs("p2", 5.0)])]
    r = run(direction, own, foreign, ["p1", "p2"])
    assert r.own_matched["p1"] == ("o1",)
    assert r.n_per_property["p2"] == 0


@pytest.mark.parametrize(
    "bad", ["OVERLOAD", "THERMAL_FAILURE", "VERSION_INCOMPATIBLE"]
)
def test_non_success_excluded(direction, bad):
    own = simple("ox", [1, 2], outcome=bad) + simple("o", [3, 4])
    foreign = simple("fx", [1], outcome=bad) + simple("f", [2, 3, 4])
    r = run(direction, own, foreign, ["p1"])
    assert r.own_matched["p1"] == ("o3", "o4")
    assert r.foreign_matched["p1"] == ("f2", "f3")


def test_null_values_excluded(direction):
    own = [ex("o1", 1, [obs("p1", None)]), ex("o2", 2, [obs("p1", 1.0)])]
    foreign = [ex("f1", 1, [obs("p1", 1.0)]), ex("f2", 2, [obs("p1", None)])]
    r = run(direction, own, foreign, ["p1"])
    assert r.own_matched["p1"] == ("o2",)
    assert r.foreign_matched["p1"] == ("f1",)


def test_identical_duplicates_counted_once(direction):
    own = [
        ex("o1", 1, [obs("p1", 1.0), obs("p1", 1.0)]),
        ex("o1", 1, [obs("p1", 1.0)]),
        ex("o2", 2, [obs("p1", 1.0)]),
    ]
    foreign = simple("f", [1, 2, 3, 4])
    r = run(direction, own, foreign, ["p1"])
    assert r.own_matched["p1"] == ("o1", "o2")
    assert r.n_per_property["p1"] == 2


def test_earliest_in_clock_order_with_execution_id_tiebreak(direction):
    # Listed out of order; o_b and o_a tie at minute 5.
    own = [
        ex("o_late", 90, [obs("p1", 1.0)]),
        ex("o_b", 5, [obs("p1", 1.0)]),
        ex("o_a", 5, [obs("p1", 1.0)]),
        ex("o_first", 1, [obs("p1", 1.0)]),
    ]
    foreign = simple("f", range(1, 20))
    r = run(direction, own, foreign, ["p1"])
    assert r.own_matched["p1"] == ("o_first", "o_a", "o_b", "o_late")
    assert r.foreign_matched["p1"] == ("f1", "f2", "f3", "f4")

    r2 = run(direction, own, simple("g", [50, 51]), ["p1"])
    assert r2.own_matched["p1"] == ("o_first", "o_a")  # earliest two, tie by id


def test_clock_order_is_chronological_not_lexicographic(direction):
    own = [ex("a_zzz", 600, [obs("p1", 1.0)]), ex("z_aaa", 2, [obs("p1", 1.0)])]
    foreign = simple("f", [1])
    r = run(direction, own, foreign, ["p1"])
    assert r.own_matched["p1"] == ("z_aaa",)


def test_properties_outside_closure_never_matched(direction):
    own = [ex("o1", 1, [obs("p1", 1.0), obs("out", 1.0)])]
    foreign = [ex("f1", 1, [obs("p1", 1.0), obs("out", 1.0)])]
    r = run(direction, own, foreign, ["p1"])
    assert r.shared_properties == ("p1",)
    assert "out" not in r.own_matched and "out" not in r.foreign_matched
    assert "out" not in r.n_per_property
    assert r.coverage == 1.0


def test_property_in_only_one_history_excluded(direction):
    own = [ex("o1", 1, [obs("p1", 1.0), obs("p_own", 1.0)])]
    foreign = [ex("f1", 1, [obs("p1", 1.0), obs("p_for", 1.0)])]
    r = run(direction, own, foreign, ["p1", "p_own", "p_for"])
    assert r.shared_properties == ("p1",)
    assert set(r.own_matched) == set(r.foreign_matched) == {"p1"}
    assert r.coverage == pytest.approx(1 / 3)


def test_directions_reported_separately_and_differ():
    a = hist("procedure_1", [ex("a1", 1, [obs("x", 1.0), obs("y", 1.0)]),
                             ex("a2", 2, [obs("x", 1.0)]),
                             ex("a3", 3, [obs("x", 1.0)])])
    b = hist("procedure_2", [ex("b1", 1, [obs("y", 1.0), obs("x", 1.0), obs("z", 1.0)]),
                             ex("b2", 2, [obs("y", 1.0), obs("z", 1.0)])])
    fwd = match_h0_history(a, b, ["x", "y"])
    rev = match_h0_history(b, a, ["y", "z", "x"])
    assert fwd.direction == ("procedure_1", "procedure_2")
    assert rev.direction == ("procedure_2", "procedure_1")
    assert fwd.n_per_property == {"x": 1, "y": 1}
    assert rev.n_per_property == {"x": 1, "y": 1}
    assert fwd.coverage == 1.0
    assert rev.coverage == pytest.approx(2 / 3)  # z not in a; closure has 3
    assert fwd != rev
    assert fwd.own_matched["x"] == ("a1",) and rev.own_matched["x"] == ("b1",)
    # Computing one direction must not change the other (independent, pure).
    assert match_h0_history(a, b, ["x", "y"]) == fwd


def test_explicit_direction_label_is_reported(direction):
    r = match_h0_history(
        hist(direction[0], simple("o", [1])),
        hist(direction[1], simple("f", [1])),
        ["p1"],
        direction=("A", "B"),
    )
    assert r.direction == ("A", "B")


def test_empty_closure_gives_coverage_none_not_zero(direction):
    r = run(direction, simple("o", [1, 2]), simple("f", [1, 2]), [])
    assert r.coverage is None
    assert r.shared_properties == ()
    assert r.own_matched == {} and r.foreign_matched == {} and r.n_per_property == {}


def test_nonempty_closure_without_overlap_gives_zero_coverage(direction):
    r = run(direction, simple("o", [1]), simple("f", [1], prop="q"), ["p1", "q"])
    assert r.coverage == 0.0


def test_ineligible_everything_yields_zero_count(direction):
    r = run(
        direction,
        simple("o", [1, 2], outcome="OVERLOAD"),
        simple("f", [1, 2]),
        ["p1"],
    )
    assert r.shared_properties == ("p1",)
    assert r.n_per_property["p1"] == 0
    assert r.own_matched["p1"] == () and r.foreign_matched["p1"] == ()
    assert r.matched_properties == ()
    assert r.coverage == 0.0  # shared but all-ineligible contributes 0


# ---------------------------------------------------------------------------
# Real generated history
# ---------------------------------------------------------------------------

SEEDS = [4101, 4102, 4103]


@lru_cache(maxsize=None)
def _generated(seed: int):
    topo = TopologyGenerator().generate(seed)
    history, _ = generate_history(topo, random.Random(seed + 4000))
    return topo, history


def _observed_property_closure(topo, role: str) -> frozenset[str]:
    """Evaluation-side tooling: closure over the detector-visible observed graph."""
    dv = TopologyGenerator().to_detector_visible(topo)
    target = next(
        t.target_component_id
        for t in dv.procedure_targets
        if t.procedure_id == next(p.procedure_id for p in topo.procedures if p.role == role)
    )
    adj: dict[str, list[str]] = {}
    for e in dv.observed_graph:
        adj.setdefault(e.from_id, []).append(e.to_id)
    seen, stack = {target}, [target]
    while stack:
        for nxt in adj.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return frozenset(o.property_id for o in dv.property_ownership if o.component_id in seen)


def _eligible_ids(fixture: dict, prop: str) -> set[str]:
    out = set()
    for e in fixture["executions"]:
        if e["outcome"] != "SUCCESS":
            continue
        o = [x for x in e["observations"] if x["property_id"] == prop]
        if any(x["value"] is not None for x in o) and not any(x["conflict"] for x in o):
            out.add(e["execution_id"])
    return out


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize(
    "roles",
    [("procedure_1", "procedure_2"), ("procedure_2", "procedure_1")],
    ids=["p1_target", "p2_target"],
)
def test_real_history_counts_equal_and_bounded(seed, roles):
    topo, history = _generated(seed)
    tgt, frn = history["full"][roles[0]], history["full"][roles[1]]
    closure = _observed_property_closure(topo, roles[0])
    assert closure
    r = match_h0_history(tgt, frn, closure)

    assert r.direction == (tgt["procedure_id"], frn["procedure_id"])
    assert set(r.shared_properties) <= closure
    assert set(r.own_matched) == set(r.foreign_matched) == set(r.shared_properties)
    expected_matched = tuple(p for p in r.shared_properties if r.n_per_property[p] > 0)
    assert r.matched_properties == expected_matched
    assert r.coverage == len(expected_matched) / len(closure)
    clock = {e["execution_id"]: (e["action_time"], e["execution_id"])
             for f in (tgt, frn) for e in f["executions"]}
    for prop in r.shared_properties:
        own_el, for_el = _eligible_ids(tgt, prop), _eligible_ids(frn, prop)
        n = r.n_per_property[prop]
        assert len(r.own_matched[prop]) == len(r.foreign_matched[prop]) == n
        assert n == min(len(own_el), len(for_el))
        assert set(r.own_matched[prop]) <= own_el
        assert set(r.foreign_matched[prop]) <= for_el
        assert len(set(r.own_matched[prop])) == n
        # earliest retained: ordered, and nothing eligible-and-earlier left out
        for ids, el in ((r.own_matched[prop], own_el), (r.foreign_matched[prop], for_el)):
            keys = [clock[i] for i in ids]
            assert keys == sorted(keys)
            if ids:
                cutoff = keys[-1]
                assert all(i in ids for i in el if clock[i] <= cutoff)


@pytest.mark.parametrize("seed", SEEDS)
def test_real_history_directions_independent_and_deterministic(seed):
    topo, history = _generated(seed)
    p1, p2 = history["full"]["procedure_1"], history["full"]["procedure_2"]
    c1 = _observed_property_closure(topo, "procedure_1")
    c2 = _observed_property_closure(topo, "procedure_2")
    fwd1 = match_h0_history(p1, p2, c1)
    fwd2 = match_h0_history(p1, p2, c1)
    rev1 = match_h0_history(p2, p1, c2)
    rev2 = match_h0_history(p2, p1, c2)
    assert fwd1 == fwd2 and rev1 == rev2
    assert fwd1.direction != rev1.direction
    # Input order of the closure does not matter.
    assert match_h0_history(p1, p2, sorted(c1, reverse=True)) == fwd1
