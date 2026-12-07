"""Unit tests for opsmem.contracts.evaluate (M4 task 3.3).

Expected values come from the frozen rules (PREREG freshness 60 s, inclusive
age 0..60 fresh; MASTER_SPEC conjunctive verdict; PREREG 3.1 headroom with
equality as success), not from the implementation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from opsmem.contracts.evaluate import (
    ContractVerdict,
    PredicateReason,
    PredicateState,
    combine,
    evaluate_contract,
    evaluate_predicate,
)
from opsmem.contracts.types import (
    BoolPredicate,
    ContractRevision,
    LinearPredicate,
    Provenance,
)
from opsmem.detector.config import DetectorConfig
from opsmem.detector.types import CurrentObservation

T = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
PROV = Provenance("op", "2026-01-01", "basis", "src", False)
S, R, U = PredicateState, PredicateReason, ContractVerdict


def obs(pid, value, typ="float", unit="W", age=5, masked=False):
    return CurrentObservation(pid, value, typ, unit, T - timedelta(seconds=age), masked)


def bobs(pid, value, **kw):
    kw.setdefault("unit", None)
    return obs(pid, value, typ="bool", **kw)


BP = BoolPredicate("pr01", "avail", True)
LP = LinearPredicate("pr04", (("cap", 1), ("load", -1)), 45, "W")


def ev(pred, observations):
    r = evaluate_predicate(pred, observations, T)
    return r.state, r.reason


# ---- bool predicate, one row per reason code ------------------------------
@pytest.mark.parametrize(
    "observations,state,reason",
    [
        ([bobs("avail", True)], S.TRUE, R.OK),
        ([bobs("avail", False)], S.FALSE, R.OK),
        ([], S.UNKNOWN, R.MISSING),
        ([bobs("other", True)], S.UNKNOWN, R.MISSING),
        ([bobs("avail", True), bobs("avail", True)], S.UNKNOWN, R.AMBIGUOUS),
        ([bobs("avail", True, masked=True)], S.UNKNOWN, R.MASKED),
        ([bobs("avail", None)], S.UNKNOWN, R.NULL),
        ([bobs("avail", None, masked=True)], S.UNKNOWN, R.MASKED),  # masked checked before null
        ([bobs("avail", True, age=120)], S.UNKNOWN, R.STALE),
        ([bobs("avail", True, age=-1)], S.UNKNOWN, R.FUTURE),
        ([obs("avail", 1.0, typ="float")], S.UNKNOWN, R.TYPE_MISMATCH),
        ([bobs("avail", 1)], S.UNKNOWN, R.TYPE_MISMATCH),  # label bool, value int
        (
            [CurrentObservation("avail", True, "bool", None, datetime(2026, 1, 1, 11, 59))],
            S.UNKNOWN,
            R.TYPE_MISMATCH,  # naive timestamp is invalid evidence
        ),
    ],
)
def test_bool_predicate_table(observations, state, reason):
    assert ev(BP, observations) == (state, reason)


def test_bool_required_false():
    p = BoolPredicate("pr02", "maint", False)
    assert ev(p, [bobs("maint", False)]) == (S.TRUE, R.OK)
    assert ev(p, [bobs("maint", True)]) == (S.FALSE, R.OK)


# ---- linear predicate, one row per reason code ----------------------------
def lin(cap, load):
    return [obs("cap", cap), obs("load", load)]


@pytest.mark.parametrize(
    "observations,state,reason",
    [
        (lin(150.0, 50.0), S.TRUE, R.OK),
        (lin(100.0, 90.0), S.FALSE, R.OK),
        ([obs("load", 50.0)], S.UNKNOWN, R.MISSING),
        ([], S.UNKNOWN, R.MISSING),
        ([obs("cap", 100.0), obs("cap", 100.0), obs("load", 10.0)], S.UNKNOWN, R.AMBIGUOUS),
        ([obs("cap", 100.0), obs("load", 10.0, masked=True)], S.UNKNOWN, R.MASKED),
        ([obs("cap", None), obs("load", 10.0)], S.UNKNOWN, R.NULL),
        ([obs("cap", 100.0, age=61), obs("load", 10.0)], S.UNKNOWN, R.STALE),
        ([obs("cap", 100.0), obs("load", 10.0, age=-1)], S.UNKNOWN, R.FUTURE),
        ([obs("cap", True, typ="bool", unit=None), obs("load", 10.0)], S.UNKNOWN, R.TYPE_MISMATCH),
        ([obs("cap", 100.0, typ="category"), obs("load", 10.0)], S.UNKNOWN, R.TYPE_MISMATCH),
        ([obs("cap", True), obs("load", 10.0)], S.UNKNOWN, R.TYPE_MISMATCH),  # bool value, float label
        ([obs("cap", float("inf")), obs("load", 10.0)], S.UNKNOWN, R.TYPE_MISMATCH),
        ([obs("cap", 100.0, unit="V"), obs("load", 10.0)], S.UNKNOWN, R.UNIT_MISMATCH),
        ([obs("cap", 100.0, unit=None), obs("load", 10.0)], S.UNKNOWN, R.UNIT_MISMATCH),
    ],
)
def test_linear_predicate_table(observations, state, reason):
    assert ev(LP, observations) == (state, reason)


def test_linear_computed_and_inputs_reported_in_term_order():
    r = evaluate_predicate(LP, [obs("load", 30.0), obs("cap", 100.0)], T)
    assert r.computed == 70.0  # 1*100 + (-1)*30
    assert r.inputs == (("cap", 100.0), ("load", 30.0))
    assert (r.threshold, r.unit, r.kind) == (45, "W", "linear_ge")


def test_unknown_input_hides_deciding_known_input():
    # cap alone would make the sum 100 >= 45, but load is missing: UNKNOWN, no sum.
    r = evaluate_predicate(LP, [obs("cap", 100.0)], T)
    assert r.state is S.UNKNOWN and r.computed is None


# ---- freshness boundary (frozen: 60 s fresh, 61 stale, negative future) ---
@pytest.mark.parametrize(
    "age,state,reason",
    [
        (0, S.TRUE, R.OK),
        (60, S.TRUE, R.OK),
        (60.5, S.UNKNOWN, R.STALE),
        (61, S.UNKNOWN, R.STALE),
        (-1, S.UNKNOWN, R.FUTURE),
    ],
)
def test_freshness_boundary_bool_and_linear(age, state, reason):
    assert ev(BP, [bobs("avail", True, age=age)]) == (state, reason)
    assert ev(LP, [obs("cap", 150.0, age=age), obs("load", 50.0, age=age)]) == (state, reason)


def test_freshness_follows_config_not_a_constant():
    o = [bobs("avail", True, age=30)]
    cfg = DetectorConfig(freshness_seconds=10)
    assert evaluate_predicate(BP, o, T, cfg).reason is R.STALE
    assert evaluate_predicate(BP, o, T).reason is R.OK


# ---- headroom boundary (>= is inclusive: equality is success) -------------
@pytest.mark.parametrize(
    "cap,load,state,computed",
    [
        (100.0, 55.0, S.TRUE, 45.0),   # difference == threshold
        (100.0, 56.0, S.FALSE, 44.0),  # one below
        (100.0, 54.0, S.TRUE, 46.0),   # one above
        (150, 105, S.TRUE, 45),        # integer values
    ],
)
def test_headroom_boundary(cap, load, state, computed):
    r = evaluate_predicate(LP, [obs("cap", cap), obs("load", load)], T)
    assert (r.state, r.computed) == (state, computed)


# ---- verdict rule ----------------------------------------------------------
@pytest.mark.parametrize(
    "states,verdict",
    [
        ([S.TRUE], U.VALID),
        ([S.TRUE, S.TRUE, S.TRUE], U.VALID),
        ([S.UNKNOWN], U.UNKNOWN),
        ([S.TRUE, S.UNKNOWN], U.UNKNOWN),
        ([S.FALSE], U.INVALID),
        ([S.TRUE, S.FALSE], U.INVALID),
        ([S.UNKNOWN, S.FALSE], U.INVALID),  # known FALSE beats UNKNOWN
        ([S.FALSE, S.UNKNOWN, S.TRUE], U.INVALID),
    ],
)
def test_combine_table(states, verdict):
    assert combine(states) is verdict
    assert combine(reversed(states)) is verdict


def test_combine_empty_raises():
    with pytest.raises(ValueError):
        combine([])


def _rev():
    return ContractRevision.build(
        "pv",
        1,
        [
            BoolPredicate("pv-contract-r1-pr01", "avail", True),
            BoolPredicate("pv-contract-r1-pr02", "maint", False),
            LinearPredicate("pv-contract-r1-pr03", (("cap", 1), ("load", -1)), 45, "W"),
        ],
        PROV,
    )


def good():
    return [bobs("avail", True), bobs("maint", False), obs("cap", 150.0), obs("load", 50.0)]


def test_contract_valid_and_metadata():
    rev = _rev()
    res = evaluate_contract(rev, good(), T)
    assert res.verdict is U.VALID
    assert (res.contract_version_id, res.revision, res.content_hash) == (
        rev.contract_version_id, 1, rev.content_hash)
    assert [p.predicate_id for p in res.predicates] == sorted(p.predicate_id for p in res.predicates)


def test_contract_false_beats_unknown():
    o = [bobs("avail", False), obs("cap", 150.0), obs("load", 50.0)]  # maint missing
    res = evaluate_contract(_rev(), o, T)
    assert [p.state for p in res.predicates] == [S.FALSE, S.UNKNOWN, S.TRUE]
    assert res.verdict is U.INVALID


def test_contract_unknown_when_no_false():
    o = [bobs("avail", True), bobs("maint", False), obs("cap", 150.0)]  # load missing
    assert evaluate_contract(_rev(), o, T).verdict is U.UNKNOWN


def test_contract_unknown_beats_nothing_valid_needs_all_true():
    o = good()
    o[0] = bobs("avail", True, age=61)
    assert evaluate_contract(_rev(), o, T).verdict is U.UNKNOWN


def test_contract_independent_of_observation_order_and_deterministic():
    o = good()
    a = evaluate_contract(_rev(), o, T)
    b = evaluate_contract(_rev(), list(reversed(o)), T)
    assert a == b == evaluate_contract(_rev(), o, T)
