"""Shared domain primitives. Standard library only; no detector logic."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional, Union

# Identifier aliases (plain strings; namespaced by topology id by generators).
TopologyId = str
ComponentId = str
PropertyId = str
ProcedureId = str
ProcedureVersionId = str
ExecutionId = str

Value = Union[float, str, None]


class Outcome(str, Enum):
    SUCCESS = "SUCCESS"
    OVERLOAD = "OVERLOAD"
    THERMAL_FAILURE = "THERMAL_FAILURE"
    VERSION_INCOMPATIBLE = "VERSION_INCOMPATIBLE"


@dataclass(frozen=True)
class Observation:
    execution_id: ExecutionId
    property_id: PropertyId
    value: Value  # None only when masked is True
    type: str
    unit: Optional[str]
    observed_at: datetime
    masked: bool = False
    conflict: bool = False


@dataclass(frozen=True)
class Execution:
    id: ExecutionId
    procedure_version_id: ProcedureVersionId
    topology_id: TopologyId
    outcome: Outcome
    action_time: datetime


__all__ = [
    "TopologyId",
    "ComponentId",
    "PropertyId",
    "ProcedureId",
    "ProcedureVersionId",
    "ExecutionId",
    "Value",
    "Outcome",
    "Observation",
    "Execution",
]
