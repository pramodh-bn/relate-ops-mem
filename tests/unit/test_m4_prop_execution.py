"""Property 9: recheck outcome matches the mutation (M4 Property 9, rewritten in M5).

**Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8**

Simulated execution succeeds only for an eligible, unchanged state. The fake
repository serves real, hash-consistent contract records built with
``ContractRevision.build`` and ``opsmem.contracts.io.to_record``. Self-contained
fakes (no shared helper) so this file does not depend on other tasks.

Codex review F1: ``simulate_execution`` re-runs ``assess`` and requires the
supplied assessment to equal it. ELIGIBLE assessments here therefore come from a
real ``Gateway.assess`` call (real contract evaluation, stub detector returning
FAMILIAR). A hand-built ELIGIBLE assessment (``fabricated``) or a real one with a
replaced field (``altered``) gives FAILED_CLOSED with ``assessment_mismatch``.
"""

from __future__ import annotations

import copy
import dataclasses
import json
from datetime import datetime, timezone

from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from opsmem.contracts.evaluate import ContractVerdict
from opsmem.contracts.io import to_record
from opsmem.contracts.types import (
    BoolPredicate,
    ContractRevision,
    LinearPredicate,
    Provenance,
    canonical_json,
)
from opsmem.detector.config import DETECTOR_VERSION, DetectorConfig
from opsmem.detector.types import (
    CurrentObservation,
    DetectionRequest,
    DetectionResult,
    PropertyResult,
    ReasonCode,
    Status,
)
from opsmem.gateway.assess import Gateway
from opsmem.gateway.disposition import Disposition
from opsmem.gateway.snapshot import build_snapshot
from opsmem.gateway.types import Assessment, ExecStatus, SimulatedAuthorization
from opsmem.repository.records import ClosureEntry, ContractRecord

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)
PV = "pv-1"
CFG = DetectorConfig()
# Phase.explain is left out: it adds nothing to a reported counterexample here.
SETTINGS = settings(
    max_examples=100,
    deadline=None,
    phases=[Phase.explicit, Phase.reuse, Phase.generate, Phase.target, Phase.shrink],
)

ident = st.text(alphabet="abcdefgh0123", min_size=1, max_size=5)
entry = st.builds(
    ClosureEntry,
    property_id=ident,
    path_nodes=st.lists(ident, min_size=1, max_size=3).map(tuple),
    path_rels=st.lists(ident, max_size=2).map(tuple),
    type=st.sampled_from(["float", "bool", "int"]),
    unit=st.one_of(st.none(), st.sampled_from(["W", "s"])),
)
closures = st.lists(entry, min_size=1, max_size=5, unique_by=lambda e: e.property_id)
PROV = Provenance(
    author_role="test-author",
    authored_on="2025-01-01",
    basis="synthetic test records",
    id_source="test",
    holdout_labels_viewed=False,
)


class FakeRepo:
    """Read-only protocol methods over mutable in-memory state. Records every call."""

    def __init__(self, known: bool, records: list, closure: list) -> None:
        self.known = known
        self.records = list(records)
        self.closure_entries = list(closure)
        self.raise_in: str | None = None
        self.calls: list[str] = []

    def _maybe_raise(self, name: str) -> None:
        self.calls.append(name)
        if self.raise_in == name:
            raise RuntimeError(f"boom in {name}")

    def has_procedure_version(self, pv):
        self._maybe_raise("has_procedure_version")
        return self.known

    def closure(self, pv):
        self._maybe_raise("closure")
        return list(self.closure_entries)

    def contract_versions(self, pv):
        self._maybe_raise("contract_versions")
        return list(self.records)

    def unread(self, pv, *, contract_version_id=None):
        self._maybe_raise("unread")
        return []

    def state(self):
        return copy.deepcopy((self.known, self.records, self.closure_entries))


class StubDetector:
    """Deterministic FAMILIAR result with one property (the real detector is not needed)."""

    def check(self, request):
        return DetectionResult(
            procedure_version_id=request.procedure_version_id,
            decision_time=request.decision_time,
            summary=Status.FAMILIAR,
            summary_reason=ReasonCode.OK,
            novelty_flag=False,
            uncertainty_flag=False,
            properties=(PropertyResult("p1", Status.FAMILIAR, ReasonCode.OK, n=5),),
            detector_version="stub",
        )


