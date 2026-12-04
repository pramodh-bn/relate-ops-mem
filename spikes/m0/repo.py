"""M0 spike repository over the real Relate engine (relate-db, `import relate`).

Exploratory only. All traversal and aggregation run inside Relate; Python
does only parameter binding, the documented set difference for unread(), and
sorting of already-aggregated rows.
"""
import relate

import fixture as fx

CLOSURE_Q = """
MATCH p = (pv:ProcedureVersion {id: $pv})-[:ACTUATES]->(:Component)-[:DEPENDS_ON*0..50]->(c:Component)-[:HAS_PROPERTY]->(prop:Property)
WITH prop, p ORDER BY length(p), [n IN nodes(p) | n.id]
WITH prop, collect(p)[0] AS best
RETURN prop.id AS pid, [n IN nodes(best) | n.id] AS ids, [r IN relationships(best) | type(r)] AS rels
ORDER BY pid
"""

READS_Q = """
MATCH (pv:ProcedureVersion {id: $pv})-[:HAS_CONTRACT]->(cv:ContractVersion {version: $cver})-[:REQUIRES]->(:Predicate)-[:READS]->(prop:Property)
RETURN DISTINCT prop.id AS pid ORDER BY pid
"""

HISTORY_Q = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_EXECUTION]->(e:Execution {outcome: 'success'})-[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property)
WHERE p.id IN $pids AND o.value IS NOT NULL
RETURN p.id AS pid, o.type AS type, o.unit AS unit,
       count(DISTINCT e) AS n_exec, count(o) AS n_obs,
       min(o.value) AS vmin, max(o.value) AS vmax,
       collect(DISTINCT o.value) AS seen, collect(DISTINCT e.id) AS evidence
ORDER BY pid, type, unit
"""


class Repo:
    def __init__(self, path, read_only=False):
        self.path = path
        self.db = relate.connect(path, read_only=True) if read_only else relate.connect(path)

    def close(self):
        self.db.close()

    # -- write side ------------------------------------------------------
    def seed(self, executions=None):
        x = self.db.execute
        props = [{"id": pid, "type": t, "unit": u} for c in fx.COMPONENTS.values() for pid, t, u in c]
        comps = [{"id": c} for c in fx.COMPONENTS]
        x("UNWIND $rows AS r CREATE (:Component {id: r.id})", {"rows": comps})
        x("UNWIND $rows AS r CREATE (:Property {id: r.id, type: r.type, unit: r.unit})", {"rows": props})
        x("UNWIND $rows AS r MATCH (c:Component {id: r.c}), (p:Property {id: r.p}) CREATE (c)-[:HAS_PROPERTY]->(p)",
          {"rows": [{"c": c, "p": pid} for c, ps in fx.COMPONENTS.items() for pid, _, _ in ps]})
        x("UNWIND $rows AS r MATCH (a:Component {id: r.a}), (b:Component {id: r.b}) CREATE (a)-[:DEPENDS_ON]->(b)",
          {"rows": [{"a": a, "b": b} for a, b in fx.DEPENDS_ON]})
        x("UNWIND $rows AS r CREATE (:ProcedureVersion {id: r.id, procedure_id: r.pid, version: r.v})",
          {"rows": [{"id": i, "pid": p, "v": v} for i, p, v, _ in fx.PROCEDURES]})
        x("UNWIND $rows AS r MATCH (pv:ProcedureVersion {id: r.pv}), (c:Component {id: r.c}) CREATE (pv)-[:ACTUATES]->(c)",
          {"rows": [{"pv": i, "c": c} for i, _, _, cs in fx.PROCEDURES for c in cs]})
        for cid, pv, ver, reads in fx.CONTRACTS:
            x("MATCH (pv:ProcedureVersion {id: $pv}) CREATE (pv)-[:HAS_CONTRACT]->(:ContractVersion {id: $cid, version: $ver})",
              {"pv": pv, "cid": cid, "ver": ver})
            for k, pid in enumerate(reads):
                x("MATCH (cv:ContractVersion {id: $cid}), (p:Property {id: $pid}) "
                  "CREATE (cv)-[:REQUIRES]->(:Predicate {id: $prid})-[:READS]->(p)",
                  {"cid": cid, "pid": pid, "prid": f"{cid}-p{k}"})
        for e in (executions if executions is not None else fx.build_executions()):
            self.record_execution(e)

    def record_execution(self, e):
        """One transaction-per-statement spike version of record_execution(record)."""
        self.db.execute("MATCH (pv:ProcedureVersion {id: $pv}) "
                        "CREATE (pv)-[:HAS_EXECUTION]->(:Execution {id: $id, outcome: $outcome, started_at: $t})",
                        {"pv": e["pv"], "id": e["id"], "outcome": e["outcome"], "t": e["started_at"]})
        rows = [{"oid": f"{e['id']}-o{k}", "prop": o["prop"], "value": o["value"], "type": o["type"],
                 "unit": o["unit"], "at": o["observed_at"], "sv": o["state_version"]}
                for k, o in enumerate(e["obs"])]
        self.db.execute(
            "UNWIND $rows AS r MATCH (e:Execution {id: $id}), (p:Property {id: r.prop}) "
            "CREATE (e)-[:HAS_OBSERVATION]->(o:Observation {id: r.oid, value: r.value, type: r.type, unit: r.unit, "
            "observed_at: r.at, state_version: r.sv})-[:OF_PROPERTY]->(p)",
            {"rows": rows, "id": e["id"]})

    # -- read side -------------------------------------------------------
    def counts(self):
        out = {}
        for label in ["ProcedureVersion", "Component", "Property", "Execution", "Observation",
                      "ContractVersion", "Predicate"]:
            out[label] = self.db.execute(f"MATCH (n:{label}) RETURN count(n) AS n").single()["n"]
        out["rel_total"] = self.db.execute("MATCH ()-[r]->() RETURN count(r) AS n").single()["n"]
        return out

    def ids(self, label):
        return sorted(r["id"] for r in self.db.execute(f"MATCH (n:{label}) RETURN n.id AS id"))

    def closure(self, pv):
        return [{"property": r["pid"], "path_nodes": list(r["ids"]), "path_rels": list(r["rels"])}
                for r in self.db.execute(CLOSURE_Q, {"pv": pv})]

    def contract_reads(self, pv, cver):
        return [r["pid"] for r in self.db.execute(READS_Q, {"pv": pv, "cver": cver})]

    def unread(self, pv, cver):
        """closure minus contract reads: two scoped Relate queries + Python set difference (permitted by ARCHITECTURE)."""
        clos = {c["property"] for c in self.closure(pv)}
        return sorted(clos - set(self.contract_reads(pv, cver)))

    def history_stats(self, pv, pids):
        out = {}
        for r in self.db.execute(HISTORY_Q, {"pv": pv, "pids": list(pids)}):
            out.setdefault(r["pid"], []).append({
                "type": r["type"], "unit": r["unit"], "n_exec": r["n_exec"], "n_obs": r["n_obs"],
                "min": r["vmin"], "max": r["vmax"], "seen": sorted(r["seen"]), "evidence": sorted(r["evidence"])})
        return out
