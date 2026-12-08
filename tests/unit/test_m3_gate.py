"""Tests for the frozen M3 gate (docs/EXPERIMENT_PROTOCOL.md, Exploratory gate).

Expected outcomes come from the frozen text, not from gate.py:
  STOP if incremental harm recall <50% or C does not exceed H0 in harm flags;
  otherwise NARROW if safe drift warning rate >50%; otherwise GO.
  INCONCLUSIVE first: invalid experiment, C-prime mismatch, zero required
  denominator, incomparable H0 coverage.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.evaluation.gate import (
    GO,
    INCONCLUSIVE,
    NARROW,
    STOP,
    GateInputs,
    coverage_comparability,
    decide,
)


def base(**kw) -> GateInputs:
    """A clean GO input: recall 8/10, C beats H0 6>3, warning rate 2/10."""
    d = dict(
        experiment_valid=True,
        invalid_reasons=(),
        cprime_mismatches=0,
        harmful_valid_den=10,
        safe_valid_drift_den=10,
        h0_coverage_comparable=True,
        noncomparable=(),
        recall_num=8,
        recall_den=10,
        cm_harm_flags=6,
        h0_harm_flags=3,
        warn_num=2,
        warn_den=10,
    )
    d.update(kw)
    return GateInputs(**d)


def test_clean_case_is_go():
    assert decide(base()).outcome == GO


def test_recall_exactly_50_percent_is_not_stop():
    assert decide(base(recall_num=5, recall_den=10)).outcome == GO


def test_recall_just_below_50_percent_is_stop():
    assert decide(base(recall_num=4, recall_den=10)).outcome == STOP
    assert decide(base(recall_num=49, recall_den=100)).outcome == STOP


def test_recall_just_above_50_percent_is_not_stop():
    assert decide(base(recall_num=51, recall_den=100)).outcome == GO


def test_harm_flag_tie_is_stop():
    assert decide(base(cm_harm_flags=4, h0_harm_flags=4)).outcome == STOP


def test_c_below_h0_is_stop():
    assert decide(base(cm_harm_flags=2, h0_harm_flags=4)).outcome == STOP


def test_c_exceeding_h0_by_one_is_not_stop():
    assert decide(base(cm_harm_flags=4, h0_harm_flags=3)).outcome == GO


def test_warning_exactly_50_percent_is_go():
    assert decide(base(warn_num=5, warn_den=10)).outcome == GO


def test_warning_above_50_percent_is_narrow():
    assert decide(base(warn_num=6, warn_den=10)).outcome == NARROW
    assert decide(base(warn_num=51, warn_den=100)).outcome == NARROW


def test_warning_below_50_percent_is_go():
    assert decide(base(warn_num=4, warn_den=10)).outcome == GO


def test_stop_and_narrow_together_is_stop():
    r = decide(base(recall_num=1, recall_den=10, warn_num=9, warn_den=10))
    assert r.outcome == STOP
    r = decide(base(cm_harm_flags=3, h0_harm_flags=3, warn_num=9, warn_den=10))
    assert r.outcome == STOP


TRIGGERS = {
    "invalid": dict(experiment_valid=False, invalid_reasons=("bad",)),
    "invalid_no_reason": dict(experiment_valid=False),
    "cprime": dict(cprime_mismatches=1),
    "zero_harmful_den": dict(harmful_valid_den=0),
    "zero_safe_drift_den": dict(safe_valid_drift_den=0),
    "incomparable": dict(h0_coverage_comparable=False, noncomparable=("x",)),
    "incomparable_no_reason": dict(h0_coverage_comparable=False),
}

STOP_CONDITIONS = {
    "recall_below": dict(recall_num=1, recall_den=10),
    "tie": dict(cm_harm_flags=3, h0_harm_flags=3),
}


@pytest.mark.parametrize("trigger", sorted(TRIGGERS))
def test_inconclusive_trigger_alone(trigger):
    r = decide(base(**TRIGGERS[trigger]))
    assert r.outcome == INCONCLUSIVE
    assert r.reasons


@pytest.mark.parametrize("stop", sorted(STOP_CONDITIONS))
@pytest.mark.parametrize("trigger", sorted(TRIGGERS))
def test_inconclusive_beats_stop(trigger, stop):
    r = decide(base(**TRIGGERS[trigger], **STOP_CONDITIONS[stop]))
    assert r.outcome == INCONCLUSIVE


@pytest.mark.parametrize("trigger", sorted(TRIGGERS))
def test_inconclusive_beats_narrow(trigger):
    r = decide(base(**TRIGGERS[trigger], warn_num=9, warn_den=10))
    assert r.outcome == INCONCLUSIVE


def test_gate_result_is_labelled_advisory():
    assert "advisory" in decide(base()).labels


def test_decide_is_deterministic():
    g = base(recall_num=3)
    assert decide(g) == decide(replace(g))


# Property 11: Gate precedence
@settings(max_examples=200, deadline=None)
@given(
    valid=st.booleans(),
    mism=st.integers(0, 3),
    hden=st.integers(0, 20),
    sden=st.integers(0, 20),
    comparable=st.booleans(),
    rnum=st.integers(0, 20),
    rden=st.integers(0, 20),
    cm=st.integers(0, 20),
    h0=st.integers(0, 20),
    wnum=st.integers(0, 20),
    wden=st.integers(0, 20),
)
def test_property_gate_precedence(valid, mism, hden, sden, comparable, rnum, rden, cm, h0, wnum, wden):
    """**Validates: Requirements 12.6, 13.1**"""
    rnum, wnum = min(rnum, rden), min(wnum, wden)
    g = base(
        experiment_valid=valid,
        cprime_mismatches=mism,
        harmful_valid_den=hden,
        safe_valid_drift_den=sden,
        h0_coverage_comparable=comparable,
        recall_num=rnum,
        recall_den=rden,
        cm_harm_flags=cm,
        h0_harm_flags=h0,
        warn_num=wnum,
        warn_den=wden,
    )
    out = decide(g).outcome
    if not valid or mism > 0 or hden == 0 or sden == 0 or not comparable:
        assert out == INCONCLUSIVE
    elif 100 * rnum < 50 * rden or cm <= h0:
        assert out == STOP
    elif 100 * wnum > 50 * wden:
        assert out == NARROW
    else:
        assert out == GO


# coverage_comparability (A11)
def rec(topo, tgt, frm, coverage=0.5, matched=("p",)):
    return {
        "topology_id": topo,
        "target_procedure": tgt,
        "foreign_procedure": frm,
        "coverage": coverage,
        "matched_properties": list(matched),
    }


def test_coverage_comparable_when_both_directions_present():
    ok, why = coverage_comparability(
        [rec("T1", "a", "b"), rec("T1", "b", "a")], expected_topologies=["T1"]
    )
    assert ok and why == ()


def test_coverage_none_is_incomparable():
    ok, why = coverage_comparability([rec("T1", "a", "b", coverage=None)])
    assert not ok and why


def test_empty_matched_set_is_incomparable():
    ok, _ = coverage_comparability([rec("T1", "a", "b", matched=())])
    assert not ok


def test_missing_direction_is_incomparable():
    ok, why = coverage_comparability([rec("T1", "a", "b")], expected_topologies=["T1"])
    assert not ok and why
