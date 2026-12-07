"""Evaluation-side check: history_stats on the cx06 duplicates/conflicts history.

Reads the private expectation (permitted here only, never from src/). The visible
history is loaded into a real Relate store; the private expectation fixes the raw,
distinct and conflict counts, and per-property answers are hand-computed below.
"""

from __future__ import annotations

import json
from pathlib import Path

from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
M1 = ROOT / "fixtures" / "m1"
PRIV_CX = M1 / "private" / "counterexamples"
EXPECTATION = PRIV_CX / "duplicates_conflicts" / "expectation.json"
ID_MAP = M1 / "private" / "t4101" / "id_map.json"
VERSION = "t4101-procedure_1-v1"


def _json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


# Resolve the visible directory through cx_map.json instead of hardcoding its name.
_CX_MAP = _json(PRIV_CX / "cx_map.json")["map"]
HISTORY = M1 / "counterexamples" / next(
    k for k, v in _CX_MAP.items() if v["name"] == "duplicates_conflicts"
) / "history.json"


def test_cx06_stats_match_private_expectation(tmp_path):
    exp = _json(EXPECTATION)
    id_map = _json(ID_MAP)["id_map"]
    hist = _json(HISTORY)

    # Private expectation names the conflicting property in private terms; map it to the visible id.
    visible_conflict_pids = {id_map[c["property_id"]] for c in exp["conflicting_observations"]}
    assert visible_conflict_pids == {"t4101-p15"}
    conflict_eids = {c["execution_id"] for c in exp["conflicting_observations"]}
    assert conflict_eids == {"t4101-procedure_1-cx06-x01"}
    conflict_values = sorted(c["value"] for c in exp["conflicting_observations"])

    # Raw and distinct observation counts of the visible file agree with the expectation.
    rows = [
        (e["execution_id"], o["property_id"], o["value"])
        for e in hist["executions"]
        for o in e["observations"]
    ]
    assert len(rows) == exp["raw_observation_count"] == 14
    assert len(set(rows)) == exp["distinct_count"] == 13
    assert len(rows) - len(set(rows)) == exp["identical_duplicate_count"] == 1
    flagged = {
        (e["execution_id"], o["property_id"], o["value"])
        for e in hist["executions"]
        for o in e["observations"]
        if o["conflict"]
    }
    assert sorted(v for _, _, v in flagged) == conflict_values

    pids = sorted({r[1] for r in rows})
    with OpsMemRepository(tmp_path / "s") as repo:
        repo.load_topology_view(M1 / "t4101" / "topology_view_1.json")
        repo.load_history(HISTORY)
        stats = repo.history_stats(VERSION, pids)

    # Conflict groups: exactly the expected number, on the expected property.
    assert sum(stats.excluded_conflicts.values()) == exp["conflict_group_count"] == 1
    assert stats.excluded_conflicts == {"t4101-p15": 1}

    # Hand-computed per property. x00 and x01 are SUCCESS; x02 is OVERLOAD and excluded.
    def one(pid):
        assert len(stats.groups[pid]) == 1
        return stats.groups[pid][0]

    x00, x01 = "t4101-procedure_1-cx06-x00", "t4101-procedure_1-cx06-x01"
    p10 = one("t4101-p10")  # 25, 22
    assert (p10.type, p10.unit, p10.n_exec, p10.n_obs) == ("float", "C", 2, 2)
    assert (p10.vmin, p10.vmax, p10.seen, p10.evidence) == (22.0, 25.0, (22, 25), (x00, x01))
    p15 = one("t4101-p15")  # x00=150; x01 conflicting (150 vs 100) excluded; x02 OVERLOAD
    assert (p15.n_exec, p15.n_obs, p15.vmin, p15.vmax, p15.seen, p15.evidence) == (
        1, 1, 150.0, 150.0, (150,), (x00,),
    )
    p17 = one("t4101-p17")  # category "v2" in x00 and x01
    assert (p17.type, p17.unit, p17.n_exec, p17.n_obs) == ("category", None, 2, 2)
    assert (p17.vmin, p17.vmax, p17.seen, p17.evidence) == (None, None, ("v2",), (x00, x01))
    p18 = one("t4101-p18")  # x00 holds 40 twice (identical duplicate, counted once); x01=30
    assert (p18.n_exec, p18.n_obs, p18.vmin, p18.vmax, p18.seen, p18.evidence) == (
        2, 2, 30.0, 40.0, (30, 40), (x00, x01),
    )

    # Accounting identity: every distinct raw observation is either counted, part of the
    # excluded conflict pair, or belongs to the non-SUCCESS execution x02 (4 observations).
    counted = sum(g.n_obs for gs in stats.groups.values() for g in gs)
    in_conflict = sum(1 for r in set(rows) if r[0] in conflict_eids and r[1] in visible_conflict_pids)
    non_success = len({r for r in set(rows) if r[0].endswith("-x02")})
    assert counted + in_conflict + non_success == exp["distinct_count"]
    assert (counted, in_conflict, non_success) == (7, 2, 4)
