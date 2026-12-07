"""M3 task 3.4: tests for C-prime (closure, entries, run_cprime, compare_results).

Validates: Requirements 6.1, 6.2, 6.4, 6.5, 6.6.
Visible fixtures only; no private files are read.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))

from helpers import request_from_state  # noqa: E402
from opsmem.detector.detector import FamiliarityDetector  # noqa: E402
from opsmem.detector.types import DetectionRequest, ReasonCode, Status  # noqa: E402
from opsmem.evaluation.cprime import (  # noqa: E402
    cprime_closure,
    cprime_entries,
    compare_results,
    run_cprime,
)
from opsmem.repository.store import OpsMemRepository  # noqa: E402

FIXTURES = ROOT / "fixtures" / "m1"
TOPOLOGIES = [f"t{n}" for n in range(4101, 4113)]
VIEWS = [1, 2]


def _doc(edges, owners, targets=(("v", "a"),)):
    return {
        "procedure_targets": [{"version": v, "target_component_id": c} for v, c in targets],
        "observed_graph": [{"from_id": f, "to_id": t} for f, t in edges],
        "property_ownership": [
            {"component_id": c, "property_id": p, "type": "bool", "unit": None} for c, p in owners
        ],
    }


# ---------------------------------------------------------------- hand graphs
def test_diamond_tie_break_picks_lexicographically_smallest():
    doc = _doc([("a", "c"), ("a", "b"), ("b", "d"), ("c", "d")], [("d", "p")])
    assert cprime_closure(doc, "v") == {"p": ("v", "a", "b", "d", "p")}


def test_shortest_beats_lexicographically_smaller_longer_path():
    # a->b->c->d is lexicographically smaller but longer than a->z->d.
    doc = _doc([("a", "b"), ("b", "c"), ("c", "d"), ("a", "z"), ("z", "d")], [("d", "p")])
    assert cprime_closure(doc, "v")["p"] == ("v", "a", "z", "d", "p")


def test_chain():
    doc = _doc([("a", "b"), ("b", "c")], [("a", "pa"), ("b", "pb"), ("c", "pc")])
    assert cprime_closure(doc, "v") == {
        "pa": ("v", "a", "pa"),
        "pb": ("v", "a", "b", "pb"),
        "pc": ("v", "a", "b", "c", "pc"),
    }
    rels = {e.property_id: e.path_rels for e in cprime_entries(doc, "v")}
    assert rels["pa"] == ("ACTUATES", "HAS_PROPERTY")
    assert rels["pc"] == ("ACTUATES", "DEPENDS_ON", "DEPENDS_ON", "HAS_PROPERTY")


def test_cycle_terminates():
    doc = _doc([("a", "b"), ("b", "a"), ("b", "c")], [("c", "p")])
    assert cprime_closure(doc, "v") == {"p": ("v", "a", "b", "c", "p")}


def test_unreachable_owner_is_excluded():
    doc = _doc([("a", "b")], [("b", "pb"), ("q", "pq")])
    assert set(cprime_closure(doc, "v")) == {"pb"}


def test_edges_are_directed():
    doc = _doc([("b", "a")], [("b", "pb")])
    assert cprime_closure(doc, "v") == {}


def test_unknown_version_gives_empty_closure_and_entries():
    doc = _doc([("a", "b")], [("b", "pb")])
    assert cprime_closure(doc, "nope") == {}
    assert cprime_entries(doc, "nope") == []


def test_entries_sorted_with_type_and_unit():
    doc = _doc([("a", "b")], [("b", "p2"), ("a", "p1")])
    doc["property_ownership"][0].update(type="float", unit="C")
    entries = cprime_entries(doc, "v")
    assert [e.property_id for e in entries] == ["p1", "p2"]
    assert (entries[1].type, entries[1].unit) == ("float", "C")


# ------------------------------------------------- closure vs the Relate closure
def _view_path(topo, view):
    return FIXTURES / topo / f"topology_view_{view}.json"


@pytest.mark.parametrize("topo", TOPOLOGIES)
@pytest.mark.parametrize("view", VIEWS)
def test_cprime_entries_equal_repo_closure(tmp_path, topo, view):
    path = _view_path(topo, view)
    doc = json.loads(path.read_text(encoding="utf-8"))
    versions = sorted(t["version"] for t in doc["procedure_targets"])
    assert versions
    with OpsMemRepository(tmp_path / "s") as repo:
        repo.load_topology_view(path)
        for v in versions:
            expected = sorted(repo.closure(v), key=lambda e: e.property_id)
            actual = cprime_entries(doc, v)
            assert actual == expected, (topo, view, v)


# ---------------------------------------------------- run_cprime vs check()
@pytest.fixture(scope="module")
def t4101_repo(tmp_path_factory):
    d = FIXTURES / "t4101"
    repo = OpsMemRepository(tmp_path_factory.mktemp("cprime") / "s")
    repo.load_topology_view(d / "topology_view_1.json")
    repo.load_history(d / "history_procedure_1.json")
    repo.load_history(d / "history_procedure_2.json")
    yield repo
    repo.close()


def test_run_cprime_equals_check_on_sample_states(t4101_repo):
    d = FIXTURES / "t4101"
    doc = json.loads((d / "topology_view_1.json").read_text(encoding="utf-8"))
    states = json.loads((d / "evaluation.json").read_text(encoding="utf-8"))["states"]
    sample = states[:10] + states[10::17]
    assert len(sample) >= 15
    det = FamiliarityDetector(t4101_repo)
    for s in sample:
        req = request_from_state(s)
        assert compare_results(det.check(req).to_dict(), run_cprime(t4101_repo, doc, req).to_dict()) == []


def test_run_cprime_equals_check_for_unknown_version(t4101_repo):
    d = FIXTURES / "t4101"
    doc = json.loads((d / "topology_view_1.json").read_text(encoding="utf-8"))
    req = DetectionRequest("no-such-version", datetime(2026, 1, 1, tzinfo=timezone.utc), ())
    got = run_cprime(t4101_repo, doc, req)
    assert got.summary == Status.UNKNOWN and got.summary_reason == ReasonCode.UNKNOWN_PROCEDURE_VERSION
    assert got.to_dict() == FamiliarityDetector(t4101_repo).check(req).to_dict()


def test_run_cprime_empty_closure(t4101_repo):
    doc = _doc([], [], targets=(("t4101-procedure_1-v1", "lonely"),))
    req = DetectionRequest("t4101-procedure_1-v1", datetime(2026, 1, 1, tzinfo=timezone.utc), ())
    got = run_cprime(t4101_repo, doc, req)
    assert got.summary == Status.UNKNOWN
    assert got.summary_reason == ReasonCode.EMPTY_CLOSURE
    assert got.properties == ()


def test_compare_reports_deliberate_difference_in_run_cprime(t4101_repo):
    """A C-prime view missing one ownership row must differ from check(); the comparator says where."""
    d = FIXTURES / "t4101"
    doc = json.loads((d / "topology_view_1.json").read_text(encoding="utf-8"))
    states = json.loads((d / "evaluation.json").read_text(encoding="utf-8"))["states"]
    req = request_from_state(next(s for s in states if s["procedure_version_id"].endswith("procedure_2-v1")))
    ref = FamiliarityDetector(t4101_repo).check(req).to_dict()
    assert ref["properties"], "need a non-empty closure to drop an edge from"
    pv = req.procedure_version_id
    target = {t["version"]: t["target_component_id"] for t in doc["procedure_targets"]}[pv]
    broken = copy.deepcopy(doc)
    dropped = ref["properties"][-1]["property_id"]
    broken["property_ownership"] = [p for p in doc["property_ownership"] if p["property_id"] != dropped]
    diffs = compare_results(ref, run_cprime(t4101_repo, broken, req).to_dict())
    assert "properties.length" in diffs
    assert target in ref["properties"][-1]["path_nodes"]


# ------------------------------------------------------------ compare_results
def test_compare_results_equal_and_differences():
    a = {"x": 1, "l": [{"k": "a"}, {"k": "b"}], "n": None}
    assert compare_results(a, copy.deepcopy(a)) == []
    b = copy.deepcopy(a)
    b["l"][1]["k"] = "c"
    assert compare_results(a, b) == ["l[1].k"]
    b = copy.deepcopy(a)
    b["l"].append({})
    assert compare_results(a, b) == ["l.length"]
    b = copy.deepcopy(a)
    del b["n"]
    assert compare_results(a, b) == ["n"]
    assert compare_results({"x": 1}, {"x": True}) == ["x"]  # type difference counts
    assert compare_results(1, 2) == ["$"]


# --------------------------------------------------------------- properties
def _brute(edges, start, owner):
    """Enumerate every simple path start->owner; return (len, list) minimum or None."""
    adj = {}
    for f, t in edges:
        adj.setdefault(f, []).append(t)
    best = []

    def dfs(u, path):
        if u == owner:
            best.append(tuple(path))
            return
        for v in adj.get(u, ()):
            if v not in path:
                dfs(v, path + [v])

    dfs(start, [start])
    return min(best, key=lambda p: (len(p), p)) if best else None


@st.composite
def small_digraphs(draw):
    n = draw(st.integers(1, 6))
    nodes = [f"n{i}" for i in range(n)]
    edges = draw(st.lists(st.tuples(st.sampled_from(nodes), st.sampled_from(nodes)), max_size=14))
    return nodes, list(dict.fromkeys(edges))


@settings(max_examples=200, deadline=None)
@given(small_digraphs())
def test_property4_closure_paths_are_shortest_lexicographic(g):
    """Property 4: C-prime closure paths are valid shortest paths. Validates: Requirements 6.1, 6.2"""
    nodes, edges = g
    doc = _doc(edges, [(c, f"p-{c}") for c in nodes], targets=(("v", nodes[0]),))
    got = cprime_closure(doc, "v")
    for c in nodes:
        ref = _brute(edges, nodes[0], c)
        if ref is None:
            assert f"p-{c}" not in got
        else:
            assert got[f"p-{c}"] == ("v",) + ref + (f"p-{c}",)


def _leaf_paths(x, prefix=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _leaf_paths(v, f"{prefix}.{k}" if prefix else str(k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _leaf_paths(v, f"{prefix}[{i}]")
    else:
        yield prefix


@settings(max_examples=100, deadline=None)
@given(st.data())
def test_property5_comparator_detects_every_difference(data):
    """Property 5: mutating any one leaf yields exactly that path. Validates: Requirements 6.4, 6.5, 6.6"""
    base = {
        "summary": "FAMILIAR",
        "flag": False,
        "properties": [
            {"property_id": "p1", "n": 5, "lower": 0.5, "seen": [1, 2]},
            {"property_id": "p2", "n": None, "lower": None, "seen": []},
        ],
        "excluded_conflicts": {"p1": 2},
    }
    paths = list(_leaf_paths(base))
    path = data.draw(st.sampled_from(paths))
    mutated = copy.deepcopy(base)
    cur = mutated
    toks = re.findall(r"\[(\d+)\]|([^.\[\]]+)", path)
    keys = [int(i) if i else k for i, k in toks]
    for k in keys[:-1]:
        cur = cur[k]
    cur[keys[-1]] = {"__mutated__": 1}  # differs in type and value from every leaf
    assert compare_results(base, mutated) == [path]
