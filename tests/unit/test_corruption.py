"""Graph corruption tests (M1 task 7.9).

Feature: m1-simulator-fixtures, Property 16: Graph corruption is deterministic
and well-formed.
Validates: Requirements 5.7, 5.8, 5.9, 5.10, 8.13

Parametrized pytest over the 12 fixed seeds (Requirement 8.25).
"""

from __future__ import annotations

import json
import math
import random

import pytest
from jsonschema import Draft202012Validator

from opsmem.fixtures.corruption import (
    canonical_edge_id,
    corrupt_graph,
    corruption_counts,
)
from opsmem.fixtures.io import load_schema
from opsmem.simulator.binding import resolve_latent_state
from opsmem.simulator.oracle import Oracle
from opsmem.simulator.topology import Edge, TopologyGenerator

SEEDS = list(range(4101, 4113))
GEN = TopologyGenerator()


def _corrupt(seed: int):
    t = GEN.generate(seed)
    res = corrupt_graph(
        t,
        random.Random(seed + 2000),
        seed=seed,
        corruption_id=f"c{seed}",
        fixture_id=f"f{seed}",
        detector_fixture_id=f"d{seed}",
    )
    return t, res


def _pairs(edge_dicts) -> set[tuple[str, str]]:
    return {(e["from_id"], e["to_id"]) for e in edge_dicts}


def test_counts_match_floor_rule_for_small_edge_counts() -> None:
    for e in range(0, 51):
        assert corruption_counts(e) == (
            math.floor(0.30 * e + 0.5),
            math.floor(0.10 * e + 0.5),
        ), e


@pytest.mark.parametrize("seed", SEEDS)
def test_counts_for_topology(seed: int) -> None:
    t, res = _corrupt(seed)
    e = len(t.true_edges)
    assert res.spec["true_edge_count"] == e
    assert res.spec["removed_count"] == math.floor(0.30 * e + 0.5)
    assert res.spec["added_count"] == math.floor(0.10 * e + 0.5)
    assert len(res.spec["removed_edges"]) == res.spec["removed_count"]
    assert len(res.spec["added_edges"]) == res.spec["added_count"]


@pytest.mark.parametrize("seed", SEEDS)
def test_selection_is_reproducible(seed: int) -> None:
    _, a = _corrupt(seed)
    _, b = _corrupt(seed)
    assert a.spec == b.spec
    assert a.detector_topology == b.detector_topology


@pytest.mark.parametrize("seed", SEEDS)
def test_selection_matches_independent_reimplementation(seed: int) -> None:
    t, res = _corrupt(seed)
    true_sorted = sorted(
        ((e.from_id, e.to_id) for e in t.true_edges), key=lambda p: f"{p[0]}->{p[1]}"
    )
    true_set = set(true_sorted)
    ids = [c.component_id for c in t.components]
    non_edges = sorted(
        ((a, b) for a in ids for b in ids if a != b and (a, b) not in true_set),
        key=lambda p: f"{p[0]}->{p[1]}",
    )
    n_remove = math.floor(0.30 * len(true_sorted) + 0.5)
    n_add = math.floor(0.10 * len(true_sorted) + 0.5)
    rng = random.Random(seed + 2000)
    removed = rng.sample(true_sorted, n_remove)
    added = rng.sample(non_edges, n_add)
    key = lambda p: f"{p[0]}->{p[1]}"  # noqa: E731
    assert [(e["from_id"], e["to_id"]) for e in res.spec["removed_edges"]] == sorted(removed, key=key)
    assert [(e["from_id"], e["to_id"]) for e in res.spec["added_edges"]] == sorted(added, key=key)


@pytest.mark.parametrize("seed", SEEDS)
def test_added_edges_well_formed_and_removed_subset(seed: int) -> None:
    t, res = _corrupt(seed)
    true_set = {(e.from_id, e.to_id) for e in t.true_edges}
    added = [(e["from_id"], e["to_id"]) for e in res.spec["added_edges"]]
    removed = [(e["from_id"], e["to_id"]) for e in res.spec["removed_edges"]]
    assert all(a != b for a, b in added)
    assert not (set(added) & true_set)
    assert len(set(added)) == len(added)
    assert set(removed) <= true_set
    assert len(set(removed)) == len(removed)


@pytest.mark.parametrize("seed", SEEDS)
def test_achieved_rates(seed: int) -> None:
    t, res = _corrupt(seed)
    e = len(t.true_edges)
    assert e > 0
    assert res.spec["removal_rate_achieved"] == res.spec["removed_count"] / e
    assert res.spec["addition_rate_achieved"] == res.spec["added_count"] / e


@pytest.mark.parametrize("seed", SEEDS)
def test_detector_output_is_schema_valid_and_has_no_corruption_reference(seed: int) -> None:
    _, res = _corrupt(seed)
    det = res.detector_topology
    errors = list(Draft202012Validator(load_schema("detector_topology")).iter_errors(det))
    assert errors == []

    def keys(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield k
                yield from keys(v)
        elif isinstance(o, list):
            for v in o:
                yield from keys(v)

    for k in keys(det):
        low = k.lower()
        assert "corrupt" not in low and "removed" not in low and "added" not in low, k
    text = json.dumps(det).lower()
    assert "corrupt" not in text
    assert "removed" not in text
    assert "added" not in text


@pytest.mark.parametrize("seed", SEEDS)
def test_observed_graph_is_true_minus_removed_plus_added(seed: int) -> None:
    t, res = _corrupt(seed)
    true_set = {(e.from_id, e.to_id) for e in t.true_edges}
    expected = (true_set - _pairs(res.spec["removed_edges"])) | _pairs(res.spec["added_edges"])
    observed = res.detector_topology["observed_graph"]
    assert _pairs(observed) == expected
    assert len(observed) == len(expected)  # no duplicate observed edges
    ids = [canonical_edge_id(Edge(e["from_id"], e["to_id"])) for e in observed]
    assert ids == sorted(ids)


@pytest.mark.parametrize("seed", SEEDS)
def test_oracle_labels_unchanged_by_corruption(seed: int) -> None:
    t = GEN.generate(seed)
    before = {}
    oracle = Oracle()
    rng = random.Random(seed)

    def labels(topology):
        out = {}
        for p in topology.procedures:
            vrng = random.Random(seed * 7 + 1)
            for i in range(10):
                vals = {}
                for prop in topology.properties:
                    if prop.role == "component_version":
                        vals[prop.property_id] = "v1" if vrng.random() < 0.5 else "v2"
                    elif prop.role == "load_w":
                        vals[prop.property_id] = vrng.randint(15, 100)
                    elif prop.role == "capacity_w":
                        vals[prop.property_id] = vrng.choice((100, 150))
                    elif prop.role == "temperature_c":
                        vals[prop.property_id] = vrng.randint(18, 35)
                    elif prop.type == "bool":
                        vals[prop.property_id] = vrng.random() < 0.9
                    else:
                        vals[prop.property_id] = vrng.randint(15, 90)
                state = resolve_latent_state(
                    topology, p.procedure_id, vals, procedure_version=p.version_id
                )
                out[(p.procedure_id, i)] = oracle.evaluate(state)
        return out

    del rng
    before = labels(t)
    corrupt_graph(
        t,
        random.Random(seed + 2000),
        seed=seed,
        corruption_id="c",
        fixture_id="f",
        detector_fixture_id="d",
    )
    after = labels(t)
    assert before == after
    assert t == GEN.generate(seed)  # the true topology itself is untouched
