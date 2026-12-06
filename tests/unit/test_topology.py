"""Topology generator tests (M1 task 4.7).

Property 1: Topology generation is deterministic.
Property 2: Topology structural invariants hold.
Property 3: Identifiers are globally unique.

Parametrized pytest over the 12 fixed seeds (Requirement 8.25), not Hypothesis.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.9, 2.10, 8.5**
"""

from __future__ import annotations

import dataclasses
import json
from dataclasses import replace

import pytest

from opsmem.simulator.topology import (
    DEFAULT_SEEDS,
    ROLES,
    DetectorVisibleTopology,
    TopologyGenerationError,
    TopologyGenerator,
    TrueTopology,
    dependency_closure,
    validate_topology,
)

SEEDS = tuple(range(4101, 4113))
GEN = TopologyGenerator()
FORBIDDEN_KEYS = {
    "relevant",
    "relevance",
    "role",
    "closure",
    "closures",
    "mapping",
    "private_mapping",
    "load_property_id",
    "capacity_property_id",
    "temperature_property_id",
    "version_property_id",
    "psus",
    "true_edges",
    "seed",
}


def canon(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def walk(obj, path=()):
    """Yield (path, key_or_None, value) for every node of a JSON-like tree."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield path, k, v
            yield from walk(v, path + (k,))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from walk(v, path)


def all_ids(t: TrueTopology) -> list[str]:
    return (
        [c.component_id for c in t.components]
        + [p.property_id for p in t.properties]
        + [p.procedure_id for p in t.procedures]
        + [p.version_id for p in t.procedures]
    )


def test_default_seeds_are_the_twelve_fixed_seeds():
    assert tuple(DEFAULT_SEEDS) == SEEDS
    assert tuple(t.seed for t in GEN.generate_all()) == SEEDS


# ---- Property 1: determinism ------------------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_generation_is_byte_identical(seed):
    a, b = GEN.generate(seed), TopologyGenerator().generate(seed)
    assert canon(a.to_dict()) == canon(b.to_dict())
    assert canon(GEN.to_detector_visible(a).to_dict()) == canon(
        GEN.to_detector_visible(b).to_dict()
    )


def test_different_seeds_give_different_topologies():
    serial = [canon(t.to_dict()) for t in GEN.generate_all(SEEDS)]
    assert len(set(serial)) == len(SEEDS)
    visible = [canon(GEN.to_detector_visible(t).to_dict()) for t in GEN.generate_all(SEEDS)]
    assert len(set(visible)) == len(SEEDS)


# ---- Property 2: structural invariants -------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_structural_constraints(seed):
    t = GEN.generate(seed)
    validate_topology(t)
    assert t.topology_id == f"t{seed}"
    assert 2 <= len(t.psus) <= 3
    actuated = [c for c in t.components if c.kind == "actuated"]
    assert 4 <= len(actuated) <= 8
    assert tuple(p.role for p in t.procedures) == ROLES

    psu_ids = {c.component_id for c in t.psus}
    c1, c2 = (dependency_closure(t, r) for r in ROLES)
    shared = c1 & c2 & psu_ids
    assert shared
    assert t.closure(ROLES[0]) == c1

    reached = c1 | c2
    unrelated = [c for c in actuated if c.component_id not in reached]
    assert unrelated

    # One property id for the shared PSU's load and capacity, used by both procedures.
    m = t.private_mapping
    assert m.load_property_id[ROLES[0]] == m.load_property_id[ROLES[1]]
    assert m.capacity_property_id[ROLES[0]] == m.capacity_property_id[ROLES[1]]
    by_id = {p.property_id: p for p in t.properties}
    assert by_id[m.load_property_id[ROLES[0]]].component_id in shared
    assert by_id[m.capacity_property_id[ROLES[0]]].component_id in shared

    for proc in t.procedures:
        closure = dependency_closure(t, proc.role)
        relevant = [p for p in t.properties if p.relevant and p.component_id in closure]
        assert len(relevant) == 4
        unrel = [
            p
            for p in t.properties
            if p.component_id == proc.target_component_id and p.role == "unrelated"
        ]
        assert len(unrel) == 8 and not any(p.relevant for p in unrel)
        owned = {p.role for p in t.properties if p.component_id == proc.target_component_id}
        assert {"availability", "maintenance", "permission"} <= owned


# ---- Property 3: identifier uniqueness -------------------------------------


def test_identifiers_unique_within_and_across_topologies():
    topologies = GEN.generate_all(SEEDS)
    seen: dict[str, str] = {}
    for t in topologies:
        ids = all_ids(t)
        assert len(set(ids)) == len(ids), t.topology_id
        for i in ids:
            assert i not in seen, f"{i} in {seen.get(i)} and {t.topology_id}"
            seen[i] = t.topology_id


# ---- Errors name seed and constraint ---------------------------------------


def _base(seed=4101) -> TrueTopology:
    return GEN.generate(seed)


def _expect(t: TrueTopology, seed: int, constraint_prefix: str):
    with pytest.raises(TopologyGenerationError) as ei:
        validate_topology(t)
    assert ei.value.seed == seed
    assert ei.value.constraint.startswith(constraint_prefix)
    assert str(seed) in str(ei.value)
    assert ei.value.constraint in str(ei.value)


def test_error_too_few_psus():
    t = _base(4102)
    t = replace(t, psus=t.psus[:1])
    _expect(t, 4102, "psu_count_must_be_2_to_3")


def test_error_too_few_actuated():
    t = _base(4103)
    keep = [c for c in t.components if c.kind == "psu"] + [
        c for c in t.components if c.kind == "actuated"
    ][:3]
    _expect(replace(t, components=tuple(keep)), 4103, "actuated_component_count_must_be_4_to_8")


def test_error_duplicate_property_id():
    t = _base(4104)
    props = t.properties + (t.properties[0],)
    _expect(replace(t, properties=props), 4104, "duplicate_property_id")


def test_error_identifier_not_namespaced():
    t = _base(4105)
    bad = dataclasses.replace(t.properties[0], property_id="plain-id")
    _expect(
        replace(t, properties=(bad,) + t.properties[1:]),
        4105,
        "identifier_not_namespaced_by_topology_id",
    )


def test_error_no_shared_psu():
    t = _base(4106)
    p2_target = t.procedures[1].target_component_id
    edges = tuple(e for e in t.true_edges if e.from_id != p2_target)
    # Removing procedure_2's outgoing edge can leave a lone target; also drop the
    # intermediate hop if present so the closure holds no PSU.
    t2 = replace(t, true_edges=edges)
    _expect(t2, 4106, "procedure_closures_share_no_psu")


def test_error_no_unrelated_component():
    t = _base(4107)
    reached = dependency_closure(t, ROLES[0]) | dependency_closure(t, ROLES[1])
    unrelated = [
        c.component_id for c in t.components if c.kind == "actuated" and c.component_id not in reached
    ]
    from opsmem.simulator.topology import Edge

    shared = next(iter(dependency_closure(t, ROLES[0]) & dependency_closure(t, ROLES[1]) & {c.component_id for c in t.psus}))
    extra = tuple(Edge(u, shared) for u in unrelated)
    # Make each unrelated component reachable from procedure_1's target.
    target = t.procedures[0].target_component_id
    edges = t.true_edges + tuple(Edge(target, u) for u in unrelated)
    _expect(replace(t, true_edges=edges), 4107, "no_unrelated_component_without_path")
    assert extra  # sanity: at least one unrelated component existed


def test_error_zero_relevant_properties_rejected():
    t = _base(4108)
    props = tuple(replace(p, relevant=False) for p in t.properties)
    _expect(replace(t, properties=props), 4108, "zero_relevant_properties_in_closure:procedure_1")


def test_generate_never_returns_invalid_topology():
    for t in GEN.generate_all(SEEDS):
        validate_topology(t)  # must not raise


# ---- Detector-visible projection -------------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_projection_dataclass_fields_have_no_private_information(seed):
    v = GEN.to_detector_visible(GEN.generate(seed))
    assert isinstance(v, DetectorVisibleTopology)
    names = {f.name for f in dataclasses.fields(v)}
    assert names == {
        "topology_id",
        "components",
        "property_ownership",
        "procedure_targets",
        "observed_graph",
    }
    for rec in v.property_ownership:
        assert {f.name for f in dataclasses.fields(rec)} == {
            "property_id",
            "component_id",
            "type",
            "unit",
        }
    for rec in v.procedure_targets:
        assert {f.name for f in dataclasses.fields(rec)} == {
            "procedure_id",
            "version",
            "target_component_id",
        }


@pytest.mark.parametrize("seed", SEEDS)
def test_projection_serialized_json_has_no_leaked_keys_or_flags(seed):
    t = GEN.generate(seed)
    d = GEN.to_detector_visible(t).to_dict()
    parsed = json.loads(canon(d))
    keys = {k for _, k, _ in walk(parsed)}
    assert not (keys & FORBIDDEN_KEYS), keys & FORBIDDEN_KEYS
    assert not any("relev" in k or "closure" in k or "mapping" in k for k in keys)
    # No boolean values anywhere (a relevance flag would be a bool).
    assert not any(isinstance(v, bool) for _, _, v in walk(parsed))
    # Projection is a pure function of true topology: edges and ownership match.
    assert [(e["from_id"], e["to_id"]) for e in parsed["observed_graph"]] == [
        (e.from_id, e.to_id) for e in t.true_edges
    ]
    assert {o["property_id"] for o in parsed["property_ownership"]} == {
        p.property_id for p in t.properties
    }


@pytest.mark.parametrize("seed", SEEDS)
def test_projection_does_not_expose_latent_or_mapping_values(seed):
    t = GEN.generate(seed)
    text = canon(GEN.to_detector_visible(t).to_dict())
    # Private-only structures: role keys of the mapping, and mapping dict contents.
    assert '"private_mapping"' not in text and '"load_property_id"' not in text
    # No latent numeric state exists in a topology; confirm no latent-value keys.
    for forbidden in ("latent", "load_w\":", "capacity_w\":", "temperature_c\":"):
        assert forbidden not in text
    # The projection must not reveal which role a property plays via a field value.
    roles = {"load_w", "capacity_w", "temperature_c", "component_version", "unrelated",
             "availability", "maintenance", "permission"}
    parsed = json.loads(text)
    for o in parsed["property_ownership"]:
        for field in ("type", "unit"):
            assert o[field] not in roles
