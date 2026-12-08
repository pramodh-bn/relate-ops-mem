"""Readers for detector-visible fixture files (phase 1).

``load_json`` refuses any path with a ``private`` component. The single
documented exception is ``read_clean_view_file``: it opens the per-Topology
corruption file under the private directory and returns only the value of
``clean_view_file``. It opens no other private file, and every other field of
that file is discarded unread.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from opsmem.detector.types import CurrentObservation, DetectionRequest

__all__ = [
    "VisibleInputError",
    "TopologyInputs",
    "CLEAN_VIEW_NAMES",
    "PROCEDURE_ROLES",
    "read_clean_view_file",
    "locate_inputs",
    "load_json",
    "parse_ts",
    "observation_from_json",
    "request_from_state",
]

CLEAN_VIEW_NAMES: tuple[str, str] = ("topology_view_1.json", "topology_view_2.json")
PROCEDURE_ROLES: tuple[str, str] = ("procedure_1", "procedure_2")


class VisibleInputError(ValueError):
    """A detector-visible input (or the clean-view lookup) is missing or malformed."""


@dataclass(frozen=True)
class TopologyInputs:
    topology_id: str
    views: dict[str, Path]  # {"clean": ..., "corrupt": ...}
    history: dict[tuple[str, str], Path]  # (procedure_role, "full"|"sparse") -> path
    evaluation: Path


def read_clean_view_file(private_dir: str | Path, topology_id: str) -> str:
    """Return ``clean_view_file`` from ``<private_dir>/<topology_id>/corruption.json``.

    The only function that opens a Private_File in phase 1. Checks the value
    names ``topology_view_1.json`` or ``topology_view_2.json``; every other
    field of the file is discarded.
    """
    path = Path(private_dir) / topology_id / "corruption.json"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise VisibleInputError(f"{topology_id}: corruption file missing") from exc
    except OSError as exc:
        raise VisibleInputError(f"{topology_id}: corruption file unreadable: {exc}") from exc
    try:
        doc = json.loads(text)
    except ValueError as exc:
        raise VisibleInputError(f"{topology_id}: corruption file is not valid JSON") from exc
    if not isinstance(doc, dict) or "clean_view_file" not in doc:
        raise VisibleInputError(f"{topology_id}: corruption file has no clean_view_file")
    value = doc["clean_view_file"]
    del doc
    if not isinstance(value, str) or value not in CLEAN_VIEW_NAMES:
        raise VisibleInputError(f"{topology_id}: unexpected clean_view_file value")
    return value


def locate_inputs(fixtures: str | Path, topology_id: str, clean_view: str) -> TopologyInputs:
    """Locate the detector-visible files of one Topology; the other view is the corrupted one."""
    if clean_view not in CLEAN_VIEW_NAMES:
        raise VisibleInputError(f"{topology_id}: unexpected clean view name {clean_view!r}")
    base = Path(fixtures) / topology_id
    corrupt_view = CLEAN_VIEW_NAMES[1] if clean_view == CLEAN_VIEW_NAMES[0] else CLEAN_VIEW_NAMES[0]
    history: dict[tuple[str, str], Path] = {}
    for n, role in enumerate(PROCEDURE_ROLES, start=1):
        history[(role, "full")] = base / f"history_procedure_{n}.json"
        history[(role, "sparse")] = base / f"history_procedure_{n}_sparse.json"
    inputs = TopologyInputs(
        topology_id=topology_id,
        views={"clean": base / clean_view, "corrupt": base / corrupt_view},
        history=history,
        evaluation=base / "evaluation.json",
    )
    for p in (*inputs.views.values(), *inputs.history.values(), inputs.evaluation):
        if not p.is_file():
            raise VisibleInputError(f"{topology_id}: missing visible file {p.name}")
    return inputs


def load_json(path: str | Path) -> Any:
    """Load a detector-visible JSON file; refuse any path with a ``private`` component."""
    p = Path(path)
    if any(part.lower() == "private" for part in p.parts):
        raise VisibleInputError(f"refusing to read a private path: {p.name}")
    with open(p, "r", encoding="utf-8") as fh:
        return json.load(fh)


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
    """Convert one evaluation state into a DetectionRequest (same mapping as the test helper)."""
    return DetectionRequest(
        procedure_version_id=state["procedure_version_id"],
        decision_time=parse_ts(state["decision_time"]),
        observations=tuple(observation_from_json(o) for o in state["observations"]),
    )
