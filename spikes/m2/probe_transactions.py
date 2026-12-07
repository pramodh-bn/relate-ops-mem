"""Probe Relate explicit transactions (autocommit=False, commit/rollback) in a tmp store."""
import sys, tempfile, os
import relate
print("relate", getattr(relate, "__version__", "?"), "python", sys.version.split()[0])
d = tempfile.mkdtemp()
db = relate.connect(os.path.join(d, "s"))
def n(label): return db.execute(f"MATCH (n:{label}) RETURN count(n) AS n").single()["n"]
print("autocommit default:", db.autocommit)
db.execute("CREATE (:Base {id: 'b'})")
db.autocommit = False
db.execute("UNWIND $rows AS r CREATE (:Execution {id: r.id})", {"rows": [{"id": "e1"}]})
print("inside txn, Execution count:", n("Execution"))
db.rollback()
db.autocommit = True
print("after rollback, Execution count:", n("Execution"), "Base:", n("Base"))
db.autocommit = False
db.execute("CREATE (:Execution {id: 'e2'})")
db.commit()
db.autocommit = True
print("after commit, Execution count:", n("Execution"))
db.autocommit = False
db.execute("CREATE (:Execution {id: 'e3'})")
try:
    db.execute("THIS IS NOT CYPHER")
except Exception as e:
    print("error:", type(e).__name__)
db.rollback()
db.autocommit = True
print("after error+rollback, Execution count:", n("Execution"))
db.close()
# reopen to confirm durability of rollback
db = relate.connect(os.path.join(d, "s"))
print("reopened Execution count:", n("Execution"))
db.close()