def _revision(rev: int, predicates, supersedes: str | None) -> ContractRevision:
    return ContractRevision.build(PV, rev, predicates, PROV, supersedes=supersedes)


def _record(rev: int, predicates, supersedes: str | None = None) -> ContractRecord:
    """A real, hash-consistent stored record."""
    return to_record(_revision(rev, predicates, supersedes))


REQUEST = DetectionRequest(
    procedure_version_id=PV,
    decision_time=T0,
    observations=(
        CurrentObservation("p1", 1.0, "float", "W", T0),
        CurrentObservation("b1", True, "bool", None, T0),
    ),
)
# Same request without observations: the contract is UNKNOWN, so the real
# assessment is REVIEW, never ELIGIBLE.
EMPTY_REQUEST = DetectionRequest(procedure_version_id=PV, decision_time=T0, observations=())


def _gateway(repo: FakeRepo) -> Gateway:
    return Gateway(repo, StubDetector(), CFG)


def _assessment(repo: FakeRepo, disposition=Disposition.ELIGIBLE, error=None) -> Assessment:
    """A real assessment from ``Gateway.assess``. A ``disposition`` or ``error``
    other than the real values replaces that field on the real assessment."""
    active = max(repo.records, key=lambda r: r.revision)
    real = _gateway(repo).assess(REQUEST, contract_version_id=active.contract_version_id)
    assert real.error is None and real.disposition is Disposition.ELIGIBLE
    if disposition is not Disposition.ELIGIBLE:
        real = dataclasses.replace(real, disposition=disposition)
    if error is not None:
        real = dataclasses.replace(real, error=error)
    return real


def _fabricated(repo: FakeRepo) -> Assessment:
    """The shape the old helper built: ELIGIBLE with no contract and no detector result."""
    active = max(repo.records, key=lambda r: r.revision)
    snap = build_snapshot(
        REQUEST,
        contract_version_id=active.contract_version_id,
        contract_hash=active.content_hash,
        closure=repo.closure_entries,
        detector_version=DETECTOR_VERSION,
        detector_config=CFG.to_dict(),
    )
    return Assessment(
        request=REQUEST,
        contract=None,
        detector=None,
        unread=(),
        disposition=Disposition.ELIGIBLE,
        reasons=("test",),
        snapshot=snap,
    )


AUTH = SimulatedAuthorization(granted_by="tester", test_mode=True)


@st.composite
def predicate_lists(draw, closure):
    """1 to 3 predicates the REQUEST satisfies (p1 = 1.0 W, b1 = True), unique ids."""
    n = draw(st.integers(1, 3))
    preds = []
    for i in range(n):
        if draw(st.booleans()):
            preds.append(BoolPredicate(f"b{i}", "b1", True))
        else:
            threshold = draw(
                st.one_of(
                    st.integers(-5, 1),
                    st.floats(-1000, 1, allow_nan=False, allow_infinity=False),
                )
            )
            preds.append(LinearPredicate(f"l{i}", (("p1", 1),), threshold, "W"))
    return preds


@st.composite
def worlds(draw):
    closure = draw(closures)
    closure = [e for e in closure if e.property_id not in ("p1", "b1")]
    closure += [
        ClosureEntry("p1", ("n1",), (), "float", "W"),
        ClosureEntry("b1", ("n2",), (), "bool", None),
    ]
    n_rev = draw(st.integers(1, 3))
    records = []
    for i in range(1, n_rev + 1):
        prev = records[-1].contract_version_id if records else None
        records.append(_record(i, draw(predicate_lists(closure)), prev))
    return FakeRepo(True, records, closure)


MUTATIONS = [
    "none",
    "new_revision",
    "closure",
    "hash",
    "unknown_pv",
    "raise_has_pv",
    "raise_closure",
    "raise_contract_versions",
    "predicate_text",
    "predicate_text_rehash",
    "reads",
    "not_json",
    "provenance_keys",
]


def _alter_text(spec_json: str) -> str:
    """Change the predicate text without changing the property ids it reads."""
    spec = json.loads(spec_json)
    if spec["kind"] == "bool_equals":
        spec["required"] = not spec["required"]
    else:
        spec["threshold"] = spec["threshold"] + 1
    out = canonical_json(spec)
    assert out != spec_json
    return out


