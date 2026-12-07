"""M4 Task 2.1: Cypher probe for contract persistence against a real Relate store.

Runs every planned construct against fresh stores (persistent tmp dir, reopened,
and in-memory) and records the raw result or exact error. Nothing is assumed.
Usage: python spikes/m4/probe_contract_cypher.py [out_dir]
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

import relate

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results/m4/probe")
RESULTS: list[dict] = []

Q_VERSIONS = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_CONTRACT]->(c:ContractVersion)
RETURN c.id AS id, c.revision AS revision, c.supersedes AS supersedes,
       c.content_hash AS hash, c.provenance_json AS prov ORDER BY revision
"""
Q_PREDICATES = """
MATCH (:ContractVersion {id: $cv})-[:REQUIRES]->(p:Predicate)
RETURN p.id AS id, p.kind AS kind, p.spec_json AS spec, p.ordinal AS ordinal ORDER BY ordinal
"""
Q_PRED_READS = """
MATCH (:ContractVersion {id: $cv})-[:REQUIRES]->(p:Predicate)-[:READS]->(prop:Property)
RETURN p.id AS pid, prop.id AS prop ORDER BY pid, prop
"""
Q_READS_ONE = """
MATCH (:ContractVersion {id: $cv})-[:REQUIRES]->(:Predicate)-[:READS]->(prop:Property)
RETURN DISTINCT prop.id AS pid ORDER BY pid
"""
# Existing M2 query, must also work on nodes written with the new schema.
Q_READS_PV = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_CONTRACT]->(:ContractVersion)-[:REQUIRES]->(:Predicate)-[:READS]->(prop:Property)
RETURN DISTINCT prop.id AS pid ORDER BY pid
"""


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


def run(db, name, query, params=None, note="", expect=None):
    t0 = time.perf_counter()
    rec = {"name": name, "note": note, "query": query.strip(), "params": params}
    try:
        rec["rows"] = rows_of(db.execute(query, params or {}))
        rec["ok"] = True
    except Exception as e:
        rec["ok"] = False
        rec["error_type"] = f"{type(e).__module__}.{type(e).__name__}"
        rec["error"] = str(e)
    rec["elapsed_s"] = round(time.perf_counter() - t0, 6)
    if expect is not None:
        rec["expected"] = expect
        rec["matches_expected"] = bool(rec["ok"] and rec["rows"] == expect)
    RESULTS.append(rec)
    flag = "OK  " if rec["ok"] else "FAIL"
    if expect is not None:
        flag += " match" if rec["matches_expected"] else " MISMATCH"
    print(f"[{flag}] {name}")
    if not rec["ok"]:
        print("      ", rec["error_type"], rec["error"])
    elif expect is not None and not rec["matches_expected"]:
        print("       got:", rec["rows"])
    return rec


def seed_base(db):
    x = db.execute
    x("UNWIND $rows AS r CREATE (:Component {id: r.id})", {"rows": [{"id": "ca"}, {"id": "cb"}]})
    props = [
        {"id": "ca.avail", "type": "bool", "unit": None},
        {"id": "ca.cap", "type": "float", "unit": "W"},
        {"id": "cb.load", "type": "float", "unit": "W"},
        {"id": "cb.other", "type": "float", "unit": "W"},
    ]
    x("UNWIND $rows AS r CREATE (:Property {id: r.id, type: r.type, unit: r.unit})", {"rows": props})
    x("CREATE (:ProcedureVersion {id: 'pv1', procedure_id: 'p1', version: 'v1'})")
    x("CREATE (:ProcedureVersion {id: 'pv2', procedure_id: 'p1', version: 'v2'})")


def write_contracts(db):
    """Insert r3, r1, r2 in that order (reverse of revision order) to test ORDER BY."""
    x = db.execute
    cvs = [
        {"id": "pv1-contract-r3", "rev": 3, "sup": "pv1-contract-r2", "hash": "h3", "prov": '{"a":"3"}'},
        {"id": "pv1-contract-r1", "rev": 1, "sup": None, "hash": "h1", "prov": '{"a":"1"}'},
        {"id": "pv1-contract-r2", "rev": 2, "sup": "pv1-contract-r1", "hash": "h2", "prov": '{"a":"2"}'},
    ]
    x("UNWIND $rows AS r MATCH (pv:ProcedureVersion {id: 'pv1'}) "
      "CREATE (pv)-[:HAS_CONTRACT]->(:ContractVersion {id: r.id, revision: r.rev, supersedes: r.sup, "
      "content_hash: r.hash, provenance_json: r.prov})", {"rows": cvs})
    spec1 = '{"kind":"bool_equals","predicate_id":"pv1-contract-r2-pr01","property_id":"ca.avail","required":true}'
    spec2 = ('{"kind":"linear_ge","predicate_id":"pv1-contract-r2-pr02","terms":[["ca.cap",1],["cb.load",-1]],'
             '"threshold":45,"unit":"W"}')
    preds = [  # inserted out of ordinal order on purpose
        {"cv": "pv1-contract-r2", "id": "pv1-contract-r2-pr02", "kind": "linear_ge", "spec": spec2, "ord": 2,
         "reads": ["ca.cap", "cb.load"]},
        {"cv": "pv1-contract-r2", "id": "pv1-contract-r2-pr01", "kind": "bool_equals", "spec": spec1, "ord": 1,
         "reads": ["ca.avail"]},
        {"cv": "pv1-contract-r1", "id": "pv1-contract-r1-pr01", "kind": "bool_equals", "spec": spec1, "ord": 1,
         "reads": ["ca.avail"]},
    ]
    x("UNWIND $rows AS r MATCH (c:ContractVersion {id: r.cv}) "
      "CREATE (c)-[:REQUIRES]->(:Predicate {id: r.id, kind: r.kind, spec_json: r.spec, ordinal: r.ord})",
      {"rows": preds})
    reads = [{"p": p["id"], "prop": prop} for p in preds for prop in p["reads"]]
    x("UNWIND $rows AS r MATCH (p:Predicate {id: r.p}), (prop:Property {id: r.prop}) "
      "CREATE (p)-[:READS]->(prop)", {"rows": reads})


def query_battery(db, tag, pv2_committed=False):
    R2 = "pv1-contract-r2"
    run(db, f"{tag}:contract_versions pv1 (inserted r3,r1,r2)", Q_VERSIONS, {"pv": "pv1"},
        note="ORDER BY integer alias; revision 1 supersedes null; expect 1,2,3",
        expect=[
            {"id": "pv1-contract-r1", "revision": 1, "supersedes": None, "hash": "h1", "prov": '{"a":"1"}'},
            {"id": "pv1-contract-r2", "revision": 2, "supersedes": "pv1-contract-r1", "hash": "h2", "prov": '{"a":"2"}'},
            {"id": "pv1-contract-r3", "revision": 3, "supersedes": "pv1-contract-r2", "hash": "h3", "prov": '{"a":"3"}'},
        ])
    run(db, f"{tag}:contract_versions unknown pv", Q_VERSIONS, {"pv": "nope"}, expect=[])
    run(db, f"{tag}:contract_versions pv2", Q_VERSIONS, {"pv": "pv2"},
        expect=[{"id": "pv2-contract-r1", "revision": 1, "supersedes": None, "hash": "x", "prov": "{}"}] if pv2_committed else [])
    spec1 = '{"kind":"bool_equals","predicate_id":"pv1-contract-r2-pr01","property_id":"ca.avail","required":true}'
    spec2 = ('{"kind":"linear_ge","predicate_id":"pv1-contract-r2-pr02","terms":[["ca.cap",1],["cb.load",-1]],'
             '"threshold":45,"unit":"W"}')
    run(db, f"{tag}:contract_predicates r2 (inserted ordinal 2,1)", Q_PREDICATES, {"cv": R2},
        note="ORDER BY integer ordinal; spec_json string round trip incl. quotes, brackets, negative number",
        expect=[
            {"id": "pv1-contract-r2-pr01", "kind": "bool_equals", "spec": spec1, "ordinal": 1},
            {"id": "pv1-contract-r2-pr02", "kind": "linear_ge", "spec": spec2, "ordinal": 2},
        ])
    run(db, f"{tag}:contract_predicates unknown", Q_PREDICATES, {"cv": "nope"}, expect=[])
    run(db, f"{tag}:predicate_reads r2", Q_PRED_READS, {"cv": R2},
        expect=[
            {"pid": "pv1-contract-r2-pr01", "prop": "ca.avail"},
            {"pid": "pv1-contract-r2-pr02", "prop": "ca.cap"},
            {"pid": "pv1-contract-r2-pr02", "prop": "cb.load"},
        ])
    run(db, f"{tag}:contract_reads_one r2", Q_READS_ONE, {"cv": R2},
        expect=[{"pid": "ca.avail"}, {"pid": "ca.cap"}, {"pid": "cb.load"}])
    run(db, f"{tag}:contract_reads_one r1", Q_READS_ONE, {"cv": "pv1-contract-r1"},
        expect=[{"pid": "ca.avail"}])
    run(db, f"{tag}:contract_reads_one r3 (no predicates)", Q_READS_ONE, {"cv": "pv1-contract-r3"}, expect=[])
    run(db, f"{tag}:contract_reads_one unknown", Q_READS_ONE, {"cv": "nope"}, expect=[])
    run(db, f"{tag}:existing M2 CONTRACT_READS pv1 (all revisions)", Q_READS_PV, {"pv": "pv1"},
        expect=[{"pid": "ca.avail"}, {"pid": "ca.cap"}, {"pid": "cb.load"}])
    run(db, f"{tag}:existing M2 CONTRACT_READS pv2", Q_READS_PV, {"pv": "pv2"}, expect=[])
    # Property type fidelity: int stays int, null stays null (not string 'None')
    run(db, f"{tag}:type check", "MATCH (c:ContractVersion) RETURN c.id AS id, c.revision AS rev, "
        "c.supersedes IS NULL AS sup_null ORDER BY rev",
        note="IS NULL on stored null property",
        expect=([{"id": "pv1-contract-r1", "rev": 1, "sup_null": True}]
                + ([{"id": "pv2-contract-r1", "rev": 1, "sup_null": True}] if pv2_committed else [])
                + [{"id": "pv1-contract-r2", "rev": 2, "sup_null": False},
                   {"id": "pv1-contract-r3", "rev": 3, "sup_null": False}]))
    run(db, f"{tag}:revision python type", "MATCH (c:ContractVersion {id: 'pv1-contract-r2'}) RETURN c.revision AS rev",
        expect=[{"rev": 2}])
    # Existence/validation helpers planned for add_contract_version
    run(db, f"{tag}:existing ContractVersion ids", "MATCH (n:ContractVersion) WHERE n.id IN $ids RETURN n.id AS id ORDER BY id",
        {"ids": ["pv1-contract-r1", "zzz"]}, expect=[{"id": "pv1-contract-r1"}])
    run(db, f"{tag}:existing Predicate ids", "MATCH (n:Predicate) WHERE n.id IN $ids RETURN n.id AS id ORDER BY id",
        {"ids": ["pv1-contract-r2-pr01", "zzz"]}, expect=[{"id": "pv1-contract-r2-pr01"}])
    run(db, f"{tag}:count rels HAS_CONTRACT/REQUIRES/READS",
        "MATCH ()-[r]->() WHERE type(r) IN ['HAS_CONTRACT','REQUIRES','READS'] RETURN type(r) AS t, count(r) AS n ORDER BY t",
        expect=[{"t": "HAS_CONTRACT", "n": 4 if pv2_committed else 3}, {"t": "READS", "n": 4}, {"t": "REQUIRES", "n": 3}])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="m4probe_"))
    store = tmp / "store"
    try:
        print(f"relate-db {getattr(relate, '__version__', '?')}  store={store}")
        # 1. persistent store
        db = relate.connect(str(store))
        seed_base(db)
        write_contracts(db)
        query_battery(db, "persistent")
        # transaction: rollback of a contract write leaves nothing (relied on by add_contract_version)
        db.autocommit = False
        db.execute("MATCH (pv:ProcedureVersion {id: 'pv2'}) CREATE (pv)-[:HAS_CONTRACT]->"
                   "(:ContractVersion {id: 'pv2-contract-r1', revision: 1, supersedes: $s, content_hash: 'x', provenance_json: '{}'})",
                   {"s": None})
        run(db, "persistent:in-txn visible before rollback", Q_VERSIONS, {"pv": "pv2"})
        db.rollback()
        db.autocommit = True
        run(db, "persistent:after rollback", Q_VERSIONS, {"pv": "pv2"}, expect=[])
        # committed transaction
        db.autocommit = False
        db.execute("MATCH (pv:ProcedureVersion {id: 'pv2'}) CREATE (pv)-[:HAS_CONTRACT]->"
                   "(:ContractVersion {id: 'pv2-contract-r1', revision: 1, supersedes: $s, content_hash: 'x', provenance_json: '{}'})",
                   {"s": None})
        db.commit()
        db.autocommit = True
        run(db, "persistent:after commit", Q_VERSIONS, {"pv": "pv2"},
            expect=[{"id": "pv2-contract-r1", "revision": 1, "supersedes": None, "hash": "x", "prov": "{}"}])
        db.close()
        # 2. reopen the same store
        db = relate.connect(str(store))
        query_battery(db, "reopened", pv2_committed=True)
        run(db, "reopened:pv2 contract persisted", Q_VERSIONS, {"pv": "pv2"},
            expect=[{"id": "pv2-contract-r1", "revision": 1, "supersedes": None, "hash": "x", "prov": "{}"}])
        db.close()
        # 3. in-memory store
        mem = relate.connect(":memory:")
        seed_base(mem)
        write_contracts(mem)
        query_battery(mem, "memory")
        mem.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    n = len(RESULTS)
    failed = [r for r in RESULTS if not r["ok"]]
    mism = [r for r in RESULTS if r["ok"] and r.get("matches_expected") is False]
    summary = {"relate_version": getattr(relate, "__version__", None), "statements": n,
               "raised": len(failed), "mismatches": len(mism),
               "failed_names": [r["name"] for r in failed], "mismatch_names": [r["name"] for r in mism]}
    (OUT / "probe_results.json").write_text(json.dumps({"summary": summary, "results": RESULTS}, indent=2, default=str),
                                            encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2))
    return 0 if not failed and not mism else 1


if __name__ == "__main__":
    sys.exit(main())
