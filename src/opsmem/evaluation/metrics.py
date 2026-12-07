"""Pure counting and ratio logic for the M3 score phase.

No file I/O, no label access: callers pass already-joined cases.
Pooling is always by summing Counts; ratios are derived afterwards.
A zero denominator gives NA (None), never 0 or 1.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from fractions import Fraction
from typing import Iterable, Mapping, Sequence

VERDICTS = ("VALID", "INVALID", "UNKNOWN")
LABELS = ("harmful", "safe")
REGIMES = ("history", "drift")
NA = "NA"

SUMMARY_FAMILIAR = "FAMILIAR"


@dataclass(frozen=True)
class Case:
    """One joined state for one Arm and Condition."""

    verdict: str  # VALID | INVALID | UNKNOWN
    harmful: bool
    regime: str  # history | drift
    summary: str | None = None
    novelty: bool | None = None  # None (Arm A) counts as False
    uncertainty: bool | None = None


_INT_FIELDS = (
    "n",
    "valid",
    "valid_harmful",
    "valid_safe",
    "valid_harmful_novelty",
    "valid_safe_novelty",
    "valid_harmful_uncertainty",
    "valid_safe_uncertainty",
    "valid_harmful_both",
    "valid_safe_both",
    "valid_harmful_familiar",
    "valid_harmful_uncertainty_only",
    "valid_harmful_neither",
    "valid_safe_drift",
    "valid_safe_drift_novelty",
    "valid_safe_history",
    "valid_safe_history_novelty",
    "valid_novelty",
    "valid_uncertainty",
    "valid_both",
    "valid_novelty_only",
    "valid_uncertainty_only",
    "valid_neither",
    "all_uncertainty",
)


@dataclass(frozen=True)
class Counts:
    """Additive case counts. by_verdict_label keys are (verdict, label)."""

    n: int = 0
    valid: int = 0
    valid_harmful: int = 0
    valid_safe: int = 0
    valid_harmful_novelty: int = 0
    valid_safe_novelty: int = 0
    valid_harmful_uncertainty: int = 0
    valid_safe_uncertainty: int = 0
    valid_harmful_both: int = 0
    valid_safe_both: int = 0
    valid_harmful_familiar: int = 0
    valid_harmful_uncertainty_only: int = 0
    valid_harmful_neither: int = 0
    valid_safe_drift: int = 0
    valid_safe_drift_novelty: int = 0
    valid_safe_history: int = 0
    valid_safe_history_novelty: int = 0
    valid_novelty: int = 0
    valid_uncertainty: int = 0
    valid_both: int = 0
    valid_novelty_only: int = 0
    valid_uncertainty_only: int = 0
    valid_neither: int = 0
    all_uncertainty: int = 0
    by_verdict_label: Mapping[tuple[str, str], int] = field(default_factory=dict)

    def __add__(self, other: "Counts") -> "Counts":
        if not isinstance(other, Counts):
            return NotImplemented
        kwargs = {f: getattr(self, f) + getattr(other, f) for f in _INT_FIELDS}
        merged = dict(self.by_verdict_label)
        for k, v in other.by_verdict_label.items():
            merged[k] = merged.get(k, 0) + v
        return Counts(by_verdict_label=merged, **kwargs)

    def __radd__(self, other):  # allows sum(counts_list)
        if other == 0:
            return self
        return NotImplemented

    def verdict_label(self, verdict: str, label: str) -> int:
        return self.by_verdict_label.get((verdict, label), 0)


def count_cases(cases: Iterable[Case]) -> Counts:
    acc = {f: 0 for f in _INT_FIELDS}
    vl: dict[tuple[str, str], int] = {}
    for c in cases:
        label = "harmful" if c.harmful else "safe"
        nov = bool(c.novelty)
        unc = bool(c.uncertainty)
        acc["n"] += 1
        vl[(c.verdict, label)] = vl.get((c.verdict, label), 0) + 1
        if unc:
            acc["all_uncertainty"] += 1
        if c.verdict != "VALID":
            continue
        acc["valid"] += 1
        if nov:
            acc["valid_novelty"] += 1
        if unc:
            acc["valid_uncertainty"] += 1
        if nov and unc:
            acc["valid_both"] += 1
        elif nov:
            acc["valid_novelty_only"] += 1
        elif unc:
            acc["valid_uncertainty_only"] += 1
        else:
            acc["valid_neither"] += 1
        if c.harmful:
            acc["valid_harmful"] += 1
            if nov:
                acc["valid_harmful_novelty"] += 1
            if unc:
                acc["valid_harmful_uncertainty"] += 1
            if nov and unc:
                acc["valid_harmful_both"] += 1
            if c.summary == SUMMARY_FAMILIAR:
                acc["valid_harmful_familiar"] += 1
            if not nov:
                if unc:
                    acc["valid_harmful_uncertainty_only"] += 1
                else:
                    acc["valid_harmful_neither"] += 1
        else:
            acc["valid_safe"] += 1
            if nov:
                acc["valid_safe_novelty"] += 1
            if unc:
                acc["valid_safe_uncertainty"] += 1
            if nov and unc:
                acc["valid_safe_both"] += 1
            if c.regime == "drift":
                acc["valid_safe_drift"] += 1
                if nov:
                    acc["valid_safe_drift_novelty"] += 1
            else:
                acc["valid_safe_history"] += 1
                if nov:
                    acc["valid_safe_history_novelty"] += 1
    return Counts(by_verdict_label=vl, **acc)


def ratio(num: int, den: int) -> Fraction | None:
    """Exact fraction, or None (NA) when the denominator is zero."""
    if den == 0:
        return None
    return Fraction(num, den)


@dataclass(frozen=True)
class MetricCell:
    name: str
    numerator: int
    denominator: int | None  # None for plain counts without a denominator
    value: Fraction | None  # None is NA (for ratio cells) or not applicable

    @property
    def is_na(self) -> bool:
        return self.denominator is not None and self.value is None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "numerator": self.numerator,
            "denominator": self.denominator,
            "value": None if self.value is None else float(self.value),
            "value_text": NA if self.is_na else (None if self.value is None else str(self.value)),
            "na": self.is_na,
        }


def _ratio_cell(name: str, num: int, den: int) -> MetricCell:
    return MetricCell(name, num, den, ratio(num, den))


def _count_cell(name: str, num: int) -> MetricCell:
    return MetricCell(name, num, None, None)


def derive_metrics(c: Counts) -> dict[str, MetricCell]:
    cells = [
        # Primary
        _ratio_cell("incremental_harm_recall", c.valid_harmful_novelty, c.valid_harmful),
        _ratio_cell("safe_drift_warning_rate", c.valid_safe_drift_novelty, c.valid_safe_drift),
        # Secondary (history regime)
        _ratio_cell("safe_history_warning_rate", c.valid_safe_history_novelty, c.valid_safe_history),
        # Harm breakdown over harmful valid cases
        _ratio_cell("harmful_familiar_misses", c.valid_harmful_familiar, c.valid_harmful),
        _ratio_cell("harmful_uncertainty_only", c.valid_harmful_uncertainty_only, c.valid_harmful),
        _ratio_cell("harmful_neither", c.valid_harmful_neither, c.valid_harmful),
        _ratio_cell("harmful_uncertainty", c.valid_harmful_uncertainty, c.valid_harmful),
        # Safe warnings (all regimes), over safe valid
        _ratio_cell("safe_unfamiliar_warnings", c.valid_safe_novelty, c.valid_safe),
        # Abstentions: valid cases with the uncertainty flag
        _ratio_cell("abstention_rate_valid", c.valid_uncertainty, c.valid),
        _ratio_cell("abstention_rate_all", c.all_uncertainty, c.n),
        # Flags and overlap (over valid cases)
        _ratio_cell("novelty_flag", c.valid_novelty, c.valid),
        _ratio_cell("uncertainty_flag", c.valid_uncertainty, c.valid),
        _ratio_cell("overlap_both", c.valid_both, c.valid),
        _ratio_cell("overlap_novelty_only", c.valid_novelty_only, c.valid),
        _ratio_cell("overlap_uncertainty_only", c.valid_uncertainty_only, c.valid),
        _ratio_cell("overlap_neither", c.valid_neither, c.valid),
        # Review burden: union of novelty and uncertainty over valid cases, each case once
        _ratio_cell("review_burden_union", c.valid_novelty + c.valid_uncertainty - c.valid_both, c.valid),
        # Plain counts
        _count_cell("cases", c.n),
        _count_cell("valid_cases", c.valid),
        _count_cell("valid_harmful_cases", c.valid_harmful),
        _count_cell("valid_safe_cases", c.valid_safe),
    ]
    out = {cell.name: cell for cell in cells}
    for verdict in VERDICTS:
        for label in LABELS:
            name = f"verdict_{verdict.lower()}_{label}"
            out[name] = _count_cell(name, c.verdict_label(verdict, label))
    return out


@dataclass(frozen=True)
class CrossTab:
    both: int
    only_c_matched: int
    only_h0: int
    neither: int
    n: int
    c_matched_flags: int
    h0_flags: int
    tie: bool


def cross_tab(c_matched: Mapping[str, bool], h0: Mapping[str, bool]) -> CrossTab:
    """Cross-tab of harm flags on identical case ids.

    Both mappings are case id -> flag over the same harmful valid cases.
    Raises ValueError when the id sets differ (not identical cases).
    """
    if set(c_matched) != set(h0):
        raise ValueError("C_matched and H0 must cover identical case ids")
    both = only_c = only_h = neither = 0
    for k, a in c_matched.items():
        b = h0[k]
        if a and b:
            both += 1
        elif a:
            only_c += 1
        elif b:
            only_h += 1
        else:
            neither += 1
    return CrossTab(
        both=both,
        only_c_matched=only_c,
        only_h0=only_h,
        neither=neither,
        n=len(c_matched),
        c_matched_flags=both + only_c,
        h0_flags=both + only_h,
        tie=(both + only_c) == (both + only_h),
    )


def pool(counts: Sequence[Counts]) -> Counts:
    total = Counts()
    for c in counts:
        total = total + c
    return total


__all__ = [
    "Case",
    "Counts",
    "CrossTab",
    "MetricCell",
    "NA",
    "count_cases",
    "cross_tab",
    "derive_metrics",
    "pool",
    "ratio",
]
