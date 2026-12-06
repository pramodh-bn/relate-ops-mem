"""Detector-visible id projection (ADR-004 naming-leak fix).

Internal property ids (``t4101-psu02-load_w``, ``t4101-c01-vibration`` ...) end in
role words, so a detector that parses ids could find the four relevant
properties. The generator, the Oracle, the binding and every private file keep
the internal ids unchanged: sampling sorts and draws by internal id, so no
sampled value, draw order, label or stream changes.

This module is the single projection applied when a DETECTOR-VISIBLE file is
written. It renames property ids only; component ids, procedure ids and state
ids are untouched here.

Scheme ``sha256-sorted-opaque-v1`` (``SCHEME``)
    * Every property that is not a contract input gets the opaque id
      ``<topology_id>-p<NN>`` (NN = 01, 02, ... zero-padded). The properties are
      numbered in ascending order of ``sha256(internal_property_id)`` (hex
      digest of the UTF-8 bytes), so the number reveals neither the role nor the
      generation order.
    * Contract-input properties (availability, maintenance, permission) keep
      their internal id ``<target_component_id>-<name>``. The contract declares
      what it reads, so readable names are legitimate. The component id in the
      name is the procedure target, which ``procedure_targets`` already shows,
      so the name adds no relevance information. They are not renumbered.
    * Lists of records keyed by ``property_id`` (observations, property
      ownership) are stably re-sorted by the visible id, so list order no
      longer follows internal id order (which is role order).

The mapping (internal -> visible) is private: ``private/<topology_id>/id_map.json``.

Imports: standard library and ``opsmem.simulator.topology`` only.
"""

from __future__ import annotations

import copy
import hashlib
from typing import Any, Mapping

from opsmem.simulator.topology import TrueTopology

__all__ = [
    "SCHEME",
    "CONTRACT_ROLES",
    "build_id_map",
    "id_map_file",
    "project_visible",
    "ProjectionError",
]

SCHEME = "sha256-sorted-opaque-v1"
CONTRACT_ROLES = frozenset({"availability", "maintenance", "permission"})
_PROPERTY_KEY = "property_id"


class ProjectionError(Exception):
    """A detector-visible object holds a property id the id map does not know."""


def _digest(internal_id: str) -> str:
    return hashlib.sha256(internal_id.encode("utf-8")).hexdigest()


def build_id_map(topology: TrueTopology) -> dict[str, str]:
    """Internal property id -> detector-visible property id (deterministic)."""
    tid = topology.topology_id
    opaque = sorted(
        (p.property_id for p in topology.properties if p.role not in CONTRACT_ROLES),
        key=_digest,
    )
    mapping = {pid: f"{tid}-p{n:02d}" for n, pid in enumerate(opaque, start=1)}
    for p in topology.properties:
        if p.role in CONTRACT_ROLES:
            mapping[p.property_id] = p.property_id
    return dict(sorted(mapping.items()))


def id_map_file(topology: TrueTopology, mapping: Mapping[str, str]) -> dict[str, Any]:
    """The private ``id_map.json`` content (schema ``id_map``)."""
    kept = sorted(k for k, v in mapping.items() if k == v)
    return {
        "schema_version": "1",
        "fixture_id": f"{topology.topology_id}-id-map",
        "topology_id": topology.topology_id,
        "scheme": SCHEME,
        "opaque_count": len(mapping) - len(kept),
        "readable_contract_inputs": kept,
        "id_map": dict(sorted(mapping.items())),
    }


def project_visible(obj: Any, mapping: Mapping[str, str]) -> Any:
    """Return a copy of a detector-visible object with property ids renamed.

    Every ``property_id`` value is replaced; every list of dicts that carry a
    ``property_id`` is stably re-sorted by the visible id. Sampled values,
    masks, times and all other fields are untouched. Raises ``ProjectionError``
    for an id the map does not contain.
    """
    return _walk(copy.deepcopy(obj), mapping)


def _walk(node: Any, mapping: Mapping[str, str]) -> Any:
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k == _PROPERTY_KEY and isinstance(v, str):
                if v not in mapping:
                    raise ProjectionError(f"property id {v!r} is not in the id map")
                out[k] = mapping[v]
            else:
                out[k] = _walk(v, mapping)
        return out
    if isinstance(node, (list, tuple)):
        items = [_walk(x, mapping) for x in node]
        if items and all(isinstance(x, dict) and _PROPERTY_KEY in x for x in items):
            items.sort(key=lambda x: x[_PROPERTY_KEY])  # stable
        return items
    return node
