"""Integration tests for contract persistence in the Relate store (M4 task 2.3).

Hand-built contract records on a ``t4101`` store (clean topology view and the
procedure_1 history, loaded into ``tmp_path``). Every expected number below is
computed by hand from the fixture:

* closure of ``t4101-procedure_1-v1`` = 13 property ids
  (3 on c01: availability, maintenance, permission; plus p01 p05 p08 p09 p10
  p11 p13 p14 p16 p17);
* a fresh view load has 0 ContractVersion and 0 Predicate nodes.

Only detector-visible fixtures are read. No ``opsmem.contracts`` import.
"""

from __future__ import annotations

import dataclasses
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from opsmem.repository.errors import (
    ContractChainError,
    DuplicateIdError,
    RepositoryError,
    UnknownIdError,
)
from opsmem.repository.records import ContractRecord, PredicateRecord
from opsmem.repository.store import OpsMemRepository

from contract_helpers import insert_contract

ROOT = Path(__file__).resolve().parents[2]
T4101 = ROOT / "fixtures" / "m1" / "t4101"
VIEW = T4101 / "topology_view_1.json"
HISTORY = T4101 / "history_procedure_1.json"

PV = "t4101-procedure_1-v1"
PV2 = "t4101-procedure_2-v1"

CLOSURE = [
    "t4101-c01-availability", "t4101-c01-maintenance", "t4101-c01-permission",
    "t4101-p01", "t4101-p05", "t4101-p08", "t4101-p09", "t4101-p10",
    "t4101-p11", "t4101-p13", "t4101-p14", "t4101-p16", "t4101-p17",
]
BASE = ["t4101-c01-availability", "t4101-c01-maintenance", "t4101-c01-permission"]
R1_ID = f"{PV}-contract-r1"
R2_ID = f"{PV}-contract-r2"


def _pred(pid: str, ordinal: int, reads: tuple[str, ...], kind: str = "bool") -> PredicateRecord:
    return PredicateRecord(pid, kind, json.dumps({"id": pid}, sort_keys=True), ordinal, reads)


def r1() -> ContractRecord:
    """Revision 1: three predicates, one read each (3 READS edges)."""
    return ContractRecord(
        R1_ID, PV, 1, None, "hash-r1", '{"author":"t"}',
        (
            _pred("r1-pr01", 0, (BASE[0],)),
            _pred("r1-pr02", 1, (BASE[1],)),
            _pred("r1-pr03", 2, (BASE[2],)),
        ),
    )


def r2() -> ContractRecord:
    """Revision 2: the three base predicates plus one linear predicate reading p01 and p05."""
    return ContractRecord(
        R2_ID, PV, 2, R1_ID, "hash-r2", '{"author":"t"}',
        (
            _pred("r2-pr01", 0, (BASE[0],)),
            _pred("r2-pr02", 1, (BASE[1],)),
            _pred("r2-pr03", 2, (BASE[2],)),
            _pred("r2-pr04", 3, ("t4101-p01", "t4101-p05"), kind="linear"),
        ),
    )


@pytest.fixture
def repo(tmp_path):
    with OpsMemRepository(tmp_path / "store") as r:
        r.load_topology_view(VIEW)
        yield r


# graph shape ------------------------------------------------------------
def test_closure_baseline_matches_hand_list(repo):
    assert [e.property_id for e in repo.closure(PV)] == CLOSURE
    assert repo.counts()["ContractVersion"] == 0 and repo.counts()["Predicate"] == 0


def test_graph_shape_after_revision_1_and_2(repo):
    before = repo.counts()
    repo.add_contract_version(r1())
    after1 = repo.counts()
    # 1 ContractVersion, 3 Predicate; edges: 1 HAS_CONTRACT + 3 REQUIRES + 3 READS = 7.
    assert after1["ContractVersion"] == 1
    assert after1["Predicate"] == 3
    assert after1["rel_total"] - before["rel_total"] == 7
    for label in ("ProcedureVersion", "Component", "Property", "Execution", "Observation"):
        assert after1[label] == before[label]

    repo.add_contract_version(r2())
    after2 = repo.counts()
    # +1 ContractVersion, +4 Predicate; edges: 1 + 4 + (1+1+1+2 = 5) = 10.
    assert after2["ContractVersion"] == 2
    assert after2["Predicate"] == 7
    assert after2["rel_total"] - after1["rel_total"] == 10


def test_stored_record_reads_back_equal(repo):
    repo.add_contract_version(r1())
    got = repo.get_contract_version(R1_ID)
    assert got == r1()
    assert repo.get_contract_version("no-such-contract") is None
    assert repo.contract_versions("t4101-procedure_9-v9") == []
    assert repo.contract_versions(PV2) == []


