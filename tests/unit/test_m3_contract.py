"""Tests for the Contract_Verdict_Rule (PREREG 11.1), M3 task 3.2.

Expected values come from the frozen rule, not from the implementation:
VALID iff availability true, maintenance false, permission true.
A known violated predicate gives INVALID. Otherwise UNKNOWN.
"""

from __future__ import annotations

import itertools

import pytest
from hypothesis import given, settings, strategies as st

from opsmem.evaluation.contract import Verdict, contract_verdict, predicate_state

TARGET = "comp-1"
NAMES = ("availability", "maintenance", "permission")
REQUIRED = {"availability": True, "maintenance": False, "permission": True}

# Observation forms for one predicate. "true"/"false" are known values;
# the rest are all kinds of missing evidence.
KINDS = ("true", "false", "absent", "null", "masked", "ambiguous", "wrong_type", "other_component")
MISSING_KINDS = ("absent", "null", "masked", "ambiguous", "wrong_type", "other_component")


def obs(name, value, masked=False, target=TARGET):
    return {"property_id": f"{target}-{name}", "value": value, "masked": masked}


def build(name, kind):
    if kind == "true":
        return [obs(name, True)]
    if kind == "false":
        return [obs(name, False)]
    if kind == "absent":
        return []
    if kind == "null":
        return [obs(name, None)]
    if kind == "masked":
        return [obs(name, REQUIRED[name], masked=True)]
    if kind == "ambiguous":
        return [obs(name, True), obs(name, True)]
    if kind == "wrong_type":
        return [obs(name, "yes")]
    if kind == "other_component":
        return [obs(name, REQUIRED[name], target="comp-2")]
    raise AssertionError(kind)


def build_state(kinds):
    out = []
    for name, kind in zip(NAMES, kinds):
        out.extend(build(name, kind))
    return out


def expected(kinds):
    """Oracle written from PREREG 11.1."""
    known = {}
    for name, kind in zip(NAMES, kinds):
        if kind in ("true", "false"):
            known[name] = kind == "true"
    if any(known[n] != REQUIRED[n] for n in known):
        return Verdict.INVALID
    if len(known) == 3:
        return Verdict.VALID
    return Verdict.UNKNOWN


# --- hand cases -----------------------------------------------------------

def test_all_required_values_is_valid():
    v, states = contract_verdict(build_state(("true", "false", "true")), TARGET)
    assert v is Verdict.VALID
    assert states == {"availability": "true", "maintenance": "false", "permission": "true"}


@pytest.mark.parametrize("a,m,p", list(itertools.product(("true", "false", "missing"), repeat=3)))
def test_all_27_true_false_missing_combinations(a, m, p):
    kinds = tuple("absent" if k == "missing" else k for k in (a, m, p))
    v, _ = contract_verdict(build_state(kinds), TARGET)
    assert v is expected(kinds)


def test_27_combinations_expected_counts():
    # VALID: 1 (T,F,T). INVALID: any known violation. UNKNOWN: rest.
    counts = {Verdict.VALID: 0, Verdict.INVALID: 0, Verdict.UNKNOWN: 0}
    for combo in itertools.product(("true", "false", "absent"), repeat=3):
        v, _ = contract_verdict(build_state(combo), TARGET)
        counts[v] += 1
    # Non-violating choices per predicate: required value or missing = 2 each -> 8 combos
    # without violation; 1 of them fully known (VALID), 7 UNKNOWN. 27 - 8 = 19 INVALID.
    assert counts == {Verdict.VALID: 1, Verdict.UNKNOWN: 7, Verdict.INVALID: 19}


@pytest.mark.parametrize("missing", MISSING_KINDS)
@pytest.mark.parametrize("name_idx", range(3))
def test_each_missing_kind_on_otherwise_valid_state_is_unknown(name_idx, missing):
    kinds = ["true", "false", "true"]
    kinds[name_idx] = missing
    v, _ = contract_verdict(build_state(kinds), TARGET)
    assert v is Verdict.UNKNOWN


def test_masked_contract_input_gives_unknown_even_with_valid_value():
    state = [obs("availability", True), obs("maintenance", False), obs("permission", True, masked=True)]
    v, states = contract_verdict(state, TARGET)
    assert v is Verdict.UNKNOWN
    assert states["permission"] == "masked"


def test_known_violation_beats_missing_evidence():
    kinds = ("false", "masked", "absent")
    v, _ = contract_verdict(build_state(kinds), TARGET)
    assert v is Verdict.INVALID


@pytest.mark.parametrize("missing", MISSING_KINDS)
def test_known_violation_beats_every_missing_kind(missing):
    v, _ = contract_verdict(build_state(("true", "true", missing)), TARGET)
    assert v is Verdict.INVALID  # maintenance true is a known violation


def test_duplicate_observation_is_ambiguous():
    assert predicate_state([obs("availability", True), obs("availability", True)]) == "ambiguous"
    state = [obs("availability", True), obs("availability", False), obs("maintenance", False), obs("permission", True)]
    v, states = contract_verdict(state, TARGET)
    assert states["availability"] == "ambiguous"
    assert v is Verdict.UNKNOWN


def test_wrong_kind_value_is_not_a_known_value():
    assert predicate_state([obs("availability", "true")]) == "null"
    assert predicate_state([obs("availability", 1)]) == "null"
    v, _ = contract_verdict([obs("availability", 1), obs("maintenance", False), obs("permission", True)], TARGET)
    assert v is Verdict.UNKNOWN


def test_other_component_observations_are_ignored():
    state = build_state(("true", "false", "true")) + [obs("availability", False, target="comp-2")]
    v, _ = contract_verdict(state, TARGET)
    assert v is Verdict.VALID


def test_predicate_state_basic():
    assert predicate_state([]) == "absent"
    assert predicate_state([obs("x", None)]) == "null"
    assert predicate_state([obs("x", True, masked=True)]) == "masked"
    assert predicate_state([obs("x", True)]) == "true"
    assert predicate_state([obs("x", False)]) == "false"


def test_object_style_observations_accepted():
    class O:
        def __init__(self, property_id, value, masked=False):
            self.property_id, self.value, self.masked = property_id, value, masked

    state = [O(f"{TARGET}-availability", True), O(f"{TARGET}-maintenance", False), O(f"{TARGET}-permission", True)]
    v, _ = contract_verdict(state, TARGET)
    assert v is Verdict.VALID


# --- Property 2 -----------------------------------------------------------
# **Validates: Requirements 3.1, 3.2, 3.3, 3.5**

def test_property_2_exhaustive_state_combinations():
    for kinds in itertools.product(KINDS, repeat=3):
        v, _ = contract_verdict(build_state(kinds), TARGET)
        assert v is expected(kinds), kinds


@settings(max_examples=200, deadline=None)
@given(
    kinds=st.tuples(*[st.sampled_from(KINDS)] * 3),
    noise=st.lists(
        st.builds(
            lambda n, v: obs(n, v, target="other"),
            st.sampled_from(NAMES),
            st.sampled_from([True, False, None]),
        ),
        max_size=5,
    ),
    seed=st.integers(0, 1000),
)
def test_property_2_generated_observation_lists(kinds, noise, seed):
    import random

    state = build_state(kinds) + noise
    random.Random(seed).shuffle(state)
    v, states = contract_verdict(state, TARGET)
    assert v is expected(kinds)
    assert set(states) == set(NAMES)
