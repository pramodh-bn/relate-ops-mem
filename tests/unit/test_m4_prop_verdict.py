"""Property 3: The verdict follows the conjunctive rule and is order independent.

**Validates: Requirements 2.8, 3.1, 3.2, 3.3, 3.6**

The expected verdict comes from an independent restatement of the frozen rule
(any FALSE gives INVALID, else any UNKNOWN gives UNKNOWN, else VALID), not from
``combine``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import given, settings, strategies as st

from opsmem.contracts.evaluate import (
    ContractVerdict,
    PredicateState,
    combine,
    evaluate_contract,
)
from opsmem.contracts.types import BoolPredicate, ContractRevision, Provenance
from opsmem.detector.types import CurrentObservation

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
PROV = Provenance("test", "2026-01-01", "property test", "synthetic", False)

states_st = st.sampled_from(list(PredicateState))


def expected_verdict(states) -> ContractVerdict:
    """Independent restatement of the frozen conjunctive rule."""
    names = [s.value for s in states]
    if "FALSE" in names:
        return ContractVerdict.INVALID
    if "UNKNOWN" in names:
        return ContractVerdict.UNKNOWN
    return ContractVerdict.VALID


@settings(max_examples=200, deadline=None)
@given(st.lists(states_st, min_size=1, max_size=12), st.randoms(use_true_random=False))
def test_combine_follows_rule_and_ignores_order(states, rnd):
    expected = expected_verdict(states)
    assert combine(states) is expected
    shuffled = list(states)
    rnd.shuffle(shuffled)
    assert combine(shuffled) is expected
    assert combine(states) is combine(states)


def test_combine_empty_raises():
    with pytest.raises(ValueError):
        combine([])


def _build(states):
    """One bool predicate per state, each on its own property.

    TRUE: fresh matching value. FALSE: fresh opposite value. UNKNOWN: no observation.
    """
    preds, obs = [], []
    for i, (state, required) in enumerate(states):
        pid = f"p{i:02d}"
        prop = f"prop{i:02d}"
        preds.append(BoolPredicate(pid, prop, required))
        if state is PredicateState.TRUE:
            value = required
        elif state is PredicateState.FALSE:
            value = not required
        else:
            continue
        obs.append(CurrentObservation(prop, value, "bool", None, T0 - timedelta(seconds=5)))
    rev = ContractRevision.build("proc-v1", 1, preds, PROV)
    return rev, obs


@settings(max_examples=150, deadline=None)
@given(
    st.lists(st.tuples(states_st, st.booleans()), min_size=1, max_size=10),
    st.randoms(use_true_random=False),
)
def test_evaluate_contract_verdict_and_order_independence(spec, rnd):
    rev, obs = _build(spec)
    result = evaluate_contract(rev, obs, T0)

    # Per-predicate states are the ones the generator constructed.
    assert [r.state for r in result.predicates] == [s for s, _ in spec]
    assert result.verdict is expected_verdict([s for s, _ in spec])

    # Evaluating twice gives equal results.
    assert evaluate_contract(rev, obs, T0) == result

    # Permuting observations and predicate order gives the same verdict and sorted output.
    shuffled_obs = list(obs)
    rnd.shuffle(shuffled_obs)
    preds = list(rev.predicates)
    rnd.shuffle(preds)
    # ContractRevision requires sorted predicates; the evaluator sorts its output by id,
    # so permute through a revision-shaped object with shuffled predicates.
    object.__setattr__(rev_copy := _clone(rev), "predicates", tuple(preds))
    again = evaluate_contract(rev_copy, shuffled_obs, T0)
    assert again.verdict is result.verdict
    assert again.predicates == result.predicates
    ids = [r.predicate_id for r in again.predicates]
    assert ids == sorted(ids)


def _clone(rev: ContractRevision) -> ContractRevision:
    return ContractRevision(
        rev.contract_version_id,
        rev.procedure_version_id,
        rev.revision,
        rev.supersedes,
        rev.predicates,
        rev.provenance,
        rev.content_hash,
    )
