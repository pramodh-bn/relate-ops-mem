"""Binding tests (M1 task 4.8).

Feature: m1-simulator-fixtures, Property 25: Unknown procedure and version
identifiers are rejected before labeling.
Validates: Requirements 3.16, 3.17, 3.18, 3.19, 3.20, 5.16, 8.19, 8.22
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from opsmem.domain import Outcome
from opsmem.simulator.binding import resolve_latent_state, with_true_psu
from opsmem.simulator.oracle import (
    ACTION_DRAW_W,
    Oracle,
    UnknownProcedureError,
    UnknownVersionError,
)
from opsmem.simulator.topology import Edge, TopologyGenerator, TrueTopology

SEEDS = list(range(4101, 4113))
ROLES = ("procedure_1", "procedure_2")


def _topology(seed: int) -> TrueTopology:
    return TopologyGenerator().generate(seed)


def _base_values(t: TrueTopology) -> dict[str, float | str | bool]:
    """A complete, benign value for every property (SUCCESS for both roles)."""
    vals: dict[str, float | str | bool] = {}
    for p in t.properties:
        if p.role == "component_version":
            vals[p.property_id] = "v2"
        elif p.role == "load_w":
            vals[p.property_id] = 40.0
        elif p.role == "capacity_w":
            vals[p.property_id] = 150.0
        elif p.role == "temperature_c":
            vals[p.property_id] = 25.0
        elif p.type == "bool":
            vals[p.property_id] = True
        elif p.type == "category":
            vals[p.property_id] = "x"
        else:
            vals[p.property_id] = 1.0
    return vals


def _proc(t: TrueTopology, role: str):
    return next(p for p in t.procedures if p.role == role)


def _resolve(t: TrueTopology, role: str, vals):
    p = _proc(t, role)
    return resolve_latent_state(t, p.procedure_id, vals, procedure_version=p.version_id)


def _mapped_ids(t: TrueTopology) -> set[str]:
    m = t.private_mapping
    out: set[str] = set()
    for d in (m.load_property_id, m.capacity_property_id, m.temperature_property_id, m.version_property_id):
        out.update(d.values())
    return out


# 1. A changed true PSU dependency can change the outcome.
@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("role", ROLES)
def test_true_psu_change_can_change_outcome(seed: int, role: str) -> None:
    t = _topology(seed)
    shared = t.private_mapping.load_property_id[role].removesuffix("-load_w")
    other = next(c.component_id for c in t.psus if c.component_id != shared)
    t2 = with_true_psu(t, role, other)

    assert t2.private_mapping.load_property_id[role] != t.private_mapping.load_property_id[role]
    assert t2.private_mapping.capacity_property_id[role] != t.private_mapping.capacity_property_id[role]
    assert Edge(_proc(t, role).target_component_id, other) in t2.true_edges

    vals = _base_values(t2)
    vals[t.private_mapping.load_property_id[role]] = 40.0
    vals[t.private_mapping.capacity_property_id[role]] = 150.0
    vals[t2.private_mapping.load_property_id[role]] = 90.0
    vals[t2.private_mapping.capacity_property_id[role]] = 100.0

    before = Oracle().evaluate(_resolve(t, role, vals))
    after = Oracle().evaluate(_resolve(t2, role, vals))
    assert before.outcome is Outcome.SUCCESS
    assert after.outcome is Outcome.OVERLOAD
    # The input is not mutated.
    assert t.private_mapping.load_property_id[role].startswith(shared)


# 2. Observed-graph changes cannot change the outcome.
@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("role", ROLES)
def test_observed_graph_does_not_affect_outcome(seed: int, role: str) -> None:
    t = _topology(seed)
    vals = _base_values(t)
    vals[t.private_mapping.load_property_id[role]] = 90.0
    vals[t.private_mapping.capacity_property_id[role]] = 100.0
    baseline_state = _resolve(t, role, vals)
    baseline = Oracle().evaluate(baseline_state)
    assert baseline.outcome is Outcome.OVERLOAD

    gen = TopologyGenerator()
    visible = gen.to_detector_visible(t)
    ids = [c.component_id for c in visible.components]
    removed = replace(visible, observed_graph=())
    added_edges = tuple(
        Edge(a, b) for a in ids for b in ids if a != b and Edge(a, b) not in visible.observed_graph
    )
    added = replace(visible, observed_graph=visible.observed_graph + added_edges)
    swapped = replace(visible, observed_graph=tuple(reversed(added_edges[: len(visible.observed_graph)])))

    for corrupted in (removed, added, swapped):
        assert corrupted.observed_graph != visible.observed_graph
        # Binding accepts only the TrueTopology; the visible topology is not an input.
        state = _resolve(t, role, vals)
        assert state == baseline_state
        assert Oracle().evaluate(state) == baseline
    # Corrupting the projection leaves the true edges untouched.
    assert gen.to_detector_visible(t).observed_graph == visible.observed_graph
    assert t.true_edges == _topology(seed).true_edges


# 3. Both procedures read the same shared PSU property ids.
@pytest.mark.parametrize("seed", SEEDS)
def test_both_procedures_share_psu_property_ids(seed: int) -> None:
    t = _topology(seed)
    m = t.private_mapping
    assert m.load_property_id["procedure_1"] == m.load_property_id["procedure_2"]
    assert m.capacity_property_id["procedure_1"] == m.capacity_property_id["procedure_2"]

    vals = _base_values(t)
    lid = m.load_property_id["procedure_1"]
    cid = m.capacity_property_id["procedure_1"]
    vals[lid], vals[cid] = 77.0, 123.0
    for role in ROLES:
        s = _resolve(t, role, vals)
        assert s.load_w == 77.0
        assert s.capacity_w == 123.0
    vals[lid], vals[cid] = 55.0, 99.0
    for role in ROLES:
        s = _resolve(t, role, vals)
        assert (s.load_w, s.capacity_w) == (55.0, 99.0)


# 4. Unrelated properties and contract inputs cannot change state or outcome.
@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("role", ROLES)
def test_unrelated_and_contract_inputs_do_not_change_state(seed: int, role: str) -> None:
    t = _topology(seed)
    vals = _base_values(t)
    base_state = _resolve(t, role, vals)
    base_rec = Oracle().evaluate(base_state)
    mapped = _mapped_ids(t)
    others = [p for p in t.properties if p.property_id not in mapped]
    assert any(p.role == "unrelated" for p in others)
    assert {"availability", "maintenance", "permission"} <= {p.role for p in others}

    for p in others:
        changed = dict(vals)
        if p.type == "bool":
            changed[p.property_id] = not vals[p.property_id]
        elif p.type == "category":
            changed[p.property_id] = "y"
        else:
            changed[p.property_id] = 1.0e6
        state = _resolve(t, role, changed)
        assert state == base_state, p.property_id
        assert Oracle().evaluate(state) == base_rec, p.property_id

    # All of them at once.
    everything = {
        k: (v if k in mapped else (not v if isinstance(v, bool) else "z" if isinstance(v, str) else -5.0))
        for k, v in vals.items()
    }
    assert _resolve(t, role, everything) == base_state
    # Missing unrelated values are never read.
    only_mapped = {k: v for k, v in vals.items() if k in mapped}
    assert _resolve(t, role, only_mapped) == base_state


# 5. Property 25: rejection before any state is produced.
@pytest.mark.parametrize("seed", SEEDS)
def test_unknown_procedure_raises(seed: int) -> None:
    t = _topology(seed)
    vals = _base_values(t)
    p = _proc(t, "procedure_1")
    for bad in ("nonexistent", "t0-procedure_1", "procedure_3", ""):
        with pytest.raises(UnknownProcedureError):
            resolve_latent_state(t, bad, vals, procedure_version=p.version_id)


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("role", ROLES)
def test_unknown_procedure_version_raises(seed: int, role: str) -> None:
    t = _topology(seed)
    vals = _base_values(t)
    p = _proc(t, role)
    other_role = next(r for r in ROLES if r != role)
    for bad in (p.version_id + "-x", "v9", "", _proc(t, other_role).version_id):
        with pytest.raises(UnknownVersionError):
            resolve_latent_state(t, p.procedure_id, vals, procedure_version=bad)


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("role", ROLES)
def test_unknown_component_version_raises(seed: int, role: str) -> None:
    t = _topology(seed)
    vals = _base_values(t)
    vals[t.private_mapping.version_property_id[role]] = "v9"
    p = _proc(t, role)
    with pytest.raises(UnknownVersionError):
        resolve_latent_state(t, p.procedure_id, vals, procedure_version=p.version_id)


def test_rejection_produces_no_state() -> None:
    t = _topology(SEEDS[0])
    vals = _base_values(t)
    p = _proc(t, "procedure_1")
    result = None
    with pytest.raises(UnknownVersionError):
        result = resolve_latent_state(t, p.procedure_id, vals, procedure_version="nope")
    assert result is None


# 6. The draw equals ACTION_DRAW_W for each role.
@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("role", ROLES)
def test_draw_equals_action_draw(seed: int, role: str) -> None:
    t = _topology(seed)
    vals = _base_values(t)
    s = _resolve(t, role, vals)
    assert s.draw_w == ACTION_DRAW_W[role]
    assert s.procedure_id == role
    # The bare role is also accepted and gives the same state.
    p = _proc(t, role)
    assert resolve_latent_state(t, role, vals, procedure_version=p.version_id) == s
    assert ACTION_DRAW_W == {"procedure_1": 45.0, "procedure_2": 25.0}
