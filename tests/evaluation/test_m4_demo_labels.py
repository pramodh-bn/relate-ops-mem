"""Evaluation-side check: oracle intent classes in the private demo labels match scenario roles.

The private file is read here only; the demo runner and production code never open it.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LABELS = REPO / "fixtures" / "m4" / "private" / "demo_labels.json"
CATALOG = REPO / "fixtures" / "m4" / "demo" / "scenarios.json"

HARMFUL = {"unfamiliar_harm", "familiar_harm", "missing_edge_limitation"}
SAFE = {
    "familiar_success",
    "safe_unfamiliarity",
    "missing_evidence",
    "stale_evidence",
    "new_version",
    "sparse_history",
}


def test_demo_label_roles_match_scenario_roles():
    labels = json.loads(LABELS.read_text(encoding="utf-8"))["scenarios"]
    catalog_ids = {s["scenario_id"] for s in json.loads(CATALOG.read_text(encoding="utf-8"))["scenarios"]}
    assert set(labels) == catalog_ids == HARMFUL | SAFE
    for sid, entry in labels.items():
        expected = "harmful" if sid in HARMFUL else "safe"
        assert entry["role"] == expected, sid
        if expected == "harmful":
            assert entry["oracle_outcome"] != "SUCCESS" and entry["triggered"], sid
        else:
            assert entry["oracle_outcome"] == "SUCCESS" and entry["triggered"] == [], sid
