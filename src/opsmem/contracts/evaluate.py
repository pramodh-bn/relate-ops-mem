"""Pure tri-state contract evaluation (no clock, no randomness, no I/O).

Freshness reuses the detector's rule through ``classify_current`` and
``DetectorConfig`` (age 0..freshness_seconds is fresh, above is stale, an
observation later than the decision time is FUTURE). The detector result is
never an input here: the contract is evaluated independently of familiarity.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Iterable, Sequence

from opsmem.contracts.types import (
    BoolPredicate,
    ContractRevision,
    LinearPredicate,
    Number,
    Predicate,
)
from opsmem.detector.config import DetectorConfig
from opsmem.detector.rules import classify_current
from opsmem.detector.types import CurrentObservation, ReasonCode


class PredicateState(str, Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


class PredicateReason(str, Enum):
    OK = "OK"
    MISSING = "MISSING"
    MASKED = "MASKED"
    NULL = "NULL"
    STALE = "STALE"
    FUTURE = "FUTURE"
    TYPE_MISMATCH = "TYPE_MISMATCH"
    UNIT_MISMATCH = "UNIT_MISMATCH"
    AMBIGUOUS = "AMBIGUOUS"


class ContractVerdict(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class PredicateResult:
    predicate_id: str
    kind: str
    state: PredicateState
    reason: PredicateReason
    inputs: tuple[tuple[str, object], ...]
    computed: Number | None
    threshold: Number | None
    unit: str | None


@dataclass(frozen=True)
class ContractResult:
    contract_version_id: str
    revision: int
    content_hash: str
    verdict: ContractVerdict
    predicates: tuple[PredicateResult, ...]


def combine(states: Iterable[PredicateState]) -> ContractVerdict:
    """INVALID if any FALSE, else UNKNOWN if any UNKNOWN, else VALID.

    An empty input raises ValueError: no evidence must never read as VALID.
    """
    items = list(states)
    for s in items:
        if not isinstance(s, PredicateState):
            raise ValueError(f"combine accepts only PredicateState members, got {s!r}")
    seen = set(items)
    if not seen:
        raise ValueError("combine requires at least one predicate state")
    if PredicateState.FALSE in seen:
        return ContractVerdict.INVALID
    if PredicateState.UNKNOWN in seen:
        return ContractVerdict.UNKNOWN
    return ContractVerdict.VALID


def _usable_input(
    property_id: str,
    observations: Sequence[CurrentObservation],
    decision_time: datetime,
    config: DetectorConfig,
) -> tuple[object, PredicateReason, CurrentObservation | None]:
    """Return (observed value, reason, observation); reason OK means fresh and unmasked."""
    matches = [o for o in observations if o.property_id == property_id]
    if not matches:
        return None, PredicateReason.MISSING, None
    if len(matches) > 1:
        return None, PredicateReason.AMBIGUOUS, None
    obs = matches[0]
    if obs.masked:
        return obs.value, PredicateReason.MASKED, obs
    if obs.value is None:
        return None, PredicateReason.NULL, obs
    cls = classify_current(obs, decision_time, config)
    if cls is ReasonCode.OK:
        return obs.value, PredicateReason.OK, obs
    if cls is ReasonCode.STALE:
        return obs.value, PredicateReason.STALE, obs
    if cls is ReasonCode.FUTURE:
        return obs.value, PredicateReason.FUTURE, obs
    # MASKED cannot occur here (handled above); INVALID = naive or non-datetime time
    return obs.value, PredicateReason.TYPE_MISMATCH, obs


def _eval_bool(
    pred: BoolPredicate,
    observations: Sequence[CurrentObservation],
    decision_time: datetime,
    config: DetectorConfig,
) -> PredicateResult:
    value, reason, obs = _usable_input(pred.property_id, observations, decision_time, config)
    inputs = ((pred.property_id, value),)

    def res(state: PredicateState, why: PredicateReason) -> PredicateResult:
        return PredicateResult(pred.predicate_id, pred.kind, state, why, inputs, None, None, None)

    if reason is not PredicateReason.OK:
        return res(PredicateState.UNKNOWN, reason)
    assert obs is not None
    if obs.type != "bool" or not isinstance(value, bool):
        return res(PredicateState.UNKNOWN, PredicateReason.TYPE_MISMATCH)
    state = PredicateState.TRUE if value == pred.required else PredicateState.FALSE
    return res(state, PredicateReason.OK)


def _is_finite(x: Number) -> bool:
    try:
        return math.isfinite(x)
    except OverflowError:  # an int too large for float is not a usable number
        return False


def _eval_linear(
    pred: LinearPredicate,
    observations: Sequence[CurrentObservation],
    decision_time: datetime,
    config: DetectorConfig,
) -> PredicateResult:
    inputs: list[tuple[str, object]] = []
    first_reason: PredicateReason | None = None
    total: Number = 0
    for pid, coef in pred.terms:
        value, reason, obs = _usable_input(pid, observations, decision_time, config)
        inputs.append((pid, value))
        if reason is PredicateReason.OK:
            assert obs is not None
            if (
                obs.type != "float"
                or isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not _is_finite(value)
            ):
                reason = PredicateReason.TYPE_MISMATCH
            elif obs.unit != pred.unit:
                reason = PredicateReason.UNIT_MISMATCH
        if reason is not PredicateReason.OK:
            if first_reason is None:
                first_reason = reason
            continue
        total = total + coef * value  # type: ignore[operator]

    def res(state, why, computed):
        return PredicateResult(
            pred.predicate_id, pred.kind, state, why, tuple(inputs), computed,
            pred.threshold, pred.unit,
        )

    if first_reason is not None:
        return res(PredicateState.UNKNOWN, first_reason, None)
    if not _is_finite(total):
        return res(PredicateState.UNKNOWN, PredicateReason.TYPE_MISMATCH, None)
    state = PredicateState.TRUE if total >= pred.threshold else PredicateState.FALSE
    return res(state, PredicateReason.OK, total)


def evaluate_predicate(
    pred: Predicate,
    observations: Sequence[CurrentObservation],
    decision_time: datetime,
    config: DetectorConfig = DetectorConfig(),
) -> PredicateResult:
    if isinstance(pred, BoolPredicate):
        return _eval_bool(pred, observations, decision_time, config)
    if isinstance(pred, LinearPredicate):
        return _eval_linear(pred, observations, decision_time, config)
    raise TypeError(f"unsupported predicate type {type(pred).__name__}")


def evaluate_contract(
    rev: ContractRevision,
    observations: Sequence[CurrentObservation],
    decision_time: datetime,
    config: DetectorConfig = DetectorConfig(),
) -> ContractResult:
    results = tuple(
        sorted(
            (evaluate_predicate(p, observations, decision_time, config) for p in rev.predicates),
            key=lambda r: r.predicate_id,
        )
    )
    return ContractResult(
        contract_version_id=rev.contract_version_id,
        revision=rev.revision,
        content_hash=rev.content_hash,
        verdict=combine(r.state for r in results),
        predicates=results,
    )
