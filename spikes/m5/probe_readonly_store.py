"""M5 spike: can a store built by `seed` be reopened read-only and assessed?

Run from the repository root:  $env:PYTHONPATH="src"; python spikes/m5/probe_readonly_store.py
Reads the two fixtures/m1 sources directly (the bundle copies are byte-identical).
Prints only repository-relative names; the temporary path is redacted.
"""
from __future__ import annotations

import json
import sys
import tempfile
import traceback
from pathlib import Path

from opsmem.contracts.io import read_contract_fixture, to_record
from opsmem.detector.detector import FamiliarityDetector
from opsmem.gateway import demo
from opsmem.gateway.assess import Gateway
from opsmem.repository.store import OpsMemRepository

ROOT = Path.cwd()
PV = "t4101-procedure_1-v1"
VIEW = ROOT / "fixtures/m1/t4101/topology_view_2.json"
HIST = ROOT / "fixtures/m1/t4101/history_procedure_1.json"
CONTRACTS = [
    ROOT / "fixtures/m4/contracts/t4101-procedure_1-v1.contract_r1.json",
    ROOT / "fixtures/m4/contracts/t4101-procedure_1-v1.contract_r2.json",
]
STATE = ROOT / "fixtures/m4/demo/states/familiar_success.json"


def step(name: str, fn):
    try:
        value = fn()
        print(f"{name}: OK {value!r}"[:300])
        return True, value
    except Exception as exc:  # recorded, not hidden
        print(f"{name}: FAILED {type(exc).__name__}: {exc}"[:300])
        return False, None


def main() -> int:
    failures = 0
    with tempfile.TemporaryDirectory() as td:
        store = Path(td) / "store"
        with OpsMemRepository(store) as repo:
            repo.load_topology_view(VIEW)
            repo.load_history(HIST)
            wanted = None
            for fx in CONTRACTS:
                rev = read_contract_fixture(fx)
                repo.add_contract_version(to_record(rev))
                if rev.revision == 2:
                    wanted = rev.contract_version_id
            written = repo.counts()
        kind = "directory" if store.is_dir() else "file" if store.is_file() else "missing"
        print(f"store path kind: {kind}")
        print(f"counts after writer close: {written}")

        try:
            repo = OpsMemRepository(store, read_only=True)
        except Exception as exc:
            print(f"read-only open: FAILED {type(exc).__name__}: {exc}")
            traceback.print_exc(file=sys.stdout)
            print("DEVIATION D-M5-1: fallback = writable open, no writes, counts compared")
            return 1
        print("read-only open: OK")
        with repo:
            ok, _ = step("has_procedure_version", lambda: repo.has_procedure_version(PV))
            failures += not ok
            ok, clos = step("closure", lambda: repo.closure(PV))
            failures += not ok
            ids = [getattr(c, "property_id", None) for c in clos] if ok else []
            print(f"closure size: {len(ids)}")
            ok, cv = step("contract_versions", lambda: [(r.revision, r.contract_version_id) for r in repo.contract_versions(PV)])
            failures += not ok
            ok, _ = step("unread", lambda: repo.unread(PV))
            failures += not ok
            ok, hs = step("history_stats", lambda: type(repo.history_stats(PV, ids)).__name__)
            failures += not ok
            ok, c1 = step("counts", repo.counts)
            failures += not ok
            print(f"counts equal to writer counts: {c1 == written}")
            failures += c1 != written

            state = json.loads(STATE.read_text(encoding="utf-8"))["states"][0]
            request = demo._request(state)
            before = repo.counts()
            a = Gateway(repo, FamiliarityDetector(repo)).assess(request, contract_version_id=wanted)
            print(f"Gateway.assess disposition: {a.disposition.name} error: {a.error!r}")
            print(f"counts unchanged by assess: {repo.counts() == before}")
            failures += a.disposition.name != "ELIGIBLE" or a.error is not None or repo.counts() != before

            # Write attempt on the read-only handle must not succeed.
            try:
                repo.load_history(HIST)
                print("write attempt on read-only handle: ACCEPTED (unexpected)")
                failures += 1
            except Exception as exc:
                print(f"write attempt on read-only handle: rejected {type(exc).__name__}")
    print(f"probe result: {'read-only open works' if not failures else 'PROBLEMS: ' + str(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
