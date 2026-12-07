"""Rendering stays inside the ADR-007 narrowed claim (Requirements 7.2 to 7.7)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from opsmem.contracts.evaluate import (
    ContractResult,
    ContractVerdict,
    PredicateReason,
    PredicateResult,
    PredicateState,
)
from opsmem.detector.config import DetectorConfig
from opsmem.detector.types import (
    CurrentObservation,
    DetectionRequest,
    DetectionResult,
    PropertyResult,
    ReasonCode,
    Status,
)
from opsmem.gateway import render
from opsmem.gateway.disposition import Disposition
from opsmem.gateway.render import find_forbidden, render_text, to_dict
from opsmem.gateway.snapshot import build_snapshot
from opsmem.gateway.types import CLAIM_NOTICE, Assessment

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
PV = "t4101-procedure_1-v1"

# Words the owner forbids, matched as whole words in rendered output.
WORDS = re.compile(r"\b(" + "sa" + "fe|appro" + "ved|authori" + "zed|guaran" + "tee[ds]?" + r")\b", re.I)
PHRASES = (
    "is sa" + "fe", "sa" + "fe to", "appro" + "ved", "certi" + "fied", "guaran" + "teed",
    "validated " + "by", "authori" + "zed by", "production" + "-ready",
)


def _pred(state: PredicateState, pid: str = "pr04") -> PredicateResult:
    return PredicateResult(
        predicate_id=pid, kind="linear_ge", state=state,
        reason=PredicateReason.OK,
        inputs=(("cap", 100), ("load", 90)), computed=10, threshold=45, unit="W",
    )


def _prop(status: Status) -> PropertyResult:
    return PropertyResult(
        property_id="t4101-p01", status=status, reason=ReasonCode.OK, n=30,
        lower=0.0, upper=80.0, evidence_ids=("ex2", "ex1"),
        path_nodes=("proc", "comp", "prop"), path_rels=("HAS", "HAS_PROPERTY"),
        current_value=50, type="float", unit="W", observed_at=NOW,
    )


def _assessment(disp: Disposition, verdict: ContractVerdict, summary: Status,
                state: PredicateState, error=None) -> Assessment:
    req = DetectionRequest(
        PV, NOW,
        (CurrentObservation("t4101-p01", 50, "float", "W", NOW, False),),
    )
    contract = ContractResult(
        f"{PV}-contract-r2", 2, "ab" * 32, verdict, (_pred(state),),
    )
    det = DetectionResult(
        PV, NOW, summary, ReasonCode.OK, False, False, (_prop(summary),),
        config=DetectorConfig(), detector_version="opsmem-detector-m2-0.1.0",
    )
    snap = build_snapshot(
        req, contract_version_id=contract.contract_version_id,
        contract_hash=contract.content_hash, closure=[],
        detector_version=det.detector_version, detector_config=det.config.to_dict(),
    )
    return Assessment(
        request=req, contract=contract, detector=det, unread=("t4101-p07",),
        disposition=disp, reasons=(f"reason for {disp.value}",), snapshot=snap, error=error,
    )


CASES = {
    Disposition.REJECT: (ContractVerdict.INVALID, Status.FAMILIAR, PredicateState.FALSE),
    Disposition.REVIEW: (ContractVerdict.UNKNOWN, Status.FAMILIAR, PredicateState.UNKNOWN),
    Disposition.ELIGIBLE: (ContractVerdict.VALID, Status.FAMILIAR, PredicateState.TRUE),
    Disposition.ADVISORY_REVIEW: (ContractVerdict.VALID, Status.UNFAMILIAR, PredicateState.TRUE),
}


def _sample(disp: Disposition) -> Assessment:
    v, s, st = CASES[disp]
    return _assessment(disp, v, s, st)


def test_module_source_has_no_forbidden_phrases():
    src = Path(render.__file__).read_text(encoding="utf-8")
    assert find_forbidden(src) == []
    assert not WORDS.search(src)
    low = src.lower()
    assert [p for p in PHRASES if p in low] == []


@pytest.mark.parametrize("disp", list(Disposition))
def test_rendered_text_has_no_forbidden_wording(disp):
    a = _sample(disp)
    text = render_text(a)
    dumped = json.dumps(to_dict(a), sort_keys=True)
    for blob in (text, dumped):
        assert not WORDS.search(blob), WORDS.search(blob)
        assert find_forbidden(blob) == []
        low = blob.lower()
        assert [p for p in PHRASES if p in low] == []


def test_notice_content():
    n = CLAIM_NOTICE.lower()
    assert "advisory" in n
    assert "not safety certification" in n
    assert "not authorization" in n
    assert "synthetic" in n
    assert "connected history added harm detection over contract-only checks" in n
    assert "other-procedure history" in n
    assert "high review burden" in n
    assert "mode: test" in n
    assert find_forbidden(CLAIM_NOTICE) == []


@pytest.mark.parametrize("disp", list(Disposition))
def test_notice_and_sections_in_order(disp):
    a = _sample(disp)
    text = render_text(a)
    assert text.startswith(CLAIM_NOTICE)
    assert to_dict(a)["claim_notice"] == CLAIM_NOTICE
    assert to_dict(a)["mode"] == "TEST"
    order = ["REQUEST", "CONTRACT", "DETECTOR", "UNREAD", "DISPOSITION", "SNAPSHOT"]
    pos = [text.index("\n" + s + "\n") for s in order]
    assert pos == sorted(pos)


def test_text_shows_evidence_paths_unread_and_snapshot():
    a = _sample(Disposition.ADVISORY_REVIEW)
    text = render_text(a)
    assert "evidence executions: ex1, ex2" in text
    assert "proc -[HAS]-> comp -[HAS_PROPERTY]-> prop" in text
    assert "t4101-p07" in text
    assert a.snapshot.snapshot_id in text
    assert f"{PV}-contract-r2" in text and "ab" * 32 in text


def test_eligible_text_states_separate_authorization_required():
    text = render_text(_sample(Disposition.ELIGIBLE)).lower()
    assert "separate normal authorization is still required" in text
    assert "familiarity grants none" in text
    other = render_text(_sample(Disposition.ADVISORY_REVIEW)).lower()
    assert "separate normal authorization is still required" not in other


def test_reject_text_names_false_predicates_and_inputs():
    text = render_text(_sample(Disposition.REJECT))
    tail = text[text.index("DISPOSITION"):]
    assert "pr04" in tail and "FALSE" in tail
    assert "('cap', 100)" not in tail  # inputs rendered as id=value
    assert "cap=100" in tail and "load=90" in tail


def test_error_assessment_renders():
    a = _assessment(Disposition.REVIEW, ContractVerdict.UNKNOWN, Status.UNKNOWN,
                    PredicateState.UNKNOWN, error=("ContractIntegrityError", "hash mismatch"))
    text = render_text(a)
    assert "ContractIntegrityError" in text
    assert to_dict(a)["error"] == {"type": "ContractIntegrityError", "message": "hash mismatch"}


def test_minimal_assessment_without_contract_or_detector():
    req = DetectionRequest("unknown-pv", NOW, ())
    a = Assessment(request=req, contract=None, detector=None, unread=(),
                   disposition=Disposition.REVIEW, reasons=("NO_CONTRACT",), snapshot=None)
    text = render_text(a)
    assert "NO_CONTRACT" in text
    d = to_dict(a)
    assert d["contract"] is None and d["detector"] is None and d["snapshot"] is None
    json.dumps(d, sort_keys=True)


@pytest.mark.parametrize("disp", list(Disposition))
def test_to_dict_json_serializable_and_deterministic(disp):
    a = _sample(disp)
    s1 = json.dumps(to_dict(a), sort_keys=True)
    s2 = json.dumps(to_dict(_sample(disp)), sort_keys=True)
    assert s1 == s2
    assert render_text(a) == render_text(_sample(disp))


def test_find_forbidden_detects_each_phrase():
    for p in PHRASES:
        assert find_forbidden(f"x {p} y")
    assert find_forbidden("The change was Approved.")
    assert find_forbidden("no " + "guaran" + "tee here")
    assert find_forbidden("safety certification, authorization") == []
