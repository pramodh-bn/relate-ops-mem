"""Random stream setup and seed-distinctness guard for the M1 fixture generator.

Requirements: 2.8, 2.11, 2.12, 2.13, 2.14.

RNG implementation
    The single named RNG is the Python standard-library ``random.Random``.

Streams
    Each Topology has five separate ``random.Random`` instances, each
    constructed independently from its own Stream_Seed:

    ============  ======================  =============
    stream        seed formula            range
    ============  ======================  =============
    topology      topology_seed           4101..4112
    history       topology_seed + 4000    8101..8112
    evaluation    topology_seed + 1000    5101..5112
    corruption    topology_seed + 2000    6101..6112
    masking       topology_seed + 3000    7101..7112
    ============  ======================  =============

Draw order (one section per stream; the consuming module owns the exact
per-draw detail and must keep it in step with docs/PREREG.md)

    topology
        Consumed by the topology generator (``opsmem.fixtures.topology``,
        placeholder). Order: component layout, shared PSU / property
        ownership, procedure targets, dependency edges, Private_Mapping
        resolution. [exact order: see consuming module]
    history
        Consumed by ``opsmem.fixtures.generator`` (task 7.2). One continuous
        stream per Topology: for each attempt, in order, the history state
        sampling (capacity, load, temperature, component versions, unrelated
        properties, contract inputs), then the attempt/success loop continues
        until 30 successes or 1000 attempts. [exact order: generator.py]
    evaluation
        Consumed by ``opsmem.fixtures.generator`` (evaluation sampling,
        placeholder). History_State / Drift_State sampling for the 100 test
        states, in state-index order. [exact order: generator.py]
    corruption
        Consumed by ``opsmem.fixtures.corruption`` (placeholder). Draw 1:
        ``rng.sample(true_edges_sorted, n_remove)``. Draw 2:
        ``rng.sample(non_edge_pairs_sorted, n_add)``. Same Random instance,
        in this order.
    masking
        Consumed by ``opsmem.fixtures.masking`` (placeholder). One continuous
        stream per Topology, never reseeded per state. One ``random()`` draw
        per observation, in order: procedure_id, state index, property_id.

Independence
    The streams are separate seeded generators. Each output sequence depends
    only on its own seed and its own draw count, so changing the number of
    draws taken from one stream does not change what any other stream
    produces. NO claim of statistical independence between streams is made.

Seed guard
    ``check_seed_distinctness`` compares all 60 Stream_Seeds (5 streams x 12
    Topologies) pairwise and must run before any fixture is generated.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from itertools import combinations
from typing import Any

TOPOLOGY_SEEDS: range = range(4101, 4113)  # 4101..4112 inclusive

STREAM_OFFSETS: dict[str, int] = {
    "topology": 0,
    "history": 4000,
    "evaluation": 1000,
    "corruption": 2000,
    "masking": 3000,
}


class DuplicateStreamSeedError(Exception):
    """Two streams share the same Stream_Seed value."""

    def __init__(self, stream_a: str, stream_b: str, seed_value: int) -> None:
        self.stream_a = stream_a
        self.stream_b = stream_b
        self.seed_value = seed_value
        super().__init__(
            f"duplicate Stream_Seed {seed_value}: streams {stream_a!r} and {stream_b!r}"
        )


def stream_seeds(topology_seed: int) -> dict[str, int]:
    """Return the five Stream_Seeds for one Topology, keyed by stream name."""
    return {name: topology_seed + off for name, off in STREAM_OFFSETS.items()}


def make_streams(topology_seed: int) -> dict[str, random.Random]:
    """Return five separate ``random.Random`` instances for one Topology."""
    return {name: random.Random(seed) for name, seed in stream_seeds(topology_seed).items()}


def default_seed_maps() -> dict[int, dict[str, int]]:
    """Seed maps for all 12 Topologies (60 values)."""
    return {t: stream_seeds(t) for t in TOPOLOGY_SEEDS}


def check_seed_distinctness(
    all_seed_maps: Mapping[Any, Mapping[str, int]] | None = None,
) -> None:
    """Raise ``DuplicateStreamSeedError`` if any two Stream_Seeds are equal.

    ``all_seed_maps`` maps a topology key to a ``{stream_name: seed}`` mapping.
    Defaults to the real 12-Topology assignment. Streams are named
    ``"<topology_key>:<stream_name>"`` in the error. Comparison is pairwise in
    deterministic (insertion) order.
    """
    if all_seed_maps is None:
        all_seed_maps = default_seed_maps()
    entries = [
        (f"{tkey}:{sname}", seed)
        for tkey, smap in all_seed_maps.items()
        for sname, seed in smap.items()
    ]
    for (name_a, seed_a), (name_b, seed_b) in combinations(entries, 2):
        if seed_a == seed_b:
            raise DuplicateStreamSeedError(name_a, name_b, seed_a)
