"""Property 9: simulated execution succeeds only for an eligible, unchanged state.

**Validates: Requirements 8.2, 8.3, 8.4, 8.5, 8.6, 8.8**

Self-contained fakes (no shared helper) so this file does not depend on other tasks.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone

from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.detector.config import DETECTOR_VERSION, DetectorConfig
from opsmem.detector.types import CurrentObservation, DetectionRequest
from opsmem.gateway.assess import Gateway
from opsmem.gateway.disposition import Disposition
from opsmem.gateway.snapshot import build_snapshot
from opsmem.gateway.types import Assessment, ExecStatus, SimulatedAuthorization
from opsmem.repository.records import ClosureEntry, ContractRecord

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)
PV = "pv-1"
CFG = DetectorConfig()
SETTINGS = settings(max_examples=100, deadline=None)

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
hashes = st.text(alphabet="0123456789abcdef", min_size=8, max_size=16)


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
    def check(self, request):  # never used by simulate_execution
        raise AssertionError("detector must not be called during simulate_execution")


def _record(rev: int, h: str) -> ContractRecord:
    return ContractRecord(
        contract_version_id=f"cv-{rev}",
        procedure_version_id=PV,
        revision=rev,
        supersedes=None if rev == 1 else f"cv-{rev - 1}",
        content_hash=h,
        provenance_json="{}",
        predicates=(),
    )


REQUEST = DetectionRequest(
    procedure_version_id=PV,
    decision_time=T0,
    observations=(CurrentObservation("p1", 1.0, "float", "W", T0),),
)


def _assessment(repo: FakeRepo, disposition=Disposition.ELIGIBLE, error=None) -> Assessment:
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
        disposition=disposition,
        reasons=("test",),
        snapshot=snap,
        error=error,
    )


AUTH = SimulatedAuthorization(granted_by="tester", test_mode=True)


def _gateway(repo: FakeRepo) -> Gateway:
    return Gateway(repo, StubDetector(), CFG)


@st.composite
def worlds(draw):
    n_rev = draw(st.integers(1, 3))
    records = [_record(i, draw(hashes) + f"-{i}") for i in range(1, n_rev + 1)]
    return FakeRepo(True, records, draw(closures))


MUTATIONS = [
    "none",
    "new_revision",
    "closure",
    "hash",
    "unknown_pv",
    "raise_has_pv",
    "raise_closure",
    "raise_contract_versions",
]


def _mutate(repo: FakeRepo, name: str, extra: ClosureEntry) -> set[str]:
    """Apply the mutation; return the expected changed field set (empty if none/raised)."""
    if name == "none":
        return set()
    if name == "new_revision":
        top = max(r.revision for r in repo.records)
        repo.records.append(_record(top + 1, "newhash-new"))
        return {"contract_version_id", "contract_hash"}
    if name == "closure":
        repo.closure_entries.append(
            ClosureEntry("zz-" + extra.property_id, extra.path_nodes, extra.path_rels, extra.type, extra.unit)
        )
        return {"closure_fingerprint"}
    if name == "hash":
        top = max(repo.records, key=lambda r: r.revision)
        repo.records[repo.records.index(top)] = ContractRecord(
            top.contract_version_id,
            top.procedure_version_id,
            top.revision,
            top.supersedes,
            top.content_hash + "-tampered",
            top.provenance_json,
            top.predicates,
        )
        return {"contract_hash"}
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
    no_snapshot = Assessment(
        request=REQUEST,
        contract=None,
        detector=None,
        unread=(),
        disposition=Disposition.ELIGIBLE,
        reasons=(),
        snapshot=None,
    )
    assert gw.simulate_execution(no_snapshot, AUTH).status is ExecStatus.REFUSED


def test_fake_repository_has_no_write_methods():
    public = {n for n in dir(FakeRepo) if not n.startswith("_")}
    assert not any(w in n for n in public for w in ("add", "write", "delete", "update", "put"))
