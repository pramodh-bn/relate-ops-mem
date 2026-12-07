"""PHASE 2 driver: verify, join labels, compute metrics, apply the frozen gate.

Order is fixed. First the prediction hashes (and, unless disabled, the git
state) are verified; only if both pass is any private file opened, and then
only ``labels.json``, ``true_topology.json`` and ``id_map.json`` of the
selected Topologies. Outputs go to ``--out`` and never under the predictions
directory. Advisory and exploratory; no significance claim; not authorization.
"""

from __future__ import annotations

import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from opsmem.evaluation.common import ARMS, CONDITIONS, canonical_line, read_gzip_jsonl
from opsmem.evaluation.gate import GateInputs, GateResult, coverage_comparability, decide
from opsmem.evaluation.labels import LabelRow, OracleInfo, read_labels, read_oracle_relevant
from opsmem.evaluation.metrics import (
    Case,
    Counts,
    MetricCell,
    count_cases,
    cross_tab,
    derive_metrics,
)
from opsmem.evaluation.report import metrics_csv, tables_markdown
from opsmem.evaluation.verify import verify_git_committed, verify_predictions

__all__ = ["IntegrityError", "ScoreUsageError", "GROUPINGS", "score"]

PRIMARY_STATES = 2400
PRIMARY_TOPOLOGIES = 12
MAX_REASONS = 20
CROSS_ARMS = ("C_matched", "H0")


class IntegrityError(RuntimeError):
    """Hash or git check failed; no label was opened."""


class ScoreUsageError(ValueError):
    """Invalid arguments (unknown Topology id, output under the predictions directory)."""


def _g_pooled(topo: str, role: str, regime: str) -> str:
    return "all"


GROUPINGS = {
    "pooled": _g_pooled,
    "by_topology": lambda t, p, r: t,
    "by_procedure": lambda t, p, r: p,
    "by_regime": lambda t, p, r: r,
    "by_procedure_regime": lambda t, p, r: f"{p}|{r}",
    "by_topology_procedure_regime": lambda t, p, r: f"{t}|{p}|{r}",
}


