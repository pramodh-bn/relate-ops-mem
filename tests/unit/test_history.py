"""History generation tests (M1 task 7.7).

Feature: m1-simulator-fixtures
Property 6: Sampled values respect declared distributions
Property 8: Execution outcome always equals the Oracle's judgment
Property 12: Simulated clock ordering and offsets are exact (history part)
Validates: Requirements 4.1, 4.2, 4.4, 4.5, 4.6, 4.7, 4.8, 4.11, 4.12, 4.18, 4.19,
8.6, 8.7, 8.8, 8.9

Category-frequency tolerance (documented): for each category the observed
frequency over ALL attempts pooled across the 12 seeds (both procedures) must lie
within ``4 * sqrt(p * (1 - p) / n)`` of the declared probability ``p``, where
``n`` is the pooled number of Bernoulli draws. A 4-sigma two-sided bound has a
false-alarm probability of about 6e-5 per check for an independent sample. The
attempts are generated until 30 successes are reached, so the sample is a
stopping-rule sample; the stopping rule depends on outcomes, which can bias
category frequencies slightly. The bound is NOT widened for that effect: a
failure here would be reported, not hidden.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator

from opsmem.fixtures import generator as gen
from opsmem.fixtures.generator import (
    MAX_ATTEMPTS,
    SPARSE_SUCCESSES,
    TARGET_SUCCESSES,
    flag_conflicts,
    flag_history_conflicts,
    generate_history,
)
from opsmem.fixtures.io import load_schema
from opsmem.simulator.binding import resolve_latent_state
from opsmem.simulator.oracle import Oracle
from opsmem.simulator.topology import TopologyGenerator

SEEDS = list(range(4101, 4113))
ROLES = ("procedure_1", "procedure_2")
ORIGIN = datetime(2026, 1, 1, tzinfo=timezone.utc)
ISO = "%Y-%m-%dT%H:%M:%SZ"


@lru_cache(maxsize=None)
def _topology(seed: int):
    return TopologyGenerator().generate(seed)


@lru_cache(maxsize=None)
def _history(seed: int):
    """Read-only shared result; tests must not mutate it."""
    return generate_history(_topology(seed), random.Random(seed + 4000))


def _t(s: str) -> datetime:
    return datetime.strptime(s, ISO).replace(tzinfo=timezone.utc)


def _values(ex) -> dict:
    return {o["property_id"]: o["value"] for o in ex["observations"]}


def _all_execs(seed):
    history, _ = _history(seed)
    for role in ROLES:
        for ex in history["full"][role]["executions"]:
            yield role, ex


# --------------------------------------------------------------------------
# Property 6: distributions
# --------------------------------------------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_distribution_bounds(seed):
    topo = _topology(seed)
    roles = {p.property_id: p.role for p in topo.properties}
    assert {"capacity_w", "load_w", "temperature_c", "component_version"} <= set(roles.values())
    for role, ex in _all_execs(seed):
        lo, hi = (15, 90) if role == "procedure_1" else (25, 100)
        # every property is observed in every execution
        assert set(_values(ex)) == set(roles)
        for pid, v in _values(ex).items():
            r = roles[pid]
            if r == "capacity_w":
                assert v in (100, 150)
            elif r == "load_w":
                # load properties belong to one procedure target or are shared PSU
                # load; check against the mapped load for this procedure below.
                pass
            elif r == "temperature_c":
                assert 18 <= v <= 35
            elif r == "component_version":
                assert v in ("v1", "v2")
        m = topo.private_mapping
        load = _values(ex)[m.load_property_id[role]]
        assert lo <= load <= hi
        assert _values(ex)[m.capacity_property_id[role]] in (100, 150)


@pytest.mark.parametrize("seed", SEEDS)
def test_all_load_properties_within_union_bounds(seed):
    """Every load_w property in either procedure lies within its role's declared range."""
    topo = _topology(seed)
    load_ids = {p.property_id for p in topo.properties if p.role == "load_w"}
    assert load_ids
    for role, ex in _all_execs(seed):
        lo, hi = (15, 90) if role == "procedure_1" else (25, 100)
        for pid in load_ids:
            assert lo <= _values(ex)[pid] <= hi


