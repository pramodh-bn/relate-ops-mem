"""Properties 10, 11 and 12 of m5-cli-demo: non-finite values fail closed.

Feature: m5-cli-demo, Property 10: Non-finite requests fail closed and render
Feature: m5-cli-demo, Property 11: Non-finite linear sums are UNKNOWN, finite sums are unchanged
Feature: m5-cli-demo, Property 12: combine accepts only Predicate_State members

**Validates: Requirements 10.1, 10.2, 10.3, 10.4**
"""

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from opsmem.contracts.evaluate import (
    ContractVerdict,
    PredicateReason,
    PredicateState,
    combine,
    evaluate_predicate,
)
from opsmem.contracts.io import to_record
from opsmem.contracts.types import ContractRevision, LinearPredicate, Provenance
from opsmem.detector.types import (
    CurrentObservation,
    DetectionRequest,
    DetectionResult,
    ReasonCode,
    Status,
)
from opsmem.gateway.assess import Gateway
from opsmem.gateway.disposition import Disposition
from opsmem.gateway.render import render_text, to_dict
from opsmem.repository.records import ClosureEntry

PBT = settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)

NOW = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
_PV = "pv-1"
_PROV = Provenance("operator", "2025-01-01", "basis", "ids", False)
NON_FINITE = st.sampled_from([math.nan, math.inf, -math.inf])


# ------------------------------------------------------------------- fakes
class FakeRepo:
    """Read-only in-memory repository."""

    def __init__(self, data: dict) -> None:
        self._data = data

    def has_procedure_version(self, pv):
        return pv in self._data

    def closure(self, pv):
        return list(self._data[pv]["closure"])

    def contract_versions(self, pv):
        return list(self._data[pv]["records"])

    def unread(self, pv, *, contract_version_id=None):
        recs = [r for r in self._data[pv]["records"] if r.contract_version_id == contract_version_id]
        read = {pid for r in recs for p in r.predicates for pid in p.reads}
        return sorted({e.property_id for e in self._data[pv]["closure"]} - read)


class StubDetector:
    def check(self, request):
        return DetectionResult(
            procedure_version_id=request.procedure_version_id,
            decision_time=request.decision_time,
            summary=Status.FAMILIAR,
            summary_reason=ReasonCode.OK,
            novelty_flag=False,
            uncertainty_flag=False,
            properties=(),
            detector_version="stub",
        )


def _obs(pid, value, unit="u", age=0):
    return CurrentObservation(pid, value, "float", unit, NOW - timedelta(seconds=age), False)


def _linear(terms, threshold, unit="u"):
    return LinearPredicate("pr-1", tuple(terms), threshold, unit)


# -------------------------------------------------------------- Property 10
@PBT
@given(
    bad=NON_FINITE,
    other=st.floats(-1e6, 1e6, allow_nan=False, allow_infinity=False),
    bad_first=st.booleans(),
    coef=st.integers(1, 5),
)
def test_nonfinite_request_fails_closed_and_renders(bad, other, bad_first, coef):
    # Feature: m5-cli-demo, Property 10
    pred = LinearPredicate("pv-1-contract-r1-pr00", (("p-a", coef), ("p-b", 1)), 0, "u")
    rev = ContractRevision.build(_PV, 1, [pred], _PROV, None)
    closure = [ClosureEntry(p, (_PV, f"n-{p}", p), ("USES", "HAS"), "float", "u") for p in ("p-a", "p-b")]
    repo = FakeRepo({_PV: {"closure": closure, "records": [to_record(rev)]}})
    obs = (_obs("p-a", bad if bad_first else other), _obs("p-b", other if bad_first else bad))
    request = DetectionRequest(_PV, NOW, obs)

    a = Gateway(repo, StubDetector()).assess(request)

    assert a.error is not None
    assert a.disposition is Disposition.REVIEW
    assert a.disposition is not Disposition.ELIGIBLE

    text = render_text(a)
    assert "request hash: unavailable" in text
    d = to_dict(a)
    assert d["request"]["request_hash"] == "unavailable"
    assert d["disposition"] == "REVIEW"
    assert d["error"] is not None
    json.dumps(d)  # must stay serializable


# -------------------------------------------------------------- Property 11
@st.composite
def linear_cases(draw):
    n = draw(st.integers(1, 3))
    pids = [f"p-{i}" for i in range(n)]
    coefs = [draw(st.integers(-5, 5).filter(lambda c: c != 0)) for _ in pids]
    vals = [draw(st.floats(-1e6, 1e6, allow_nan=False, allow_infinity=False)) for _ in pids]
    threshold = draw(st.integers(-1000, 1000))
    return pids, coefs, vals, threshold


