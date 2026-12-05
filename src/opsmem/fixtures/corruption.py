"""Graph corruption (M1, Requirements 5.7-5.10, 6.13).

Imports: standard library, ``opsmem.simulator.topology`` and the fixture schema
loader only.

Corruption-stream draw order (the caller supplies ONE ``random.Random`` seeded
with ``topology_seed + 2000``; this module never creates or reseeds it). Both
draws use ``Random.sample`` on the same instance, in this order:

 1. removed = rng.sample(true_edges_sorted, n_remove)
      true edges sorted by canonical id ``"from->to"``.
 2. added   = rng.sample(non_edge_pairs_sorted, n_add)
      ordered pairs of distinct components (PSUs included) that are not true
      edges, sorted by canonical id ``"from->to"``.

Counts, in integer arithmetic equal to ``floor(x + 0.5)``:
    n_remove = floor(0.30 * E + 0.5) = (3 * E + 5) // 10
    n_add    = floor(0.10 * E + 0.5) = (E + 5) // 10
If ``n_add`` exceeds the number of candidate pairs, ``CorruptionError`` is
raised. Selected edges are returned in canonical-id order (the sample order is
not exposed). The Oracle is never called with the corrupted graph.

The detector-visible output equals ``to_detector_visible`` except for
``observed_graph = sorted((true - removed) + added)``; it carries no reference
to the corruption.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator

from opsmem.simulator.topology import Edge, TopologyGenerator, TrueTopology

from .io import load_schema

__all__ = [
    "CorruptionError",
    "CorruptionResult",
    "VIEW_FILES",
    "VIEW_FIXTURE_SUFFIXES",
    "view_assignment",
    "canonical_edge_id",
    "corruption_counts",
    "corrupt_graph",
]


class CorruptionError(Exception):
    """Corruption could not be performed as specified."""


@dataclass(frozen=True)
class CorruptionResult:
    spec: dict[str, Any]  # private; validated against corruption.schema.json
    detector_topology: dict[str, Any]  # detector-visible; detector_topology schema


VIEW_FILES: tuple[str, str] = ("topology_view_1.json", "topology_view_2.json")
VIEW_FIXTURE_SUFFIXES: tuple[str, str] = ("topology-view-1", "topology-view-2")


def view_assignment(topology_seed: int) -> dict[str, int]:
    """Neutral view slot (0 or 1) of the clean and the graph-corrupted topology file.

    Detector-visible names must not reveal which topology variant is damaged,
    so both variants use the same neutral naming ``topology_view_1`` /
    ``topology_view_2``. The slot of the clean variant is fixed per Topology by
    the parity of the Topology seed (even: clean is view 1; odd: clean is
    view 2), so the assignment is deterministic and alternates across
    Topologies. The assignment is recorded only in private fixtures.
    """
    clean = topology_seed % 2
    return {"clean": clean, "corrupted": 1 - clean}


def canonical_edge_id(edge: Edge) -> str:
    return f"{edge.from_id}->{edge.to_id}"


def corruption_counts(edge_count: int) -> tuple[int, int]:
    """(n_remove, n_add) = (floor(0.30*E+0.5), floor(0.10*E+0.5))."""
    return (3 * edge_count + 5) // 10, (edge_count + 5) // 10


def _edge_dict(e: Edge) -> dict[str, str]:
    return {"from_id": e.from_id, "to_id": e.to_id}


def _listify(obj: Any) -> Any:
    if isinstance(obj, (tuple, list)):
        return [_listify(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _listify(v) for k, v in obj.items()}
    return obj


def _validate(obj: dict[str, Any], schema_name: str) -> None:
    errors = sorted(
        Draft202012Validator(load_schema(schema_name)).iter_errors(obj),
        key=lambda e: list(e.absolute_path),
    )
    if errors:
        raise CorruptionError(f"{schema_name} schema violation: {errors[0].message}")


def corrupt_graph(
    topology: TrueTopology,
    rng: random.Random,
    *,
    seed: int,
    corruption_id: str,
    fixture_id: str,
    detector_fixture_id: str,
) -> CorruptionResult:
    """Corrupt the observed graph of ``topology`` using the caller's corruption stream."""
    true_sorted = sorted(topology.true_edges, key=canonical_edge_id)
    e = len(true_sorted)
    n_remove, n_add = corruption_counts(e)

    true_pairs = {(x.from_id, x.to_id) for x in true_sorted}
    ids = [c.component_id for c in topology.components]
    non_edges = sorted(
        (Edge(a, b) for a in ids for b in ids if a != b and (a, b) not in true_pairs),
        key=canonical_edge_id,
    )
    if n_add > len(non_edges):
        raise CorruptionError(
            f"n_add={n_add} exceeds the {len(non_edges)} candidate non-edge pairs"
        )

    removed = rng.sample(true_sorted, n_remove)  # draw 1
    added = rng.sample(non_edges, n_add)  # draw 2, same stream
    removed_set = {(x.from_id, x.to_id) for x in removed}
    removed = sorted(removed, key=canonical_edge_id)
    added = sorted(added, key=canonical_edge_id)
    observed = sorted(
        [x for x in true_sorted if (x.from_id, x.to_id) not in removed_set] + added,
        key=canonical_edge_id,
    )

    slots = view_assignment(topology.seed)
    spec = {
        "clean_view_file": VIEW_FILES[slots["clean"]],
        "corrupted_view_file": VIEW_FILES[slots["corrupted"]],
        "schema_version": "1",
        "corruption_id": corruption_id,
        "fixture_id": fixture_id,
        "topology_id": topology.topology_id,
        "seed": seed,
        "true_edge_count": e,
        "removed_edges": [_edge_dict(x) for x in removed],
        "added_edges": [_edge_dict(x) for x in added],
        "removed_count": len(removed),
        "added_count": len(added),
        "removal_rate_achieved": (len(removed) / e) if e else 0.0,
        "addition_rate_achieved": (len(added) / e) if e else 0.0,
    }
    _validate(spec, "corruption")

    visible = _listify(TopologyGenerator().to_detector_visible(topology).to_dict())
    visible["observed_graph"] = [_edge_dict(x) for x in observed]
    visible["schema_version"] = "1"
    visible["fixture_id"] = detector_fixture_id
    _validate(visible, "detector_topology")
    return CorruptionResult(spec=spec, detector_topology=visible)
