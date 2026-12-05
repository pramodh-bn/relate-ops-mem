"""Unit tests for the synthetic Oracle (task 4.3)."""

from __future__ import annotations

from itertools import combinations

import pytest

from opsmem.domain import Outcome
from opsmem.simulator.oracle import (
    ACTION_DRAW_W,
    PRECEDENCE,
    DrawMismatchError,
    FailureCondition,
    LatentState,
    Oracle,
    UnknownProcedureError,
    UnknownVersionError,
)

ORACLE = Oracle()
OV = FailureCondition.OVERLOAD
TH = FailureCondition.THERMAL_FAILURE
VI = FailureCondition.VERSION_INCOMPATIBLE

# Version that is incompatible / compatible per procedure.
BAD_VERSION = {"procedure_1": "v3", "procedure_2": "v1"}
OK_VERSION = {"procedure_1": "v2", "procedure_2": "v2"}


def state(proc="procedure_1", load=10.0, capacity=100.0, temp=25.0, version=None, draw=None):
    return LatentState(
        procedure_id=proc,
        load_w=load,
        draw_w=ACTION_DRAW_W[proc] if draw is None else draw,
        capacity_w=capacity,
        temperature_c=temp,
        component_version=OK_VERSION[proc] if version is None else version,
    )


def test_draw_constants():
    assert ACTION_DRAW_W == {"procedure_1": 45.0, "procedure_2": 25.0}


def test_precedence_order():
    assert PRECEDENCE == (OV, TH, VI)


# ---- each law: one passing, one failing example -----------------------------


@pytest.mark.parametrize("proc", ["procedure_1", "procedure_2"])
def test_overload_law(proc):
    draw = ACTION_DRAW_W[proc]
    ok = ORACLE.evaluate(state(proc, load=50.0, capacity=100.0))
    assert ok.outcome is Outcome.SUCCESS and ok.triggered == ()
    bad = ORACLE.evaluate(state(proc, load=100.0 - draw + 1.0, capacity=100.0))
    assert bad.outcome is Outcome.OVERLOAD and bad.triggered == (OV,)


@pytest.mark.parametrize("proc", ["procedure_1", "procedure_2"])
def test_thermal_law(proc):
    ok = ORACLE.evaluate(state(proc, temp=30.0))
    assert ok.outcome is Outcome.SUCCESS
    bad = ORACLE.evaluate(state(proc, temp=55.0))
    assert bad.outcome is Outcome.THERMAL_FAILURE and bad.triggered == (TH,)


@pytest.mark.parametrize("proc", ["procedure_1", "procedure_2"])
def test_version_law(proc):
    ok = ORACLE.evaluate(state(proc, version=OK_VERSION[proc]))
    assert ok.outcome is Outcome.SUCCESS
    bad = ORACLE.evaluate(state(proc, version=BAD_VERSION[proc]))
    assert bad.outcome is Outcome.VERSION_INCOMPATIBLE and bad.triggered == (VI,)


@pytest.mark.parametrize(
    "proc,version,expected",
    [
        ("procedure_1", "v1", Outcome.SUCCESS),
        ("procedure_1", "v2", Outcome.SUCCESS),
        ("procedure_1", "v3", Outcome.VERSION_INCOMPATIBLE),
        ("procedure_2", "v1", Outcome.VERSION_INCOMPATIBLE),
        ("procedure_2", "v2", Outcome.SUCCESS),
        ("procedure_2", "v3", Outcome.SUCCESS),
    ],
)
def test_version_matrix(proc, version, expected):
    assert ORACLE.evaluate(state(proc, version=version)).outcome is expected


# ---- boundaries -------------------------------------------------------------


@pytest.mark.parametrize("proc", ["procedure_1", "procedure_2"])
def test_exact_capacity_is_success(proc):
    draw = ACTION_DRAW_W[proc]
    rec = ORACLE.evaluate(state(proc, load=100.0 - draw, capacity=100.0))
    assert rec.outcome is Outcome.SUCCESS and rec.triggered == ()


@pytest.mark.parametrize("proc", ["procedure_1", "procedure_2"])
def test_just_over_capacity_is_overload(proc):
    draw = ACTION_DRAW_W[proc]
    rec = ORACLE.evaluate(state(proc, load=100.0 - draw + 0.5, capacity=100.0))
    assert rec.outcome is Outcome.OVERLOAD


@pytest.mark.parametrize(
    "temp,expected",
    [(40.0, Outcome.SUCCESS), (41.0, Outcome.THERMAL_FAILURE)],
)
def test_temperature_boundary(temp, expected):
    assert ORACLE.evaluate(state(temp=temp)).outcome is expected


def test_g7_pair():
    low = ORACLE.evaluate(state("procedure_1", load=65.0, capacity=100.0))
    high = ORACLE.evaluate(state("procedure_1", load=65.0, capacity=150.0))
    assert low.outcome is Outcome.OVERLOAD
    assert high.outcome is Outcome.SUCCESS


# ---- precedence -------------------------------------------------------------


def _state_triggering(proc, conds):
    return state(
        proc,
        load=100.0 if OV in conds else 10.0,
        capacity=100.0,
        temp=50.0 if TH in conds else 25.0,
        version=BAD_VERSION[proc] if VI in conds else OK_VERSION[proc],
    )


COMBOS = [c for n in (1, 2, 3) for c in combinations(PRECEDENCE, n)]


@pytest.mark.parametrize("proc", ["procedure_1", "procedure_2"])
@pytest.mark.parametrize("conds", COMBOS, ids=lambda c: "+".join(x.name for x in c))
def test_precedence_and_full_trigger_list(proc, conds):
    rec = ORACLE.evaluate(_state_triggering(proc, set(conds)))
    # Every triggered condition is listed, in precedence order.
    assert rec.triggered == tuple(conds)
    # Outcome is the highest-precedence triggered condition.
    assert rec.outcome is Outcome[conds[0].name]


@pytest.mark.parametrize("proc", ["procedure_1", "procedure_2"])
def test_no_conditions_is_success(proc):
    rec = ORACLE.evaluate(_state_triggering(proc, set()))
    assert rec.triggered == () and rec.outcome is Outcome.SUCCESS


# ---- rejection --------------------------------------------------------------


def test_unknown_procedure_rejected():
    s = LatentState("procedure_9", 10.0, 45.0, 100.0, 25.0, "v2")
    with pytest.raises(UnknownProcedureError):
        ORACLE.evaluate(s)


@pytest.mark.parametrize("version", ["v0", "v4", "", "V2", "2"])
def test_unknown_version_rejected(version):
    with pytest.raises(UnknownVersionError):
        ORACLE.evaluate(state(version=version))


@pytest.mark.parametrize(
    "proc,draw",
    [("procedure_1", 25.0), ("procedure_1", 0.0), ("procedure_2", 45.0), ("procedure_2", 25.5)],
)
def test_draw_mismatch_rejected(proc, draw):
    with pytest.raises(DrawMismatchError):
        ORACLE.evaluate(state(proc, draw=draw))


def test_evaluate_is_deterministic():
    s = _state_triggering("procedure_1", {OV, TH, VI})
    assert ORACLE.evaluate(s) == ORACLE.evaluate(s)
