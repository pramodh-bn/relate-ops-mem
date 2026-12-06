"""Observation masking (task 7.3; Requirements 5.4, 5.18).

One continuous masking stream per Topology (seed + 3000) is created by the
caller and passed through every state. It is never reseeded here.
"""

from __future__ import annotations

import random
from collections.abc import Iterable
from typing import Any

__all__ = ["mask_observations", "MASK_RATE"]

MASK_RATE = 0.10


def mask_observations(
    observations_in_order: Iterable[dict[str, Any]],
    masking_rng: random.Random,
    rate: float = MASK_RATE,
) -> list[dict[str, Any]]:
    """Return new observation dicts with ``masked`` set.

    Exactly one ``masking_rng.random() < rate`` draw is made per observation,
    in the given order. Masked observations get ``value=None, masked=True``;
    others keep their value with ``masked=False``. Inputs are not mutated.
    """
    out: list[dict[str, Any]] = []
    for obs in observations_in_order:
        rec = dict(obs)
        if masking_rng.random() < rate:
            rec["value"] = None
            rec["masked"] = True
        else:
            rec["masked"] = False
        out.append(rec)
    return out
