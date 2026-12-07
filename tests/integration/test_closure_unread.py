"""Integration tests for closure and unread on a real Relate store.

Expected property sets and paths are written by hand from the topologies in
this file, or computed by an independent breadth-first walk over the fixture
JSON. Nothing is taken from the store's own answer. The full equivalence
check across all topologies is a separate task.
"""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path

import pytest

from opsmem.repository.errors import RepositoryError
from opsmem.repository.store import OpsMemRepository
from tests.integration.contract_helpers import insert_contract

ROOT = Path(__file__).resolve().parents[2]
T4101 = ROOT / "fixtures" / "m1" / "t4101"


def _topology(components, edges, targets, props) -> dict:
    return {
        "fixture_id": "hand",
        "components": [{"component_id": c, "kind": "k"} for c in components],
        "observed_graph": [{"from_id": a, "to_id": b} for a, b in edges],
        "procedure_targets": [
            {"procedure_id": v + "-proc", "target_component_id": c, "version": v}
            for v, c in targets
        ],
        "property_ownership": [
            {"component_id": c, "property_id": p, "type": "float", "unit": "kPa"} for c, p in props
        ],
    }


def _load(repo: OpsMemRepository, tmp_path: Path, doc: dict, name: str = "topo.json") -> None:
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    repo.load_topology_view(path)


# Hand-built topology (arrows are DEPENDS_ON).
#
#   R -> X2 -> T          diamond: two 2-hop paths R-X2-T and R-X1-T. The X2 edges are
#   R -> X1 -> T          listed first, so declaration order disagrees with the tie-break.
#   R -> X0 -> X00 -> T   3-hop path through lexicographically smaller ids; must lose.
#   T -> T2 -> T3         chain below the diamond
#   U                     unrelated component, no edge to anything
#   E                     isolated component with no property (empty closure)
COMPONENTS = ["R", "X0", "X00", "X1", "X2", "T", "T2", "T3", "U", "E"]
EDGES = [
    ("R", "X2"),
    ("X2", "T"),
    ("R", "X1"),
    ("X1", "T"),
    ("R", "X0"),
    ("X0", "X00"),
    ("X00", "T"),
    ("T", "T2"),
    ("T2", "T3"),
]
TARGETS = [("v-r", "R"), ("v-e", "E"), ("v-t2", "T2")]
PROPS = [("R", "pR"), ("X1", "pX1"), ("T", "pT"), ("T2", "pT2"), ("T3", "pT3"), ("U", "pU")]

PV = "v-r"
ACT = "ACTUATES"
DEP = "DEPENDS_ON"
HAS = "HAS_PROPERTY"

EXPECTED_V_R = {
    "pR": (("v-r", "R", "pR"), (ACT, HAS)),
    "pT": (("v-r", "R", "X1", "T", "pT"), (ACT, DEP, DEP, HAS)),
    "pT2": (("v-r", "R", "X1", "T", "T2", "pT2"), (ACT, DEP, DEP, DEP, HAS)),
    "pT3": (("v-r", "R", "X1", "T", "T2", "T3", "pT3"), (ACT, DEP, DEP, DEP, DEP, HAS)),
    "pX1": (("v-r", "R", "X1", "pX1"), (ACT, DEP, HAS)),
}


@pytest.fixture
def repo(tmp_path: Path):
    r = OpsMemRepository(tmp_path / "store")
    try:
        yield r
    finally:
        r.close()


@pytest.fixture
def hand(repo: OpsMemRepository, tmp_path: Path) -> OpsMemRepository:
    _load(repo, tmp_path, _topology(COMPONENTS, EDGES, TARGETS, PROPS))
    return repo


def _as_dict(entries):
    return {e.property_id: (e.path_nodes, e.path_rels) for e in entries}


# --------------------------------------------------------------------------
# closure on the hand-built topology
# --------------------------------------------------------------------------
def test_closure_property_set_and_sort_order(hand):
    got = hand.closure(PV)
    ids = [e.property_id for e in got]
    assert ids == sorted(EXPECTED_V_R)  # exact set, sorted by property id
    assert "pU" not in ids  # unrelated component excluded


def test_closure_paths_diamond_tie_break_and_shortest_first(hand):
    got = _as_dict(hand.closure(PV))
    assert got == EXPECTED_V_R
    # Diamond: equal length, X1 < X2 wins although X2 edges were written first.
    assert got["pT"][0] == ("v-r", "R", "X1", "T", "pT")
    # Shortest beats lexicographic: the 3-hop path through X0/X00 loses.
    assert "X0" not in got["pT"][0]


def test_closure_carries_type_and_unit(hand):
    for e in hand.closure(PV):
        assert (e.type, e.unit) == ("float", "kPa")


def test_closure_from_chain_midpoint_excludes_upstream(hand):
    got = _as_dict(hand.closure("v-t2"))
    assert got == {
        "pT2": (("v-t2", "T2", "pT2"), (ACT, HAS)),
        "pT3": (("v-t2", "T2", "T3", "pT3"), (ACT, DEP, HAS)),
    }


def test_closure_empty_when_target_has_no_reachable_property(hand):
    assert hand.closure("v-e") == []


def test_closure_empty_for_unknown_version(hand):
    assert hand.closure("no-such-version") == []


def test_closure_is_repeatable(hand):
    assert hand.closure(PV) == hand.closure(PV)