@PBT
@given(case=linear_cases())
def test_finite_sums_keep_m4_behavior(case):
    # Feature: m5-cli-demo, Property 11 (finite part)
    pids, coefs, vals, threshold = case
    pred = _linear(list(zip(pids, coefs)), threshold)
    res = evaluate_predicate(pred, [_obs(p, v) for p, v in zip(pids, vals)], NOW)
    total = 0
    for c, v in zip(coefs, vals):
        total = total + c * v
    if math.isfinite(total):
        expected = PredicateState.TRUE if total >= threshold else PredicateState.FALSE
        assert res.state is expected
        assert res.reason is PredicateReason.OK
        assert res.computed == total
    else:  # finite inputs whose sum overflows to infinity
        assert res.state is PredicateState.UNKNOWN
        assert res.reason is PredicateReason.TYPE_MISMATCH
        assert res.computed is None


@PBT
@given(
    coef=st.integers(1, 5),
    sign=st.sampled_from([1, -1]),
    value=st.floats(1e307, 1.7976931348623157e308),
    threshold=st.integers(-1000, 1000),
)
def test_overflowing_finite_inputs_give_unknown(coef, sign, value, threshold):
    # Feature: m5-cli-demo, Property 11 (non-finite sum from finite inputs)
    big = sign * value
    pred = _linear([("p-0", coef), ("p-1", coef)], threshold)
    res = evaluate_predicate(pred, [_obs("p-0", big), _obs("p-1", big)], NOW)
    total = coef * big + coef * big
    if math.isfinite(total):
        assert res.state in (PredicateState.TRUE, PredicateState.FALSE)
    else:
        assert res.state is PredicateState.UNKNOWN
        assert res.reason is PredicateReason.TYPE_MISMATCH
        assert res.computed is None


@PBT
@given(
    coef=st.integers(1, 5),
    exp=st.integers(400, 2000),
    sign=st.sampled_from([1, -1]),
    threshold=st.integers(-1000, 1000),
)
def test_huge_int_sum_is_unknown_not_a_crash(coef, exp, sign, threshold):
    # Feature: m5-cli-demo, Property 11 (OverflowError from huge ints)
    huge = sign * 10**exp
    pred = _linear([("p-0", coef)], threshold)
    obs = CurrentObservation("p-0", huge, "float", "u", NOW, False)
    res = evaluate_predicate(pred, [obs], NOW)
    assert res.state is PredicateState.UNKNOWN
    assert res.reason is PredicateReason.TYPE_MISMATCH
    assert res.computed is None


@PBT
@given(bad=NON_FINITE, n=st.integers(1, 3), coef=st.integers(1, 5))
def test_nonfinite_input_value_is_unknown_type_mismatch(bad, n, coef):
    # Feature: m5-cli-demo, Property 11 (non-finite input)
    pids = [f"p-{i}" for i in range(n)]
    pred = _linear([(p, coef) for p in pids], 0)
    obs = [_obs(p, bad if i == 0 else 1.0) for i, p in enumerate(pids)]
    res = evaluate_predicate(pred, obs, NOW)
    assert res.state is PredicateState.UNKNOWN
    assert res.reason is PredicateReason.TYPE_MISMATCH
    assert res.computed is None


# -------------------------------------------------------------- Property 12
_states = st.sampled_from(list(PredicateState))
_not_states = st.one_of(
    st.sampled_from(["TRUE", "FALSE", "UNKNOWN", "VALID", ""]),
    st.none(),
    st.booleans(),
    st.integers(),
    st.sampled_from(list(ContractVerdict)),
)


@PBT
@given(states=st.lists(_states, min_size=1, max_size=8))
def test_combine_of_members_follows_rule(states):
    # Feature: m5-cli-demo, Property 12 (members only)
    if PredicateState.FALSE in states:
        expected = ContractVerdict.INVALID
    elif PredicateState.UNKNOWN in states:
        expected = ContractVerdict.UNKNOWN
    else:
        expected = ContractVerdict.VALID
    assert combine(states) is expected
    assert combine(iter(states)) is expected


@PBT
@given(
    states=st.lists(_states, min_size=0, max_size=6),
    bad=st.lists(_not_states, min_size=1, max_size=3),
    data=st.data(),
)
def test_combine_rejects_any_non_member(states, bad, data):
    # Feature: m5-cli-demo, Property 12 (non-member anywhere raises ValueError)
    items: list = list(states)
    for b in bad:
        items.insert(data.draw(st.integers(0, len(items))), b)
    with pytest.raises(ValueError):
        combine(items)
