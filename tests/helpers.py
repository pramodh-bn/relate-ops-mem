"""Test helpers: adapt detector-visible fixture JSON to detector requests.

Reads only detector-visible fields (evaluation.json states). No private files.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping

from opsmem.detector.types import CurrentObservation, DetectionRequest


def parse_ts(value: str | None) -> datetime | None:
    """Parse an ISO-8601 timestamp (a trailing Z means UTC); None stays None."""
    if value is None:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def observation_from_json(obs: Mapping[str, Any]) -> CurrentObservation:
    return CurrentObservation(
        property_id=obs["property_id"],
        value=obs["value"],
        type=obs["type"],
        unit=obs["unit"],
        observed_at=parse_ts(obs["observed_at"]),
        masked=bool(obs["masked"]),
    )


def request_from_state(state: Mapping[str, Any]) -> DetectionRequest:
    """Convert one evaluation.json state into a DetectionRequest."""
    return DetectionRequest(
        procedure_version_id=state["procedure_version_id"],
        decision_time=parse_ts(state["decision_time"]),
        observations=tuple(observation_from_json(o) for o in state["observations"]),
    )