def test_closure_omits_properties_behind_missing_edge(tmp_path):
    """Same components and properties, edge T -> T2 not observed."""
    edges = [e for e in EDGES if e != ("T", "T2")]
    with OpsMemRepository(tmp_path / "s") as r:
        _load(r, tmp_path, _topology(COMPONENTS, edges, TARGETS, PROPS))
        got = _as_dict(r.closure(PV))
    assert sorted(got) == ["pR", "pT", "pX1"]  # pT2 and pT3 only reachable through the removed edge
    assert got["pT"] == EXPECTED_V_R["pT"]


def test_closure_keeps_property_with_alternative_route_when_one_edge_missing(tmp_path):
    """Removing R -> X1 leaves T reachable via X2 (still 2 hops); the path changes."""
    edges = [e for e in EDGES if e != ("R", "X1")]
    with OpsMemRepository(tmp_path / "s") as r:
        _load(r, tmp_path, _topology(COMPONENTS, edges, TARGETS, PROPS))
        got = _as_dict(r.closure(PV))
    assert sorted(got) == ["pR", "pT", "pT2", "pT3"]  # pX1 now unreachable
    assert got["pT"] == (("v-r", "R", "X2", "T", "pT"), (ACT, DEP, DEP, HAS))


def test_closure_terminates_and_stays_correct_with_cycle(tmp_path):
    comps = ["A", "B"]
    with OpsMemRepository(tmp_path / "s") as r:
        _load(r, tmp_path, _topology(comps, [("A", "B"), ("B", "A")], [("v", "A")],
                                     [("A", "pA"), ("B", "pB")]))
        got = _as_dict(r.closure("v"))
    assert got == {
        "pA": (("v", "A", "pA"), (ACT, HAS)),
        "pB": (("v", "A", "B", "pB"), (ACT, DEP, HAS)),
    }


# --------------------------------------------------------------------------
# unread
# --------------------------------------------------------------------------
def test_unread_without_contract_nodes_is_full_closure(hand):
    assert hand.unread(PV) == sorted(EXPECTED_V_R)


def test_unread_excludes_properties_read_by_contract(hand):
    insert_contract(hand, PV, "c1", {"pr1": ["pT", "pR"], "pr2": ["pT3"]})
    assert hand.unread(PV) == ["pT2", "pX1"]


def test_unread_ignores_reads_outside_closure_and_other_versions(hand):
    # pU is not in the closure; a contract on another version must not leak in.
    insert_contract(hand, PV, "c1", {"pr1": ["pU"]})
    insert_contract(hand, "v-t2", "c2", {"pr2": ["pT2", "pT3"]})
    assert hand.unread(PV) == sorted(EXPECTED_V_R)
    assert hand.unread("v-t2") == []


def test_unread_all_read_gives_empty(hand):
    insert_contract(hand, PV, "c1", {"p": sorted(EXPECTED_V_R)})
    assert hand.unread(PV) == []


def test_unread_unknown_version_and_empty_closure(hand):
    assert hand.unread("no-such-version") == []
    assert hand.unread("v-e") == []


def test_closure_and_unread_after_close_raise(tmp_path):
    r = OpsMemRepository(tmp_path / "s")
    r.close()
    with pytest.raises(RepositoryError):
        r.closure("v")
    with pytest.raises(RepositoryError):
        r.unread("v")


# --------------------------------------------------------------------------
# real t4101 views: independent BFS over the fixture JSON
# --------------------------------------------------------------------------
def _bfs_closure(doc: dict, version: str) -> dict[str, int]:
    """Property id -> shortest DEPENDS_ON hop count, computed from the JSON only."""
    target = next(t["target_component_id"] for t in doc["procedure_targets"] if t["version"] == version)
    adj: dict[str, list[str]] = {}
    for e in doc["observed_graph"]:
        adj.setdefault(e["from_id"], []).append(e["to_id"])
    dist = {target: 0}
    queue = deque([target])
    while queue:
        cur = queue.popleft()
        for nxt in adj.get(cur, []):
            if nxt not in dist:
                dist[nxt] = dist[cur] + 1
                queue.append(nxt)
    return {p["property_id"]: dist[p["component_id"]]
            for p in doc["property_ownership"] if p["component_id"] in dist}


@pytest.mark.parametrize("view", [1, 2])
def test_t4101_views_closure_invariants(tmp_path, view):
    path = T4101 / f"topology_view_{view}.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    kinds = {c["component_id"]: c["kind"] for c in doc["components"]}
    owner = {p["property_id"]: p["component_id"] for p in doc["property_ownership"]}
    psu_props = {p for p, c in owner.items() if kinds[c] == "psu"}
    with OpsMemRepository(tmp_path / "s") as r:
        r.load_topology_view(path)
        for t in doc["procedure_targets"]:
            version = t["version"]
            expected = _bfs_closure(doc, version)
            got = r.closure(version)
            assert got, f"{version} closure empty in view {view}"
            ids = [e.property_id for e in got]
            assert ids == sorted(expected)
            for e in got:
                hops = expected[e.property_id]
                assert e.path_nodes[0] == version
                assert e.path_nodes[1] == t["target_component_id"]
                assert e.path_nodes[-2] == owner[e.property_id]
                assert e.path_nodes[-1] == e.property_id
                assert e.path_rels == (ACT,) + (DEP,) * hops + (HAS,)
                assert len(e.path_nodes) == hops + 3
            assert r.unread(version) == ids  # no contract nodes loaded
            if view == 2:
                # View 2 holds the c01 -> c05 edge, so both procedures reach a PSU.
                assert psu_props & set(ids), f"{version}: no PSU property in view 2 closure"
            elif version.endswith("procedure_1-v1"):
                # View 1 lacks c01 -> c05: procedure_1 reaches no PSU property.
                assert not (psu_props & set(ids))
