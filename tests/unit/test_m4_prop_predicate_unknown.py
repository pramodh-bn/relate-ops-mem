"""Property 2: Any unusable input makes a predicate UNKNOWN (M4 task 3.5).

Feature: m4-gateway-refinement, Property 2: Any unusable input makes a predicate UNKNOWN

**Validates: Requirements 2.6, 2.7**

Expected reasons are derived from the spec rules (freshness 0..60 s fresh,
older is STALE, later than decision time is FUTURE), not from the evaluator.
For a linear predicate with several unusable inputs the reason reported is the
one of the first unusable term in term order.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.contracts.evaluate import PredicateReason, PredicateState, evaluate_predicate
from opsmem.contracts.types import BoolPredicate, LinearPredicate
from opsmem.detector.types import CurrentObservation

T = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
R = PredicateReason

COMMON_FAULTS = ["MISSING", "AMBIGUOUS", "MASKED", "NULL", "STALE", "FUTURE", "TYPE_MISMATCH"]
LINEAR_FAULTS = COMMON_FAULTS + ["UNIT_MISMATCH"]

values = st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False)
fresh_age = st.integers(min_value=0, max_value=60)
stale_age = st.integers(min_value=61, max_value=10**6)
future_age = st.integers(min_value=-(10**6), max_value=-1)


def _obs(pid, value, typ, unit, age, masked=False):
    return CurrentObservation(pid, value, typ, unit, T - timedelta(seconds=age), masked)


@st.composite
def faulty_inputs(draw, pred):
    """Return (observations, expected_reason) for a predicate with >= 1 faulty input."""
    is_bool = isinstance(pred, BoolPredicate)
    pids = list(pred.reads())
    faults = BOOL_FAULTS if is_bool else LINEAR_FAULTS
    # at least one faulty property; the rest are usable and would decide the comparison
    flags = draw(st.lists(st.booleans(), min_size=len(pids), max_size=len(pids)))
    if not any(flags):
        flags[draw(st.integers(0, len(pids) - 1))] = True
    observations: list[CurrentObservation] = []
    expected = None
    for pid, faulty in zip(pids, flags):
        if is_bool:
            good = _obs(pid, draw(st.booleans()), "bool", None, draw(fresh_age))
        else:
            good = _obs(pid, draw(values), "float", pred.unit, draw(fresh_age))
        if not faulty:
            observations.append(good)
            continue
        fault = draw(st.sampled_from(faults))
        if fault == "MISSING":
            reason = R.MISSING
        elif fault == "AMBIGUOUS":
            dup = draw(st.sampled_from([good, _obs(pid, good.value, good.type, good.unit, 1)]))
            observations.extend([good, dup])
            reason = R.AMBIGUOUS
        elif fault == "MASKED":
            observations.append(
                _obs(pid, good.value, good.type, good.unit, draw(fresh_age), masked=True)
            )
            reason = R.MASKED
        elif fault == "NULL":
            observations.append(_obs(pid, None, good.type, good.unit, draw(fresh_age)))
            reason = R.NULL
        elif fault == "STALE":
            observations.append(_obs(pid, good.value, good.type, good.unit, draw(stale_age)))
            reason = R.STALE
        elif fault == "FUTURE":
            observations.append(_obs(pid, good.value, good.type, good.unit, draw(future_age)))
            reason = R.FUTURE
        elif fault == "TYPE_MISMATCH":
            if is_bool:
                bad = draw(
                    st.sampled_from(
                        [
                            _obs(pid, good.value, "float", None, 1),  # declared type wrong
                            _obs(pid, draw(st.integers(0, 1)), "bool", None, 1),  # int, not bool
                            _obs(pid, "yes", "bool", None, 1),
                        ]
                    )
                )
            else:
                bad = draw(
                    st.sampled_from(
                        [
                            _obs(pid, good.value, "bool", pred.unit, 1),  # declared type wrong
                            _obs(pid, good.value, "string", pred.unit, 1),
                            _obs(pid, draw(st.booleans()), "float", pred.unit, 1),  # bool value
                        ]
                    )
                )
            observations.append(bad)
            reason = R.TYPE_MISMATCH
        else:  # UNIT_MISMATCH (linear only)
            other = draw(st.sampled_from(["V", "A", "Hz", "w", "kW"]))
            observations.append(_obs(pid, good.value, "float", other, draw(fresh_age)))
            reason = R.UNIT_MISMATCH
        if expected is None:
            expected = reason
    order = draw(st.permutations(observations))
    return list(order), expected


BOOL_FAULTS = COMMON_FAULTS

ident = st.text(alphabet="abcdefgh", min_size=1, max_size=4)
bool_preds = st.builds(
    lambda pid, prop, req: BoolPredicate(pid, prop, req), ident, ident, st.booleans()
)


@st.composite
def linear_preds(draw):
    props = draw(st.lists(ident, min_size=1, max_size=4, unique=True))
    coefs = [draw(st.integers(-5, 5).filter(lambda c: c != 0)) for _ in props]
    thr = draw(st.integers(-1000, 1000))
    return LinearPredicate("p", tuple(zip(props, coefs)), thr, "W")


@st.composite
def case(draw):
    pred = draw(st.one_of(bool_preds, linear_preds()))
    observations, expected = draw(faulty_inputs(pred))
    return pred, observations, expected


@settings(max_examples=300, deadline=None)
@given(case())
def test_property_2_unusable_input_makes_predicate_unknown(c):
    pred, observations, expected = c
    result = evaluate_predicate(pred, observations, T)
    assert result.state is PredicateState.UNKNOWN
    assert result.reason is expected
    if isinstance(pred, LinearPredicate):
        assert result.computed is None
