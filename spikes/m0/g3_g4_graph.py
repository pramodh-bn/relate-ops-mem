"""G3 closure + explanation path, G4 unread, against a persistent store seeded in a separate process
(re-uses the G2 directory store; reopened read-only here to avoid writes)."""
import json, sys
from pathlib import Path

import fixture as fx
from repo import Repo

ROOT = Path(__file__).resolve().parents[2]
store = ROOT / "results" / "m0" / "stores" / "g2_dir"
r = Repo(str(store), read_only=True)
res, ok = {}, True


def check(name, cond, detail):
    global ok
    ok &= bool(cond); res[name] = {"pass": bool(cond), **detail}
    print(("PASS " if cond else "FAIL ") + name, json.dumps(detail, sort_keys=True, default=sorted))


clA = r.closure("A@v1"); setA = {c["property"] for c in clA}
check("G3.closure_A_v1_equals_hand", setA == fx.HAND["closure_A_v1"], {"got": sorted(setA), "want": sorted(fx.HAND["closure_A_v1"])})
check("G3.unrelated_excluded", not (setA & fx.HAND["excluded_from_A_v1"]), {"leaked": sorted(setA & fx.HAND["excluded_from_A_v1"])})
pathmap = {c["property"]: c["path_nodes"] for c in clA}
for prop, want in fx.HAND["paths_A_v1"].items():
    check(f"G3.path[{prop}]", pathmap.get(prop) == want, {"got": pathmap.get(prop), "want": want})
rel_ok = {c["property"]: c["path_rels"] for c in clA}["grid_feed.state"] == ["ACTUATES", "DEPENDS_ON", "DEPENDS_ON", "HAS_PROPERTY"]
check("G3.path_relationship_types[grid_feed.state]", rel_ok, {"got": {c["property"]: c["path_rels"] for c in clA}["grid_feed.state"]})
clB = {c["property"] for c in r.closure("B@v1")}
check("G3.closure_B_v1_equals_hand", clB == fx.HAND["closure_B_v1"], {"got": sorted(clB), "want": sorted(fx.HAND["closure_B_v1"])})
check("G3.multi_hop_depth_ge_2_DEPENDS_ON", any(c["path_rels"].count("DEPENDS_ON") >= 2 for c in clA), {})
check("G3.closure_unknown_procedure_empty", r.closure("NOPE@v9") == [], {})

reads = r.contract_reads("A@v1", 1)
check("G4.contract_reads_A_v1", set(reads) == {"cooling_a.availability", "cooling_a.maintenance", "cooling_a.permission"}, {"got": reads})
un = set(r.unread("A@v1", 1))
check("G4.unread_A_v1_equals_hand", un == fx.HAND["unread_A_v1"], {"got": sorted(un), "want": sorted(fx.HAND["unread_A_v1"])})
unB = set(r.unread("B@v1", 1))
check("G4.unread_B_v1_equals_hand", unB == fx.HAND["unread_B_v1"], {"got": sorted(unB), "want": sorted(fx.HAND["unread_B_v1"])})
r.close()
(ROOT / "results" / "m0" / "g3_g4_result.json").write_text(json.dumps(res, indent=2, default=sorted))
print("G3/G4", "OK" if ok else "FAIL"); sys.exit(0 if ok else 1)
