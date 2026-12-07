"""Property 7: assessments are deterministic, complete and JSON-serializable.

Feature: m4-gateway-refinement, Property 7: Assessments are deterministic,
complete and JSON-serializable

**Validates: Requirements 6.7, 6.8, 7.1, 7.2, 7.4**

Uses an in-memory fake repository and a stub detector. The fake exposes only
the read-only protocol methods and records every call, so a write attempt
would be visible as an unknown call name or a changed internal state.
"""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from opsmem.contracts.io import to_record
from opsmem.contracts.types import BoolPredicate, ContractRevision, Provenance
from opsmem.detector.types import (
    CurrentObservation,
    DetectionRequest,
    DetectionResult,
    PropertyResult,
    ReasonCode,
    Status,
)
from opsmem.gateway.assess import NO_CONTRACT, Gateway
from opsmem.gateway.disposition import Disposition
from opsmem.gateway.render import to_dict
from opsmem.gateway.types import CLAIM_NOTICE
from opsmem.repository.records import ClosureEntry

PBT = settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)

NOW = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
READ_METHODS = {"has_procedure_version", "closure", "contract_versions", "unread"}
REQUIRED_KEYS = {
    "claim_notice",
    "mode",
    "request",
    "contract",
    "detector",
    "unread",
    "disposition",
    "reasons",
    "snapshot",
    "error",
}


# ------------------------------------------------------------------- fakes
class FakeRepo:
    """Read-only in-memory repository that logs every call."""

    def __init__(self, data: dict) -> None:
        # data: pv -> {"closure": [ClosureEntry], "records": [ContractRecord]}
        self._data = data
        self.calls: list[str] = []

    def _log(self, name: str) -> None:
        self.calls.append(name)

    def has_procedure_version(self, pv):
        self._log("has_procedure_version")
        return pv in self._data

    def closure(self, pv):
        self._log("closure")
        return list(self._data[pv]["closure"])

    def contract_versions(self, pv):
        self._log("contract_versions")
        return list(self._data[pv]["records"])

    def unread(self, pv, *, contract_version_id=None):
        self._log("unread")
        recs = [r for r in self._data[pv]["records"] if r.contract_version_id == contract_version_id]
        read = {pid for r in recs for p in r.predicates for pid in p.reads}
        return sorted({e.property_id for e in self._data[pv]["closure"]} - read)


class StubDetector:
    def __init__(self, result: DetectionResult) -> None:
        self._result = result

    def check(self, request):
        return replace(
            self._result,
            procedure_version_id=request.procedure_version_id,
            decision_time=request.decision_time,
        )


# -------------------------------------------------------------- strategies
_pid = st.sampled_from(["p-a", "p-b", "p-c", "p-d", "p-e"])
_PV = "pv-1"

_provenance = Provenance("operator", "2025-01-01", "basis", "ids", False)


@st.composite
def revisions(draw, pv=_PV, revision=1):
    pids = draw(st.lists(_pid, min_size=1, max_size=3, unique=True))
    preds = [
        BoolPredicate(f"{pv}-contract-r{revision}-pr{i:02d}", pid, draw(st.booleans()))
        for i, pid in enumerate(pids)
    ]
    sup = None if revision == 1 else f"{pv}-contract-r{revision - 1}"
    return ContractRevision.build(pv, revision, preds, _provenance, sup)


@st.composite
def closures(draw):
    pids = draw(st.lists(_pid, min_size=0, max_size=5, unique=True))
    return [ClosureEntry(p, (_PV, f"n-{p}", p), ("USES", "HAS"), "bool", None) for p in pids]


@st.composite
def observations(draw):
    pids = draw(st.lists(_pid, min_size=0, max_size=5, unique=True))
    out = []
    for p in pids:
        age = draw(st.integers(min_value=0, max_value=300))
        out.append(
            CurrentObservation(
                p,
                draw(st.booleans()),
                "bool",
                None,
                NOW - timedelta(seconds=age),
                draw(st.booleans()),
            )
        )
    return tuple(out)


@st.composite
def detector_results(draw):
    summary = draw(st.sampled_from(list(Status)))
    n_props = draw(st.integers(min_value=0, max_value=3))
    props = tuple(
        PropertyResult(
            f"p-{i}",
            draw(st.sampled_from(list(Status))),
            draw(st.sampled_from(list(ReasonCode))),
            n=draw(st.one_of(st.none(), st.integers(0, 50))),
            lower=draw(st.one_of(st.none(), st.floats(-10, 10))),
            upper=draw(st.one_of(st.none(), st.floats(-10, 10))),
            seen=tuple(sorted(draw(st.sets(st.integers(0, 3), max_size=3)))),
            evidence_ids=tuple(sorted(draw(st.sets(st.sampled_from(["e1", "e2", "e3"]), max_size=3)))),
            path_nodes=("a", "b"),
            path_rels=("R",),
        )
        for i in range(n_props)
    )
    return DetectionResult(
        procedure_version_id=_PV,
        decision_time=NOW,
        summary=summary,
        summary_reason=draw(st.sampled_from(list(ReasonCode))),
        novelty_flag=draw(st.booleans()),
        uncertainty_flag=draw(st.booleans()),
        properties=props,
        detector_version="stub",
    )