def _replace_active(repo: FakeRepo, **changes) -> None:
    top = max(repo.records, key=lambda r: r.revision)
    new = dataclasses.replace(top, **changes)
    assert new != top  # every mutation changes the record
    repo.records[repo.records.index(top)] = new


def _replace_predicate(repo: FakeRepo, index: int, **changes) -> None:
    top = max(repo.records, key=lambda r: r.revision)
    preds = list(top.predicates)
    preds[index] = dataclasses.replace(preds[index], **changes)
    _replace_active(repo, predicates=tuple(preds))


def _mutate(repo: FakeRepo, name: str, extra: ClosureEntry) -> set[str]:
    """Apply the mutation; return the expected changed field set (empty if none/raised)."""
    if name == "none":
        return set()
    if name == "new_revision":
        top = max(repo.records, key=lambda r: r.revision)
        new_pred = BoolPredicate("n0", repo.closure_entries[0].property_id, True)
        repo.records.append(_record(top.revision + 1, [new_pred], top.contract_version_id))
        return {"contract_version_id", "contract_hash"}
    if name == "closure":
        repo.closure_entries.append(
            ClosureEntry("zz-" + extra.property_id, extra.path_nodes, extra.path_rels, extra.type, extra.unit)
        )
        return {"closure_fingerprint"}
    if name == "hash":
        top = max(repo.records, key=lambda r: r.revision)
        _replace_active(repo, content_hash=top.content_hash + "-tampered")
        return {"contract_hash", "contract_integrity"}
    if name == "predicate_text":
        # text changed, reads unchanged, stored hash kept
        top = max(repo.records, key=lambda r: r.revision)
        _replace_predicate(repo, 0, spec_json=_alter_text(top.predicates[0].spec_json))
        return {"contract_integrity"}
    if name == "predicate_text_rehash":
        # text changed on the last predicate; stored hash explicitly equal to the
        # snapshot hash (the M4 fail-open path: stored-hash comparison alone passes)
        top = max(repo.records, key=lambda r: r.revision)
        snapshot_hash = top.content_hash
        _replace_predicate(
            repo, -1, spec_json=_alter_text(top.predicates[-1].spec_json)
        )
        assert max(repo.records, key=lambda r: r.revision).content_hash == snapshot_hash
        return {"contract_integrity"}
    if name == "reads":
        top = max(repo.records, key=lambda r: r.revision)
        old = top.predicates[0].reads
        _replace_predicate(repo, 0, reads=tuple(sorted(old + ("zz-extra",))))
        return {"contract_integrity"}
    if name == "not_json":
        _replace_predicate(repo, 0, spec_json="not json {")
        return {"contract_integrity"}
    if name == "provenance_keys":
        _replace_active(repo, provenance_json="{}")
        return {"contract_integrity"}
    if name == "unknown_pv":
        repo.known = False
        return {"procedure_version_id", "contract_version_id", "contract_hash", "closure_fingerprint"}
    repo.raise_in = {
        "raise_has_pv": "has_procedure_version",
        "raise_closure": "closure",
        "raise_contract_versions": "contract_versions",
    }[name]
    return {"recheck_error"}


@SETTINGS
@given(repo=worlds(), mutation=st.sampled_from(MUTATIONS), extra=entry)
def test_eligible_recheck_outcome_matches_mutation(repo, mutation, extra):
    assessment = _assessment(repo)
    expected = _mutate(repo, mutation, extra)
    before = repo.state()
    attempt = _gateway(repo).simulate_execution(assessment, AUTH)

    assert attempt.mode == "TEST"
    assert repo.state() == before  # nothing written
    if mutation == "none":
        assert attempt.status is ExecStatus.SIMULATED_RAN
        assert attempt.changed_fields == ()
    else:
        assert attempt.status is ExecStatus.FAILED_CLOSED
        assert set(attempt.changed_fields) == expected
        assert attempt.changed_fields  # names the differing field(s)


