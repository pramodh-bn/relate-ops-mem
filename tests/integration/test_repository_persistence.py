"""Cross-process persistence and lock tests on a real Relate store.

A writer process loads fixtures, records one extra execution and closes. A
separate reader process reopens the path and prints JSON. The parent compares
that JSON with expectations it computes from the fixture files with plain
Python (independent traversal and statistics), and with an in-process reload
of the same files. Only detector-visible fixtures are read.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest

from opsmem.repository.errors import RepositoryError, StoreLockedError
from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
T4101 = ROOT / "fixtures" / "m1" / "t4101"
VIEW = T4101 / "topology_view_1.json"
HISTORY = T4101 / "history_procedure_1.json"
VERSION = "t4101-procedure_1-v1"
EXTRA_ID = "t4101-procedure_1-extra-x9999"
EXTRA_TIME = "2026-02-01T00:00:00Z"
EXTRA_OBS_TIME = "2026-01-31T23:59:55Z"
EXTRA_VALUE = 123456.5

_WRITER = r"""
import json, sys
from opsmem.repository.records import ExecutionRecord, ObservationRecord
from opsmem.repository.store import OpsMemRepository
store, view, hist, version, prop, ptype, punit, eid, etime, otime, value = sys.argv[1:12]
with OpsMemRepository(store) as repo:
    repo.load_topology_view(view)
    repo.load_history(hist)
    repo.record_execution(ExecutionRecord(
        eid, version, "SUCCESS", etime,
        (ObservationRecord(prop, float(value), ptype, punit or None, otime, False),)))
print(json.dumps({"closed": True}))
"""

_READER = r"""
import json, sys
from opsmem.repository.store import OpsMemRepository
store, version, mode = sys.argv[1:4]
repo = OpsMemRepository(store, read_only=(mode == "ro"))
try:
    closure = repo.closure(version)
    pids = [e.property_id for e in closure]
    stats = repo.history_stats(version, pids)
    meta = repo.property_meta(pids)
    out = {
        "counts": repo.counts(),
        "has_version": repo.has_procedure_version(version),
        "property_ids": sorted(meta),
        "closure": [[e.property_id, list(e.path_nodes), list(e.path_rels), e.type, e.unit]
                    for e in closure],
        "stats": {pid: [[g.type, g.unit, g.n_exec, g.n_obs, g.vmin, g.vmax,
                         list(g.seen), list(g.evidence)] for g in gs]
                  for pid, gs in stats.groups.items()},
        "excluded": stats.excluded_conflicts,
    }
finally:
    repo.close()
print(json.dumps(out))
"""

_HOLDER = r"""
import sys
from opsmem.repository.store import OpsMemRepository
repo = OpsMemRepository(sys.argv[1])
print("READY", flush=True)
sys.stdin.readline()
repo.close()
"""

_WRITER2 = r"""
import sys
from opsmem.repository.errors import StoreLockedError
from opsmem.repository.store import OpsMemRepository
try:
    OpsMemRepository(sys.argv[1]).close()
except StoreLockedError as exc:
    print("LOCKED:" + str(exc))
    sys.exit(0)
