"""Task 3.1 smoke test (throwaway): closure and unread on fixtures/m1_demo/t4101."""

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, "tests/integration")
from contract_helpers import insert_contract  # noqa: E402
from opsmem.repository.store import OpsMemRepository  # noqa: E402

base = Path("fixtures/m1_demo/t4101")
for view in (1, 2):
    with tempfile.TemporaryDirectory() as d, OpsMemRepository(Path(d) / "s") as repo:
        summ = repo.load_topology_view(base / f"topology_view_{view}.json")
        print(f"view {view}:", summ.counts)
        for proc in (1, 2):
            pvs = [t for t in repo.counts().items() if t[0] == "ProcedureVersion"]
            # discover version ids from the loaded view
            db = repo._require_open()
            vers = sorted(r["id"] for r in db.execute("MATCH (v:ProcedureVersion) RETURN v.id AS id"))
        print(" versions:", vers)
        for pv in vers:
            t0 = time.perf_counter()
            cl = repo.closure(pv)
            dt = time.perf_counter() - t0
            print(f" {pv}: closure={len(cl)} ({dt*1000:.1f} ms) unread_no_contract={len(repo.unread(pv))}")
            if cl:
                e = max(cl, key=lambda x: len(x.path_nodes))
                print("   longest:", e.property_id, " > ".join(e.path_nodes), "|", ",".join(e.path_rels))
                insert_contract(repo, pv, f"{pv}-c", {f"{pv}-p": [cl[0].property_id]})
                un = repo.unread(pv)
                print(f"   with contract reading {cl[0].property_id}: unread={len(un)} excluded={cl[0].property_id not in un}")
        print(" unknown:", repo.closure("nope"), repo.unread("nope"))
