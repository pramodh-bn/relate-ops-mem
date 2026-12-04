"""G7: sandbox 65 W existing load + 45 W procedure draw on a 100 W PSU -> oracle OVERLOAD although the
original contract (availability/maintenance/permission only) is VALID. Control: same draw on a 150 W
PSU -> SUCCESS. Interpretation note: the requirement text says "safe 150 W case"; it is read here as
PSU capacity 150 W with identical 65+45=110 W demand (assumption recorded in the report).
Supplementary: the exploratory detector (Relate-backed) is also run on the same state; not required by G7."""
import copy, json, sys
from pathlib import Path

import contract, detect, oracle
from repo import Repo

ROOT = Path(__file__).resolve().parents[2]
res, ok = {}, True


def check(name, cond, detail):
    global ok
    ok &= bool(cond); res[name] = {"pass": bool(cond), **detail}
    print(("PASS " if cond else "FAIL ") + name, json.dumps(detail, sort_keys=True))


obs = {"cooling_a.availability": "available", "cooling_a.maintenance": "none", "cooling_a.permission": "granted"}
bad = {"psu_load_w": 65.0, "procedure_draw_w": 45.0, "psu_capacity_w": 100.0}
safe = {"psu_load_w": 65.0, "procedure_draw_w": 45.0, "psu_capacity_w": 150.0}

c = contract.evaluate(contract.CONTRACT_A1, obs)
check("G7.original_contract_VALID", c == "VALID", {"contract": c})
o_bad = oracle.simulate(bad)
check("G7.oracle_reports_overload_65+45>100", o_bad["outcome"] == "OVERLOAD" and o_bad["total_draw_w"] == 110.0, o_bad)
o_safe = oracle.simulate(safe)
check("G7.safe_control_succeeds_65+45<=150", o_safe["outcome"] == "SUCCESS", o_safe)
check("G7.edge_exactly_at_capacity_is_success", oracle.simulate({**bad, "psu_capacity_w": 110.0})["outcome"] == "SUCCESS", {})
check("G7.contract_unknown_when_evidence_missing", contract.evaluate(contract.CONTRACT_A1, {**obs, "cooling_a.permission": None}) == "UNKNOWN", {})
check("G7.contract_invalid_when_known_false", contract.evaluate(contract.CONTRACT_A1, {**obs, "cooling_a.maintenance": "active"}) == "INVALID", {})
src = (ROOT / "spikes" / "m0" / "oracle.py").read_text()
check("G7.oracle_imports_nothing", "import" not in src.replace("Imports nothing", ""), {})

# Supplementary: the Relate-backed exploratory detector on the overload state (65 W load).
r = Repo(str(ROOT / "results" / "m0" / "stores" / "g2_dir"), read_only=True)
cur = copy.deepcopy(detect.baseline_current()); cur["psu_shared.load_w"]["value"] = 65.0
d = detect.check(r, "A@v1", cur); r.close()
v = {p["property"]: p["verdict"] for p in d["properties"]}
res["supplementary_detector_on_overload_state"] = {"summary": d["summary"], "psu_shared.load_w": v["psu_shared.load_w"]}
print("SUPPLEMENTARY detector:", res["supplementary_detector_on_overload_state"])
(ROOT / "results" / "m0" / "g7_result.json").write_text(json.dumps(res, indent=2))
print("G7", "OK" if ok else "FAIL"); sys.exit(0 if ok else 1)