print("OPENED")
sys.exit(3)
"""


def _env() -> dict[str, str]:
    env = dict(os.environ)
    src = str(ROOT / "src")
    env["PYTHONPATH"] = src + os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else src
    return env


def _run(code: str, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", code, *args],
        capture_output=True, text=True, timeout=timeout, env=_env(), cwd=str(ROOT),
    )


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _expected_closure_props(view: dict, version: str) -> list[str]:
    """Independent traversal: components reachable along from_id -> to_id."""
    target = next(t["target_component_id"] for t in view["procedure_targets"] if t["version"] == version)
    adj = defaultdict(list)
    for e in view["observed_graph"]:
        adj[e["from_id"]].append(e["to_id"])
    seen, stack = {target}, [target]
    while stack:
        for nxt in adj[stack.pop()]:
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return sorted(p["property_id"] for p in view["property_ownership"] if p["component_id"] in seen)


def _expected_stats(hist: dict, extra: dict, view: dict, version: str, pids: list[str]) -> dict:
    """Hand model: SUCCESS, exact version, non-null, one distinct value per (execution, property)."""
    meta = {p["property_id"]: (p["type"], p["unit"]) for p in view["property_ownership"]}
    per_pair: dict[tuple[str, str], set] = defaultdict(set)
    for ex in hist["executions"] + [extra]:
        if ex["procedure_version_id"] != version or ex["outcome"] != "SUCCESS":
            continue
        for o in ex["observations"]:
            if o["property_id"] in pids and o["value"] is not None:
                per_pair[(ex["execution_id"], o["property_id"])].add((o["type"], o["unit"], json.dumps(o["value"])))
    groups: dict[str, dict[tuple, dict]] = defaultdict(dict)
    excluded: dict[str, int] = defaultdict(int)
    for (eid, pid), vals in per_pair.items():
        if len(vals) != 1:
            excluded[pid] += 1
            continue
        (typ, unit, raw), = vals
        assert (typ, unit) == meta[pid]
        g = groups[pid].setdefault((typ, unit), {"execs": set(), "values": []})
        g["execs"].add(eid)
        g["values"].append(json.loads(raw))
    out = {}
    for pid, gs in groups.items():
        out[pid] = []
        for (typ, unit), g in sorted(gs.items(), key=lambda kv: (kv[0][0], kv[0][1] is not None, kv[0][1] or "")):
            vals = g["values"]
            numeric = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals)
            out[pid].append({
                "type": typ, "unit": unit, "n_exec": len(g["execs"]), "n_obs": len(vals),
                "vmin": float(min(vals)) if numeric else None,
                "vmax": float(max(vals)) if numeric else None,
                "evidence": sorted(g["execs"]),
            })
    return {"groups": out, "excluded": dict(excluded)}


def _expected_counts(view: dict, hist: dict) -> dict[str, int]:
    n_exec = len(hist["executions"]) + 1
    n_obs = sum(len(e["observations"]) for e in hist["executions"]) + 1
    n_prop, n_ver = len(view["property_ownership"]), len(view["procedure_targets"])
    return {
        "ProcedureVersion": n_ver,
        "Component": len(view["components"]),
        "Property": n_prop,
        "Execution": n_exec,
        "Observation": n_obs,
        "ContractVersion": 0,
        "Predicate": 0,
        "rel_total": n_prop + len(view["observed_graph"]) + n_ver + n_exec + 2 * n_obs,
    }


def _summarise(out: dict) -> dict:
    """Normalise a reader JSON payload to compare stats without the seen list."""
    return {
        pid: [{"type": g[0], "unit": g[1], "n_exec": g[2], "n_obs": g[3],
               "vmin": g[4], "vmax": g[5], "evidence": g[7]} for g in gs]
        for pid, gs in out["stats"].items()
    }


@pytest.fixture(scope="module")
def written(tmp_path_factory):
    """Writer process loads view + history + one extra execution, then exits."""
    view, hist = _json(VIEW), _json(HISTORY)
    closure_ids = _expected_closure_props(view, VERSION)
    meta = {p["property_id"]: p for p in view["property_ownership"]}
    # Extra execution targets a float closure property so min/max must change.
    prop = next(
        pid for pid in closure_ids
        if meta[pid]["type"] == "float"
        and any(o["property_id"] == pid and o["value"] is not None
                for e in hist["executions"] for o in e["observations"])
    )
    extra = {
        "execution_id": EXTRA_ID, "procedure_version_id": VERSION, "outcome": "SUCCESS",
        "action_time": EXTRA_TIME,
        "observations": [{"property_id": prop, "value": EXTRA_VALUE, "type": "float",
                          "unit": meta[prop]["unit"], "observed_at": EXTRA_OBS_TIME, "conflict": False}],
    }
    store = tmp_path_factory.mktemp("persist") / "store"
    proc = _run(_WRITER, str(store), str(VIEW), str(HISTORY), VERSION, prop, "float",
                meta[prop]["unit"] or "", EXTRA_ID, EXTRA_TIME, EXTRA_OBS_TIME, repr(EXTRA_VALUE))
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout.strip().splitlines()[-1]) == {"closed": True}
    return {"store": store, "view": view, "hist": hist, "extra": extra, "closure_ids": closure_ids, "prop": prop}


def test_reader_process_matches_independent_expectation(written):
    proc = _run(_READER, str(written["store"]), VERSION, "rw")
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    view, hist, extra, ids = written["view"], written["hist"], written["extra"], written["closure_ids"]

    assert out["counts"] == _expected_counts(view, hist)
    assert out["has_version"] is True
    assert out["property_ids"] == ids
    assert [c[0] for c in out["closure"]] == ids
    assert ids, "closure must not be empty for the persistence test to mean anything"

    exp = _expected_stats(hist, extra, view, VERSION, ids)
    assert _summarise(out) == exp["groups"]
    assert out["excluded"] == exp["excluded"]
    # The extra execution made it to disk and moved the max for its property.
    group = next(g for g in out["stats"][written["prop"]])
    assert EXTRA_ID in group[7]
    assert group[5] == EXTRA_VALUE


def test_reader_process_matches_in_process_reload(written, tmp_path):
    proc = _run(_READER, str(written["store"]), VERSION, "rw")
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)

    from opsmem.repository.records import ExecutionRecord, ObservationRecord

    extra = written["extra"]
    with OpsMemRepository(tmp_path / "fresh") as repo:
        repo.load_topology_view(VIEW)
        repo.load_history(HISTORY)
        o = extra["observations"][0]
        repo.record_execution(ExecutionRecord(
            EXTRA_ID, VERSION, "SUCCESS", EXTRA_TIME,
            (ObservationRecord(o["property_id"], o["value"], o["type"], o["unit"], o["observed_at"], False),)))
        closure = repo.closure(VERSION)
        pids = [e.property_id for e in closure]
        stats = repo.history_stats(VERSION, pids)
        assert out["counts"] == repo.counts()
        assert out["closure"] == [[e.property_id, list(e.path_nodes), list(e.path_rels), e.type, e.unit]
                                  for e in closure]
        assert out["stats"] == {
            pid: [[g.type, g.unit, g.n_exec, g.n_obs, g.vmin, g.vmax, list(g.seen), list(g.evidence)]
                  for g in gs]
            for pid, gs in stats.groups.items()
        }
        assert out["excluded"] == stats.excluded_conflicts


def test_second_writer_process_gets_locked_error_while_owner_holds(tmp_path):
    store = tmp_path / "held"
    holder = subprocess.Popen(
        [sys.executable, "-c", _HOLDER, str(store)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, env=_env(), cwd=str(ROOT),
    )
    try:
        assert holder.stdout.readline().strip() == "READY", holder.stderr.read()

        # Writer in a second process.
        proc = _run(_WRITER2, str(store))
        assert proc.returncode == 0, (proc.stdout, proc.stderr)
        assert proc.stdout.startswith("LOCKED:")
        assert str(store) in proc.stdout

        # Writer in the test process.
        with pytest.raises(StoreLockedError) as info:
            OpsMemRepository(store)
        assert str(store) in str(info.value)
    finally:
        holder.communicate(input="\n", timeout=60)
    assert holder.returncode == 0

    # After the owner closes, a new writer succeeds.
    OpsMemRepository(store).close()


def test_read_only_access_while_owner_holds(tmp_path):
    """Records the actual Relate behaviour for read_only while another process owns the store."""
    store = tmp_path / "held_ro"
    with OpsMemRepository(store) as repo:
        repo.load_topology_view(VIEW)
    holder = subprocess.Popen(
        [sys.executable, "-c", _HOLDER, str(store)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, env=_env(), cwd=str(ROOT),
    )
    try:
        assert holder.stdout.readline().strip() == "READY", holder.stderr.read()
        proc = _run(_READER, str(store), VERSION, "ro")
    finally:
        holder.communicate(input="\n", timeout=60)
    if proc.returncode != 0:
        # Relate does not allow a reader beside a writer; the failure must be the lock error.
        assert "StoreLockedError" in proc.stderr, proc.stderr
        pytest.skip("Relate refuses read_only open while another process holds the store")
    out = json.loads(proc.stdout)
    assert out["has_version"] is True


def test_read_only_reopen_after_close_and_rejects_writes(written):
    proc = _run(_READER, str(written["store"]), VERSION, "ro")
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["counts"] == _expected_counts(written["view"], written["hist"])
    with OpsMemRepository(written["store"], read_only=True) as ro:
        with pytest.raises(RepositoryError):
            ro.load_history(HISTORY)
