"""Integration tests: the advisory Gateway on a real Relate store (M4 task 5.7).

The store is a tmp copy loaded from the visible ``fixtures/m1/t4101`` view and
histories, with a hand-built contract revision 1 (``test_m4_contracts_relate``
helpers). The real ``FamiliarityDetector`` and real ``Gateway`` are used, with no
mocks. Requests come from the visible ``evaluation.json`` states; one state per
disposition class is picked by running the gateway and the test asserts every class
was reached. Rendered text and dictionaries are scanned for forbidden wording.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opsmem.contracts.io import to_record
from opsmem.contracts.types import BoolPredicate, canonical_json
from opsmem.detector.detector import FamiliarityDetector
from opsmem.gateway.assess import NO_CONTRACT, Gateway
from opsmem.gateway.disposition import Disposition
from opsmem.gateway.render import find_forbidden, render_text, to_dict
from opsmem.gateway.types import ExecStatus, SimulatedAuthorization
from opsmem.repository.store import OpsMemRepository
from tests.helpers import request_from_state
from tests.integration.test_m4_contracts_relate import AVAIL, PV, make_r1, make_r2

FIX = Path(__file__).resolve().parents[2] / "fixtures" / "m1" / "t4101"
AUTH = SimulatedAuthorization(granted_by="test-suite", test_mode=True)


@pytest.fixture
def repo(tmp_path):
    with OpsMemRepository(tmp_path / "store") as r:
        r.load_topology_view(FIX / "topology_view_1.json")
        r.load_history(FIX / "history_procedure_1.json")
        r.load_history(FIX / "history_procedure_2.json")
        r.add_contract_version(to_record(make_r1()))
        yield r


@pytest.fixture
def gw(repo):
    return Gateway(repo, FamiliarityDetector(repo))


@pytest.fixture(scope="module")
def requests():
    states = json.loads((FIX / "evaluation.json").read_text(encoding="utf-8"))["states"]
    return [request_from_state(s) for s in states if s["procedure_version_id"] == PV]


@pytest.fixture
def by_class(gw, requests):
    """First request (and its assessment) for each disposition class."""
    out: dict[Disposition, tuple] = {}
    for req in requests:
        a = gw.assess(req)
        out.setdefault(a.disposition, (req, a))
    return out


def test_every_disposition_class_is_reachable_with_revision_1(by_class):
    assert set(by_class) == set(Disposition)
    for disp, (_, a) in by_class.items():
        assert a.error is None
        assert a.contract is not None and a.contract.revision == 1
        assert a.snapshot is not None
        assert a.snapshot.contract_version_id == make_r1().contract_version_id
        assert a.mode == "TEST"


def test_disposition_matches_contract_and_detector_results(by_class):
    from opsmem.contracts.evaluate import ContractVerdict
    from opsmem.detector.types import Status

    _, elig = by_class[Disposition.ELIGIBLE]
    assert elig.contract.verdict is ContractVerdict.VALID
    assert elig.detector.summary is Status.FAMILIAR
    _, rej = by_class[Disposition.REJECT]
    assert rej.contract.verdict is ContractVerdict.INVALID
    _, rev = by_class[Disposition.REVIEW]
    assert rev.contract.verdict is ContractVerdict.UNKNOWN
    _, adv = by_class[Disposition.ADVISORY_REVIEW]
    assert adv.contract.verdict is ContractVerdict.VALID
    assert adv.detector.summary is not Status.FAMILIAR


def test_assessment_writes_nothing(repo, gw, requests):
    before = repo.counts()
    contracts_before = [c.content_hash for c in repo.contract_versions(PV)]
    for req in requests:
        gw.assess(req)
    gw.assess(requests[0], contract_version_id=make_r1().contract_version_id)
    assert repo.counts() == before
    assert [c.content_hash for c in repo.contract_versions(PV)] == contracts_before


def test_output_shows_evidence_paths_and_unread_of_the_contract_version(repo, by_class):
    _, a = by_class[Disposition.ELIGIBLE]
    r1 = make_r1()
    expected_unread = repo.unread(PV, contract_version_id=r1.contract_version_id)
    assert len(expected_unread) == 10
    assert list(a.unread) == expected_unread

    text = render_text(a)
    d = to_dict(a)
    assert r1.contract_version_id in text and r1.content_hash in text
    assert d["unread"] == expected_unread
    for pid in expected_unread:
        assert pid in text
    # No property read by revision 1 is listed as unread.
    assert not set(r1.read_property_ids()) & set(d["unread"])

    props = a.detector.properties
    assert props
    with_evidence = [p for p in props if p.evidence_ids]
    assert with_evidence
    for p in with_evidence:
        for eid in p.evidence_ids:
            assert eid in text
        assert p.path_nodes and p.path_rels
        for node in p.path_nodes:
            assert node in text
        for rel in p.path_rels:
            assert rel in text
    # The dictionary carries the same ids and paths.
    for pd in d["detector"]["properties"]:
        src = next(p for p in props if p.property_id == pd["property_id"])
        assert pd["evidence_ids"] == sorted(src.evidence_ids)
        assert pd["path_nodes"] == list(src.path_nodes)
        assert pd["path_rels"] == list(src.path_rels)
    json.dumps(d, sort_keys=True)


def test_rendered_real_assessments_have_no_forbidden_wording(gw, requests, repo):
    texts: list[str] = []
    seen: set[Disposition] = set()
    for req in requests:
        a = gw.assess(req)
        seen.add(a.disposition)
        texts.append(render_text(a))
        texts.append(json.dumps(to_dict(a), sort_keys=True))
    assert seen == set(Disposition)
    # No-contract and error renderings too.
    import dataclasses

    texts.append(render_text(gw.assess(dataclasses.replace(requests[0], procedure_version_id="nope"))))
    db = repo._require_writable()
    db.execute(
        "MATCH (p:Predicate {id: $pid}) SET p.spec_json = $spec",
        {"pid": "r1-pr01", "spec": canonical_json(BoolPredicate("r1-pr01", AVAIL, False).to_spec())},
    )
    err = gw.assess(requests[0])
    assert err.error is not None
    texts.append(render_text(err))
    texts.append(json.dumps(to_dict(err), sort_keys=True))
    for t in texts:
        assert find_forbidden(t) == [], find_forbidden(t)


def test_unknown_procedure_version_gives_review_no_contract(gw, requests):
    import dataclasses

    a = gw.assess(dataclasses.replace(requests[0], procedure_version_id="t4101-procedure_1-v999"))
    assert a.disposition is Disposition.REVIEW
    assert NO_CONTRACT in a.reasons
    assert a.contract.contract_version_id == NO_CONTRACT
    assert a.error is None
    assert a.unread == ()
    assert gw.simulate_execution(a, AUTH).status is ExecStatus.REFUSED


def test_known_version_without_contract_gives_review_no_contract(tmp_path, requests):
    with OpsMemRepository(tmp_path / "bare") as r:
        r.load_topology_view(FIX / "topology_view_1.json")
        r.load_history(FIX / "history_procedure_1.json")
        a = Gateway(r, FamiliarityDetector(r)).assess(requests[0])
    assert a.disposition is Disposition.REVIEW and NO_CONTRACT in a.reasons


def test_simulate_execution_runs_on_unchanged_state_and_refuses_otherwise(gw, by_class):
    _, elig = by_class[Disposition.ELIGIBLE]
    ran = gw.simulate_execution(elig, AUTH)
    assert ran.status is ExecStatus.SIMULATED_RAN and ran.changed_fields == ()
    assert gw.simulate_execution(elig, None).status is ExecStatus.REFUSED
    assert (
        gw.simulate_execution(elig, SimulatedAuthorization("x", False)).status
        is ExecStatus.REFUSED
    )
    for disp, (_, a) in by_class.items():
        if disp is not Disposition.ELIGIBLE:
            assert gw.simulate_execution(a, AUTH).status is ExecStatus.REFUSED


def test_new_revision_after_eligible_assessment_fails_closed(repo, gw, by_class):
    _, elig = by_class[Disposition.ELIGIBLE]
    r1 = make_r1()
    repo.add_contract_version(to_record(make_r2(r1)))
    attempt = gw.simulate_execution(elig, AUTH)
    assert attempt.status is ExecStatus.FAILED_CLOSED
    assert "contract_version_id" in attempt.changed_fields
    assert "contract_hash" in attempt.changed_fields
    # Re-assessing now uses revision 2, a fresh assessment has its own snapshot.
    fresh = gw.assess(elig.request)
    assert fresh.contract.revision == 2
    assert fresh.snapshot.snapshot_id != elig.snapshot.snapshot_id
    # The pinned revision 1 is still assessable and unread matches the store.
    pinned = gw.assess(elig.request, contract_version_id=r1.contract_version_id)
    assert pinned.contract.revision == 1
    assert list(pinned.unread) == repo.unread(PV, contract_version_id=r1.contract_version_id)


def test_tampered_predicate_text_gives_error_assessment_not_eligible(repo, gw, by_class):
    req, elig = by_class[Disposition.ELIGIBLE]
    db = repo._require_writable()
    db.execute(
        "MATCH (p:Predicate {id: $pid}) SET p.spec_json = $spec",
        {"pid": "r1-pr01", "spec": canonical_json(BoolPredicate("r1-pr01", AVAIL, False).to_spec())},
    )
    a = gw.assess(req)
    assert a.error is not None and a.error[0] == "ContractIntegrityError"
    assert a.disposition is Disposition.REVIEW
    assert a.disposition is not Disposition.ELIGIBLE
    assert a.snapshot is None and a.contract is None
    assert gw.simulate_execution(a, AUTH).status is ExecStatus.REFUSED
    assert "Assessment error" in render_text(a)


def test_tampered_extra_reads_edge_gives_error_assessment(repo, gw, by_class):
    req, _ = by_class[Disposition.ELIGIBLE]
    db = repo._require_writable()
    db.execute(
        "MATCH (p:Predicate {id: $pid}), (prop:Property {id: $prop}) CREATE (p)-[:READS]->(prop)",
        {"pid": "r1-pr01", "prop": "t4101-p09"},
    )
    a = gw.assess(req)
    assert a.error is not None and a.disposition is Disposition.REVIEW