@SETTINGS
@given(
    repo=worlds(),
    disposition=st.sampled_from([d for d in Disposition if d is not Disposition.ELIGIBLE]),
    mutation=st.sampled_from(["none", "new_revision", "closure", "hash"]),
    extra=entry,
)
def test_non_eligible_is_refused_whatever_the_state(repo, disposition, mutation, extra):
    assessment = _assessment(repo, disposition=disposition)
    _mutate(repo, mutation, extra)
    before = repo.state()
    attempt = _gateway(repo).simulate_execution(assessment, AUTH)
    assert attempt.status is ExecStatus.REFUSED
    assert attempt.changed_fields == ()
    assert repo.state() == before


@SETTINGS
@given(
    repo=worlds(),
    auth=st.one_of(
        st.none(),
        st.builds(SimulatedAuthorization, granted_by=st.text(max_size=5), test_mode=st.just(False)),
    ),
    mutation=st.sampled_from(MUTATIONS[:4]),
    extra=entry,
)
def test_missing_or_non_test_authorization_is_refused(repo, auth, mutation, extra):
    assessment = _assessment(repo)
    _mutate(repo, mutation, extra)
    attempt = _gateway(repo).simulate_execution(assessment, auth)
    assert attempt.status is ExecStatus.REFUSED
    assert attempt.status is not ExecStatus.SIMULATED_RAN


@SETTINGS
@given(repo=worlds())
def test_error_assessment_or_missing_snapshot_is_refused(repo):
    gw = _gateway(repo)
    with_error = _assessment(repo, error=("RuntimeError", "x"))
    assert gw.simulate_execution(with_error, AUTH).status is ExecStatus.REFUSED
    no_snapshot = dataclasses.replace(_assessment(repo), snapshot=None)
    assert gw.simulate_execution(no_snapshot, AUTH).status is ExecStatus.REFUSED


def test_fake_repository_has_no_write_methods():
    public = {n for n in dir(FakeRepo) if not n.startswith("_")}
    assert not any(w in n for n in public for w in ("add", "write", "delete", "update", "put"))


# ---- Codex review F1: a supplied ELIGIBLE assessment is not trusted ----------


def _altered(repo: FakeRepo, how: str) -> Assessment:
    real = _assessment(repo)
    if how == "review_made_eligible":
        review = _gateway(repo).assess(
            EMPTY_REQUEST, contract_version_id=real.snapshot.contract_version_id
        )
        assert review.disposition is Disposition.REVIEW
        return dataclasses.replace(review, disposition=Disposition.ELIGIBLE)
    if how == "contract_replaced":
        other = dataclasses.replace(real.contract, verdict=ContractVerdict.INVALID)
        return dataclasses.replace(real, contract=other)
    if how == "contract_dropped":
        return dataclasses.replace(real, contract=None)
    if how == "detector_replaced":
        other = dataclasses.replace(real.detector, detector_version="other")
        return dataclasses.replace(real, detector=other)
    if how == "unread_added":
        return dataclasses.replace(real, unread=("x",))
    raise AssertionError(how)


ALTERATIONS = [
    "review_made_eligible",
    "contract_replaced",
    "contract_dropped",
    "detector_replaced",
    "unread_added",
]


@SETTINGS
@given(repo=worlds())
def test_fabricated_eligible_assessment_never_runs(repo):
    before = repo.state()
    attempt = _gateway(repo).simulate_execution(_fabricated(repo), AUTH)
    assert attempt.status is ExecStatus.FAILED_CLOSED
    assert attempt.status is not ExecStatus.SIMULATED_RAN
    assert attempt.changed_fields == ("assessment_mismatch",)
    assert repo.state() == before


@SETTINGS
@given(repo=worlds(), how=st.sampled_from(ALTERATIONS))
def test_altered_assessment_never_runs(repo, how):
    altered = _altered(repo, how)
    before = repo.state()
    attempt = _gateway(repo).simulate_execution(altered, AUTH)
    assert attempt.status is ExecStatus.FAILED_CLOSED
    assert attempt.changed_fields == ("assessment_mismatch",)
    assert repo.state() == before


@SETTINGS
@given(repo=worlds())
def test_detector_error_in_fresh_assessment_fails_closed(repo):
    assessment = _assessment(repo)

    class Boom:
        def check(self, request):
            raise RuntimeError("detector down")

    attempt = Gateway(repo, Boom(), CFG).simulate_execution(assessment, AUTH)
    assert attempt.status is ExecStatus.FAILED_CLOSED
    assert attempt.changed_fields == ("recheck_error",)
