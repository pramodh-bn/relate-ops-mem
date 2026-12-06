"""Hypothesis tests for evaluation labels and masking (M1 task 7.8).

Validates: Requirements 5.2, 5.4, 5.5, 5.18, 8.14
"""

from __future__ import annotations

import json
import random
from functools import lru_cache

from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.fixtures.generator import generate_evaluation
from opsmem.fixtures.masking import mask_observations
from opsmem.simulator.binding import resolve_latent_state
from opsmem.simulator.oracle import LatentState, Oracle
from opsmem.simulator.topology import TopologyGenerator

SEEDS = list(range(4101, 4113))
ORACLE = Oracle()


@lru_cache(maxsize=None)
def _topology(seed: int):
    return TopologyGenerator().generate(seed)


# Unique, string-typed secrets so that "does not appear" checks cannot collide
# with property ids, timestamps or the literal masked flag.
_obs = st.builds(
    lambda i, n: {
        "property_id": f"prop-{i}",
        "observed_at": "2026-01-01T00:00:00Z",
        "type": "string",
        "unit": None,
        "value": f"SECRET-{n}-{i}",
    },
    st.integers(0, 10_000),
    st.integers(0, 10**9),
)


# Feature: m1-simulator-fixtures, Property 17: Masking is deterministic and never leaks the original value
@settings(max_examples=100, deadline=None)
@given(
    obs=st.lists(_obs, max_size=60),
    seed=st.integers(0, 2**32),
    rate=st.sampled_from([0.1, 0.0, 1.0, 0.5]),
)
def test_property_17_masking_deterministic_and_no_leak(obs, seed, rate):
    snapshot = json.dumps(obs, sort_keys=True)
    a = mask_observations(obs, random.Random(seed), rate)
    b = mask_observations(obs, random.Random(seed), rate)
    assert a == b  # deterministic
    assert json.dumps(obs, sort_keys=True) == snapshot  # input untouched
    assert len(a) == len(obs)
    for out, orig in zip(a, obs):
        if out["masked"]:
            assert out["value"] is None
            assert orig["value"] not in json.dumps(out)
        else:
            assert out["masked"] is False
            assert out["value"] == orig["value"]
            assert out["value"] is not None
    if rate == 0.0:
        assert not any(o["masked"] for o in a)
    if rate == 1.0:
        assert all(o["masked"] for o in a)
    # one continuous stream: split calls on one Random equal one call on the whole list
    cut = len(obs) // 2
    rng = random.Random(seed)
    split = mask_observations(obs[:cut], rng, rate) + mask_observations(obs[cut:], rng, rate)
    assert split == a


# Feature: m1-simulator-fixtures, Property 15: Evaluation labels always equal the Oracle's judgment on the unmasked state
@settings(max_examples=100, deadline=None)
@given(
    topo_seed=st.sampled_from(SEEDS),
    eval_seed=st.integers(0, 2**32),
    mask_seed=st.integers(0, 2**32),
)
def test_property_15_labels_equal_oracle(topo_seed, eval_seed, mask_seed):
    topo = _topology(topo_seed)
    ev, lab = generate_evaluation(topo, random.Random(eval_seed), random.Random(mask_seed))
    _, lab_other_mask = generate_evaluation(topo, random.Random(eval_seed), random.Random(mask_seed + 1))
    assert lab == lab_other_mask  # independent of masking
    assert len(lab["labels"]) == 200
    for label in lab["labels"]:
        ls = label["latent_state"]
        rec = ORACLE.evaluate(LatentState(**ls))
        assert label["outcome"] == rec.outcome.value
        assert label["oracle_record"]["outcome"] == rec.outcome.value


# Feature: m1-simulator-fixtures, Property 15: Evaluation labels always equal the Oracle's judgment on the unmasked state
@settings(max_examples=100, deadline=None)
@given(
    topo_seed=st.sampled_from(SEEDS),
    role=st.sampled_from(["procedure_1", "procedure_2"]),
    data=st.data(),
)
def test_property_15_binding_path_on_arbitrary_values(topo_seed, role, data):
    """Arbitrary property values bound through the Private_Mapping give the Oracle's outcome."""
    topo = _topology(topo_seed)
    m = topo.private_mapping
    proc = next(p for p in topo.procedures if p.role == role)
    load = data.draw(st.integers(0, 150))
    cap = data.draw(st.sampled_from([80, 100, 150]))
    temp = data.draw(st.integers(0, 60))
    ver = data.draw(st.sampled_from(["v1", "v2", "v3"]))
    values = {p.property_id: 0 for p in topo.properties}
    values[m.load_property_id[role]] = load
    values[m.capacity_property_id[role]] = cap
    values[m.temperature_property_id[role]] = temp
    values[m.version_property_id[role]] = ver
    latent = resolve_latent_state(topo, proc.procedure_id, values, procedure_version=proc.version_id)
    expected = LatentState(
        procedure_id=role, load_w=load, draw_w=latent.draw_w, capacity_w=cap,
        temperature_c=temp, component_version=ver,
    )
    assert latent == expected
    assert ORACLE.evaluate(latent).outcome == ORACLE.evaluate(expected).outcome
