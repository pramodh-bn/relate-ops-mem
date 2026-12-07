"""M2 Task 1.2: exploratory Cypher probe against a real Relate store.

Runs every construct listed in the design against a fresh temp store and
records the raw result or exact error. Nothing is assumed to work.
Usage: python spikes/m2/probe_cypher.py [out_dir]
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
import traceback
from pathlib import Path

import relate

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results/m2/probe")
RESULTS: list[dict] = []


def rows_of(res):
    out = []
    for r in res:
        try:
            out.append(dict(r))
        except Exception:
            try:
                out.append({k: r[k] for k in r.keys()})
            except Exception:
                out.append(repr(r))
    return out


def run(db, name, query, params=None, note=""):
    t0 = time.perf_counter()
    rec = {"name": name, "note": note, "query": query.strip(), "params": params}
    try:
        rec["rows"] = rows_of(db.execute(query, params or {}))
        rec["ok"] = True
    except Exception as e:  # record exact error
        rec["ok"] = False
        rec["error_type"] = f"{type(e).__module__}.{type(e).__name__}"
        rec["error"] = str(e)
    rec["elapsed_s"] = round(time.perf_counter() - t0, 6)
    RESULTS.append(rec)
    print(f"[{'OK ' if rec['ok'] else 'FAIL'}] {name}")
    if not rec["ok"]:
        print("      ", rec["error_type"], rec["error"])
    return rec


def seed(db):
    x = db.execute
    comps = [{"id": c} for c in ["ca", "cb", "cc", "cd", "cx"]]
    x("UNWIND $rows AS r CREATE (:Component {id: r.id})", {"rows": comps})
    props = [
        {"id": "ca.load", "type": "float", "unit": "W"},
        {"id": "cb.mode", "type": "category", "unit": None},
        {"id": "cc.temp", "type": "float", "unit": "C"},
        {"id": "cd.state", "type": "category", "unit": None},
        {"id": "cx.other", "type": "float", "unit": "W"},
    ]
    x("UNWIND $rows AS r CREATE (:Property {id: r.id, type: r.type, unit: r.unit})", {"rows": props})
    x("UNWIND $rows AS r MATCH (c:Component {id: r.c}), (p:Property {id: r.p}) CREATE (c)-[:HAS_PROPERTY]->(p)",
      {"rows": [{"c": p["id"].split(".")[0], "p": p["id"]} for p in props]})
    edges = [("ca", "cb"), ("ca", "cc"), ("cb", "cd"), ("cc", "cd")]  # diamond
    x("UNWIND $rows AS r MATCH (a:Component {id: r.a}), (b:Component {id: r.b}) CREATE (a)-[:DEPENDS_ON]->(b)",
      {"rows": [{"a": a, "b": b} for a, b in edges]})
    x("CREATE (:ProcedureVersion {id: 'pv1', procedure_id: 'p1', version: 'v1'})")
    x("CREATE (:ProcedureVersion {id: 'pv2', procedure_id: 'p1', version: 'v2'})")
    x("MATCH (pv:ProcedureVersion {id: 'pv1'}), (c:Component {id: 'ca'}) CREATE (pv)-[:ACTUATES]->(c)")
    x("MATCH (pv:ProcedureVersion {id: 'pv2'}), (c:Component {id: 'ca'}) CREATE (pv)-[:ACTUATES]->(c)")
    # executions: (id, pv, outcome, [(prop, value, type, unit)])
    execs = [
        ("e1", "pv1", "SUCCESS", [("ca.load", 10.0, "float", "W"), ("ca.load", 10.0, "float", "W"),
                                  ("cb.mode", "auto", "category", None)]),
        ("e2", "pv1", "SUCCESS", [("ca.load", 20.0, "float", "W"), ("cb.mode", "auto", "category", None)]),
        ("e3", "pv1", "SUCCESS", [("ca.load", 30.0, "float", "W"), ("ca.load", 31.0, "float", "W"),  # conflict
                                  ("cb.mode", "eco", "category", None)]),
        ("e4", "pv1", "SUCCESS", [("ca.load", None, "float", "W"), ("cb.mode", "eco", "category", None)]),  # null
        ("e5", "pv1", "FAILED", [("ca.load", 99.0, "float", "W")]),
        ("e6", "pv2", "SUCCESS", [("ca.load", 95.0, "float", "W")]),
        ("e7", "pv1", "SUCCESS", [("ca.load", 40.0, "float", "kW")]),  # unit mismatch group
    ]
    for eid, pv, outcome, obs in execs:
        x("MATCH (pv:ProcedureVersion {id: $pv}) CREATE (pv)-[:HAS_EXECUTION]->"
          "(:Execution {id: $id, outcome: $o, started_at: 'x', started_at_s: 1})",
          {"pv": pv, "id": eid, "o": outcome})
        rows = [{"oid": f"{eid}-o{k}", "prop": o[0], "value": o[1], "type": o[2], "unit": o[3]}
                for k, o in enumerate(obs)]
        x("UNWIND $rows AS r MATCH (e:Execution {id: $id}), (p:Property {id: r.prop}) "
          "CREATE (e)-[:HAS_OBSERVATION]->(o:Observation {id: r.oid, value: r.value, type: r.type, unit: r.unit, "
          "observed_at_s: 1, conflict: false})-[:OF_PROPERTY]->(p)", {"rows": rows, "id": eid})
    # contract nodes
    x("MATCH (pv:ProcedureVersion {id: 'pv1'}) CREATE (pv)-[:HAS_CONTRACT]->(:ContractVersion {id: 'cv1', version: 'c1'})")
    x("MATCH (cv:ContractVersion {id: 'cv1'}), (p:Property {id: 'ca.load'}) "
      "CREATE (cv)-[:REQUIRES]->(:Predicate {id: 'cv1-p0'})-[:READS]->(p)")


CLOSURE = """
MATCH p = (pv:ProcedureVersion {id: $pv})-[:ACTUATES]->(:Component)-[:DEPENDS_ON*0..50]->(c:Component)-[:HAS_PROPERTY]->(prop:Property)
WITH prop, p ORDER BY length(p), [n IN nodes(p) | n.id]
WITH prop, collect(p)[0] AS best
RETURN prop.id AS pid, prop.type AS type, prop.unit AS unit,
       [n IN nodes(best) | n.id] AS ids, [r IN relationships(best) | type(r)] AS rels
