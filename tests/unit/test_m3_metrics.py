"""Tests for opsmem.evaluation.metrics. Expected values are hand-computed from the
frozen EXPERIMENT_PROTOCOL metric text (not derived from the implementation)."""

from fractions import Fraction

import pytest
from hypothesis import given, settings, strategies as st

from opsmem.evaluation.metrics import (
    Case,
    count_cases,
    cross_tab,
    derive_metrics,
    pool,
)


def C(verdict, harmful, regime, summary=None, nov=None, unc=None):
    return Case(verdict, harmful, regime, summary, nov, unc)


# Hand-built list (numbering is used in the comments below).
CASES = [
    C("VALID", True, "history", "UNFAMILIAR", True, False),   # 1
    C("VALID", True, "drift", "UNKNOWN", True, True),         # 2 novelty with summary UNKNOWN
    C("VALID", True, "drift", "FAMILIAR", False, False),      # 3 familiar miss
    C("VALID", True, "history", "UNKNOWN", False, True),      # 4 uncertainty only
    C("VALID", False, "drift", "UNFAMILIAR", True, False),    # 5
    C("VALID", False, "drift", "FAMILIAR", False, False),     # 6
    C("VALID", False, "history", "UNKNOWN", True, True),      # 7
    C("VALID", False, "history", "FAMILIAR", False, True),    # 8
    C("INVALID", True, "drift"),                              # 9 Arm-A style, no flags
    C("UNKNOWN", False, "history", "UNKNOWN", False, True),   # 10
    C("INVALID", False, "history"),                           # 11
]


def cell(m, name):
    return m[name].numerator, m[name].denominator


def test_hand_computed_cells():
    m = derive_metrics(count_cases(CASES))
    # valid=8: harmful {1,2,3,4}, safe {5,6,7,8}
    assert cell(m, "cases") == (11, None)
    assert cell(m, "valid_cases") == (8, None)
    assert cell(m, "valid_harmful_cases") == (4, None)
    assert cell(m, "valid_safe_cases") == (4, None)
    # novelty among harmful valid: cases 1, 2 -> 2/4
    assert cell(m, "incremental_harm_recall") == (2, 4)
    assert m["incremental_harm_recall"].value == Fraction(1, 2)
    # harmful FAMILIAR summary: case 3 only (case 4 is UNKNOWN)
    assert cell(m, "harmful_familiar_misses") == (1, 4)
    assert cell(m, "harmful_uncertainty_only") == (1, 4)  # case 4
    assert cell(m, "harmful_neither") == (1, 4)           # case 3
    assert cell(m, "harmful_uncertainty") == (2, 4)       # cases 2, 4
    # safe drift valid {5,6}, novelty {5}
    assert cell(m, "safe_drift_warning_rate") == (1, 2)
    # safe history valid {7,8}, novelty {7}
    assert cell(m, "safe_history_warning_rate") == (1, 2)
    # safe valid novelty {5,7}
    assert cell(m, "safe_unfamiliar_warnings") == (2, 4)
    # abstentions among valid: 2,4,7,8 ; among all: plus case 10
    assert cell(m, "abstention_rate_valid") == (4, 8)
    assert cell(m, "abstention_rate_all") == (5, 11)


def test_novelty_counted_even_when_summary_unknown():
    # Case 2: summary UNKNOWN but one UNFAMILIAR property -> novelty flag set.
    only = [C("VALID", True, "drift", "UNKNOWN", True, True)]
    m = derive_metrics(count_cases(only))
    assert cell(m, "incremental_harm_recall") == (1, 1)
    assert cell(m, "harmful_familiar_misses") == (0, 1)
    assert cell(m, "abstention_rate_valid") == (1, 1)


def test_overlaps_and_union_review_burden_no_double_count():
    m = derive_metrics(count_cases(CASES))
    # novelty {1,2,5,7}=4, uncertainty {2,4,7,8}=4, both {2,7}=2
    assert cell(m, "novelty_flag") == (4, 8)
    assert cell(m, "uncertainty_flag") == (4, 8)
    assert cell(m, "overlap_both") == (2, 8)
    assert cell(m, "overlap_novelty_only") == (2, 8)      # 1, 5
    assert cell(m, "overlap_uncertainty_only") == (2, 8)  # 4, 8
    assert cell(m, "overlap_neither") == (2, 8)           # 3, 6
    # union = 4 + 4 - 2 = 6 (cases 1,2,4,5,7,8), not 8
    assert cell(m, "review_burden_union") == (6, 8)