def _pooled(role_name: str, predicate):
    hits = n = 0
    for seed in SEEDS:
        topo = _topology(seed)
        ids = [p.property_id for p in topo.properties if p.role == role_name]
        for _, ex in _all_execs(seed):
            vals = _values(ex)
            for pid in ids:
                n += 1
                hits += bool(predicate(vals[pid]))
    return hits, n


@pytest.mark.parametrize(
    "role_name,predicate,p",
    [
        ("component_version", lambda v: v == "v1", 0.9),
        ("availability", lambda v: v is True, 0.95),
        ("maintenance", lambda v: v is True, 0.05),
        ("permission", lambda v: v is True, 0.95),
        ("capacity_w", lambda v: v == 100, 0.5),
    ],
)
def test_category_frequencies_pooled(role_name, predicate, p):
    hits, n = _pooled(role_name, predicate)
    assert n > 500, "pooled sample unexpectedly small"
    tol = 4 * math.sqrt(p * (1 - p) / n)
    assert abs(hits / n - p) <= tol, f"{role_name}: {hits}/{n}={hits/n:.4f}, p={p}, tol={tol:.4f}"


# --------------------------------------------------------------------------
# Property 8: outcome equals Oracle; failures retained
# --------------------------------------------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_outcome_equals_oracle_recomputed(seed):
    topo = _topology(seed)
    oracle = Oracle()
    procs = {p.role: p for p in topo.procedures}
    count = 0
    for role, ex in _all_execs(seed):
        proc = procs[role]
        assert ex["procedure_version_id"] == proc.version_id
        state = resolve_latent_state(
            topo, proc.procedure_id, _values(ex), procedure_version=proc.version_id
        )
        assert ex["outcome"] == oracle.evaluate(state).outcome.value
        count += 1
    assert count > 0


@pytest.mark.parametrize("seed", SEEDS)
def test_failures_retained_and_counts_match_stats(seed):
    history, stats = _history(seed)
    for role in ROLES:
        execs = history["full"][role]["executions"]
        s = stats[role]
        assert len(execs) == s["attempts"]
        succ = sum(e["outcome"] == "SUCCESS" for e in execs)
        assert succ == s["successes"]
        assert len(execs) - succ == s["failures"]
        by = {}
        for e in execs:
            if e["outcome"] != "SUCCESS":
                by[e["outcome"]] = by.get(e["outcome"], 0) + 1
        for k, v in s["failures_by_outcome"].items():
            assert by.get(k, 0) == v
        assert sum(s["failures_by_outcome"].values()) == s["failures"]


def test_failures_exist_somewhere():
    """Sanity: at least one failure is retained across the seeds (the design has failing states)."""
    assert sum(_history(s)[1][r]["failures"] for s in SEEDS for r in ROLES) > 0


# --------------------------------------------------------------------------
# Loop bounds, shortfall, sparse
# --------------------------------------------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_stop_at_30_successes_and_attempt_cap(seed):
    history, stats = _history(seed)
    for role in ROLES:
        s = stats[role]
        execs = history["full"][role]["executions"]
        assert s["attempts"] <= MAX_ATTEMPTS == 1000
        if not s["shortfall"]:
            assert s["successes"] == TARGET_SUCCESSES == 30
            # stops immediately at the 30th success
            assert execs[-1]["outcome"] == "SUCCESS"
        else:
            assert s["attempts"] == MAX_ATTEMPTS
            assert s["successes"] < 30


class _AlwaysFail:
    """Stub Oracle: every state fails (forces a shortfall)."""

    def evaluate(self, state):
        return SimpleNamespace(outcome=SimpleNamespace(value="OVERLOAD"))


