"""Smoke test for FamiliarityDetector on fixtures/m1_demo/t4101 (exploratory)."""
import json
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

from opsmem.detector.config import DetectorConfig
from opsmem.detector.detector import FamiliarityDetector
from opsmem.detector.types import CurrentObservation, DetectionRequest
from opsmem.repository.store import OpsMemRepository

D = Path("fixtures/m1_demo/t4101")


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


hist_name = sys.argv[1] if len(sys.argv) > 1 else "history_procedure_1.json"
hist = json.loads((D / hist_name).read_text())
pv = hist["executions"][0]["procedure_version_id"]
state = json.loads((D / "evaluation.json").read_text())["states"][0]
req = DetectionRequest(
    procedure_version_id=pv,
    decision_time=ts(state["decision_time"]),
    observations=tuple(
        CurrentObservation(o["property_id"], o["value"], o["type"], o["unit"],
                           ts(o["observed_at"]), o["masked"])
        for o in state["observations"]
    ),
)
with tempfile.TemporaryDirectory() as t:
    with OpsMemRepository(Path(t) / "store") as repo:
        repo.load_topology_view(D / "topology_view_1.json")
        repo.load_history(D / hist_name)
        res = FamiliarityDetector(repo, DetectorConfig()).check(req)
d = res.to_dict()
print("history:", hist_name, "pv:", pv)
print("summary:", d["summary"], d["summary_reason"], "novelty", d["novelty_flag"],
      "uncertainty", d["uncertainty_flag"], "version", d["detector_version"], d["config"])
print("n_properties:", len(d["properties"]))
print("status counts:", dict(Counter(p["status"] for p in d["properties"])))
print("reason counts:", dict(Counter(p["reason"] for p in d["properties"])))
print("excluded_conflicts:", d["excluded_conflicts"])
p = d["properties"][0]
print("sample:", json.dumps(p)[:400])
