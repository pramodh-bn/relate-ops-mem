"""Property 1: Known inputs decide a predicate exactly.

**Validates: Requirements 2.3, 2.4, 2.5**

Feature: m4-gateway-refinement, Property 1.
Values are multiples of 1/4 with small magnitude, so float sums are exact and the
oracle (fractions.Fraction) must agree bit for bit with the implementation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fractions import Fraction

from hypothesis import given, settings, strategies as st

from opsmem.contracts.evaluate import (
    PredicateReason,
    PredicateState,
    evaluate_predicate,
)
from opsmem.contracts.types import BoolPredicate, LinearPredicate
from opsmem.detector.config import DetectorConfig
from opsmem.detector.types import CurrentObservation

NOW = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
CONFIG = DetectorConfig()

_quarters = st.integers(min_value=-4000, max_value=4000).map(lambda n: n / 4)
_ages = st.integers(min_value=0, max_value=CONFIG.freshness_seconds)
_ids = st.text(alphabet="abcdefghij", min_size=1, max_size=4)


def _obs(pid, value, typ, unit, age):
    return CurrentObservation(
        property_id=pid,
        value=value,
        type=typ,
        unit=unit,
        observed_at=NOW - timedelta(seconds=age),
        masked=False,
    )


@settings(max_examples=200, deadline=None)
@given(required=st.booleans(), observed=st.booleans(), age=_ages, extra=st.booleans())
def test_bool_predicate_decided_exactly(required, observed, age, extra):
    pred = BoolPredicate("p1", "prop-a", required)
    observations = [_obs("prop-a", observed, "bool", None, age)]
    if extra:  # unrelated observation must not matter
        observations.append(_obs("prop-z", 1.0, "float", "u", 0))
    r = evaluate_predicate(pred, observations, NOW, CONFIG)
    assert r.reason is PredicateReason.OK
    expected = PredicateState.TRUE if observed == required else PredicateState.FALSE
    assert r.state is expected


@st.composite
def _linear_case(draw):
    pids = draw(st.lists(_ids, min_size=1, max_size=4, unique=True))
    coefs = [
        draw(st.integers(min_value=-5, max_value=5).filter(lambda c: c != 0)) for _ in pids
    ]
    values = [draw(_quarters) for _ in pids]
    ages = [draw(_ages) for _ in pids]
    unit = draw(st.sampled_from(["MW", "pct", "C"]))
    total = sum(Fraction(c) * Fraction(v) for c, v in zip(coefs, values))
    # threshold near the sum so both sides and the equality boundary are hit
    delta = draw(st.sampled_from([Fraction(0), Fraction(1, 4), Fraction(-1, 4)]))
    wide = draw(st.booleans())
    if wide:
        threshold = draw(_quarters)
    else:
        threshold = float(total + delta)
    return pids, coefs, values, ages, unit, threshold, total


@settings(max_examples=300, deadline=None)
@given(case=_linear_case(), shuffle_seed=st.randoms(use_true_random=False))
def test_linear_predicate_decided_exactly(case, shuffle_seed):
    pids, coefs, values, ages, unit, threshold, total = case
    pred = LinearPredicate("p1", tuple(zip(pids, coefs)), threshold, unit)
    observations = [_obs(p, v, "float", unit, a) for p, v, a in zip(pids, values, ages)]
    shuffle_seed.shuffle(observations)  # input order must not matter
    r = evaluate_predicate(pred, observations, NOW, CONFIG)
    assert r.reason is PredicateReason.OK
    expected_true = total >= Fraction(threshold)
    assert r.state is (PredicateState.TRUE if expected_true else PredicateState.FALSE)
    assert Fraction(r.computed) == total
    assert r.threshold == threshold
    assert r.unit == unit


@settings(max_examples=100, deadline=None)
@given(value=_quarters, threshold=_quarters, coef=st.integers(1, 5))
def test_linear_equality_boundary_is_true(value, threshold, coef):
    """Sum exactly equal to the threshold is TRUE; one quarter below is FALSE."""
    total = coef * value
    obs = [_obs("a", value, "float", "MW", 0)]
    at = evaluate_predicate(LinearPredicate("p", (("a", coef),), total, "MW"), obs, NOW, CONFIG)
    below = evaluate_predicate(
        LinearPredicate("p", (("a", coef),), total + 0.25, "MW"), obs, NOW, CONFIG
    )
    assert at.state is PredicateState.TRUE
    assert below.state is PredicateState.FALSE
