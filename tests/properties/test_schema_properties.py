"""Hypothesis properties for canonical fixture serialization (task 6.4)."""

from __future__ import annotations

import json
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.fixtures.canonical_json import canonical_dumps

finite_floats = st.floats(allow_nan=False, allow_infinity=False)
scalars = st.one_of(
    st.none(), st.booleans(), st.integers(), finite_floats, st.text(max_size=20)
)
json_like = st.recursive(
    scalars,
    lambda children: st.one_of(
        st.lists(children, max_size=4),
        st.dictionaries(st.text(max_size=8), children, max_size=4),
    ),
    max_leaves=15,
)
fixture_objects = st.dictionaries(st.text(max_size=8), json_like, max_size=5)

non_finite = st.sampled_from([float("nan"), float("inf"), float("-inf")])


def _wrap(bad, path_kind: str, inner):
    if path_kind == "list":
        return [inner, bad]
    if path_kind == "dict":
        return {"k": inner, "bad": bad}
    return {"outer": [{"deep": bad}, inner]}


# Feature: m1-simulator-fixtures, Property 20: Fixture serialization round-trips
# **Validates: Requirements 7.4**
@settings(max_examples=100)
@given(fixture_objects)
def test_property_20_round_trip_byte_identical(obj):
    first = canonical_dumps(obj)
    second = canonical_dumps(json.loads(first.decode("utf-8")))
    assert first == second
    assert first.endswith(b"\n")
    assert b"\r" not in first


# Feature: m1-simulator-fixtures, Property 21: Non-finite values are rejected, not serialized
# **Validates: Requirements 7.3, 7.5**
@settings(max_examples=100)
@given(bad=non_finite, kind=st.sampled_from(["list", "dict", "nested"]), inner=json_like)
def test_property_21_non_finite_rejected(bad, kind, inner):
    obj = _wrap(bad, kind, inner)
    with pytest.raises(ValueError):
        canonical_dumps(obj)