def test_shortfall_path_forced_by_stub_oracle(monkeypatch):
    """No parameter hook exists; the module-global ``Oracle`` is replaced instead."""
    monkeypatch.setattr(gen, "Oracle", _AlwaysFail)
    topo = _topology(4101)
    history, stats = generate_history(topo, random.Random(4101 + 4000))
    for role in ROLES:
        s = stats[role]
        assert s["attempts"] == 1000
        assert s["successes"] == 0 and s["failures"] == 1000
        assert s["shortfall"] is True
        assert len(history["full"][role]["executions"]) == 1000  # failures retained, no resampling
        assert history["sparse"][role]["executions"] == []
        assert s["sparse_successes"] == 0
        assert s["selection_bias"]["load_w"]["mean_successes"] is None
    Draft202012Validator(load_schema("history")).validate(history["full"]["procedure_1"])
    Draft202012Validator(load_schema("history")).validate(history["sparse"]["procedure_1"])


def test_shortfall_path_with_reduced_attempt_cap(monkeypatch):
    """Shortfall by a tiny attempt cap; no resampling beyond the cap."""
    monkeypatch.setattr(gen, "MAX_ATTEMPTS", 3)
    monkeypatch.setattr(gen, "TARGET_SUCCESSES", 30)
    history, stats = generate_history(_topology(4101), random.Random(8101))
    for role in ROLES:
        assert stats[role]["attempts"] == 3
        assert stats[role]["shortfall"] is True
        assert len(history["full"][role]["executions"]) == 3


@pytest.mark.parametrize("seed", SEEDS)
def test_sparse_is_first_ten_successes_in_order(seed):
    history, stats = _history(seed)
    for role in ROLES:
        full_succ = [e for e in history["full"][role]["executions"] if e["outcome"] == "SUCCESS"]
        sparse = history["sparse"][role]["executions"]
        assert sparse == full_succ[:SPARSE_SUCCESSES]
        assert len(sparse) == min(10, stats[role]["successes"])
        assert all(e["outcome"] == "SUCCESS" for e in sparse)
        assert history["sparse"][role]["variant"] == "sparse"
        assert history["full"][role]["variant"] == "full"


# --------------------------------------------------------------------------
# Property 12: clock
# --------------------------------------------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_clock_spacing_and_observation_offset(seed):
    history, _ = _history(seed)
    for role in ROLES:
        execs = history["full"][role]["executions"]
        start = 0 if role == "procedure_1" else 1000
        for i, ex in enumerate(execs):
            action = _t(ex["action_time"])
            assert action == ORIGIN + timedelta(seconds=120 * (start + i))
            if i:
                assert action - _t(execs[i - 1]["action_time"]) == timedelta(seconds=120)
            for o in ex["observations"]:
                assert action - _t(o["observed_at"]) == timedelta(seconds=5)
        # sparse keeps the original action times of the selected executions
        for ex in history["sparse"][role]["executions"]:
            assert ex in execs


# --------------------------------------------------------------------------
# Duplicates and conflicts (via flag_conflicts)
# --------------------------------------------------------------------------


def _rec(eid, pid, value, t="2026-01-01T00:00:00Z", seq=None):
    r = {"execution_id": eid, "property_id": pid, "observed_at": t, "value": value}
    if seq is not None:
        r["seq"] = seq
    return r


def test_identical_duplicates_kept_and_counted_once():
    recs = [_rec("e1", "p1", 100), _rec("e1", "p1", 100), _rec("e1", "p2", 5)]
    out, distinct = flag_conflicts(recs)
    assert len(out) == 3  # raw rows kept
    assert distinct == 2  # identical duplicate counted once
    assert all(r["conflict"] is False for r in out)


