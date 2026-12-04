"""G6: exploratory check warns on unfamiliar values; removing history yields INSUFFICIENT, never FAMILIAR.
History removal is a real DETACH DELETE in Relate on copies of the persisted store.
Also a G3 negative control (missing edge) to show closure results depend on the graph."""
import copy, json, shutil, sys
from pathlib import Path

import detect
from repo import Repo

ROOT = Path(__file__).resolve().parents[2]
STORES = ROOT / "results" / "m0" / "stores"
SRC = STORES / "g2_dir"
res, ok = {}, True


def check(name, cond, detail):
    global ok
    ok &= bool(cond); res[name] = {"pass": bool(cond), **detail}
    print(("PASS " if cond else "FAIL ") + name, json.dumps(detail, sort_keys=True, default=str))


def clone(name):
    dst = STORES / name
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(SRC, dst)
    (dst / ".relate.writer").unlink(missing_ok=True)
    return str(dst)


def with_current(**kw):
    cur = copy.deepcopy(detect.baseline_current())
    for pid, v in kw.items():
        cur[pid.replace("__", ".")]["value"] = v
    return cur


def verdicts(out):
    return {p["property"]: p["verdict"] for p in out["properties"]}


# ---- full history (20 distinct successes) ----
r = Repo(clone("g6_full"))
base = detect.check(r, "A@v1", detect.baseline_current())
check("G6.baseline_all_familiar", base["summary"] == "FAMILIAR" and set(verdicts(base).values()) == {"FAMILIAR"}, {"summary": base["summary"]})
hi = detect.check(r, "A@v1", with_current(psu_shared__load_w=80.0))
check("G6.unfamiliar_80W_warns", verdicts(hi)["psu_shared.load_w"] == "UNFAMILIAR" and hi["summary"] == "UNFAMILIAR",
      {"load": [p for p in hi["properties"] if p["property"] == "psu_shared.load_w"][0]})
check("G6.warning_not_hidden_other_props_still_reported", len(hi["properties"]) == 7, {"n_props": len(hi["properties"])})
for v, want in [(15.0, "FAMILIAR"), (55.0, "FAMILIAR"), (55.01, "UNFAMILIAR"), (14.99, "UNFAMILIAR"), (90.0, "UNFAMILIAR")]:
    got = verdicts(detect.check(r, "A@v1", with_current(psu_shared__load_w=v)))["psu_shared.load_w"]
    check(f"G6.bounds_inclusive[{v}]", got == want, {"got": got, "want": want})
cat = verdicts(detect.check(r, "A@v1", with_current(cooling_a__mode="overdrive")))["cooling_a.mode"]
check("G6.unseen_category_overdrive_unfamiliar", cat == "UNFAMILIAR", {"got": cat})
cur = detect.baseline_current(); cur["psu_shared.load_w"]["value"] = None
miss = detect.check(r, "A@v1", cur)
check("G6.missing_current_unknown_precedence", verdicts(miss)["psu_shared.load_w"] == "UNKNOWN" and miss["summary"] == "UNKNOWN", {"summary": miss["summary"]})
r.close()

# ---- 19 distinct successes (delete one execution and its observations) ----
r = Repo(clone("g6_n19"))
r.db.execute("MATCH (e:Execution {id: 'A1-e010'})-[:HAS_OBSERVATION]->(o:Observation) DETACH DELETE o")
r.db.execute("MATCH (e:Execution {id: 'A1-e010'}) DETACH DELETE e")
n19 = detect.check(r, "A@v1", detect.baseline_current())
check("G6.n19_is_INSUFFICIENT_not_FAMILIAR", n19["summary"] == "INSUFFICIENT" and all(p["verdict"] == "INSUFFICIENT" and p["n"] == 19 for p in n19["properties"]),
      {"summary": n19["summary"], "verdicts": verdicts(n19)})
r.close()

# ---- all A@v1 history removed ----
r = Repo(clone("g6_nohist"))
r.db.execute("MATCH (:ProcedureVersion {id: 'A@v1'})-[:HAS_EXECUTION]->(e:Execution)-[:HAS_OBSERVATION]->(o:Observation) DETACH DELETE o")
r.db.execute("MATCH (:ProcedureVersion {id: 'A@v1'})-[:HAS_EXECUTION]->(e:Execution) DETACH DELETE e")
left = r.db.execute("MATCH (:ProcedureVersion {id: 'A@v1'})-[:HAS_EXECUTION]->(e) RETURN count(e) AS n").single()["n"]
nh = detect.check(r, "A@v1", detect.baseline_current())
check("G6.history_removed_executions_gone", left == 0, {"remaining_A1_executions": left})
check("G6.history_removed_is_INSUFFICIENT_never_FAMILIAR", nh["summary"] == "INSUFFICIENT" and "FAMILIAR" not in verdicts(nh).values() and all(p["n"] == 0 for p in nh["properties"]),
      {"summary": nh["summary"], "verdicts": verdicts(nh)})
nh_hi = detect.check(r, "A@v1", with_current(psu_shared__load_w=80.0))
check("G6.history_removed_80W_also_INSUFFICIENT", verdicts(nh_hi)["psu_shared.load_w"] == "INSUFFICIENT", {"got": verdicts(nh_hi)["psu_shared.load_w"]})
nv = detect.check(r, "A@v2", detect.baseline_current())
check("G6.new_version_no_inherited_history", all(p["verdict"] == "INSUFFICIENT" for p in nv["properties"]), {"summary": nv["summary"]})
r.close()

# ---- negative control: missing DEPENDS_ON edge silently shrinks closure (documented limitation) ----
r = Repo(clone("g6_missing_edge"))
before = {c["property"] for c in r.closure("A@v1")}
r.db.execute("MATCH (:Component {id: 'psu_shared'})-[d:DEPENDS_ON]->(:Component {id: 'grid_feed'}) DELETE d")
after = {c["property"] for c in r.closure("A@v1")}
check("G3.negative_control_missing_edge_drops_grid_feed", before - after == {"grid_feed.state"}, {"dropped": sorted(before - after)})
r.close()

(ROOT / "results" / "m0" / "g6_result.json").write_text(json.dumps(res, indent=2, default=str))
print("G6", "OK" if ok else "FAIL"); sys.exit(0 if ok else 1)
