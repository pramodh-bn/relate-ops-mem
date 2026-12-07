"""Pure familiarity rules (frozen PREREG semantics). No I/O, no graph access.

One identical rule is applied to every closure property. Nothing here selects,
filters or weights properties by unit, type label or ownership: type and unit
are only compared for equality with the graph's declared values, and the
comparison kind (numeric or categorical) comes from the Python kind of the
current value.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Iterable, Sequence

from opsmem.detector.config import DetectorConfig
from opsmem.detector.types import (
    CurrentObservation,
    PropertyResult,
    ReasonCode,
    Status,
)
from opsmem.repository.records import ClosureEntry, StatsGroup

PRECEDENCE: tuple[Status, ...] = (
    Status.UNKNOWN,
    Status.INSUFFICIENT,
    Status.UNFAMILIAR,
    Status.FAMILIAR,
)

# Declared type labels the loader enforces (A12). Used only to detect a current
# value whose kind disagrees with its declared label (A3); other labels skip it.
_KIND_BY_LABEL = {"float": "numeric", "bool": "bool", "category": "string"}


def value_kind(value: Any) -> str | None:
    """Return 'numeric', 'bool', 'string' or None (null or unsupported)."""
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "numeric"
    if isinstance(value, str):
        return "string"
    return None


def classify_current(
    obs: CurrentObservation, decision_time: datetime, config: DetectorConfig
) -> ReasonCode:
    """Freshness/validity of the current value: OK, MASKED, STALE, FUTURE or INVALID."""
    if obs.masked or obs.value is None:
        return ReasonCode.MASKED
    if not isinstance(obs.observed_at, datetime) or not isinstance(decision_time, datetime):
        return ReasonCode.INVALID
    try:
        age = (decision_time - obs.observed_at).total_seconds()
    except TypeError:  # naive vs aware
        return ReasonCode.INVALID
    if age < 0:
        return ReasonCode.FUTURE
    if age > config.freshness_seconds:
        return ReasonCode.STALE
    return ReasonCode.OK


def _is_invalid_value(obs: CurrentObservation, entry: ClosureEntry) -> bool:
    kind = value_kind(obs.value)
    if kind is None:
        return True
    if kind == "numeric" and not math.isfinite(obs.value):
        return True
    expected = _KIND_BY_LABEL.get(entry.type)
    if expected is not None and expected != kind:
        return True
    return obs.type != entry.type or obs.unit != entry.unit


def _same_kind_member(value: Any, seen: Iterable[Any]) -> bool:
    kind = value_kind(value)
    return any(value_kind(s) == kind and s == value for s in seen)


def decide_property(
    entry: ClosureEntry,
    current: Sequence[CurrentObservation],
    groups: Sequence[StatsGroup],
    config: DetectorConfig,
    decision_time: datetime,
) -> PropertyResult:
    def result(status, reason, obs=None, group=None, n=None):
        return PropertyResult(
            property_id=entry.property_id,
            status=status,
            reason=reason,
            n=n,
            lower=group.vmin if group is not None and obs is not None
            and value_kind(obs.value) == "numeric" else None,
            upper=group.vmax if group is not None and obs is not None
            and value_kind(obs.value) == "numeric" else None,
            seen=tuple(group.seen) if group is not None and obs is not None
            and value_kind(obs.value) in ("bool", "string") else (),
            evidence_ids=tuple(group.evidence) if group is not None else (),
            path_nodes=tuple(entry.path_nodes),
            path_rels=tuple(entry.path_rels),
            current_value=obs.value if obs is not None else None,
            type=obs.type if obs is not None else entry.type,
            unit=obs.unit if obs is not None else entry.unit,
            observed_at=obs.observed_at if obs is not None else None,
        )

    if len(current) == 0:
        return result(Status.UNKNOWN, ReasonCode.MISSING)
    if len(current) > 1:
        return result(Status.UNKNOWN, ReasonCode.AMBIGUOUS)
    obs = current[0]

    reason = classify_current(obs, decision_time, config)
    if reason is not ReasonCode.OK:
        return result(Status.UNKNOWN, reason, obs)
    if _is_invalid_value(obs, entry):
        return result(Status.UNKNOWN, ReasonCode.INVALID, obs)

    group = next(
        (g for g in groups if g.type == obs.type and g.unit == obs.unit), None
    )
    n = group.n_exec if group is not None else 0
    if group is None or n < config.n_min:
        return result(Status.INSUFFICIENT, ReasonCode.SPARSE, obs, group, n)

    if value_kind(obs.value) == "numeric":
        if group.vmin is None or group.vmax is None:
            return result(Status.UNFAMILIAR, ReasonCode.OUTSIDE_BOUNDS, obs, group, n)
        if obs.value < group.vmin or obs.value > group.vmax:
            return result(Status.UNFAMILIAR, ReasonCode.OUTSIDE_BOUNDS, obs, group, n)
        return result(Status.FAMILIAR, ReasonCode.OK, obs, group, n)

    if _same_kind_member(obs.value, group.seen):
        return result(Status.FAMILIAR, ReasonCode.OK, obs, group, n)
    return result(Status.UNFAMILIAR, ReasonCode.UNSEEN_CATEGORY, obs, group, n)


def summarize(results: Sequence[PropertyResult]) -> tuple[Status, bool, bool]:
    """Return (summary, novelty_flag, uncertainty_flag). Requires non-empty input."""
    if not results:
        raise ValueError("summarize requires at least one property result")
    present = {r.status for r in results}
    summary = next(s for s in PRECEDENCE if s in present)
    novelty = Status.UNFAMILIAR in present
    uncertainty = Status.UNKNOWN in present or Status.INSUFFICIENT in present
    return summary, novelty, uncertainty


def summary_reason(results: Sequence[PropertyResult], summary: Status) -> ReasonCode:
    """Reason code of the first (by property id) result carrying the summary status."""
    for r in sorted(results, key=lambda r: r.property_id):
        if r.status is summary:
            return r.reason
    return ReasonCode.OK
