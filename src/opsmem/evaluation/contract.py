"""Contract_Verdict_Rule (PREREG 11.1), the Arm A evaluator.

A case is VALID when availability is true, maintenance is false and
permission is true. A known violated predicate establishes INVALID.
Otherwise missing required evidence establishes UNKNOWN.

Pure function of the detector-visible observations of one state. This module
reads no labels, id map or true topology.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Iterable, Literal, Mapping

__all__ = ["Verdict", "PREDICATES", "PredicateState", "predicate_state", "contract_verdict"]


class Verdict(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"
    UNKNOWN = "UNKNOWN"


# Required value of each contract predicate.
PREDICATES: dict[str, bool] = {"availability": True, "maintenance": False, "permission": True}

PredicateState = Literal["true", "false", "null", "masked", "absent", "ambiguous"]


def _get(obs: Any, key: str, default: Any = None) -> Any:
    if isinstance(obs, Mapping):
        return obs.get(key, default)
    return getattr(obs, key, default)


def predicate_state(obs_list: Iterable[Any]) -> PredicateState:
    """State of one predicate from the observations carrying its property id."""
    items = list(obs_list)
    if not items:
        return "absent"
    if len(items) > 1:
        return "ambiguous"
    obs = items[0]
    if _get(obs, "masked", False):
        return "masked"
    value = _get(obs, "value")
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return "null"


def contract_verdict(state_obs: Iterable[Any], target_component_id: str) -> tuple[Verdict, dict[str, str]]:
    """Return ``(verdict, per-predicate states)`` for one state.

    Contract inputs are the observations whose property id is
    ``<target_component_id>-<name>`` for each predicate name.
    """
    observations = list(state_obs)
    states: dict[str, str] = {}
    for name in PREDICATES:
        pid = f"{target_component_id}-{name}"
        states[name] = predicate_state(o for o in observations if _get(o, "property_id") == pid)

    for name, required in PREDICATES.items():
        s = states[name]
        if s in ("true", "false") and (s == "true") != required:
            return Verdict.INVALID, states
    if all(states[n] in ("true", "false") and (states[n] == "true") == r for n, r in PREDICATES.items()):
        return Verdict.VALID, states
    return Verdict.UNKNOWN, states
