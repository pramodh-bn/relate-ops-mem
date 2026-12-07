"""C-prime precondition: an independent adjacency closure equals the Relate closure.

Evaluation-side test (Requirement 16). The closure below is written from scratch
over the detector-visible topology JSON and imports nothing from
``opsmem.repository`` except the store under test, which is only called to obtain
the Relate answer. Tie-break rule (assumption A11): shortest by edge count, then
the lexicographically smallest node-id list.

One store per (topology, view); both procedure versions are checked in it.
"""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path

import pytest

from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures" / "m1"
TOPOLOGIES = [f"t{n}" for n in range(4101, 4113)]
VIEWS = [1, 2]


def cprime_closure(doc: dict, version: str) -> dict[str, tuple[str, ...]]:
    """Return {property_id: node-id path (version, components..., property)}.

    Plain dict/deque adjacency walk. ``best[c]`` is the lexicographically
    smallest among the shortest paths from the target to component ``c``. It is
    built level by level: every shortest path to ``c`` has a shortest path to its
    predecessor as prefix, so the minimum over predecessors' best paths extended
    by ``c`` is the lexicographic minimum for ``c``.
    """
    target_of = {t["version"]: t["target_component_id"] for t in doc["procedure_targets"]}
    if version not in target_of:
        return {}
    adj: dict[str, list[str]] = {}
    for e in doc["observed_graph"]:
        adj.setdefault(e["from_id"], []).append(e["to_id"])

    start = target_of[version]
    dist = {start: 0}
    order = [start]
    queue = deque([start])
    while queue:
        u = queue.popleft()
        for v in adj.get(u, ()):
            if v not in dist:
                dist[v] = dist[u] + 1
                order.append(v)
                queue.append(v)

    best: dict[str, tuple[str, ...]] = {start: (start,)}
    for v in order[1:]:  # BFS order: all predecessors at distance-1 are already final
        cands = [
            best[u] + (v,)
            for u in dist
            if dist[u] == dist[v] - 1 and v in adj.get(u, ())
        ]
        best[v] = min(cands)

    out: dict[str, tuple[str, ...]] = {}
    for p in doc["property_ownership"]:
        owner = p["component_id"]
        if owner in best:
            out[p["property_id"]] = (version,) + best[owner] + (p["property_id"],)
    return out


def _cases():
    for topo in TOPOLOGIES:
        for view in VIEWS:
            yield pytest.param(topo, view, id=f"{topo}-view{view}")


def _hand_check_cprime() -> None:
    """Self-check of the tie-break on a diamond: a->b->d and a->c->d, b < c."""
    doc = {
        "procedure_targets": [{"version": "v", "target_component_id": "a"}],
        "observed_graph": [
            {"from_id": "a", "to_id": "c"},
            {"from_id": "a", "to_id": "b"},
            {"from_id": "b", "to_id": "d"},
            {"from_id": "c", "to_id": "d"},
            {"from_id": "a", "to_id": "x"},
            {"from_id": "x", "to_id": "y"},
            {"from_id": "y", "to_id": "d"},
        ],
        "property_ownership": [{"component_id": "d", "property_id": "p"}],
    }
    assert cprime_closure(doc, "v") == {"p": ("v", "a", "b", "d", "p")}


def test_cprime_tie_break_self_check():
    _hand_check_cprime()


@pytest.mark.parametrize("topo,view", list(_cases()))
def test_relate_closure_equals_cprime(tmp_path, topo, view):
    path = FIXTURES / topo / f"topology_view_{view}.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    versions = sorted(t["version"] for t in doc["procedure_targets"])
    assert len(versions) == 2, (topo, view, versions)

    mismatches: list[str] = []
    with OpsMemRepository(tmp_path / "store") as repo:
        repo.load_topology_view(path)
        for version in versions:
            expected = cprime_closure(doc, version)
            actual = {e.property_id: e for e in repo.closure(version)}
            for pid in sorted(set(expected) | set(actual)):
                where = f"topology={topo} view={view} procedure={version} property={pid}"
                if pid not in actual:
                    mismatches.append(f"{where}: missing from Relate closure")
                elif pid not in expected:
                    mismatches.append(f"{where}: extra in Relate closure")
                elif tuple(actual[pid].path_nodes) != expected[pid]:
                    mismatches.append(
                        f"{where}: path relate={list(actual[pid].path_nodes)} "
                        f"cprime={list(expected[pid])}"
                    )
    if mismatches:
        pytest.fail("C-prime mismatch:\n" + "\n".join(mismatches))