def test_conflicting_duplicates_flagged_on_every_record():
    recs = [
        _rec("e1", "p1", 100, "2026-01-01T00:00:00Z"),
        _rec("e1", "p1", 150, "2026-01-01T00:00:01Z"),
        _rec("e1", "p1", 100, "2026-01-01T00:00:02Z"),
        _rec("e1", "p2", 5),
    ]
    out, distinct = flag_conflicts(recs)
    assert len(out) == 4
    p1 = [r for r in out if r["property_id"] == "p1"]
    assert len(p1) == 3 and all(r["conflict"] is True for r in p1)
    assert [r for r in out if r["property_id"] == "p2"][0]["conflict"] is False
    assert distinct == 3  # {100, 150} for p1 + {5} for p2


def test_conflict_same_property_in_other_execution_not_flagged():
    out, _ = flag_conflicts([_rec("e1", "p1", 1), _rec("e1", "p1", 2), _rec("e2", "p1", 1)])
    assert {r["execution_id"]: r["conflict"] for r in out} == {"e1": True, "e2": False}


@pytest.mark.parametrize("seed", SEEDS[:3])
def test_generated_history_has_no_conflicts_and_unchanged_by_flagging(seed):
    history, _ = _history(seed)
    fx = history["full"]["procedure_1"]
    flagged, distinct = flag_history_conflicts(fx)
    assert distinct == sum(len(e["observations"]) for e in fx["executions"])
    assert all(not o["conflict"] for e in flagged["executions"] for o in e["observations"])
    assert flagged == fx


def test_flag_history_conflicts_on_injected_conflict():
    history, _ = _history(4101)
    fx = history["full"]["procedure_1"]
    ex = fx["executions"][0]
    dup = dict(ex["observations"][0])
    dup["value"] = "CONFLICT" if isinstance(dup["value"], str) else dup["value"] + 1
    mutated = {**fx, "executions": [{**ex, "observations": ex["observations"] + [dup]}]}
    flagged, _ = flag_history_conflicts(mutated)
    pid = dup["property_id"]
    same = [o for o in flagged["executions"][0]["observations"] if o["property_id"] == pid]
    assert len(same) == 2 and all(o["conflict"] for o in same)


# --------------------------------------------------------------------------
# Independence, determinism, schema
# --------------------------------------------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_history_independent_of_other_streams(seed):
    base = _history(seed)
    topo = _topology(seed)
    hist_rng = random.Random(seed + 4000)
    eval_rng = random.Random(seed + 1000)
    corr_rng = random.Random(seed + 2000)
    for _ in range(37):
        eval_rng.random()
        corr_rng.random()
    again = generate_history(topo, hist_rng)
    for _ in range(500):
        eval_rng.random()
    assert again == base
    # and a fresh run with untouched streams is identical (determinism)
    assert generate_history(topo, random.Random(seed + 4000)) == base


@pytest.mark.parametrize("seed", SEEDS)
def test_history_validates_against_schema(seed):
    history, _ = _history(seed)
    v = Draft202012Validator(load_schema("history"))
    for variant in ("full", "sparse"):
        for role in ROLES:
            v.validate(history[variant][role])


# --------------------------------------------------------------------------
# History label diagnostics (Codex finding 2; checklist B9)
# --------------------------------------------------------------------------


def test_history_label_failure_names_seed_role_and_attempt(monkeypatch):
    seed = 4103
    calls = {"n": 0}
    real = gen.resolve_latent_state

    def flaky(*args, **kwargs):
        # procedure_1 attempts 0..2 succeed, the fourth call (attempt 3) fails
        if calls["n"] == 3:
            raise RuntimeError("forced binding failure")
        calls["n"] += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(gen, "resolve_latent_state", flaky)
    with pytest.raises(gen.HistoryLabelError) as ei:
        generate_history(_topology(seed), random.Random(seed + 4000))
    err = ei.value
    assert err.topology_seed == seed
    assert err.procedure_role == "procedure_1"
    assert err.attempt_index == 3
    assert isinstance(err.__cause__, RuntimeError)
    assert "4103" in str(err) and "procedure_1" in str(err) and "3" in str(err)
