"""Detector request and result types (stdlib only, no I/O)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from opsmem.detector.config import DetectorConfig


class Status(str, Enum):
    UNKNOWN = "UNKNOWN"
    INSUFFICIENT = "INSUFFICIENT"
    UNFAMILIAR = "UNFAMILIAR"
    FAMILIAR = "FAMILIAR"


class ReasonCode(str, Enum):
    OK = "OK"
    MISSING = "MISSING"
    MASKED = "MASKED"
    STALE = "STALE"
    FUTURE = "FUTURE"
    INVALID = "INVALID"
    AMBIGUOUS = "AMBIGUOUS"
    SPARSE = "SPARSE"
    OUTSIDE_BOUNDS = "OUTSIDE_BOUNDS"
    UNSEEN_CATEGORY = "UNSEEN_CATEGORY"
    EMPTY_CLOSURE = "EMPTY_CLOSURE"
    UNKNOWN_PROCEDURE_VERSION = "UNKNOWN_PROCEDURE_VERSION"


@dataclass(frozen=True)
class CurrentObservation:
    property_id: str
    value: Any
    type: str
    unit: str | None
    observed_at: datetime | None
    masked: bool = False


@dataclass(frozen=True)
class DetectionRequest:
    procedure_version_id: str
    decision_time: datetime
    observations: tuple[CurrentObservation, ...] = ()


@dataclass(frozen=True)
class PropertyResult:
    property_id: str
    status: Status
    reason: ReasonCode
    n: int | None = None
    lower: float | None = None
    upper: float | None = None
    seen: tuple = ()
    evidence_ids: tuple[str, ...] = ()
    path_nodes: tuple[str, ...] = ()
    path_rels: tuple[str, ...] = ()
    current_value: Any = None
    type: str | None = None
    unit: str | None = None
    observed_at: datetime | None = None

    def to_dict(self) -> dict:
        return {
            "property_id": self.property_id,
            "status": self.status.value,
            "reason": self.reason.value,
            "n": self.n,
            "lower": self.lower,
            "upper": self.upper,
            "seen": sorted(self.seen, key=lambda x: (type(x).__name__, str(x))),
            "evidence_ids": sorted(self.evidence_ids),
            "path_nodes": list(self.path_nodes),
            "path_rels": list(self.path_rels),
            "current_value": self.current_value,
            "type": self.type,
            "unit": self.unit,
            "observed_at": _iso(self.observed_at),
        }


@dataclass(frozen=True)
class DetectionResult:
    procedure_version_id: str
    decision_time: datetime
    summary: Status
    summary_reason: ReasonCode
    novelty_flag: bool
    uncertainty_flag: bool
    properties: tuple[PropertyResult, ...]
    excluded_conflicts: dict = field(default_factory=dict)
    config: DetectorConfig = field(default_factory=DetectorConfig)
    detector_version: str = ""

    def to_dict(self) -> dict:
        return {
            "procedure_version_id": self.procedure_version_id,
            "decision_time": _iso(self.decision_time),
            "summary": self.summary.value,
            "summary_reason": self.summary_reason.value,
            "novelty_flag": self.novelty_flag,
            "uncertainty_flag": self.uncertainty_flag,
            "properties": [p.to_dict() for p in self.properties],
            "excluded_conflicts": dict(sorted(self.excluded_conflicts.items())),
            "config": self.config.to_dict(),
            "detector_version": self.detector_version,
        }


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if isinstance(dt, datetime) else None
