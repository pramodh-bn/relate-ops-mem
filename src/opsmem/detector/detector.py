"""FamiliarityDetector: advisory, procedure-specific familiarity (not authorization).

Uses only repository queries: has_procedure_version, closure, one scoped
history_stats call over the closure property ids, and property_meta. No file
access and no full-graph dump. One identical rule is applied to every closure
property.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from opsmem.detector.config import DETECTOR_VERSION, DetectorConfig
from opsmem.detector.rules import decide_property, summarize, summary_reason
from opsmem.detector.types import (
    DetectionRequest,
    DetectionResult,
    ReasonCode,
    Status,
)
from opsmem.repository.errors import UnknownIdError
from opsmem.repository.records import ClosureEntry
from opsmem.repository.store import OpsMemRepository


class FamiliarityDetector:
    def __init__(self, repo: OpsMemRepository, config: DetectorConfig = DetectorConfig()) -> None:
        self._repo = repo
        self._config = config

    def _empty(self, request: DetectionRequest, reason: ReasonCode) -> DetectionResult:
        return DetectionResult(
            procedure_version_id=request.procedure_version_id,
            decision_time=request.decision_time,
            summary=Status.UNKNOWN,
            summary_reason=reason,
            novelty_flag=False,
            uncertainty_flag=True,
            properties=(),
            excluded_conflicts={},
            config=self._config,
            detector_version=DETECTOR_VERSION,
        )

    def check(self, request: DetectionRequest) -> DetectionResult:
        pv = request.procedure_version_id
        if not self._repo.has_procedure_version(pv):
            return self._empty(request, ReasonCode.UNKNOWN_PROCEDURE_VERSION)

        entries = self._repo.closure(pv)
        if not entries:
            return self._empty(request, ReasonCode.EMPTY_CLOSURE)

        ids = [e.property_id for e in entries]
        meta = self._repo.property_meta(ids)
        return self._decide(request, entries, ids, meta)

    def check_in_scope(
        self,
        request: DetectionRequest,
        property_ids: Sequence[str],
        *,
        closure_paths: bool = False,
    ) -> DetectionResult:
        """Apply the unchanged rule to an explicit property-id scope.

        Not a selection by unit, type or ownership: the caller supplies ids.
        """
        pv = request.procedure_version_id
        if not self._repo.has_procedure_version(pv):
            return self._empty(request, ReasonCode.UNKNOWN_PROCEDURE_VERSION)

        ids = sorted(set(property_ids))
        if not ids:
            return self._empty(request, ReasonCode.EMPTY_CLOSURE)

        meta = self._repo.property_meta(ids)
        for pid in ids:
            if pid not in meta:
                raise UnknownIdError(f"unknown property id: {pid}")

        if closure_paths:
            by_id = {e.property_id: e for e in self._repo.closure(pv)}
            for pid in ids:
                if pid not in by_id:
                    raise ValueError(f"property id not in closure of {pv}: {pid}")
            entries = [by_id[pid] for pid in ids]
        else:
            entries = [ClosureEntry(pid, (), (), meta[pid][0], meta[pid][1]) for pid in ids]
        return self._decide(request, entries, ids, meta)

    def _decide(
        self,
        request: DetectionRequest,
        entries: Sequence[ClosureEntry],
        ids: list[str],
        meta: dict[str, tuple[str, str | None]],
    ) -> DetectionResult:
        pv = request.procedure_version_id
        stats = self._repo.history_stats(pv, ids)

        by_prop: dict[str, list] = {}
        for obs in request.observations:
            by_prop.setdefault(obs.property_id, []).append(obs)

        results = []
        for entry in sorted(entries, key=lambda e: e.property_id):
            declared = meta.get(entry.property_id)
            if declared is not None:
                entry = replace(entry, type=declared[0], unit=declared[1])
            results.append(
                decide_property(
                    entry,
                    by_prop.get(entry.property_id, []),
                    stats.groups.get(entry.property_id, []),
                    self._config,
                    request.decision_time,
                )
            )

        summary, novelty, uncertainty = summarize(results)
        return DetectionResult(
            procedure_version_id=pv,
            decision_time=request.decision_time,
            summary=summary,
            summary_reason=summary_reason(results, summary),
            novelty_flag=novelty,
            uncertainty_flag=uncertainty,
            properties=tuple(results),
            excluded_conflicts={
                p: stats.excluded_conflicts[p] for p in ids if p in stats.excluded_conflicts
            },
            config=self._config,
            detector_version=DETECTOR_VERSION,
        )
