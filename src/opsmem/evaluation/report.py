"""Markdown and CSV tables for the M3 score phase (pure formatting, no I/O).

Every number is taken from the metric structures built by ``score``; nothing
is recomputed here. A ratio with a zero denominator prints as NA.
Advisory and exploratory; no significance claim.
"""

from __future__ import annotations

import csv
import io
from typing import Any, Mapping

__all__ = ["fmt_cell", "metrics_csv", "tables_markdown"]

CSV_HEADER = ("arm", "condition", "grouping", "group", "metric", "numerator", "denominator", "value", "na")

# (column title, metric key) shown in the pooled per-Arm tables.
POOLED_COLUMNS = (
    ("cases", "cases"),
    ("valid", "valid_cases"),
    ("valid harmful", "valid_harmful_cases"),
    ("incremental harm recall", "incremental_harm_recall"),
    ("harmful familiar misses", "harmful_familiar_misses"),
    ("harmful uncertainty only", "harmful_uncertainty_only"),
    ("harmful neither", "harmful_neither"),
    ("safe drift warning rate", "safe_drift_warning_rate"),
    ("safe history warning rate (secondary)", "safe_history_warning_rate"),
    ("safe unfamiliar warnings", "safe_unfamiliar_warnings"),
    ("abstentions / valid", "abstention_rate_valid"),
    ("abstentions / all", "abstention_rate_all"),
    ("novelty / valid", "novelty_flag"),
    ("uncertainty / valid", "uncertainty_flag"),
    ("overlap both", "overlap_both"),
    ("novelty only", "overlap_novelty_only"),
    ("uncertainty only", "overlap_uncertainty_only"),
    ("neither", "overlap_neither"),
    ("review burden (union)", "review_burden_union"),
)
VERDICT_KEYS = tuple(
    (f"{v} {lab}", f"verdict_{v.lower()}_{lab}")
    for v in ("VALID", "INVALID", "UNKNOWN")
    for lab in ("harmful", "safe")
)
DETAIL_ARMS = ("C_full", "C_matched", "H0")
DETAIL_COLUMNS = (
    ("valid harmful", "valid_harmful_cases"),
    ("incremental harm recall", "incremental_harm_recall"),
    ("valid safe drift", "safe_drift_warning_rate"),
    ("safe unfamiliar warnings", "safe_unfamiliar_warnings"),
    ("abstentions / valid", "abstention_rate_valid"),
    ("review burden (union)", "review_burden_union"),
)


def fmt_cell(cell: Mapping[str, Any]) -> str:
    num, den = cell["numerator"], cell["denominator"]
    if den is None:
        return str(num)
    if cell["na"]:
        return f"{num}/{den} (NA)"
    return f"{num}/{den} ({cell['value']:.4f})"


