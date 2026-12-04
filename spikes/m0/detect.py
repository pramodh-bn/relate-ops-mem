"""EXPLORATORY detector for M0 only (not the production detector). Implements a subset of MASTER_SPEC
detector semantics: n_min distinct executions, inclusive numeric bounds, categorical exact membership,
UNKNOWN for missing current value, summary precedence. No freshness window, no contracts here."""
from repo import Repo

N_MIN = 20
PRECEDENCE = ["UNKNOWN", "INSUFFICIENT", "UNFAMILIAR", "FAMILIAR"]


def check(repo: Repo, pv: str, current: dict):
    """current: property id -> {"value", "type", "unit"} (value None = missing). Reachability and history come from Relate."""
    closure = repo.closure(pv)
    pids = [c["property"] for c in closure]
    stats = repo.history_stats(pv, pids)
    results = []
    for c in closure:
        pid = c["property"]
        cur = current.get(pid)
        if cur is None or cur.get("value") is None:
            results.append({"property": pid, "verdict": "UNKNOWN", "reason": "missing current value", "path": c["path_nodes"]})
            continue
        match = [s for s in stats.get(pid, []) if s["type"] == cur["type"] and s["unit"] == cur["unit"]]
        n = sum(s["n_exec"] for s in match)
        if n < N_MIN:
            results.append({"property": pid, "verdict": "INSUFFICIENT", "n": n, "path": c["path_nodes"]})
            continue
        s = match[0]
        if cur["type"] == "numeric":
            fam = s["min"] <= cur["value"] <= s["max"]
            rng = [s["min"], s["max"]]
        else:
            fam = cur["value"] in s["seen"]
            rng = s["seen"]
        results.append({"property": pid, "verdict": "FAMILIAR" if fam else "UNFAMILIAR", "n": n, "range": rng,
                        "current": cur["value"], "evidence_ids": s["evidence"], "path": c["path_nodes"]})
    results.sort(key=lambda r: r["property"])
    summary = "UNKNOWN" if not results else next(v for v in PRECEDENCE if any(r["verdict"] == v for r in results))
    return {"summary": summary, "properties": results}


def baseline_current():
    return {
        "cooling_a.availability": {"value": "available", "type": "categorical", "unit": None},
        "cooling_a.maintenance": {"value": "none", "type": "categorical", "unit": None},
        "cooling_a.permission": {"value": "granted", "type": "categorical", "unit": None},
        "cooling_a.mode": {"value": "eco", "type": "categorical", "unit": None},
        "psu_shared.load_w": {"value": 35.0, "type": "numeric", "unit": "W"},
        "psu_shared.capacity_w": {"value": 100.0, "type": "numeric", "unit": "W"},
        "grid_feed.state": {"value": "stable", "type": "categorical", "unit": None},
    }