# ordering ---------------------------------------------------------------
def test_contract_versions_ordered_by_revision_with_predicates(repo):
    repo.add_contract_version(r1())
    repo.add_contract_version(r2())
    got = repo.contract_versions(PV)
    assert [c.revision for c in got] == [1, 2]
    assert [c.contract_version_id for c in got] == [R1_ID, R2_ID]
    assert got[1].supersedes == R1_ID and got[0].supersedes is None
    assert [p.predicate_id for p in got[1].predicates] == ["r2-pr01", "r2-pr02", "r2-pr03", "r2-pr04"]
    assert got[1].predicates[3].reads == ("t4101-p01", "t4101-p05")
    assert got == [r1(), r2()]


def test_other_procedure_version_is_independent(repo):
    repo.add_contract_version(r1())
    other = ContractRecord(
        f"{PV2}-contract-r1", PV2, 1, None, "h", "{}",
        (_pred("o-pr01", 0, ("t4101-c02-availability",)),),
    )
    repo.add_contract_version(other)
    assert [c.contract_version_id for c in repo.contract_versions(PV)] == [R1_ID]
    assert [c.contract_version_id for c in repo.contract_versions(PV2)] == [other.contract_version_id]


# unread -----------------------------------------------------------------
def test_unread_with_and_without_contract_version_id(repo):
    repo.add_contract_version(r1())
    repo.add_contract_version(r2())
    r1_unread = [p for p in CLOSURE if p not in BASE]          # 10 ids
    r2_unread = [p for p in r1_unread if p not in ("t4101-p01", "t4101-p05")]  # 8 ids
    assert len(r1_unread) == 10 and len(r2_unread) == 8

    assert repo.unread(PV, contract_version_id=R1_ID) == r1_unread
    assert repo.unread(PV, contract_version_id=R2_ID) == r2_unread
    # Default: reads of every revision count; r2 reads a superset of r1.
    assert repo.unread(PV) == r2_unread
    # Headroom ids: read by r2, unread for r1.
    assert {"t4101-p01", "t4101-p05"} <= set(repo.unread(PV, contract_version_id=R1_ID))
    assert not {"t4101-p01", "t4101-p05"} & set(repo.unread(PV, contract_version_id=R2_ID))


def test_unread_default_with_only_revision_1_and_with_none(repo):
    assert repo.unread(PV) == CLOSURE
    assert repo.unread(PV, contract_version_id=R1_ID) == CLOSURE  # unknown id reads nothing
    repo.add_contract_version(r1())
    assert repo.unread(PV) == [p for p in CLOSURE if p not in BASE]
    assert repo.unread("t4101-procedure_9-v9") == []


def test_unread_for_revision_ignores_reads_of_other_revision(repo):
    """A revision-2-only property is unread for r1 even though the version-level list omits it."""
    repo.add_contract_version(r1())
    repo.add_contract_version(r2())
    assert "t4101-p01" in repo.unread(PV, contract_version_id=R1_ID)
    assert "t4101-p01" not in repo.unread(PV)


def test_m2_helper_contracts_still_counted_by_unread(repo):
    """Nodes written by the M2 helper have no revision: skipped by listings, counted by unread(pv)."""
    insert_contract(repo, PV, "legacy-contract", {"legacy-pr": ["t4101-p08"]})
    assert repo.contract_versions(PV) == []
    assert repo.get_contract_version("legacy-contract") is None
    assert repo.unread(PV) == [p for p in CLOSURE if p != "t4101-p08"]
    # The helper contract coexists with a real revision 1.
    repo.add_contract_version(r1())
    assert [c.revision for c in repo.contract_versions(PV)] == [1]
    assert repo.unread(PV) == [p for p in CLOSURE if p not in BASE and p != "t4101-p08"]
    assert repo.unread(PV, contract_version_id=R1_ID) == [p for p in CLOSURE if p not in BASE]


# revision chain rules ---------------------------------------------------
def _with(rec: ContractRecord, **kw) -> ContractRecord:
    return dataclasses.replace(rec, **kw)


