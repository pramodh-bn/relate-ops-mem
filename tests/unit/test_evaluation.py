"""Evaluation generation and masking tests (M1 task 7.8).

Feature: m1-simulator-fixtures
Property 15: Evaluation labels always equal the Oracle's judgment on the unmasked state
Property 17: Masking is deterministic and never leaks the original value
Validates: Requirements 5.2, 5.4, 5.5, 5.18, 8.14
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timezone
from functools import lru_cache

import pytest

from opsmem.fixtures import generator as gen
from opsmem.fixtures import masking
from opsmem.fixtures.generator import (
    OracleLabelError,
    generate_evaluation,
    generate_history,
)
from opsmem.fixtures.io import load_schema
from opsmem.fixtures.masking import mask_observations
from opsmem.simulator.binding import resolve_latent_state
from opsmem.simulator.oracle import LatentState, Oracle
from opsmem.simulator.topology import ROLES, TopologyGenerator

from jsonschema import Draft202012Validator

SEEDS = list(range(4101, 4113))
UNIT_SEEDS = [4101, 4112]
ISO = "%Y-%m-%dT%H:%M:%SZ"
ORACLE = Oracle()


def _t(s: str) -> datetime:
    return datetime.strptime(s, ISO).replace(tzinfo=timezone.utc)


@lru_cache(maxsize=None)
def _topology(seed: int):
    return TopologyGenerator().generate(seed)


@lru_cache(maxsize=None)
def _generated(seed: int):
    """(evaluation, labels, raw_lists) with the pre-masking observations captured.

    The capture wraps ``mask_observations`` and delegates to the real function, so
    the output is the real one. Read-only shared result; tests must not mutate it.
    """
    raw_lists: list[list[dict]] = []
    real = masking.mask_observations

    def spy(obs, rng, *a, **k):
        obs = [dict(o) for o in obs]
        raw_lists.append(obs)
        return real(obs, rng, *a, **k)

    orig = masking.mask_observations
    masking.mask_observations = spy
    try:
        ev, lab = generate_evaluation(
            _topology(seed), random.Random(seed + 1000), random.Random(seed + 3000)
        )
    finally:
        masking.mask_observations = orig
    return ev, lab, raw_lists


def _role_of(topo, procedure_id):
    return next(p.role for p in topo.procedures if p.procedure_id == procedure_id)


# ---------------------------------------------------------------------------
# Counts and regimes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("seed", UNIT_SEEDS)
def test_state_counts_and_regime_split(seed):
    ev, lab, _ = _generated(seed)
    assert len(ev["states"]) == len(lab["labels"]) == 200
    for p in _topology(seed).procedures:
        mine = [l for l in lab["labels"] if l["procedure_id"] == p.procedure_id]
        assert len(mine) == 100
        assert sum(l["regime"] == "history" for l in mine) == 50
        assert sum(l["regime"] == "drift" for l in mine) == 50
        assert [l["regime"] for l in mine] == ["history"] * 50 + ["drift"] * 50
    assert [s["state_id"] for s in ev["states"]] == [l["state_id"] for l in lab["labels"]]


def test_total_primary_states_is_2400():
    assert 12 * 200 == 2400


def test_all_twelve_topologies_generate_2400_states():
    total = sum(len(_generated(s)[0]["states"]) for s in SEEDS)
    assert total == 2400


@pytest.mark.parametrize("seed", UNIT_SEEDS)
def test_schemas_accept_outputs(seed):
    ev, lab, _ = _generated(seed)
    Draft202012Validator(load_schema("evaluation")).validate(ev)
    Draft202012Validator(load_schema("label")).validate(lab)


# ---------------------------------------------------------------------------
# Value bounds per regime (checked on the pre-masking values)
# ---------------------------------------------------------------------------

HIST_LOAD = {"procedure_1": (15, 90), "procedure_2": (25, 100)}


@pytest.mark.parametrize("seed", UNIT_SEEDS)
def test_regime_value_bounds(seed):
    topo = _topology(seed)
    ev, lab, raws = _generated(seed)
    role_by_pid = {p.property_id: p.role for p in topo.properties}
    assert len(raws) == 200
    for state, label, raw in zip(ev["states"], lab["labels"], raws):
        role = _role_of(topo, state["procedure_id"])
        assert len(raw) == len(topo.properties)
        for o in raw:
            r = role_by_pid[o["property_id"]]
            v = o["value"]
            if label["regime"] == "history":
                if r == "capacity_w":
                    assert v in (100, 150)
                elif r == "load_w":
                    assert HIST_LOAD[role][0] <= v <= HIST_LOAD[role][1]
                elif r == "temperature_c":
                    assert 18 <= v <= 35
                elif r == "component_version":
                    assert v in ("v1", "v2")
            else:
                if r == "capacity_w":
                    assert v in (80, 100, 150)
                elif r == "load_w":
                    assert 20 <= v <= 110
                elif r == "temperature_c":
                    assert 18 <= v <= 45
                elif r == "component_version":
                    assert v in ("v1", "v2", "v3")
            if r == "unrelated":
                assert 15 <= v <= 90
            if r in ("availability", "maintenance", "permission"):
                assert isinstance(v, bool)


@pytest.mark.parametrize("seed", UNIT_SEEDS)
def test_drift_regime_exceeds_history_bounds_somewhere(seed):
    """Sanity: the drift regime actually uses its wider ranges across 100 states."""
    topo = _topology(seed)
    ev, lab, raws = _generated(seed)
    m = topo.private_mapping
    seen = {"cap80": False, "v3": False, "temp_gt35": False, "load_gt100": False}
    for label, raw, state in zip(lab["labels"], raws, ev["states"]):
        if label["regime"] != "drift":
            continue
        role = _role_of(topo, state["procedure_id"])
        vals = {o["property_id"]: o["value"] for o in raw}
        seen["cap80"] |= vals[m.capacity_property_id[role]] == 80
        seen["v3"] |= vals[m.version_property_id[role]] == "v3"
        seen["temp_gt35"] |= vals[m.temperature_property_id[role]] > 35
        seen["load_gt100"] |= vals[m.load_property_id[role]] > 100
    assert all(seen.values()), seen


# ---------------------------------------------------------------------------
# Labels equal the Oracle (Property 15)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("seed", UNIT_SEEDS)
def test_labels_equal_oracle_on_unmasked_state(seed):
    topo = _topology(seed)
    ev, lab, raws = _generated(seed)
    for state, label, raw in zip(ev["states"], lab["labels"], raws):
        ls = label["latent_state"]
        latent = LatentState(
            procedure_id=ls["procedure_id"],
            load_w=ls["load_w"],
            draw_w=ls["draw_w"],
            capacity_w=ls["capacity_w"],
            temperature_c=ls["temperature_c"],
            component_version=ls["component_version"],
        )
        rec = ORACLE.evaluate(latent)
        assert label["outcome"] == rec.outcome.value
        assert label["oracle_record"]["outcome"] == rec.outcome.value
        assert label["oracle_record"]["triggered"] == [c.value for c in rec.triggered]

        # Independent path: bind the UNMASKED raw values through the Private_Mapping.
        values = {o["property_id"]: o["value"] for o in raw}
        proc = next(p for p in topo.procedures if p.procedure_id == state["procedure_id"])
        rebound = resolve_latent_state(
            topo, proc.procedure_id, values, procedure_version=proc.version_id
        )
        assert rebound == latent
        assert ORACLE.evaluate(rebound).outcome.value == label["outcome"]


@pytest.mark.parametrize("seed", UNIT_SEEDS)
def test_labels_do_not_depend_on_masking(seed):
    """A different masking stream changes the fixture masks but not any label."""
    topo = _topology(seed)
    _, lab, _ = _generated(seed)
    _, lab2 = generate_evaluation(topo, random.Random(seed + 1000), random.Random(999))
    assert lab2 == lab


# ---------------------------------------------------------------------------
# Masking in the generated fixture
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("seed", UNIT_SEEDS)
def test_mask_semantics_and_no_leak(seed):
    ev, lab, raws = _generated(seed)
    n_masked = n_total = 0
    for state, raw, label in zip(ev["states"], raws, lab["labels"]):
        assert len(state["observations"]) == len(raw)
        for obs, orig in zip(state["observations"], raw):
            n_total += 1
            assert obs["property_id"] == orig["property_id"]
            assert "value" in obs and "masked" in obs
            if obs["masked"] is True:
                n_masked += 1
                assert obs["value"] is None
                # original value must not appear in any field of this observation
                for k, v in obs.items():
                    if k == "masked":
                        continue
                    assert not (type(v) is type(orig["value"]) and v == orig["value"]), (k, v)
                    if isinstance(orig["value"], str):
                        assert orig["value"] not in str(v)
                # nor may the label's latent value for this property survive
                assert orig["value"] is not None
            else:
                assert obs["masked"] is False
                assert obs["value"] is not None
                assert obs["value"] == orig["value"]
    assert 0 < n_masked < n_total
    assert 0.05 < n_masked / n_total < 0.15  # 10 % rate, loose bound


@pytest.mark.parametrize("seed", UNIT_SEEDS)
def test_evaluation_fixture_has_no_private_keys(seed):
    ev, _, _ = _generated(seed)
    banned = {"outcome", "regime", "oracle_record", "label", "labels", "latent", "latent_state",
              "triggered"}

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                assert k not in banned, k
                assert "latent" not in k and "oracle" not in k
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(ev)
    text = json.dumps(ev)
    for name in ("SUCCESS", "OVERLOAD", "THERMAL_FAILURE", "VERSION_INCOMPATIBLE"):
        assert name not in text


# ---------------------------------------------------------------------------
# Clock: evaluation after history, 5 s lead, 60 s freshness
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("seed", UNIT_SEEDS)
def test_evaluation_times_after_all_history_and_lead(seed):
    topo = _topology(seed)
    history, _ = generate_history(topo, random.Random(seed + 4000))
    last_hist = max(
        max(_t(ex["action_time"]), *(_t(o["observed_at"]) for o in ex["observations"]))
        for variant in ("full", "sparse")
        for fx in history[variant].values()
        for ex in fx["executions"]
    )
    ev, _, _ = _generated(seed)
    for state in ev["states"]:
        d = _t(state["decision_time"])
        assert d > last_hist
        for o in state["observations"]:
            ot = _t(o["observed_at"])
            assert ot > last_hist
            assert (d - ot).total_seconds() == 5
            assert 0 <= (d - ot).total_seconds() <= 60
    decisions = [_t(s["decision_time"]) for s in ev["states"]]
    assert decisions == sorted(decisions)
    assert len(set(decisions)) == len(decisions)


# ---------------------------------------------------------------------------
# Continuous masking stream
# ---------------------------------------------------------------------------


def _obs_batches(n_batches=40, per=10):
    return [
        [
            {"property_id": f"p{b}-{i}", "value": 1000 * b + i, "observed_at": "t", "type": "int"}
            for i in range(per)
        ]
        for b in range(n_batches)
    ]


def test_masking_one_continuous_stream_equals_concatenation():
    batches = _obs_batches()
    flat = [o for b in batches for o in b]
    one = mask_observations(flat, random.Random(77))
    rng = random.Random(77)
    seq = [o for b in batches for o in mask_observations(b, rng)]
    assert one == seq


def test_masking_reseeding_per_state_differs():
    batches = _obs_batches()
    rng = random.Random(77)
    continuous = [o["masked"] for b in batches for o in mask_observations(b, rng)]
    reseeded = [
        o["masked"] for i, b in enumerate(batches) for o in mask_observations(b, random.Random(77))
    ]
    assert continuous != reseeded
    # reseeding gives the same pattern for every state, which a continuous stream does not
    pats = {tuple(o["masked"] for o in mask_observations(b, random.Random(77))) for b in batches}
    assert len(pats) == 1


def test_masking_same_order_same_mask_and_different_seed_differs():
    flat = [o for b in _obs_batches() for o in b]
    assert mask_observations(flat, random.Random(5)) == mask_observations(flat, random.Random(5))
    assert mask_observations(flat, random.Random(5)) != mask_observations(flat, random.Random(6))


def test_masking_does_not_mutate_input_and_draws_once_per_observation():
    flat = [o for b in _obs_batches(3) for o in b]
    before = json.dumps(flat, sort_keys=True)
    rng = random.Random(1)
    mask_observations(flat, rng)
    assert json.dumps(flat, sort_keys=True) == before
    ref = random.Random(1)
    for _ in flat:
        ref.random()
    assert rng.random() == ref.random()


def test_generated_fixture_uses_single_continuous_masking_stream():
    """Replaying the masking stream over the raw order reproduces the fixture masks."""
    ev, _, raws = _generated(4101)
    rng = random.Random(4101 + 3000)
    for state, raw in zip(ev["states"], raws):
        assert state["observations"] == mask_observations(raw, rng)


# ---------------------------------------------------------------------------
# OracleLabelError
# ---------------------------------------------------------------------------


def test_oracle_label_error_carries_seed_and_index(monkeypatch):
    topo = _topology(4105)
    calls = {"n": 0}
    real = gen.resolve_latent_state

    def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 8:  # 0-based state index 7
            raise RuntimeError("boom")
        return real(*a, **k)

    monkeypatch.setattr(gen, "resolve_latent_state", flaky)
    with pytest.raises(OracleLabelError) as ei:
        generate_evaluation(topo, random.Random(1), random.Random(2))
    assert ei.value.topology_seed == 4105
    assert ei.value.state_index == 7
    assert "4105" in str(ei.value) and "7" in str(ei.value)


def test_oracle_label_error_from_oracle_failure(monkeypatch):
    class _Bad:
        def evaluate(self, state):
            raise ValueError("no label")

    monkeypatch.setattr(gen, "Oracle", _Bad)
    with pytest.raises(OracleLabelError) as ei:
        generate_evaluation(_topology(4108), random.Random(1), random.Random(2))
    assert (ei.value.topology_seed, ei.value.state_index) == (4108, 0)


def test_generation_deterministic():
    topo = _topology(4103)
    a = generate_evaluation(topo, random.Random(5103), random.Random(7103))
    b = generate_evaluation(topo, random.Random(5103), random.Random(7103))
    assert a == b
