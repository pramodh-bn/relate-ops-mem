"""H0 history matching (M1 task 7.6).

Operates on plain dicts in the ``history.schema.json`` shape. Pure and
deterministic. It computes no arm comparison and no gate decision.

Design choices
--------------
* Shared properties = property ids present in BOTH histories AND in the
  target's observed closure property set. Properties are matched only by
  identical id; unrelated properties are never mapped to each other. A
  property outside the target closure is out of scope for H0.
* An execution is eligible for property ``p`` only if its outcome is
  ``SUCCESS``, it has at least one observation of ``p`` with a non-null
  value, and no observation of ``p`` in that execution has ``conflict`` true.
  Executions with the same ``execution_id`` count once.
* For each shared property ``n = min(own eligible, foreign eligible)``; the
  earliest ``n`` by (action_time, execution_id) are kept on each side.
* ``shared_properties`` lists every shared property, including those whose
  ``n_per_property`` is 0. ``matched_properties`` is the sorted subset with
  ``n_per_property > 0`` (at least one eligible execution on both sides).
* ``coverage = len(matched_properties) / len(closure)``; ``None`` (not NaN)
  when the closure is empty, so the evaluator treats the case as
  INCONCLUSIVE. A shared property with n == 0 contributes 0 to coverage.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Mapping

__all__ = ["MatchedHistories", "match_h0_history"]


@dataclass(frozen=True)
class MatchedHistories:
    """Result of matching one Matching_Direction."""

    direction: tuple[str | None, str | None]  # (target role, foreign role)
    shared_properties: tuple[str, ...]  # sorted
    own_matched: dict[str, tuple[str, ...]]  # property_id -> execution ids
    foreign_matched: dict[str, tuple[str, ...]]  # property_id -> execution ids
    n_per_property: dict[str, int]
    coverage: float | None  # None when the target closure is empty
    matched_properties: tuple[str, ...] = ()  # sorted, n_per_property > 0


def _time_key(execution: Mapping[str, Any]) -> tuple[datetime, str]:
    raw = str(execution["action_time"])
    return datetime.fromisoformat(raw.replace("Z", "+00:00")), str(
        execution["execution_id"]
    )


def _observed_property_ids(history: Mapping[str, Any]) -> set[str]:
    return {
        obs["property_id"]
        for ex in history.get("executions", [])
        for obs in ex.get("observations", [])
    }


def _eligible(history: Mapping[str, Any], prop: str) -> list[Mapping[str, Any]]:
    """Distinct eligible successful executions for ``prop``, in clock order."""
    seen: dict[str, Mapping[str, Any]] = {}
    for ex in history.get("executions", []):
        if ex.get("outcome") != "SUCCESS":
            continue
        obs_p = [o for o in ex.get("observations", []) if o.get("property_id") == prop]
        if not any(o.get("value") is not None for o in obs_p):
            continue
        if any(o.get("conflict") for o in obs_p):
            continue
        seen.setdefault(str(ex["execution_id"]), ex)
    return sorted(seen.values(), key=_time_key)


def match_h0_history(
    target_history: Mapping[str, Any],
    foreign_history: Mapping[str, Any],
    target_observed_closure_property_ids: Iterable[str],
    *,
    direction: tuple[str | None, str | None] | None = None,
) -> MatchedHistories:
    """Match target and foreign histories per shared property.

    ``direction`` is the (target role, foreign role) label; when omitted it is
    taken from each history's ``procedure_id`` (``None`` if absent).
    """
    closure = frozenset(target_observed_closure_property_ids)
    shared = tuple(
        sorted(
            _observed_property_ids(target_history)
            & _observed_property_ids(foreign_history)
            & closure
        )
    )
    own: dict[str, tuple[str, ...]] = {}
    foreign: dict[str, tuple[str, ...]] = {}
    counts: dict[str, int] = {}
    for prop in shared:
        own_el = _eligible(target_history, prop)
        for_el = _eligible(foreign_history, prop)
        n = min(len(own_el), len(for_el))
        own[prop] = tuple(str(e["execution_id"]) for e in own_el[:n])
        foreign[prop] = tuple(str(e["execution_id"]) for e in for_el[:n])
        counts[prop] = n
    matched = tuple(p for p in shared if counts[p] > 0)
    coverage = len(matched) / len(closure) if closure else None
    if direction is None:
        direction = (
            target_history.get("procedure_id"),
            foreign_history.get("procedure_id"),
        )
    return MatchedHistories(direction, shared, own, foreign, counts, coverage, matched)