def test_revision_chain_rules(repo):
    # Revision 2 without revision 1.
    with pytest.raises(ContractChainError):
        repo.add_contract_version(r2())
    # Revision 1 must not supersede.
    with pytest.raises(ContractChainError):
        repo.add_contract_version(_with(r1(), supersedes="x"))
    # Bad revision numbers.
    for bad in (0, -1, True, 1.0, "1"):
        with pytest.raises(ContractChainError):
            repo.add_contract_version(_with(r1(), revision=bad))
    assert repo.counts()["ContractVersion"] == 0

    repo.add_contract_version(r1())
    # Same revision number again under a new id.
    again = ContractRecord(f"{PV}-contract-r1b", PV, 1, None, "h", "{}", (_pred("x-pr01", 0, ()),))
    with pytest.raises(ContractChainError):
        repo.add_contract_version(again)
    # Revision 2 with the wrong supersedes (None, or an unrelated id).
    with pytest.raises(ContractChainError):
        repo.add_contract_version(_with(r2(), supersedes=None))
    with pytest.raises(ContractChainError):
        repo.add_contract_version(_with(r2(), supersedes="other"))
    # Revision 3 skipping revision 2.
    with pytest.raises(ContractChainError):
        repo.add_contract_version(_with(r2(), revision=3, supersedes=R1_ID))
    assert repo.counts()["ContractVersion"] == 1

    repo.add_contract_version(r2())
    # Revision 3 must supersede revision 2, not revision 1.
    r3 = ContractRecord(f"{PV}-contract-r3", PV, 3, R1_ID, "h3", "{}", (_pred("r3-pr01", 0, ()),))
    with pytest.raises(ContractChainError):
        repo.add_contract_version(r3)
    repo.add_contract_version(_with(r3, supersedes=R2_ID))
    assert [c.revision for c in repo.contract_versions(PV)] == [1, 2, 3]


def test_chain_is_per_procedure_version(repo):
    """Revision 1 of another procedure version is accepted while PV already has revisions."""
    repo.add_contract_version(r1())
    other = ContractRecord(f"{PV2}-contract-r1", PV2, 1, None, "h", "{}", (_pred("o-pr01", 0, ()),))
    repo.add_contract_version(other)
    assert repo.counts()["ContractVersion"] == 2


# immutability -----------------------------------------------------------
def test_no_update_or_delete_methods_for_contract_objects():
    forbidden = ("update", "delete", "remove", "drop", "rename", "modify", "replace", "set_", "edit", "clear", "purge")
    public = [n for n in dir(OpsMemRepository) if not n.startswith("_")]
    offenders = [n for n in public if any(f in n.lower() for f in forbidden)]
    assert offenders == []
    # The only contract-writing method is the append.
    assert [n for n in public if "contract" in n] == [
        "add_contract_version", "contract_versions", "get_contract_version",
    ]


def test_stored_revision_unchanged_by_later_writes(repo):
    repo.add_contract_version(r1())
    snap = repo.get_contract_version(R1_ID)
    repo.add_contract_version(r2())
    assert repo.get_contract_version(R1_ID) == snap == r1()


def test_read_only_repository_rejects_contract_write(tmp_path):
    with OpsMemRepository(tmp_path / "ro") as w:
        w.load_topology_view(VIEW)
    with OpsMemRepository(tmp_path / "ro", read_only=True) as ro:
        with pytest.raises(RepositoryError):
            ro.add_contract_version(r1())
        assert ro.counts()["ContractVersion"] == 0


# atomic rejection -------------------------------------------------------
def _expect_rejected(repo, record, exc):
    before = repo.counts()
    with pytest.raises(exc):
        repo.add_contract_version(record)
    assert repo.counts() == before


def test_atomic_rejection_leaves_counts_unchanged(repo):
    # Missing procedure version.
    _expect_rejected(repo, _with(r1(), procedure_version_id="t4101-procedure_9-v9"), UnknownIdError)
    # Missing property read by the last predicate (earlier predicates are valid).
    bad = _with(r1(), predicates=r1().predicates[:2] + (_pred("r1-pr03", 2, ("t4101-nope",)),))
    _expect_rejected(repo, bad, UnknownIdError)
    # Duplicate predicate id within the record.
    dup = _with(r1(), predicates=(_pred("same", 0, (BASE[0],)), _pred("same", 1, (BASE[1],))))
    _expect_rejected(repo, dup, DuplicateIdError)
    # Broken supersedes.
    _expect_rejected(repo, _with(r1(), supersedes="x"), ContractChainError)

    repo.add_contract_version(r1())
    # Duplicate contract id.
    _expect_rejected(repo, _with(r2(), contract_version_id=R1_ID), DuplicateIdError)
    # Predicate id already stored by r1.
    clash = _with(r2(), predicates=(_pred("r1-pr02", 0, (BASE[0],)),))
    _expect_rejected(repo, clash, DuplicateIdError)
    # Store still holds exactly revision 1 and reads back intact.
    assert repo.get_contract_version(R1_ID) == r1()
    assert repo.unread(PV) == [p for p in CLOSURE if p not in BASE]


