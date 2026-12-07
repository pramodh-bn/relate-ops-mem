"""Integration tests: contract revisions through the Relate store (M4 task 3.9).

Revisions are built with ``opsmem.contracts``, written with ``to_record`` /
``add_contract_version`` into a tmp store loaded from the visible ``t4101``
clean view, and read back with ``from_record``. Tamper cases write to the
store directly (test-only) and expect ``ContractIntegrityError``.

Hand-computed numbers: closure of ``t4101-procedure_1-v1`` has 13 property
ids; revision 1 reads the 3 component properties (unread = 10); revision 2
adds a linear predicate over p01 and p05 (unread = 8).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from opsmem.contracts.io import from_record, to_record, verify_reads
from opsmem.contracts.types import (
    BoolPredicate,
    ContractIntegrityError,
    ContractRevision,
    LinearPredicate,
    Provenance,
)
from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
VIEW = ROOT / "fixtures" / "m1" / "t4101" / "topology_view_1.json"

PV = "t4101-procedure_1-v1"
AVAIL = "t4101-c01-availability"
MAINT = "t4101-c01-maintenance"
PERM = "t4101-c01-permission"
P01 = "t4101-p01"
P05 = "t4101-p05"
P09 = "t4101-p09"

PROV = Provenance(
    author_role="test",
    authored_on="2025-01-01",
    basis="hand-built for integration test",
    id_source="visible fixture t4101",
    holdout_labels_viewed=False,
)


def _base_preds(p: str) -> list:
    return [
        BoolPredicate(p + "pr01", AVAIL, True),
        BoolPredicate(p + "pr02", MAINT, False),
        BoolPredicate(p + "pr03", PERM, True),
    ]


def make_r1() -> ContractRevision:
    return ContractRevision.build(PV, 1, _base_preds("r1-"), PROV)


def make_r2(r1: ContractRevision) -> ContractRevision:
    preds = _base_preds("r2-") + [LinearPredicate("r2-pr04", ((P01, 1), (P05, -1)), 5, "units")]
    return ContractRevision.build(PV, 2, preds, PROV, supersedes=r1.contract_version_id)


@pytest.fixture
def repo(tmp_path):
    with OpsMemRepository(tmp_path / "store") as r:
        r.load_topology_view(VIEW)
        yield r


@pytest.fixture
def both(repo):
    r1 = make_r1()
    r2 = make_r2(r1)
    repo.add_contract_version(to_record(r1))
    repo.add_contract_version(to_record(r2))
    return r1, r2


def test_round_trip_revisions_equal(repo, both):
    r1, r2 = both
    stored = repo.contract_versions(PV)
    assert [c.revision for c in stored] == [1, 2]
    back = [from_record(c) for c in stored]
    assert back == [r1, r2]
    assert back[1].supersedes == r1.contract_version_id
    assert back[0].content_hash == r1.content_hash
    got = repo.get_contract_version(r2.contract_version_id)
    assert from_record(got) == r2


def test_extra_reads_edge_is_detected(repo, both):
    r1, _ = both
    db = repo._require_writable()
    db.execute(
        "MATCH (p:Predicate {id: $pid}), (prop:Property {id: $prop}) CREATE (p)-[:READS]->(prop)",
        {"pid": "r1-pr01", "prop": P09},
    )
    rec = repo.get_contract_version(r1.contract_version_id)
    assert P09 in dict((p.predicate_id, p.reads) for p in rec.predicates)["r1-pr01"]
    with pytest.raises(ContractIntegrityError):
        verify_reads(rec)
    with pytest.raises(ContractIntegrityError):
        from_record(rec)


def test_changed_predicate_text_is_detected(repo, both):
    r1, _ = both
    db = repo._require_writable()
    tampered = BoolPredicate("r1-pr01", AVAIL, False)
    from opsmem.contracts.types import canonical_json

    db.execute(
        "MATCH (p:Predicate {id: $pid}) SET p.spec_json = $spec",
        {"pid": "r1-pr01", "spec": canonical_json(tampered.to_spec())},
    )
    rec = repo.get_contract_version(r1.contract_version_id)
    assert "false" in dict((p.predicate_id, p.spec_json) for p in rec.predicates)["r1-pr01"]
    # READS still match the text, so the content hash must catch it.
    with pytest.raises(ContractIntegrityError):
        from_record(rec)


def test_changed_predicate_text_reading_other_property_is_detected(repo, both):
    r1, _ = both
    db = repo._require_writable()
    from opsmem.contracts.types import canonical_json

    tampered = BoolPredicate("r1-pr01", P09, True)
    db.execute(
        "MATCH (p:Predicate {id: $pid}) SET p.spec_json = $spec",
        {"pid": "r1-pr01", "spec": canonical_json(tampered.to_spec())},
    )
    rec = repo.get_contract_version(r1.contract_version_id)
    with pytest.raises(ContractIntegrityError):
        verify_reads(rec)


def test_unread_per_revision(repo, both):
    r1, r2 = both
    closure = {e.property_id for e in repo.closure(PV)}
    assert len(closure) == 13

    read1 = set(r1.read_property_ids())
    read2 = set(r2.read_property_ids())
    assert read1 == {AVAIL, MAINT, PERM}
    assert read2 == read1 | {P01, P05}

    u1 = repo.unread(PV, contract_version_id=r1.contract_version_id)
    u2 = repo.unread(PV, contract_version_id=r2.contract_version_id)
    assert u1 == sorted(closure - read1) and len(u1) == 10
    assert u2 == sorted(closure - read2) and len(u2) == 8
    # Revision 1 lists p01 and p05 as unread; revision 2 omits them.
    assert P01 in u1 and P05 in u1
    assert P01 not in u2 and P05 not in u2
    assert set(u2) < set(u1)
    # Default (all revisions) counts the reads of both.
    assert repo.unread(PV) == u2
