"""Stream isolation tests.

Feature: m1-simulator-fixtures
Property 4: Random streams are separately seeded and draw-count independent
Property 5: Seed distinctness guard
Validates: Requirements 2.8, 2.11, 2.12, 2.13, 2.14
"""

from __future__ import annotations

import random
from functools import lru_cache

import pytest

from opsmem.fixtures.generator import generate_evaluation, generate_history
from opsmem.fixtures.streams import (
    STREAM_OFFSETS,
    TOPOLOGY_SEEDS,
    DuplicateStreamSeedError,
    check_seed_distinctness,
    default_seed_maps,
    make_streams,
    stream_seeds,
)
from opsmem.simulator.topology import TopologyGenerator

GEN_SEED = 4101


@lru_cache(maxsize=None)
def _topology(seed: int):
    return TopologyGenerator().generate(seed)


def _next_outputs(rng: random.Random, n: int = 5) -> list[float]:
    return [rng.random() for _ in range(n)]


def test_seed_formulas_exact():
    assert stream_seeds(4101) == {
        "topology": 4101,
        "history": 8101,
        "evaluation": 5101,
        "corruption": 6101,
        "masking": 7101,
    }
    assert set(STREAM_OFFSETS) == {"topology", "history", "evaluation", "corruption", "masking"}


def test_all_sixty_seeds_distinct_and_guard_passes():
    maps = default_seed_maps()
    values = [v for m in maps.values() for v in m.values()]
    assert len(values) == 60
    assert len(set(values)) == 60
    assert list(maps) == list(TOPOLOGY_SEEDS)
    check_seed_distinctness()  # must not raise
    check_seed_distinctness(maps)


def test_injected_collision_names_both_streams_and_value():
    maps = default_seed_maps()
    maps[4101] = dict(maps[4101])
    maps[4101]["masking"] = maps[4102]["history"]  # 8102
    with pytest.raises(DuplicateStreamSeedError) as exc:
        check_seed_distinctness(maps)
    err = exc.value
    assert {err.stream_a, err.stream_b} == {"4101:masking", "4102:history"}
    assert err.seed_value == 8102
    msg = str(err)
    assert "4101:masking" in msg and "4102:history" in msg and "8102" in msg


def test_make_streams_five_distinct_objects():
    streams = make_streams(GEN_SEED)
    assert set(streams) == set(STREAM_OFFSETS)
    assert all(isinstance(r, random.Random) for r in streams.values())
    assert len({id(r) for r in streams.values()}) == 5


@pytest.mark.parametrize("busy", sorted(STREAM_OFFSETS))
def test_extra_draws_on_one_stream_leave_others_unchanged(busy: str):
    baseline = {k: _next_outputs(r) for k, r in make_streams(GEN_SEED).items()}
    streams = make_streams(GEN_SEED)
    for _ in range(1234):
        streams[busy].random()
    after = {k: _next_outputs(r) for k, r in streams.items() if k != busy}
    for k, out in after.items():
        assert out == baseline[k], f"{k} changed after extra draws on {busy}"


def test_generate_history_unaffected_by_other_stream_draws():
    topo = _topology(GEN_SEED)
    base = generate_history(topo, make_streams(GEN_SEED)["history"])

    streams = make_streams(GEN_SEED)
    for name in ("evaluation", "masking", "corruption"):
        for _ in range(777):
            streams[name].random()
    assert generate_history(topo, streams["history"]) == base


def test_generate_evaluation_unaffected_by_history_draws():
    topo = _topology(GEN_SEED)
    fresh = make_streams(GEN_SEED)
    base = generate_evaluation(topo, fresh["evaluation"], fresh["masking"])

    streams = make_streams(GEN_SEED)
    generate_history(topo, streams["history"])  # consumes many history draws
    for _ in range(999):
        streams["history"].random()
    assert generate_evaluation(topo, streams["evaluation"], streams["masking"]) == base
