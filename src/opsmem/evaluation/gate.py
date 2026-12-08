"""Pure frozen gate decision for M3 (no file I/O, no label access).

Frozen wording (docs/EXPERIMENT_PROTOCOL.md, "Exploratory gate"):
  "STOP history-value claim if incremental harm recall <50% or C does not
  exceed H0 in harm flags (with comparable coverage). Otherwise NARROW if safe
  drift warning rate >50%; otherwise GO for demo."
PREREG section 12 / ADR-004: INCONCLUSIVE comes first (invalid experiment,
C-prime mismatch, zero required denominator, incomparable H0 coverage).

Comparisons are integers (requirements assumption A14), thresholds exactly 50%:
  * recall "<50%" is STRICT:        2 * recall_num < recall_den      -> STOP
    (exactly 50% is NOT stop)
  * "does not exceed" is NON-strict: cm_harm_flags <= h0_harm_flags  -> STOP
    (a tie is STOP)
  * warning ">50%" is STRICT:       2 * warn_num > warn_den          -> NARROW
    (exactly 50% is GO)
The gate is advisory and exploratory; no significance claim.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

INCONCLUSIVE = "INCONCLUSIVE"
STOP = "STOP"
NARROW = "NARROW"
GO = "GO"
OUTCOMES = (INCONCLUSIVE, STOP, NARROW, GO)

LABELS = ("advisory", "exploratory, no significance claim")

RECALL_STOP_PERCENT = 50  # frozen: STOP when recall is strictly below
WARNING_NARROW_PERCENT = 50  # frozen: NARROW when rate is strictly above


@dataclass(frozen=True)
class GateInputs:
    experiment_valid: bool
    invalid_reasons: tuple[str, ...]
    cprime_mismatches: int
    harmful_valid_den: int
    safe_valid_drift_den: int
    h0_coverage_comparable: bool
    noncomparable: tuple[str, ...]
    recall_num: int
    recall_den: int
    cm_harm_flags: int
    h0_harm_flags: int
    warn_num: int
    warn_den: int


@dataclass(frozen=True)
class GateResult:
    outcome: str
    reasons: tuple[str, ...]
    labels: tuple[str, ...] = LABELS


def decide(g: GateInputs) -> GateResult:
    """Apply the frozen precedence: INCONCLUSIVE, STOP, NARROW, GO."""
    reasons: list[str] = []
    if not g.experiment_valid:
        reasons.extend(g.invalid_reasons or ("experiment invalid",))
    if g.cprime_mismatches > 0:
        reasons.append(f"C-prime mismatch ({g.cprime_mismatches})")
    if g.harmful_valid_den == 0:
        reasons.append("zero denominator: harmful contract-VALID cases")
    if g.safe_valid_drift_den == 0:
        reasons.append("zero denominator: safe contract-VALID drift cases")
    if not g.h0_coverage_comparable:
        reasons.extend(g.noncomparable or ("H0 coverage incomparable",))
    if reasons:
        return GateResult(INCONCLUSIVE, tuple(reasons))

    stop: list[str] = []
    if 2 * g.recall_num < g.recall_den:  # strict "<50%"
        stop.append("incremental harm recall below 50%")
    if g.cm_harm_flags <= g.h0_harm_flags:  # "does not exceed": tie is STOP
        stop.append("C_matched does not exceed H0 in harm flags")
    if stop:
        return GateResult(STOP, tuple(stop))

    if 2 * g.warn_num > g.warn_den:  # strict ">50%"
        return GateResult(NARROW, ("safe drift warning rate above 50%",))
    return GateResult(GO, ())


def coverage_comparability(
    records: Iterable[Mapping],
    expected_topologies: Sequence[str] | None = None,
) -> tuple[bool, tuple[str, ...]]:
    """A11: comparable iff, for every Topology and both directions, coverage
    is not None and the matched property set is non-empty.

    Each record is a matching.coverage_record dict (one per Topology and
    direction). When expected_topologies is given, each must have two distinct
    directions present; a missing direction is reported as incomparable.
    """
    recs = list(records)
    reasons: list[str] = []
    seen: dict[str, set[tuple]] = {}
    for r in recs:
        topo = r.get("topology_id")
        direction = (r.get("target_procedure"), r.get("foreign_procedure"))
        seen.setdefault(topo, set()).add(direction)
        where = f"{topo} {direction[0]}<-{direction[1]}"
        if r.get("coverage") is None:
            reasons.append(f"H0 coverage None: {where}")
        elif not r.get("matched_properties") and not r.get("matched_count"):
            reasons.append(f"H0 matched property set empty: {where}")
    if expected_topologies is not None:
        for topo in expected_topologies:
            if len(seen.get(topo, ())) < 2:
                reasons.append(f"H0 coverage record missing for a direction: {topo}")
    return (not reasons, tuple(reasons))


__all__ = [
    "GO",
    "INCONCLUSIVE",
    "LABELS",
    "NARROW",
    "OUTCOMES",
    "STOP",
    "GateInputs",
    "GateResult",
    "coverage_comparability",
    "decide",
]