@st.composite
def worlds(draw):
    """(repo data, request, detector result, chosen contract_version_id or None)."""
    n_rev = draw(st.integers(min_value=0, max_value=2))
    revs = [draw(revisions(revision=r)) for r in range(1, n_rev + 1)]
    known = draw(st.booleans()) or n_rev > 0
    data = {_PV: {"closure": draw(closures()), "records": [to_record(r) for r in revs]}} if known else {}
    pv = _PV if known else draw(st.sampled_from(["pv-unknown", "pv-other"]))
    request = DetectionRequest(pv, NOW, draw(observations()))
    explicit = None
    if revs and draw(st.booleans()):
        explicit = draw(st.sampled_from(revs)).contract_version_id
    return data, request, draw(detector_results()), explicit


# -------------------------------------------------------------- properties
@PBT
@given(world=worlds())
def test_assessment_is_deterministic_complete_serializable_and_read_only(world):
    # Feature: m4-gateway-refinement, Property 7
    data, request, det_result, explicit = world
    before = copy.deepcopy(data)
    repo = FakeRepo(data)
    gw = Gateway(repo, StubDetector(det_result))

    a1 = gw.assess(request, contract_version_id=explicit)
    a2 = gw.assess(request, contract_version_id=explicit)

    # determinism
    assert a1 == a2
    d1, d2 = to_dict(a1), to_dict(a2)
    assert d1 == d2
    assert json.dumps(d1, sort_keys=True) == json.dumps(d2, sort_keys=True)

    # completeness
    assert REQUIRED_KEYS <= set(d1)
    assert d1["claim_notice"] == CLAIM_NOTICE
    assert d1["mode"] == "TEST"
    assert d1["contract"] is not None and d1["detector"] is not None
    assert isinstance(d1["unread"], list)
    assert d1["disposition"] in {d.value for d in Disposition}
    assert d1["reasons"] and all(isinstance(r, str) for r in d1["reasons"])
    assert d1["snapshot"] is not None and d1["snapshot"]["snapshot_id"]
    assert d1["error"] is None

    # contract result matches the case
    known = bool(data) and bool(data[_PV]["records"])
    if known:
        assert d1["contract"]["contract_version_id"] != NO_CONTRACT
        expected = explicit or max(data[_PV]["records"], key=lambda r: r.revision).contract_version_id
        assert d1["contract"]["contract_version_id"] == expected
        assert d1["contract"]["predicates"]
    else:
        assert d1["contract"]["contract_version_id"] == NO_CONTRACT
        assert d1["contract"]["verdict"] == "UNKNOWN"
        assert d1["contract"]["predicates"] == []
        assert d1["disposition"] == Disposition.REVIEW.value
        assert NO_CONTRACT in d1["reasons"]

    # JSON round trip
    assert json.loads(json.dumps(d1)) == d1

    # no write: only read calls, repository state unchanged
    assert set(repo.calls) <= READ_METHODS
    assert data == before


@PBT
@given(world=worlds(), data=st.data())
def test_error_assessment_is_review_complete_and_serializable(world, data):
    # Feature: m4-gateway-refinement, Property 7: error paths stay complete and never ELIGIBLE
    repo_data, request, det_result, _ = world
    repo = FakeRepo(repo_data)
    gw = Gateway(repo, StubDetector(det_result))
    if repo_data and repo_data[_PV]["records"]:
        mode = data.draw(st.sampled_from(["foreign_id", "tampered_text"]))
        explicit = None
        if mode == "foreign_id":
            explicit = "not-a-version-of-this-pv"
        else:
            rec = max(repo_data[_PV]["records"], key=lambda r: r.revision)
            pr0 = rec.predicates[0]
            changed = pr0.spec_json.replace('"property_id":"', '"property_id":"x', 1)
            assert changed != pr0.spec_json
            bad = replace(pr0, spec_json=changed)
            repo_data[_PV]["records"] = [
                replace(r, predicates=(bad,) + r.predicates[1:]) if r is rec else r
                for r in repo_data[_PV]["records"]
            ]
        a = gw.assess(request, contract_version_id=explicit)
        assert a.error is not None
        assert a.disposition is not Disposition.ELIGIBLE
        assert a.disposition is Disposition.REVIEW
        d = to_dict(a)
        assert REQUIRED_KEYS <= set(d)
        assert d["claim_notice"] == CLAIM_NOTICE
        assert d["error"]["type"] and d["disposition"] == "REVIEW"
        assert json.loads(json.dumps(d)) == d
        assert set(repo.calls) <= READ_METHODS


def test_detector_exception_gives_error_assessment_not_eligible():
    class Boom:
        def check(self, request):
            raise RuntimeError("detector down")

    repo = FakeRepo({_PV: {"closure": [], "records": []}})
    a = Gateway(repo, Boom()).assess(DetectionRequest(_PV, NOW, ()))
    assert a.error == ("RuntimeError", "detector down")
    assert a.disposition is Disposition.REVIEW
    d = to_dict(a)
    assert json.loads(json.dumps(d)) == d