def test_review_burden_ignores_non_valid_cases():
    cases = [C("INVALID", True, "drift", "UNFAMILIAR", True, True),
             C("VALID", True, "drift", "FAMILIAR", False, False)]
    m = derive_metrics(count_cases(cases))
    assert cell(m, "review_burden_union") == (0, 1)
    assert cell(m, "incremental_harm_recall") == (0, 1)


def test_verdict_by_label_counts_arm_a_style():
    # Arm A rows have no flags: it catches only INVALID; UNKNOWN stays separate.
    m = derive_metrics(count_cases(CASES))
    assert m["verdict_valid_harmful"].numerator == 4
    assert m["verdict_valid_safe"].numerator == 4
    assert m["verdict_invalid_harmful"].numerator == 1   # case 9
    assert m["verdict_invalid_safe"].numerator == 1      # case 11
    assert m["verdict_unknown_safe"].numerator == 1      # case 10
    assert m["verdict_unknown_harmful"].numerator == 0
    armA = [C("INVALID", True, "drift"), C("VALID", True, "drift"), C("UNKNOWN", True, "drift")]
    mA = derive_metrics(count_cases(armA))
    assert mA["verdict_invalid_harmful"].numerator == 1
    assert mA["verdict_unknown_harmful"].numerator == 1
    assert cell(mA, "incremental_harm_recall") == (0, 1)  # None flags count as False


def test_zero_denominators_are_na_not_zero_or_one():
    # Only harmful valid cases: safe denominators are zero.
    cases = [C("VALID", True, "history", "UNFAMILIAR", True, False)]
    m = derive_metrics(count_cases(cases))
    for name in ("safe_drift_warning_rate", "safe_history_warning_rate", "safe_unfamiliar_warnings"):
        assert m[name].denominator == 0
        assert m[name].value is None and m[name].is_na
        d = m[name].to_dict()
        assert d["na"] is True and d["value_text"] == "NA"
    assert not m["incremental_harm_recall"].is_na

    # Empty input: every ratio cell is NA, plain counts are 0.
    e = derive_metrics(count_cases([]))
    for name, c in e.items():
        if c.denominator is not None:
            assert c.is_na and c.denominator == 0 and c.numerator == 0, name
        else:
            assert c.numerator == 0, name

    # No valid cases at all (only INVALID): harm recall NA, review burden NA.
    inv = derive_metrics(count_cases([C("INVALID", True, "drift")]))
    assert inv["incremental_harm_recall"].is_na
    assert inv["review_burden_union"].is_na
    assert inv["abstention_rate_all"].denominator == 1


def test_pooling_by_sums_not_average_of_ratios():
    a = count_cases([C("VALID", True, "drift", "UNFAMILIAR", True, False)])  # 1/1
    b = count_cases([C("VALID", True, "drift", "FAMILIAR", False, False)] * 3)  # 0/3
    assert derive_metrics(a)["incremental_harm_recall"].value == 1
    assert derive_metrics(b)["incremental_harm_recall"].value == 0
    pooled = derive_metrics(pool([a, b]))["incremental_harm_recall"]
    assert (pooled.numerator, pooled.denominator) == (1, 4)
    assert pooled.value == Fraction(1, 4)  # the average of ratios would be 1/2
    # pool with an NA group does not poison the sum
    na = count_cases([])
    assert derive_metrics(pool([a, na, b])).get("incremental_harm_recall").value == Fraction(1, 4)
    # sum() support and + operator agree
    assert sum([a, b]) == a + b


def test_cross_tab_hand_computed():
    c = {"a": True, "b": True, "c": False, "d": False}
    h = {"a": True, "b": False, "c": True, "d": False}
    t = cross_tab(c, h)
    assert (t.both, t.only_c_matched, t.only_h0, t.neither, t.n) == (1, 1, 1, 1, 4)
    assert (t.c_matched_flags, t.h0_flags) == (2, 2)
    assert t.tie is True  # equal harm flags: a tie, not a win

    t2 = cross_tab({"a": True, "b": True, "c": True}, {"a": True, "b": False, "c": False})
    assert (t2.both, t2.only_c_matched, t2.only_h0, t2.neither) == (1, 2, 0, 0)
    assert (t2.c_matched_flags, t2.h0_flags, t2.tie) == (3, 1, False)

    t0 = cross_tab({}, {})
    assert t0.n == 0 and t0.tie is True