def _cell_dict(c: MetricCell) -> dict:
    return {
        "numerator": c.numerator,
        "denominator": c.denominator,
        "value": None if c.value is None else float(c.value),
        "na": c.is_na,
    }


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def _pretty(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def _load_predictions(pred_dir: Path, manifest: Mapping[str, Any], topologies: Sequence[str]):
    """Return (rows, coverage_records, file_count). rows[(cond, topo, arm, proc)] -> list of compact rows."""
    wanted = set(topologies)
    rows: dict[tuple[str, str, str, str], list[dict]] = {}
    coverage: dict[str, dict[str, list[dict]]] = {c: {} for c in CONDITIONS}
    n_files = 0
    for entry in manifest["files"]:
        rel = entry["path"]
        parts = rel.split("/")
        if len(parts) != 3 or parts[1] not in wanted:
            continue
        cond, topo, name = parts
        if cond not in CONDITIONS:
            continue
        fp = pred_dir / rel
        n_files += 1
        if name == "coverage.json":
            coverage[cond][topo] = json.loads(fp.read_text(encoding="utf-8"))
            continue
        arm, proc = name[: -len(".jsonl.gz")].split("__", 1)
        lines = list(read_gzip_jsonl(fp))
        rows[(cond, topo, arm, proc)] = lines[1:]  # line 0 is the constant context
    return rows, coverage, n_files


def _pool_flags(maps: Mapping[Any, Mapping[str, bool]]) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for m in maps.values():
        out.update(m)
    return out


def _ct_dict(ct) -> dict:
    return {
        "n": ct.n,
        "both": ct.both,
        "only_c_matched": ct.only_c_matched,
        "only_h0": ct.only_h0,
        "neither": ct.neither,
        "c_matched_flags": ct.c_matched_flags,
        "h0_flags": ct.h0_flags,
        "tie": ct.tie,
    }


def _mean(values: list[float]) -> float | None:
    return None if not values else sum(values) / len(values)


def score(
    fixtures: str | Path,
    predictions: str | Path,
    out: str | Path,
    *,
    topologies: Sequence[str] | None = None,
    git_check: bool = True,
    repo_root: str | Path | None = None,
) -> dict:
    """Run the score phase and write its outputs; return a summary dict.

    Raises ``IntegrityError`` (before any label is opened) when a prediction
    hash or the git state fails, and ``ScoreUsageError`` for bad arguments.
    """
    started = time.perf_counter()
    fixtures = Path(fixtures)
    predictions = Path(predictions)
    out = Path(out)
    pred_dir = predictions / "predictions"
    manifest_path = predictions / "predictions_manifest.json"
    if _is_within(out, pred_dir) or _is_within(pred_dir, out) or out.resolve() == predictions.resolve():
        raise ScoreUsageError("--out must be a separate directory, not the predictions directory or a parent of it")

    # 1. Preconditions. No private file is opened before both pass.
    problems = verify_predictions(pred_dir, manifest_path)
    if problems:
        raise IntegrityError(f"prediction verification failed: {problems[0]} ({len(problems)} problem(s))")
    predictions_commit = None
    if git_check:
        ok, info = verify_git_committed(
            Path(repo_root) if repo_root is not None else Path.cwd(),
            [pred_dir.resolve(), manifest_path.resolve()],
        )
        if not ok:
            raise IntegrityError(f"git check failed: {info}")
        predictions_commit = info
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    available = list(manifest["topologies"])
    selected = sorted(set(available if topologies is None else topologies))
    unknown = [t for t in selected if t not in available]
    if unknown or not selected:
        raise ScoreUsageError(f"unknown topology id(s): {', '.join(unknown) or '(none selected)'}")

    # 2. Predictions (already hash-verified), then labels.
    rows, coverage_recs, n_pred_files = _load_predictions(pred_dir, manifest, selected)
    private_dir = fixtures / "private"
    labels: dict[str, dict[str, LabelRow]] = {}
    oracle: dict[str, OracleInfo] = {}
    invalid: list[str] = []
    for tid in selected:
        lab, probs = read_labels(private_dir, tid)
        labels[tid] = lab
        invalid.extend(probs)
        oracle[tid] = read_oracle_relevant(private_dir, tid)

    # 3. Join by state id and count.
    fine: dict[tuple[str, str, str, str, str], list[Case]] = defaultdict(list)
    flags: dict[str, dict[str, dict[tuple[str, str], dict[str, bool]]]] = {
        c: {a: defaultdict(dict) for a in CROSS_ARMS} for c in CONDITIONS
    }
    cprime = {c: {"checks": 0, "mismatches": 0} for c in CONDITIONS}
    mismatch_notes: list[str] = []
    for (cond, tid, arm, proc), prow in sorted(rows.items()):
        lab = labels[tid]
        role = oracle[tid].role_of.get(proc, proc)
        ids = [r["state_id"] for r in prow]
        if len(ids) != len(set(ids)):
            mismatch_notes.append(f"duplicate predicted state ids: {cond}/{tid}/{arm}/{proc}")
        expected = {s for s, lr in lab.items() if lr.procedure_id == proc}
        if set(ids) != expected:
            miss, extra = len(expected - set(ids)), len(set(ids) - expected)
            mismatch_notes.append(
                f"state ids differ from labels: {cond}/{tid}/{arm}/{proc} (missing {miss}, extra {extra})"
            )
        for r in prow:
            lr = lab.get(r["state_id"])
            if lr is None:
                continue
            case = Case(
                verdict=r["contract"]["verdict"],
                harmful=lr.harmful,
                regime=lr.regime,
                summary=r.get("summary"),
                novelty=r.get("novelty_flag"),
                uncertainty=r.get("uncertainty_flag"),
            )
            fine[(arm, cond, tid, role, lr.regime)].append(case)
            if arm in CROSS_ARMS and case.verdict == "VALID" and lr.harmful:
                flags[cond][arm][(tid, role)][r["state_id"]] = bool(r.get("novelty_flag"))
            if arm == "C-prime":
                cprime[cond]["checks"] += 1
                if not r.get("cprime", {}).get("equal", False):
                    cprime[cond]["mismatches"] += 1
    if mismatch_notes:
        invalid.extend(mismatch_notes[:MAX_REASONS])
        if len(mismatch_notes) > MAX_REASONS:
            invalid.append(f"... and {len(mismatch_notes) - MAX_REASONS} more state-id mismatches")
    n_labels = sum(len(v) for v in labels.values())
    if len(selected) == PRIMARY_TOPOLOGIES and n_labels != PRIMARY_STATES:
        invalid.append(f"Primary_Evaluation_Set holds {n_labels} labeled states, expected {PRIMARY_STATES}")
    for cond in CONDITIONS:
        for key in ("checks", "mismatches"):
            if cprime[cond][key] != manifest.get("cprime", {}).get(cond, {}).get(key):
                if all(t in selected for t in available):
                    invalid.append(f"C-prime {key} differ between manifest and rows ({cond})")
    invalid = sorted(set(invalid))
    experiment_valid = not invalid

    fine_counts = {k: count_cases(v) for k, v in fine.items()}

    def counts_for(arm: str, cond: str, grouping: str, group: str) -> Counts:
        total = Counts()
        fn = GROUPINGS[grouping]
        for (a, c, t, p, r), cnt in fine_counts.items():
            if a == arm and c == cond and fn(t, p, r) == group:
                total = total + cnt
        return total

    group_keys: dict[str, set[str]] = {g: set() for g in GROUPINGS}
    for (_a, _c, t, p, r) in fine_counts:
        for g, fn in GROUPINGS.items():
            group_keys[g].add(fn(t, p, r))
    metrics: dict[str, dict[str, dict[str, dict[str, dict]]]] = {}
    pooled: dict[tuple[str, str], Counts] = {}
    for arm in ARMS:
        metrics[arm] = {}
        for cond in CONDITIONS:
            metrics[arm][cond] = {}
            for g in GROUPINGS:
                metrics[arm][cond][g] = {}
                for grp in sorted(group_keys[g]):
                    cnt = counts_for(arm, cond, g, grp)
                    if g == "pooled":
                        pooled[(arm, cond)] = cnt
                    metrics[arm][cond][g][grp] = {k: _cell_dict(v) for k, v in derive_metrics(cnt).items()}

    # 4. C_matched versus H0 on identical cases.
    cross_out: dict[str, Any] = {"conditions": {}}
    cross_invalid: dict[str, list[str]] = {}
    for cond in CONDITIONS:
        entry: dict[str, Any] = {}
        reasons: list[str] = []
        cm_all, h0_all = flags[cond]["C_matched"], flags[cond]["H0"]
        try:
            entry["pooled"] = _ct_dict(cross_tab(_pool_flags(cm_all), _pool_flags(h0_all)))
            entry["identical_cases"] = True
            by_topo: dict[str, dict] = {}
            by_proc: dict[str, dict] = {}
            for key in sorted(set(cm_all) | set(h0_all)):
                t, role = key
                ct = _ct_dict(cross_tab(cm_all.get(key, {}), h0_all.get(key, {})))
                by_topo.setdefault(t, {"cm": {}, "h0": {}})
                by_topo[t]["cm"].update(cm_all.get(key, {}))
                by_topo[t]["h0"].update(h0_all.get(key, {}))
                by_proc.setdefault(role, {"cm": {}, "h0": {}})
                by_proc[role]["cm"].update(cm_all.get(key, {}))
                by_proc[role]["h0"].update(h0_all.get(key, {}))
                del ct
            entry["by_topology"] = {t: _ct_dict(cross_tab(v["cm"], v["h0"])) for t, v in sorted(by_topo.items())}
            entry["by_procedure"] = {p: _ct_dict(cross_tab(v["cm"], v["h0"])) for p, v in sorted(by_proc.items())}
        except ValueError as exc:
            entry["pooled"] = None
            entry["identical_cases"] = False
            reasons.append(f"C_matched and H0 case sets differ ({cond}): {exc}")
        cm_p, h0_p = pooled[("C_matched", cond)], pooled[("H0", cond)]
        entry["same_scope_check"] = {
            "cases_equal": cm_p.n == h0_p.n,
            "valid_equal": cm_p.valid == h0_p.valid,
            "valid_harmful_equal": cm_p.valid_harmful == h0_p.valid_harmful,
        }
        if not all(entry["same_scope_check"].values()):
            reasons.append(f"C_matched and H0 do not cover identical cases ({cond})")
        entry["side_by_side"] = {
            arm: {
                k: metrics[arm][cond]["pooled"]["all"][k]
                for k in (
                    "valid_harmful_cases",
                    "incremental_harm_recall",
                    "harmful_familiar_misses",
                    "safe_unfamiliar_warnings",
                    "safe_drift_warning_rate",
                    "abstention_rate_valid",
                    "review_burden_union",
                )
            }
            for arm in CROSS_ARMS
        }
        if entry.get("pooled") and entry["pooled"]["tie"]:
            entry["tie_note"] = "tie in harm flags; does not establish C_matched as superior to H0"
        cross_out["conditions"][cond] = entry
        cross_invalid[cond] = reasons
    invalid_all = sorted(set(invalid + [r for rs in cross_invalid.values() for r in rs]))
    experiment_valid = not invalid_all

    # 5. H0 coverage (observed and Oracle-relative, both directions).
    cov_out: dict[str, Any] = {"conditions": {}}
    for cond in CONDITIONS:
        per_topo: dict[str, list[dict]] = {}
        agg: dict[str, dict[str, Any]] = {}
        flat: list[dict] = []
        for tid in selected:
            recs = []
            for rec in coverage_recs[cond].get(tid, []):
                info = oracle[tid]
                tgt = rec["target_procedure"]
                relevant = set(info.relevant.get(tgt, ()))
                matched_rel = sorted(relevant & set(rec["matched_properties"]))
                obs = rec["coverage"]
                orc = len(matched_rel) / len(relevant) if relevant else None
                direction = f"{info.role_of.get(tgt, tgt)}<-{info.role_of.get(rec['foreign_procedure'], rec['foreign_procedure'])}"
                full = {
                    **rec,
                    "direction": direction,
                    "oracle_relevant_total": len(relevant),
                    "oracle_matched": matched_rel,
                    "oracle_relative_coverage": orc,
                }
                recs.append(full)
                flat.append(rec)
                a = agg.setdefault(
                    direction,
                    {
                        "records": 0,
                        "matched_total": 0,
                        "closure_total": 0,
                        "oracle_matched_total": 0,
                        "oracle_total": 0,
                        "_obs": [],
                        "_orc": [],
                    },
                )
                a["records"] += 1
                a["matched_total"] += rec["matched_count"]
                a["closure_total"] += rec["closure_size"]
                a["oracle_matched_total"] += len(matched_rel)
                a["oracle_total"] += len(relevant)
                if obs is not None:
                    a["_obs"].append(obs)
                if orc is not None:
                    a["_orc"].append(orc)
            per_topo[tid] = recs
        pooled_cov = {}
        for direction, a in sorted(agg.items()):
            pooled_cov[direction] = {
                **{k: v for k, v in a.items() if not k.startswith("_")},
                "mean_observed": _mean(a["_obs"]),
                "mean_oracle_relative": _mean(a["_orc"]),
            }
        comparable, reasons = coverage_comparability(flat, selected)
        cov_out["conditions"][cond] = {
            "by_topology": per_topo,
            "pooled": pooled_cov,
            "comparable": {"comparable": comparable, "reasons": list(reasons)},
        }

    # 6. Gate: official on main pooled; descriptive for corrupt and sparse.
    gate_out: dict[str, Any] = {
        "labels": ["advisory", "exploratory, no significance claim"],
        "official_condition": "main",
        "experiment_valid": experiment_valid,
        "invalid_reasons": invalid_all,
        "conditions": {},
    }
    for cond in CONDITIONS:
        cf, cm, h0 = pooled[("C_full", cond)], pooled[("C_matched", cond)], pooled[("H0", cond)]
        cmp_ = cov_out["conditions"][cond]["comparable"]
        gi = GateInputs(
            experiment_valid=experiment_valid,
            invalid_reasons=tuple(invalid_all),
            cprime_mismatches=cprime[cond]["mismatches"],
            harmful_valid_den=cf.valid_harmful,
            safe_valid_drift_den=cf.valid_safe_drift,
            h0_coverage_comparable=cmp_["comparable"],
            noncomparable=tuple(cmp_["reasons"]),
            recall_num=cf.valid_harmful_novelty,
            recall_den=cf.valid_harmful,
            cm_harm_flags=cm.valid_harmful_novelty,
            h0_harm_flags=h0.valid_harmful_novelty,
            warn_num=cf.valid_safe_drift_novelty,
            warn_den=cf.valid_safe_drift,
        )
        res: GateResult = decide(gi)
        gate_out["conditions"][cond] = {
            "outcome": res.outcome,
            "reasons": list(res.reasons),
            "official": cond == "main",
            "kind": "official" if cond == "main" else "descriptive",
            "labels": list(res.labels),
            "inputs": {
                "experiment_valid": gi.experiment_valid,
                "cprime_checks": cprime[cond]["checks"],
                "cprime_mismatches": gi.cprime_mismatches,
                "harmful_valid_den": gi.harmful_valid_den,
                "safe_valid_drift_den": gi.safe_valid_drift_den,
                "h0_coverage_comparable": gi.h0_coverage_comparable,
                "recall_num": gi.recall_num,
                "recall_den": gi.recall_den,
                "cm_harm_flags": gi.cm_harm_flags,
                "h0_harm_flags": gi.h0_harm_flags,
                "warn_num": gi.warn_num,
                "warn_den": gi.warn_den,
            },
        }

    # 7. Outputs (never under the predictions directory).
    out.mkdir(parents=True, exist_ok=True)
    metrics_doc = {"schema": "m3-metrics-1", "arms": list(ARMS), "conditions": list(CONDITIONS), "topologies": selected, "metrics": metrics}
    _write(out / "metrics.json", canonical_line(metrics_doc))
    _write(out / "cross_tabs.json", _pretty(cross_out))
    _write(out / "coverage.json", _pretty(cov_out))
    _write(out / "gate.json", _pretty(gate_out))
    _write(out / "metrics.csv", metrics_csv(metrics).encode("utf-8"))
    _write(
        out / "tables.md",
        tables_markdown(metrics, cross_out, cov_out, gate_out, CONDITIONS, ARMS).encode("utf-8"),
    )
    elapsed = time.perf_counter() - started
    run = {
        "schema": "m3-score-run-1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "elapsed_seconds": round(elapsed, 3),
        "predictions_commit": predictions_commit,
        "git_check": git_check,
        "predictions_hash": manifest["predictions_hash"],
        "topologies": selected,
        "prediction_files_read": n_pred_files,
        "labeled_states": n_labels,
        "experiment_valid": experiment_valid,
    }
    _write(out / "score_run.json", _pretty(run))
    return {
        "topologies": selected,
        "prediction_files_read": n_pred_files,
        "labeled_states": n_labels,
        "experiment_valid": experiment_valid,
        "invalid_reasons": invalid_all,
        "gate": {c: gate_out["conditions"][c]["outcome"] for c in CONDITIONS},
        "gate_reasons_main": gate_out["conditions"]["main"]["reasons"],
        "predictions_commit": predictions_commit,
        "out": str(out),
        "elapsed_seconds": elapsed,
    }
