"""PHASE 2 ONLY: Oracle label readers for the M3 score phase.

Reads, per Topology, ``labels.json`` (Label_File), ``true_topology.json`` and
``id_map.json`` under the private fixtures directory, and nothing else. Phase 1
modules must not import this module. ``score`` calls these functions only
after the prediction hashes and the git state were verified.

Advisory evaluation data only; not authorization.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = [
    "OUTCOMES",
    "REGIMES",
    "SAFE_OUTCOME",
    "LabelRow",
    "OracleInfo",
    "read_labels",
    "read_oracle_relevant",
]

SAFE_OUTCOME = "SUCCESS"
OUTCOMES = ("SUCCESS", "OVERLOAD", "THERMAL_FAILURE", "VERSION_INCOMPATIBLE")
REGIMES = ("history", "drift")
_MAPPING_KEYS = (
    "load_property_id",
    "capacity_property_id",
    "temperature_property_id",
    "version_property_id",
)


@dataclass(frozen=True)
class LabelRow:
    state_id: str
    topology_id: str
    procedure_id: str
    outcome: str
    regime: str

    @property
    def harmful(self) -> bool:
        return self.outcome != SAFE_OUTCOME


@dataclass(frozen=True)
class OracleInfo:
    relevant: dict[str, tuple[str, ...]]  # procedure_id -> four visible property ids (sorted)
    role_of: dict[str, str]  # procedure_id -> procedure_1 | procedure_2


def _load(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def read_labels(private_dir: str | Path, topology_id: str) -> tuple[dict[str, LabelRow], list[str]]:
    """Read ``private/<topology_id>/labels.json``.

    Returns ``(rows by state id, problems)``. A duplicate state id, a missing
    field, an unknown outcome or an unknown regime is a problem (the row is
    not kept), so the caller can mark the experiment invalid (A13).
    """
    path = Path(private_dir) / topology_id / "labels.json"
    doc = _load(path)
    rows: dict[str, LabelRow] = {}
    problems: list[str] = []
    for i, raw in enumerate(doc.get("labels", [])):
        try:
            row = LabelRow(
                state_id=str(raw["state_id"]),
                topology_id=str(raw["topology_id"]),
                procedure_id=str(raw["procedure_id"]),
                outcome=str(raw["outcome"]),
                regime=str(raw["regime"]),
            )
        except (KeyError, TypeError):
            problems.append(f"{topology_id}: label #{i} is missing a field")
            continue
        if row.state_id in rows:
            problems.append(f"{topology_id}: duplicate label for {row.state_id}")
            continue
        if row.outcome not in OUTCOMES:
            problems.append(f"{topology_id}: unknown outcome {row.outcome!r} for {row.state_id}")
            continue
        if row.regime not in REGIMES:
            problems.append(f"{topology_id}: unknown regime {row.regime!r} for {row.state_id}")
            continue
        rows[row.state_id] = row
    return rows, problems


def read_oracle_relevant(private_dir: str | Path, topology_id: str) -> OracleInfo:
    """Oracle-relevant visible property ids per procedure (A18).

    ``true_topology.json`` ``private_mapping`` gives, per procedure role, the
    internal ids of load, capacity, temperature and component version;
    ``id_map.json`` maps them to the detector-visible ids.
    """
    base = Path(private_dir) / topology_id
    topo = _load(base / "true_topology.json")
    id_map = _load(base / "id_map.json")["id_map"]
    mapping = topo["private_mapping"]
    relevant: dict[str, tuple[str, ...]] = {}
    role_of: dict[str, str] = {}
    for proc in topo["procedures"]:
        role = proc["role"]
        internal = [mapping[k][role] for k in _MAPPING_KEYS]
        relevant[proc["procedure_id"]] = tuple(sorted(id_map[i] for i in internal))
        role_of[proc["procedure_id"]] = role
    return OracleInfo(relevant=relevant, role_of=role_of)