ORDER BY pid
"""

HISTORY = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_EXECUTION]->(e:Execution {outcome: 'SUCCESS'})
      -[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property)
WHERE p.id IN $pids AND o.value IS NOT NULL
WITH e, p, count(DISTINCT o.value) AS nv, collect(DISTINCT o.value) AS vals,
     collect(DISTINCT o.type) AS types, collect(DISTINCT o.unit) AS units
WHERE nv = 1 AND size(types) = 1 AND size(units) <= 1
WITH p.id AS pid, types[0] AS type, units[0] AS unit, e, vals[0] AS v
RETURN pid, type, unit, count(DISTINCT e) AS n_exec, count(v) AS n_obs,
       min(v) AS vmin, max(v) AS vmax, collect(DISTINCT v) AS seen, collect(DISTINCT e.id) AS evidence
ORDER BY pid, type, unit
"""

CONFLICT = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_EXECUTION]->(e:Execution {outcome: 'SUCCESS'})
      -[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property)
WHERE p.id IN $pids AND o.value IS NOT NULL
WITH e, p, count(DISTINCT o.value) AS nv
WHERE nv > 1
RETURN p.id AS pid, count(e) AS n_conflict
ORDER BY pid
"""

CONTRACT_READS = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_CONTRACT]->(:ContractVersion)-[:REQUIRES]->(:Predicate)-[:READS]->(prop:Property)
RETURN DISTINCT prop.id AS pid ORDER BY pid
"""

PIDS = ["ca.load", "cb.mode", "cc.temp", "cd.state"]


