"""Private_Mapping binding (M1, Requirements 3.16-3.20, 5.16).

Imports only the standard library, ``opsmem.domain`` and ``opsmem.simulator.*``.

``resolve_latent_state`` is a lookup through the TrueTopology's Private_Mapping.
It reads exactly four property ids (PSU load and capacity, target temperature
and component version). It never reads any other property value, the observed
graph or a corrupted graph, and it performs no physical simulation.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Mapping

from opsmem.simulator.oracle import (
    ACTION_DRAW_W,
    KNOWN_VERSIONS,
    LatentState,
    UnknownProcedureError,
    UnknownVersionError,
)
from opsmem.simulator.topology import Edge, PrivateMapping, PropertySpec, TrueTopology


def _role_for(topology: TrueTopology, procedure_id: str) -> str:
    """Return the role (Oracle key) for a namespaced procedure id or a bare role."""
    for p in topology.procedures:
        if procedure_id == p.procedure_id:
            return p.role
    for p in topology.procedures:
        if procedure_id == p.role:
            return p.role
    raise UnknownProcedureError(procedure_id)


def resolve_latent_state(
    topology: TrueTopology,
    procedure_id: str,
    property_values: Mapping[str, float | str],
    *,
    procedure_version: str,
) -> LatentState:
    """Build the Oracle's LatentState from the four mapped property values.

    ``procedure_id`` is the namespaced id (``t<seed>-procedure_<n>``); the bare
    role is also accepted. The returned ``LatentState.procedure_id`` is the
    role, because the Oracle keys ACTION_DRAW_W by role.

    ``procedure_version`` is the namespaced Procedure_Version id defined for the
    procedure in the topology (``ProcedureSpec.version_id``).

    Raises UnknownProcedureError for an id the topology does not define and
    UnknownVersionError for a Procedure_Version that is not the one defined for
    the procedure, or a component version outside the defined versions, in all
    cases before any state is produced.
    """
    role = _role_for(topology, procedure_id)
    if role not in ACTION_DRAW_W:
        raise UnknownProcedureError(procedure_id)
    defined = next(p.version_id for p in topology.procedures if p.role == role)
    if procedure_version != defined:
        raise UnknownVersionError(procedure_id, procedure_version)
    m = topology.private_mapping
    version = property_values[m.version_property_id[role]]
    if version not in KNOWN_VERSIONS:
        raise UnknownVersionError(procedure_id, version)
    return LatentState(
        procedure_id=role,
        load_w=float(property_values[m.load_property_id[role]]),
        draw_w=ACTION_DRAW_W[role],
        capacity_w=float(property_values[m.capacity_property_id[role]]),
        temperature_c=float(property_values[m.temperature_property_id[role]]),
        component_version=str(version),
    )


def with_true_psu(topology: TrueTopology, procedure_role: str, psu_id: str) -> TrueTopology:
    """Return a copy whose true edges and Private_Mapping send the role to ``psu_id``.

    The role's target keeps no outgoing edge except target -> psu_id, so its
    closure becomes {target, psu_id}. Edges used by the other procedure are
    untouched. If ``psu_id`` has no load_w/capacity_w property yet, relevant
    ones are added (ids ``<psu_id>-load_w`` and ``<psu_id>-capacity_w``). The
    result is not re-validated: the shared-PSU invariant intentionally no
    longer holds when the PSUs differ.
    """
    if psu_id not in {c.component_id for c in topology.psus}:
        raise ValueError(f"unknown PSU: {psu_id}")
    proc = next((p for p in topology.procedures if p.role == procedure_role), None)
    if proc is None:
        raise UnknownProcedureError(procedure_role)

    target = proc.target_component_id
    edges = tuple(e for e in topology.true_edges if e.from_id != target) + (
        Edge(target, psu_id),
    )
    props = list(topology.properties)
    ids: dict[str, str] = {}
    for role_name in ("load_w", "capacity_w"):
        found = next(
            (p for p in props if p.component_id == psu_id and p.role == role_name), None
        )
        if found is None:
            found = PropertySpec(f"{psu_id}-{role_name}", psu_id, "float", "W", True, role_name)
            props.append(found)
        ids[role_name] = found.property_id

    m = topology.private_mapping
    mapping = PrivateMapping(
        load_property_id={**m.load_property_id, procedure_role: ids["load_w"]},
        capacity_property_id={**m.capacity_property_id, procedure_role: ids["capacity_w"]},
        temperature_property_id=dict(m.temperature_property_id),
        version_property_id=dict(m.version_property_id),
    )
    return replace(
        topology,
        true_edges=tuple(sorted(edges, key=lambda e: (e.from_id, e.to_id))),
        properties=tuple(sorted(props, key=lambda p: p.property_id)),
        private_mapping=mapping,
    )