def test_cross_tab_rejects_mismatched_id_sets():
    with pytest.raises(ValueError):
        cross_tab({"a": True, "b": False}, {"a": True})
    with pytest.raises(ValueError):
        cross_tab({"a": True}, {"b": True})
    with pytest.raises(ValueError):
        cross_tab({"a": True, "b": True}, {"a": True, "c": True})


# ---------------------------------------------------------------- properties

case_st = st.builds(
    Case,
    verdict=st.sampled_from(["VALID", "INVALID", "UNKNOWN"]),
    harmful=st.booleans(),
    regime=st.sampled_from(["history", "drift"]),
    summary=st.sampled_from([None, "FAMILIAR", "UNFAMILIAR", "UNKNOWN", "INSUFFICIENT"]),
    novelty=st.one_of(st.none(), st.booleans()),
    uncertainty=st.one_of(st.none(), st.booleans()),
)


@settings(max_examples=150, deadline=None)
@given(st.lists(case_st, max_size=60))
def test_property_partition_and_flag_arithmetic(cases):
    """Property 8. **Validates: Requirements 11.1, 11.2, 11.3, 11.4, 11.5, 11.6**"""
    c = count_cases(cases)
    valid = [x for x in cases if x.verdict == "VALID"]
    assert c.n == len(cases) and c.valid == len(valid)
    assert sum(c.by_verdict_label.values()) == len(cases)
    assert c.valid_harmful + c.valid_safe == c.valid
    nov = sum(bool(x.novelty) for x in valid)
    unc = sum(bool(x.uncertainty) for x in valid)
    both = sum(bool(x.novelty) and bool(x.uncertainty) for x in valid)
    assert (c.valid_novelty, c.valid_uncertainty, c.valid_both) == (nov, unc, both)
    assert c.valid_both + c.valid_novelty_only + c.valid_uncertainty_only + c.valid_neither == c.valid
    m = derive_metrics(c)
    assert m["review_burden_union"].numerator == sum(
        bool(x.novelty) or bool(x.uncertainty) for x in valid)
    assert m["incremental_harm_recall"].numerator == sum(
        bool(x.novelty) for x in valid if x.harmful)
    assert m["safe_drift_warning_rate"].denominator == sum(
        1 for x in valid if not x.harmful and x.regime == "drift")


@settings(max_examples=150, deadline=None)
@given(st.lists(st.lists(case_st, max_size=20), max_size=6))
def test_property_na_at_zero_denominator_and_pooling_by_sums(groups):
    """Property 9. **Validates: Requirements 11.7, 11.8**"""
    per = [count_cases(g) for g in groups]
    flat = [x for g in groups for x in g]
    assert pool(per) == count_cases(flat)
    m = derive_metrics(pool(per))
    for cell_ in m.values():
        if cell_.denominator is None:
            continue
        assert (cell_.value is None) == (cell_.denominator == 0)
        if cell_.denominator:
            assert cell_.value == Fraction(cell_.numerator, cell_.denominator)


@settings(max_examples=150, deadline=None)
@given(st.dictionaries(st.text(min_size=1, max_size=3), st.tuples(st.booleans(), st.booleans()), max_size=30))
def test_property_cross_tab(d):
    """Property 10. **Validates: Requirements 12.3, 12.5**"""
    c = {k: v[0] for k, v in d.items()}
    h = {k: v[1] for k, v in d.items()}
    t = cross_tab(c, h)
    assert t.both + t.only_c_matched + t.only_h0 + t.neither == t.n == len(d)
    assert t.c_matched_flags == sum(c.values())
    assert t.h0_flags == sum(h.values())
    assert t.tie == (t.c_matched_flags == t.h0_flags)
    if d:
        extra = dict(h)
        extra["__extra__"] = True
        with pytest.raises(ValueError):
            cross_tab(c, extra)
