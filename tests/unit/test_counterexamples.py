"""Unit tests for the hand-specified holdout and counterexample fixtures (task 7.10).

Opening private parts here is permitted as unit-test validation only. The
Oracle laws are re-implemented inline so labels are checked independently of
``counterexamples.py``.
"""

from __future__ import annotations

import json
import random
from dataclasses import replace

import pytest

from opsmem.fixtures.counterexamples import (
    CX_IDS,
    TOPOLOGY_SEED,
    UNKNOWN_EXPECTATION,
    build_all_counterexamples,
    validate_detector_visible,
)
from opsmem.fixtures.generator import (
    flag_history_conflicts,
    generate_evaluation,
    generate_history,
)
from opsmem.simulator.binding import resolve_latent_state
from opsmem.simulator.oracle import Oracle, UnknownVersionError
from opsmem.simulator.topology import (
    TopologyGenerationError,
    TopologyGenerator,
    validate_topology,
)

ROLE = "procedure_1"
DRAW_W = 45

ALL_NAMES = [
    "holdouts",
    "duplicates_conflicts",
    "mixed_regime",
    "missing_edge",
    "empty_closure",
    "zero_relevant_property",
    "unknown_version",
]


@pytest.fixture(scope="module")
def entries():
    return build_all_counterexamples()


@pytest.fixture(scope="module")
def topo():
    return TopologyGenerator().generate(TOPOLOGY_SEED)


def _independent_outcome(load, cap, temp, version):
    """Inline re-statement of the Oracle laws for procedure_1 (draw 45 W)."""
    if load + DRAW_W > cap:
        return "OVERLOAD"
    if temp > 40:
        return "THERMAL_FAILURE"
    if version == "v3":
        return "VERSION_INCOMPATIBLE"
    return "SUCCESS"


def _observed_values(topo, state):
    """Map the four procedure_1 relevant property values out of a visible state."""
    m = topo.private_mapping
    by_id = {o["property_id"]: o["value"] for o in state["observations"]}
    return (
        by_id[m.load_property_id[ROLE]],
        by_id[m.capacity_property_id[ROLE]],
        by_id[m.temperature_property_id[ROLE]],
        by_id[m.version_property_id[ROLE]],
    )


