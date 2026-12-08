"""Fixture tests for the authored contract revisions r1 and r2 (M4 task 8.3).

Reads the committed fixtures read-only (never regenerates or rewrites them),
checks hashes, supersession, the added headroom predicate against the
documented law (PREREG 3.1: safe iff capacity - load >= draw, draw 45), the
provenance record, and loading into a ``t4101`` store. No label or
expectation file is opened.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from opsmem.contracts.io import from_record, read_contract_fixture, to_record
from opsmem.contracts.types import BoolPredicate, LinearPredicate
from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "fixtures" / "m4" / "contracts"
R1_PATH = CONTRACTS / "t4101-procedure_1-v1.contract_r1.json"
R2_PATH = CONTRACTS / "t4101-procedure_1-v1.contract_r2.json"
RESOLUTION = ROOT / "fixtures" / "m4" / "provenance" / "id_resolution.json"
VIEWS = [ROOT / "fixtures" / "m1" / "t4101" / f"topology_view_{n}.json" for n in (1, 2)]

PV = "t4101-procedure_1-v1"
CAPACITY = "t4101-p15"
LOAD = "t4101-p18"
DRAW_W = 45
BASE_PROPS = [
    ("t4101-c01-availability", True),
    ("t4101-c01-maintenance", False),
    ("t4101-c01-permission", True),
]


@pytest.fixture(scope="module")
def r1():
    return read_contract_fixture(R1_PATH)


@pytest.fixture(scope="module")
def r2():
    return read_contract_fixture(R2_PATH)


def test_fixture_bytes_are_unchanged_by_reading():
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (R1_PATH, R2_PATH, RESOLUTION)}
    read_contract_fixture(R1_PATH)
    read_contract_fixture(R2_PATH)
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in before}
    assert before == after


def test_hashes_verify_and_match_provenance_record(r1, r2):
    # read_contract_fixture verifies the Content_Hash and raises otherwise.
    r1.verify()
    r2.verify()
    assert len(r1.content_hash) == 64 and len(r2.content_hash) == 64
    assert r1.content_hash != r2.content_hash
    res = json.loads(RESOLUTION.read_text(encoding="utf-8"))
    assert res["contract_hashes"] == {
        r1.contract_version_id: r1.content_hash,
        r2.contract_version_id: r2.content_hash,
    }


def test_r2_supersedes_r1(r1, r2):
    assert (r1.revision, r2.revision) == (1, 2)
    assert r1.supersedes is None
    assert r2.supersedes == r1.contract_version_id
    assert r1.procedure_version_id == r2.procedure_version_id == PV


def test_r2_is_r1_plus_exactly_the_headroom_predicate(r1, r2):
    def base_view(rev):
        return [
            (p.property_id, p.required) for p in rev.predicates if isinstance(p, BoolPredicate)
        ]

    assert base_view(r1) == BASE_PROPS
    assert len(r1.predicates) == 3
    assert base_view(r2) == BASE_PROPS
    assert len(r2.predicates) == 4
    linear = [p for p in r2.predicates if isinstance(p, LinearPredicate)]
    assert len(linear) == 1
    pr = linear[0]
    # Law: safe iff capacity - load >= draw (PREREG 3.1), draw 45 W.
    assert dict(pr.terms) == {CAPACITY: 1, LOAD: -1}
    assert len(pr.terms) == 2
    assert pr.threshold == DRAW_W
    assert pr.unit == "W"
    res = json.loads(RESOLUTION.read_text(encoding="utf-8"))
    assert res["resolved"] == {"capacity_property_id": CAPACITY, "load_property_id": LOAD}
    assert res["draw_w"] == DRAW_W


@pytest.mark.parametrize("path", [R1_PATH, R2_PATH])
def test_provenance_complete_and_labels_not_viewed(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    prov = raw["provenance"]
    assert set(prov) == {"author_role", "authored_on", "basis", "id_source", "holdout_labels_viewed"}
    for key in ("author_role", "authored_on", "basis", "id_source"):
        assert isinstance(prov[key], str) and prov[key].strip()
    assert prov["holdout_labels_viewed"] is False


def test_id_resolution_record_says_labels_not_viewed():
    res = json.loads(RESOLUTION.read_text(encoding="utf-8"))
    assert res["holdout_labels_viewed"] is False
    assert res["private_files_opened"] == ["fixtures/m1/private/t4101/id_map.json"]
    assert "labels.json" in res["files_not_opened"]


@pytest.mark.parametrize("view", VIEWS, ids=lambda p: p.name)
def test_both_load_into_store_and_unread_differs(tmp_path, r1, r2, view):
    with OpsMemRepository(tmp_path / "store") as repo:
        repo.load_topology_view(view)
        repo.add_contract_version(to_record(r1))
        repo.add_contract_version(to_record(r2))
        assert [c.revision for c in repo.contract_versions(PV)] == [1, 2]
        assert from_record(repo.get_contract_version(r1.contract_version_id)) == r1
        assert from_record(repo.get_contract_version(r2.contract_version_id)) == r2

        closure = {e.property_id for e in repo.closure(PV)}
        u1 = repo.unread(PV, contract_version_id=r1.contract_version_id)
        u2 = repo.unread(PV, contract_version_id=r2.contract_version_id)
        # Capacity and load are in the closure of view 2 only (hand-checked);
        # the assertions apply to the ids that are in the closure.
        in_closure = {CAPACITY, LOAD} & closure
        if view.name == "topology_view_2.json":
            assert in_closure == {CAPACITY, LOAD}
        for pid in in_closure:
            assert pid in u1
            assert pid not in u2
        assert set(u2) == set(u1) - in_closure
        assert not ({CAPACITY, LOAD} & set(u2))