def main() -> int:
    t_start = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    print("relate version:", getattr(relate, "__version__", "?"))
    with tempfile.TemporaryDirectory() as tmp:
        store = str(Path(tmp) / "probe_store")
        db = relate.connect(store)
        seed(db)
        # 1 closure
        run(db, "closure_pv1", CLOSURE, {"pv": "pv1"}, "variable-length, ORDER BY ... collect(p)[0]")
        run(db, "closure_unknown_pv", CLOSURE, {"pv": "nope"}, "expect empty")
        # 2 history (full design query)
        run(db, "history_stats_pv1", HISTORY, {"pv": "pv1", "pids": PIDS},
            "WITH..WHERE after aggregation, size, list index, null unit grouping")
        run(db, "history_stats_pv2", HISTORY, {"pv": "pv2", "pids": PIDS})
        run(db, "conflict_count_pv1", CONFLICT, {"pv": "pv1", "pids": PIDS})
        run(db, "contract_reads_pv1", CONTRACT_READS, {"pv": "pv1"})
        # 3 individual constructs
        run(db, "c_with_where_after_agg",
            "MATCH (e:Execution)-[:HAS_OBSERVATION]->(o:Observation) WITH e, count(o) AS n WHERE n > 1 RETURN e.id AS id, n ORDER BY id")
        run(db, "c_size", "MATCH (e:Execution) WITH collect(e.id) AS ids RETURN size(ids) AS n")
        run(db, "c_list_index", "MATCH (e:Execution) WITH collect(e.id) AS ids RETURN ids[0] AS first_id, size(ids) AS n",
            note="collect order not guaranteed; checks syntax only")
        run(db, "c_list_index_empty",
            "MATCH (e:Execution {id: 'none'}) WITH collect(e.id) AS ids RETURN ids[0] AS first_id")
        run(db, "c_not_in", "MATCH (e:Execution) WHERE NOT e.id IN $xs RETURN e.id AS id ORDER BY id", {"xs": ["e1", "e2"]})
        run(db, "c_count_distinct", "MATCH (o:Observation) RETURN count(DISTINCT o.value) AS n, count(o) AS m")
        run(db, "c_min_max_num", "MATCH (o:Observation {type: 'float'}) WHERE o.value IS NOT NULL RETURN min(o.value) AS lo, max(o.value) AS hi")
        run(db, "c_min_max_str", "MATCH (o:Observation {type: 'category'}) RETURN min(o.value) AS lo, max(o.value) AS hi")
        run(db, "c_collect_distinct", "MATCH (o:Observation {type: 'category'}) RETURN collect(DISTINCT o.value) AS vals")
        run(db, "c_unwind_create", "UNWIND $rows AS r CREATE (:Tmp {id: r.id, v: r.v})",
            {"rows": [{"id": "t1", "v": 1}, {"id": "t2", "v": None}]})
        run(db, "c_unwind_readback", "MATCH (t:Tmp) RETURN t.id AS id, t.v AS v ORDER BY id")
        run(db, "c_null_unit_group",
            "MATCH (o:Observation) WHERE o.value IS NOT NULL RETURN o.type AS type, o.unit AS unit, count(o) AS n ORDER BY type, unit",
            note="null unit as grouping key")
        run(db, "c_collect_distinct_null_unit",
            "MATCH (o:Observation {type: 'category'}) WITH collect(DISTINCT o.unit) AS u RETURN u, size(u) AS n")
        run(db, "c_bool_vs_int_distinct",
            "UNWIND [true, 1, 1.0, 'x'] AS v RETURN collect(DISTINCT v) AS vals, count(DISTINCT v) AS n",
            note="mixed-kind distinctness")
        run(db, "c_mixed_minmax", "UNWIND [1, 2.5, 10] AS v RETURN min(v) AS lo, max(v) AS hi")
        run(db, "c_closure_order_tiebreak",
            "MATCH p=(:Component {id:'ca'})-[:DEPENDS_ON*0..50]->(c:Component {id:'cd'}) "
            "WITH p ORDER BY length(p), [n IN nodes(p) | n.id] RETURN [n IN nodes(p) | n.id] AS ids",
            note="diamond: expect ca,cb,cd first")
        run(db, "c_unread_scoped_ok", CONTRACT_READS, {"pv": "pv2"}, "pv2 has no contract: expect empty")
        # fallback pieces (only informative; recorded whether needed or not)
        run(db, "fb_conflict_pairs",
            "MATCH (:ProcedureVersion {id: $pv})-[:HAS_EXECUTION]->(e:Execution {outcome:'SUCCESS'})-[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property) "
            "WHERE p.id IN $pids AND o.value IS NOT NULL "
            "WITH e, p, count(DISTINCT o.value) AS nv WHERE nv > 1 RETURN e.id + '|' + p.id AS pair ORDER BY pair",
            {"pv": "pv1", "pids": PIDS})
        db.close()

    # :memory:
    try:
        mdb = relate.connect(":memory:")
        run(mdb, "mem_create", "CREATE (:A {id: 'x'})")
        run(mdb, "mem_read", "MATCH (a:A) RETURN a.id AS id")
        mdb.close()
        mem2 = relate.connect(":memory:")
        run(mem2, "mem_second_instance_isolated", "MATCH (a:A) RETURN count(a) AS n",
            note="expect 0: separate in-memory stores")
        mem2.close()
    except Exception as e:
        RESULTS.append({"name": "connect_memory", "ok": False, "error_type": type(e).__name__,
                        "error": str(e), "trace": traceback.format_exc()})
        print("[FAIL] connect(':memory:')", e)

    elapsed = round(time.perf_counter() - t_start, 3)
    summary = {"relate_version": getattr(relate, "__version__", None),
               "python": sys.version, "elapsed_s": elapsed,
               "ok": sum(1 for r in RESULTS if r.get("ok")),
               "failed": [r["name"] for r in RESULTS if not r.get("ok")],
               "results": RESULTS}
    (OUT / "probe_results.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print(f"done: {summary['ok']} ok, {len(summary['failed'])} failed, {elapsed}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