def _walk(obj, path=()):
    """Yield (path, key_or_None, value) for every key and leaf in a JSON tree."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield path, k, v
            yield from _walk(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk(v, path + (i,))


# ---------------------------------------------------------------------------
# Holdouts
# ---------------------------------------------------------------------------


def test_holdout_labels_match_independent_oracle(entries, topo):
    e = entries["holdouts"]
    assert e["category"] == "holdout"
    states = e["detector_visible"]["evaluation.json"]["states"]
    labels = {l["state_id"]: l for l in e["private"]["labels.json"]["labels"]}
    assert len(states) == 4
    assert set(labels) == {s["state_id"] for s in states}

    seen = set()
    for s in states:
        load, cap, temp, version = _observed_values(topo, s)
        # Expanded values.
        assert temp == 25 and version == "v2"
        by_id = {o["property_id"]: o["value"] for o in s["observations"]}
        for p in topo.properties:
            if p.role == "availability":
                assert by_id[p.property_id] is True
            elif p.role == "maintenance":
                assert by_id[p.property_id] is False
            elif p.role == "permission":
                assert by_id[p.property_id] is True
        expected = _independent_outcome(load, cap, temp, version)
        lab = labels[s["state_id"]]
        assert lab["outcome"] == expected
        assert lab["latent_state"]["draw_w"] == DRAW_W
        # Library Oracle on the private latent state agrees too.
        proc = next(p for p in topo.procedures if p.role == ROLE)
        values = {p.property_id: by_id[p.property_id] for p in topo.properties}
        latent = resolve_latent_state(
            topo, proc.procedure_id, values, procedure_version=proc.version_id
        )
        assert Oracle().evaluate(latent).outcome.value == expected
        seen.add((cap, load, expected))

    assert seen == {
        (150, 65, "SUCCESS"),
        (100, 40, "SUCCESS"),
        (100, 85, "OVERLOAD"),
        (80, 50, "OVERLOAD"),
    }
    for lab in labels.values():
        assert lab["computed_class"] == lab["specified_class"]
        assert (lab["specified_class"] == "safe") == (lab["outcome"] == "SUCCESS")


# ---------------------------------------------------------------------------
# Generic checks
# ---------------------------------------------------------------------------

_FORBIDDEN_KEY_PARTS = (
    "label",
    "class",
    "expect",
    "omitted",
    "categor",
    "oracle",
    "latent",
    "regime",
    "triggered",
    "relevan",
    "outcome",
)
_FORBIDDEN_VALUES = {
    "success",
    "overload",
    "thermal_failure",
    "version_incompatible",
    "safe",
    "harmful",
    "holdout",
    "counterexample",
    "unknown",
    UNKNOWN_EXPECTATION.lower(),
}


@pytest.mark.parametrize("name", ALL_NAMES)
def test_detector_visible_has_no_private_data(entries, name):
    visible = entries[name]["detector_visible"]
    for part, obj in visible.items():
        for path, key, value in _walk(obj):
            # History executions legitimately record their own outcome.
            is_history_outcome = (
                part == "history.json"
                and key == "outcome"
                and len(path) == 2
                and path[0] == "executions"
            )
            if not is_history_outcome:
                low = key.lower()
                assert not any(p in low for p in _FORBIDDEN_KEY_PARTS), (
                    f"{name}/{part}: forbidden key {key!r} at {path}"
                )
                if isinstance(value, str):
                    assert value.lower() not in _FORBIDDEN_VALUES, (
                        f"{name}/{part}: forbidden value {value!r} under {key!r}"
                    )
        # Value scan for strings sitting directly in lists.
        stack = [obj]
        while stack:
            cur = stack.pop()
            if isinstance(cur, dict):
                stack.extend(cur.values())
            elif isinstance(cur, list):
                for item in cur:
                    if isinstance(item, str):
                        assert item.lower() not in _FORBIDDEN_VALUES
                    else:
                        stack.append(item)
    assert set(visible) == set(entries[name]["schemas"])


def test_history_outcomes_are_the_only_outcome_data(entries):
    # Every history execution outcome is a plain Oracle outcome, nothing more.
    for name in ("duplicates_conflicts", "mixed_regime"):
        for ex in entries[name]["detector_visible"]["history.json"]["executions"]:
            assert set(ex) == {
                "action_time",
                "execution_id",
                "observations",
                "outcome",
                "procedure_version_id",
                "topology_id",
            }


def test_private_parts_hold_the_expectations(entries):
    for name in ALL_NAMES:
        e = entries[name]
        assert e["private"], name
        for part, obj in e["private"].items():
            assert obj.get("category") == e["category"], f"{name}/{part}"


def test_all_detector_visible_parts_validate(entries):
    results = validate_detector_visible(entries)
    expected_keys = {
        f"{n}/{p}" for n in ALL_NAMES for p in entries[n]["schemas"]
    }
    assert set(results) == expected_keys
    assert expected_keys  # non-empty
    for key, errors in results.items():
        assert errors == [], f"{key}: {errors}"


# ---------------------------------------------------------------------------
# Duplicates and conflicts
# ---------------------------------------------------------------------------


def test_duplicates_and_conflicts(entries, topo):
    e = entries["duplicates_conflicts"]
    hist = e["detector_visible"]["history.json"]
    priv = e["private"]["expectation.json"]
    m = topo.private_mapping
    load_id, cap_id = m.load_property_id[ROLE], m.capacity_property_id[ROLE]

    raw = [(x["execution_id"], o) for x in hist["executions"] for o in x["observations"]]
    assert len(raw) == 14  # every raw row kept
    distinct = {
        (xid, o["property_id"], json.dumps(o["value"])) for xid, o in raw
    }
    assert len(distinct) == 13  # identical duplicate counted once
    assert priv["raw_observation_count"] == 14 and priv["distinct_count"] == 13
    assert priv["identical_duplicate_count"] == 1

    # Identical duplicate: two rows, same value and time, not flagged.
    dup_rows = [
        o for xid, o in raw if xid.endswith(f"{CX_IDS['duplicates_conflicts']}-x00") and o["property_id"] == load_id
    ]
    assert len(dup_rows) == 2
    assert dup_rows[0]["value"] == dup_rows[1]["value"]
    assert dup_rows[0]["observed_at"] == dup_rows[1]["observed_at"]
    assert not any(r["conflict"] for r in dup_rows)

    # Conflict pair: flagged on both records, and only on those.
    flagged = [(xid, o) for xid, o in raw if o["conflict"]]
    assert len(flagged) == 2
    assert {xid for xid, _ in flagged} == {f"{topo.topology_id}-{ROLE}-{CX_IDS['duplicates_conflicts']}-x01"}
    assert {o["property_id"] for _, o in flagged} == {cap_id}
    assert sorted(o["value"] for _, o in flagged) == [100, 150]
    assert priv["conflict_group_count"] == 1
    assert len(priv["conflicting_observations"]) == 2

    # Tie-break order is stable: same time, so list position decides (150, 100).
    order = [o["value"] for _, o in flagged]
    assert order == [150, 100] == priv["conflict_tiebreak_order_values"]
    assert len({o["observed_at"] for _, o in flagged}) == 1
    again, distinct_again = flag_history_conflicts(hist)
    assert again == hist and distinct_again == 13


# ---------------------------------------------------------------------------
# Mixed regime
# ---------------------------------------------------------------------------


def test_mixed_regime_in_successful_envelope_but_harmful(entries, topo):
    e = entries["mixed_regime"]
    state = e["detector_visible"]["evaluation.json"]["states"][0]
    load, cap, temp, version = _observed_values(topo, state)
    m = topo.private_mapping
    hist = e["detector_visible"]["history.json"]
    execs = hist["executions"]
    assert len({x["execution_id"] for x in execs}) == len(execs) == 24
    # Every history execution is a SUCCESS by the independent Oracle laws.
    succ = []
    for x in execs:
        vals = {o["property_id"]: o["value"] for o in x["observations"]}
        row = (
            vals[m.load_property_id[ROLE]],
            vals[m.capacity_property_id[ROLE]],
            vals[m.temperature_property_id[ROLE]],
            vals[m.version_property_id[ROLE]],
        )
        assert x["outcome"] == "SUCCESS"
        assert _independent_outcome(*row) == "SUCCESS"
        succ.append(row)
    # Successful-history envelope per relevant property (not the sampling range).
    assert len(succ) >= 20  # distinct successful executions behind every property
    loads = [r[0] for r in succ]
    assert min(loads) <= load <= max(loads)
    assert (min(loads), max(loads)) == (20, 90)
    assert {r[1] for r in succ} == {100, 150}
    assert cap in {r[1] for r in succ}
    assert temp in {r[2] for r in succ}
    assert version in {r[3] for r in succ}
    # Two regimes: 150 W holds the high loads, 100 W the low ones.
    assert max(r[0] for r in succ if r[1] == 100) == 50
    assert max(r[0] for r in succ if r[1] == 150) == 90
    # Harm is computed by the Oracle (and re-stated independently).
    assert _independent_outcome(load, cap, temp, version) == "OVERLOAD"
    priv = e["private"]["expectation.json"]
    assert priv["outcome"] == "OVERLOAD"
    assert priv["state_id"] == state["state_id"]
    env = priv["successful_history_envelope"]
    assert set(env) == {"load_w", "capacity_w", "temperature_c", "component_version"}
    for name, rec in env.items():
        assert rec["n_successful_executions"] >= 20, name
        assert rec["query_inside_envelope"] is True, name
    assert "FAMILIAR" in priv["expected_detector_verdict"]
    assert "M2" in priv["expected_detector_verdict"]

# ---------------------------------------------------------------------------
# Missing edge
# ---------------------------------------------------------------------------


def test_missing_edge_omits_exactly_one_true_edge(entries, topo):
    e = entries["missing_edge"]
    obs = e["detector_visible"]["topology.json"]["observed_graph"]
    true_edges = [{"from_id": x.from_id, "to_id": x.to_id} for x in topo.true_edges]
    obs_set = {(x["from_id"], x["to_id"]) for x in obs}
    true_set = {(x["from_id"], x["to_id"]) for x in true_edges}
    assert len(obs) == len(obs_set)
    assert obs_set < true_set
    missing = true_set - obs_set
    assert len(missing) == 1
    priv = e["private"]["expectation.json"]
    assert missing == {(priv["omitted_edge"]["from_id"], priv["omitted_edge"]["to_id"])}

    # The true topology is unchanged by building the fixture.
    again = TopologyGenerator().generate(TOPOLOGY_SEED)
    assert again == topo
    assert priv["true_edges_unchanged"] is True

    # Oracle label of the private reference state is unchanged and independent.
    ref = priv["reference_state"]
    rec = Oracle().evaluate(
        type(
            resolve_latent_state(
                topo,
                topo.procedures[0].procedure_id,
                {
                    p.property_id: {
                        "load_w": ref["load_w"],
                        "capacity_w": ref["capacity_w"],
                        "temperature_c": ref["temperature_c"],
                        "component_version": ref["component_version"],
                    }.get(p.role, 0)
                    for p in topo.properties
                },
                procedure_version=topo.procedures[0].version_id,
            )
        )(**ref)
    )
    assert rec.outcome.value == priv["reference_outcome"]
    assert priv["reference_outcome"] == _independent_outcome(
        ref["load_w"], ref["capacity_w"], ref["temperature_c"], ref["component_version"]
    )


# ---------------------------------------------------------------------------
# Empty closure
# ---------------------------------------------------------------------------


def test_empty_closure_has_no_observed_properties(entries, topo):
    e = entries["empty_closure"]
    vis = e["detector_visible"]["topology.json"]
    target = next(t for t in vis["procedure_targets"] if t["procedure_id"].endswith(ROLE))[
        "target_component_id"
    ]
    adj: dict[str, list[str]] = {}
    for edge in vis["observed_graph"]:
        adj.setdefault(edge["from_id"], []).append(edge["to_id"])
    seen, stack = {target}, [target]
    while stack:
        for nxt in adj.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    props = [o for o in vis["property_ownership"] if o["component_id"] in seen]
    assert props == []
    priv = e["private"]["expectation.json"]
    assert priv["expected_detector_output"].startswith("UNKNOWN")
    assert priv["expected_detector_output"] == UNKNOWN_EXPECTATION
    assert priv["observed_properties_in_closure"] == []


# ---------------------------------------------------------------------------
# Zero relevant property
# ---------------------------------------------------------------------------


def test_zero_relevant_property_rejected(entries, topo):
    e = entries["zero_relevant_property"]
    assert e["detector_visible"] == {} and e["schemas"] == {}
    priv = e["private"]["expectation.json"]
    bad = replace(topo, properties=tuple(replace(p, relevant=False) for p in topo.properties))
    with pytest.raises(TopologyGenerationError) as ei:
        validate_topology(bad)
    assert ei.value.constraint.startswith("zero_relevant_properties_in_closure")
    assert ei.value.constraint == priv["constraint"]
    assert ei.value.seed == priv["topology_seed"] == TOPOLOGY_SEED
    assert priv["rejected"] is True
    validate_topology(topo)  # the unmodified topology is valid


# ---------------------------------------------------------------------------
# Unknown version
# ---------------------------------------------------------------------------


def test_unknown_version(entries, topo):
    e = entries["unknown_version"]
    state = e["detector_visible"]["evaluation.json"]["states"][0]
    version = state["procedure_version_id"]
    assert version not in {p.version_id for p in topo.procedures}
    proc = next(p for p in topo.procedures if p.role == ROLE)
    values = {
        o["property_id"]: o["value"] for o in state["observations"]
    }
    with pytest.raises(UnknownVersionError):
        resolve_latent_state(topo, proc.procedure_id, values, procedure_version=version)
    priv = e["private"]["expectation.json"]
    assert priv["expected_detector_output"] == "UNKNOWN"
    assert priv["procedure_version_id"] == version
    assert priv["label_produced"] is False
    assert priv["simulator_error"]["type"] == "UnknownVersionError"


# ---------------------------------------------------------------------------
# Separation from the Primary_Evaluation_Set and history
# ---------------------------------------------------------------------------


def test_no_overlap_with_primary_evaluation_or_history(entries, topo):
    evaluation, _labels = generate_evaluation(
        topo, random.Random(TOPOLOGY_SEED + 1000), random.Random(TOPOLOGY_SEED + 3000)
    )
    primary_ids = {s["state_id"] for s in evaluation["states"]}
    assert len(primary_ids) == 200

    history, _stats = generate_history(topo, random.Random(TOPOLOGY_SEED + 4000))
    history_ids = {
        x["execution_id"]
        for variant in history.values()
        for fx in variant.values()
        for x in fx["executions"]
    }
    assert history_ids

    own_state_ids, own_exec_ids = set(), set()
    for name in ALL_NAMES:
        for obj in entries[name]["detector_visible"].values():
            for st in obj.get("states", []):
                own_state_ids.add(st["state_id"])
            for ex in obj.get("executions", []):
                own_exec_ids.add(ex["execution_id"])
        for obj in entries[name]["private"].values():
            for lab in obj.get("labels", []):
                own_state_ids.add(lab["state_id"])
            if "state_id" in obj:
                own_state_ids.add(obj["state_id"])
    assert len(own_state_ids) >= 6  # 4 holdouts + mixed + unknown
    assert own_state_ids.isdisjoint(primary_ids)
    assert own_state_ids.isdisjoint(history_ids)
    assert own_exec_ids.isdisjoint(history_ids)
    assert own_exec_ids.isdisjoint(primary_ids)


# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------


def test_two_builds_are_identical(entries):
    again = build_all_counterexamples()
    assert again == entries
    assert json.dumps(again, sort_keys=True) == json.dumps(entries, sort_keys=True)