@pytest.mark.parametrize("fail_on", ["create_predicates", "link_reads"])
def test_failure_inside_transaction_rolls_back(repo, monkeypatch, fail_on):
    """Fault injected after the ContractVersion node (and predicates) were written: nothing remains."""
    before = repo.counts()
    real_run = repo._run

    def faulty(name, cypher, params=None):
        if name == fail_on:
            raise RepositoryError(f"injected failure at {name}")
        return real_run(name, cypher, params)

    monkeypatch.setattr(repo, "_run", faulty)
    with pytest.raises(RepositoryError, match="injected failure"):
        repo.add_contract_version(r1())
    monkeypatch.undo()

    assert repo.counts() == before
    assert repo.contract_versions(PV) == []
    assert repo.get_contract_version(R1_ID) is None
    # Autocommit was restored and the same record now writes cleanly.
    repo.add_contract_version(r1())
    assert repo.get_contract_version(R1_ID) == r1()


# persistence across close and reopen -----------------------------------
_REOPEN = r"""
import dataclasses, json, sys
from opsmem.repository.store import OpsMemRepository
store, pv, r1, r2, mode = sys.argv[1:6]
repo = OpsMemRepository(store, read_only=(mode == "ro"))
try:
    out = {
        "counts": repo.counts(),
        "contracts": [dataclasses.asdict(c) for c in repo.contract_versions(pv)],
        "by_id": dataclasses.asdict(repo.get_contract_version(r2)),
        "unread_default": repo.unread(pv),
        "unread_r1": repo.unread(pv, contract_version_id=r1),
        "unread_r2": repo.unread(pv, contract_version_id=r2),
    }
finally:
    repo.close()
print(json.dumps(out))
"""


def _env() -> dict[str, str]:
    env = dict(os.environ)
    src = str(ROOT / "src")
    env["PYTHONPATH"] = src + os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else src
    return env


def _snapshot(repo) -> dict:
    return json.loads(json.dumps({
        "counts": repo.counts(),
        "contracts": [dataclasses.asdict(c) for c in repo.contract_versions(PV)],
        "by_id": dataclasses.asdict(repo.get_contract_version(R2_ID)),
        "unread_default": repo.unread(PV),
        "unread_r1": repo.unread(PV, contract_version_id=R1_ID),
        "unread_r2": repo.unread(PV, contract_version_id=R2_ID),
    }))


@pytest.mark.parametrize("mode", ["rw", "ro"])
def test_reopen_by_second_process_returns_equal_records(tmp_path, mode):
    store = tmp_path / "persist"
    with OpsMemRepository(store) as w:
        w.load_topology_view(VIEW)
        w.load_history(HISTORY)
        w.add_contract_version(r1())
        w.add_contract_version(r2())
        written = _snapshot(w)
    assert w.closed

    # Hand-computed anchors: 41 executions, 2 contract versions, 7 predicates.
    assert written["counts"]["Execution"] == 41
    assert written["counts"]["ContractVersion"] == 2 and written["counts"]["Predicate"] == 7
    assert written["unread_r2"] == [p for p in CLOSURE if p not in BASE + ["t4101-p01", "t4101-p05"]]

    proc = subprocess.run(
        [sys.executable, "-c", _REOPEN, str(store), PV, R1_ID, R2_ID, mode],
        capture_output=True, text=True, timeout=120, env=_env(), cwd=str(ROOT),
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == written

    # Same process reopen too, and the chain continues to be enforced after reopen.
    with OpsMemRepository(store) as again:
        assert _snapshot(again) == written
        # Same ids are duplicates; a new id with a taken revision number breaks the chain.
        with pytest.raises(DuplicateIdError):
            again.add_contract_version(r2())
        with pytest.raises(DuplicateIdError):
            again.add_contract_version(r1())
        taken = ContractRecord(f"{PV}-contract-r2b", PV, 2, R1_ID, "h", "{}", (_pred("b-pr01", 0, ()),))
        with pytest.raises(ContractChainError):
            again.add_contract_version(taken)
        assert _snapshot(again) == written


def test_rejected_write_is_not_persisted_after_reopen(tmp_path):
    store = tmp_path / "rej"
    with OpsMemRepository(store) as w:
        w.load_topology_view(VIEW)
        w.add_contract_version(r1())
        with pytest.raises(UnknownIdError):
            w.add_contract_version(_with(r2(), predicates=(_pred("z", 0, ("t4101-nope",)),)))
    with OpsMemRepository(store) as again:
        assert [c.contract_version_id for c in again.contract_versions(PV)] == [R1_ID]
        assert again.counts()["Predicate"] == 3
