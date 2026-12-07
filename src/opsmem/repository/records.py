"""Frozen record types exchanged with the repository (stdlib only)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Union

Value = Union[bool, int, float, str, None]


@dataclass(frozen=True)
class ClosureEntry:
    property_id: str
    path_nodes: tuple[str, ...]
    path_rels: tuple[str, ...]
    type: str
    unit: str | None


@dataclass(frozen=True)
class StatsGroup:
    type: str
    unit: str | None
    n_exec: int
    n_obs: int
    vmin: float | None
    vmax: float | None
    seen: tuple[Value, ...]
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class HistoryStats:
    groups: dict[str, list[StatsGroup]] = field(default_factory=dict)
    excluded_conflicts: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class ObservationRecord:
    property_id: str
    value: Value
    type: str
    unit: str | None
    observed_at: str
    conflict: bool = False


@dataclass(frozen=True)
class ExecutionRecord:
    execution_id: str
    procedure_version_id: str
    outcome: str
    action_time: str
    observations: tuple[ObservationRecord, ...] = ()


@dataclass(frozen=True)
class ComponentRecord:
    component_id: str
    kind: str


@dataclass(frozen=True)
class EdgeRecord:
    from_id: str
    to_id: str


@dataclass(frozen=True)
class ProcedureTargetRecord:
    procedure_id: str
    target_component_id: str
    version: str


@dataclass(frozen=True)
class PropertyOwnershipRecord:
    component_id: str
    property_id: str
    type: str
    unit: str | None


@dataclass(frozen=True)
class TopologyData:
    topology_id: str
    components: tuple[ComponentRecord, ...]
    edges: tuple[EdgeRecord, ...]
    procedure_targets: tuple[ProcedureTargetRecord, ...]
    property_ownership: tuple[PropertyOwnershipRecord, ...]


@dataclass(frozen=True)
class LoadSummary:
    source: str
    counts: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class PredicateRecord:
    """One stored predicate: canonical JSON text, order, and the property ids it reads."""

    predicate_id: str
    kind: str
    spec_json: str
    ordinal: int
    reads: tuple[str, ...] = ()


@dataclass(frozen=True)
class ContractRecord:
    """One stored contract revision (generic; contract semantics live outside the repository)."""

    contract_version_id: str
    procedure_version_id: str
    revision: int
    supersedes: str | None
    content_hash: str
    provenance_json: str
    predicates: tuple[PredicateRecord, ...] = ()