def metrics_csv(metrics: Mapping[str, Any]) -> str:
    """CSV of every Metric_Cell: arm, condition, grouping, group, metric, numerator, denominator, value, na."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    for arm in sorted(metrics):
        for cond in sorted(metrics[arm]):
            for grouping in sorted(metrics[arm][cond]):
                for group in sorted(metrics[arm][cond][grouping]):
                    for name in sorted(metrics[arm][cond][grouping][group]):
                        c = metrics[arm][cond][grouping][group][name]
                        w.writerow(
                            [
                                arm,
                                cond,
                                grouping,
                                group,
                                name,
                                c["numerator"],
                                "" if c["denominator"] is None else c["denominator"],
                                "NA" if c["na"] else ("" if c["value"] is None else repr(c["value"])),
                                str(c["na"]).lower(),
                            ]
                        )
    return buf.getvalue()


def _md_table(header: list[str], rows: list[list[str]]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out.extend("| " + " | ".join(r) + " |" for r in rows)
    out.append("")
    return out


def _cells(metrics, arm, cond, grouping, group):
    return metrics[arm][cond][grouping][group]


def tables_markdown(
    metrics: Mapping[str, Any],
    cross_tabs: Mapping[str, Any],
    coverage: Mapping[str, Any],
    gate: Mapping[str, Any],
    conditions: tuple[str, ...],
    arms: tuple[str, ...],
) -> str:
    L: list[str] = ["# M3 score tables", ""]
    L.append("Advisory, exploratory, synthetic mechanism validation. No significance or generalization claim.")
    L.append("Each cell is numerator/denominator (value). NA means a zero denominator.")
    L.append("")
    official = gate["conditions"]["main"]
    L += [f"## Gate (official, `main` pooled): {official['outcome']}", ""]
    for r in official["reasons"]:
        L.append(f"- {r}")
    L.append("")
    for cond in conditions:
        g = gate["conditions"][cond]
        tag = "official" if cond == "main" else "descriptive"
        L += [f"## Condition `{cond}` ({tag} gate: {g['outcome']})", ""]
        L += ["### Pooled metrics per Arm", ""]
        rows = [
            [arm] + [fmt_cell(_cells(metrics, arm, cond, "pooled", "all")[k]) for _, k in POOLED_COLUMNS]
            for arm in arms
        ]
        L += _md_table(["Arm"] + [t for t, _ in POOLED_COLUMNS], rows)
        L += ["### Verdict by label per Arm (pooled)", ""]
        rows = [
            [arm] + [fmt_cell(_cells(metrics, arm, cond, "pooled", "all")[k]) for _, k in VERDICT_KEYS]
            for arm in arms
        ]
        L += _md_table(["Arm"] + [t for t, _ in VERDICT_KEYS], rows)
        for grouping, title in (
            ("by_procedure", "per procedure"),
            ("by_regime", "per Regime"),
            ("by_procedure_regime", "per procedure and Regime"),
            ("by_topology", "per Topology (seed)"),
        ):
            L += [f"### {title} (C_full, C_matched, H0)", ""]
            groups = sorted(metrics["C_full"][cond][grouping])
            rows = []
            for grp in groups:
                for arm in DETAIL_ARMS:
                    rows.append(
                        [grp, arm] + [fmt_cell(_cells(metrics, arm, cond, grouping, grp)[k]) for _, k in DETAIL_COLUMNS]
                    )
            L += _md_table(["group", "Arm"] + [t for t, _ in DETAIL_COLUMNS], rows)
        ct = cross_tabs["conditions"][cond]["pooled"]
        L += ["### C_matched versus H0 on identical harmful contract-VALID cases (pooled)", ""]
        L += _md_table(
            ["cases", "both", "only C_matched", "only H0", "neither", "C_matched flags", "H0 flags", "tie", "identical cases"],
            [
                [
                    str(ct["n"]),
                    str(ct["both"]),
                    str(ct["only_c_matched"]),
                    str(ct["only_h0"]),
                    str(ct["neither"]),
                    str(ct["c_matched_flags"]),
                    str(ct["h0_flags"]),
                    str(ct["tie"]).lower(),
                    str(cross_tabs["conditions"][cond]["identical_cases"]).lower(),
                ]
            ],
        )
        if ct["tie"]:
            L += ["A tie does not establish that C_matched is superior to H0.", ""]
        L += ["### H0 matching coverage (pooled per direction)", ""]
        rows = []
        for direction, d in sorted(coverage["conditions"][cond]["pooled"].items()):
            rows.append(
                [
                    direction,
                    str(d["records"]),
                    f"{d['matched_total']}/{d['closure_total']}",
                    "NA" if d["mean_observed"] is None else f"{d['mean_observed']:.4f}",
                    f"{d['oracle_matched_total']}/{d['oracle_total']}",
                    "NA" if d["mean_oracle_relative"] is None else f"{d['mean_oracle_relative']:.4f}",
                ]
            )
        L += _md_table(
            ["direction (target<-foreign)", "records", "matched/closure", "mean observed", "oracle matched/4n", "mean oracle-relative"],
            rows,
        )
        cmp_ = coverage["conditions"][cond]["comparable"]
        L.append(f"Coverage comparable (A11): {str(cmp_['comparable']).lower()}")
        for r in cmp_["reasons"]:
            L.append(f"- {r}")
        L.append("")
    return "\n".join(L) + "\n"
