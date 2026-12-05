"""Hypothesis property tests for the synthetic Oracle (M1, task 4.4).

The expected triggered set is computed here from the published laws, not by
calling any Oracle internals.

Property 14 note: ``resolve_latent_state`` is not part of the Oracle module, so
this file checks only the Oracle-side half of the property (a LatentState whose
draw_w differs from the procedure definition is rejected, the defined draw is
accepted). The resolve_latent_state half belongs with the topology/simulator tests.
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

from opsmem.domain import Outcome
from opsmem.simulator.oracle import (
    ACTION_DRAW_W,
    DrawMismatchError,
    FailureCondition,
    LatentState,
    Oracle,
)

PROCEDURES = ["procedure_1", "procedure_2"]
VERSIONS = ["v1", "v2", "v3"]
DEFINED_DRAW = {"procedure_1": 45.0, "procedure_2": 25.0}

# Integer-valued floats plus values at the boundaries keep ties (load+draw == capacity,
# temperature == 40) frequent enough to exercise strictness.
_watts = st.integers(min_value=0, max_value=200).map(float)
_temps = st.one_of(
    st.integers(min_value=-10, max_value=80).map(float),
    st.sampled_from([39.9, 40.0, 40.1]),
)


@st.composite
def latent_states(draw):
    proc = draw(st.sampled_from(PROCEDURES))
    load = draw(_watts)
    d = DEFINED_DRAW[proc]
    # Bias capacity around load + draw so the equality boundary is hit often.
    capacity = draw(
        st.one_of(_watts, st.sampled_from([load + d - 1, load + d, load + d + 1]))
    )
    return LatentState(
        procedure_id=proc,
        load_w=load,
        draw_w=d,
        capacity_w=capacity,
        temperature_c=draw(_temps),
        component_version=draw(st.sampled_from(VERSIONS)),
    )


def _expected_triggered(s: LatentState) -> list[FailureCondition]:
    """Independent restatement of the laws, in precedence order."""
    out = []
    if s.load_w + s.draw_w > s.capacity_w:
        out.append(FailureCondition.OVERLOAD)
    if s.temperature_c > 40:
        out.append(FailureCondition.THERMAL_FAILURE)
    if (s.procedure_id == "procedure_1" and s.component_version == "v3") or (
        s.procedure_id == "procedure_2" and s.component_version == "v1"
    ):
        out.append(FailureCondition.VERSION_INCOMPATIBLE)
    return out


# Feature: m1-simulator-fixtures, Property 13: Oracle precedence and record completeness
# Validates: Requirements 3.4, 3.5, 3.6, 3.7, 3.8, 3.12
@settings(max_examples=100)
@given(state=latent_states())
def test_property_13_oracle_precedence_and_record_completeness(state):
    expected = _expected_triggered(state)
    record = Oracle().evaluate(state)

    assert list(record.triggered) == expected
    if expected:
        assert record.outcome == Outcome[expected[0].value]
    else:
        assert record.outcome == Outcome.SUCCESS


# Feature: m1-simulator-fixtures, Property 14: Action draw is fixed by procedure definition
# Validates: Requirements 3.9
@settings(max_examples=100)
@given(
    proc=st.sampled_from(PROCEDURES),
    wrong_draw=st.floats(min_value=-1000, max_value=1000, allow_nan=False),
    load=_watts,
    capacity=_watts,
    temp=_temps,
    version=st.sampled_from(VERSIONS),
)
def test_property_14_action_draw_fixed_by_procedure(
    proc, wrong_draw, load, capacity, temp, version
):
    assert ACTION_DRAW_W == {"procedure_1": 45.0, "procedure_2": 25.0}

    def make(draw_w):
        return LatentState(proc, load, draw_w, capacity, temp, version)

    # The defined draw is accepted.
    Oracle().evaluate(make(DEFINED_DRAW[proc]))

    # Any other draw is rejected.
    if wrong_draw != DEFINED_DRAW[proc]:
        with pytest.raises(DrawMismatchError):
            Oracle().evaluate(make(wrong_draw))
