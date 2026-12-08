"""Advisory gateway: assess a request and simulate (TEST mode only) an execution.

The Gateway reads through a read-only repository protocol and never writes.
It never grants authorization: ``simulate_execution`` needs a caller-supplied
``SimulatedAuthorization`` with ``test_mode`` True, rechecks the captured
state and fails closed on any change or error. The recheck compares the
active contract version id, the stored hash and the closure fingerprint, and
rebuilds the active record with ``from_record`` (recomputing the Content_Hash,
verifying READS and stored text): ``ContractIntegrityError`` gives
``contract_integrity``, any other error gives ``recheck_error``.
"""

from __future__ import annotations

from opsmem.contracts.evaluate import ContractResult, ContractVerdict, evaluate_contract
from opsmem.contracts.io import from_record
from opsmem.contracts.types import ContractIntegrityError
from opsmem.detector.config import DETECTOR_VERSION, DetectorConfig
from opsmem.detector.types import DetectionRequest, DetectionResult, Status
from opsmem.gateway.disposition import Disposition, decide
from opsmem.gateway.snapshot import Snapshot, build_snapshot, closure_fingerprint
from opsmem.gateway.types import (
    MODE,
    Assessment,
    DetectorLike,
    ExecStatus,
    ExecutionAttempt,
    GatewayRepository,
    SimulatedAuthorization,
)

NO_CONTRACT = "NO_CONTRACT"


def _no_contract_result() -> ContractResult:
    return ContractResult(
        contract_version_id=NO_CONTRACT,
        revision=0,
        content_hash="",
        verdict=ContractVerdict.UNKNOWN,
        predicates=(),
    )


class Gateway:
    MODE = MODE

    def __init__(
        self,
        repo: GatewayRepository,
        detector: DetectorLike,
        config: DetectorConfig = DetectorConfig(),
    ) -> None:
        self._repo = repo
        self._detector = detector
        self._config = config

    # ------------------------------------------------------------------ assess
    def assess(
        self, request: DetectionRequest, *, contract_version_id: str | None = None
    ) -> Assessment:
        try:
            return self._assess(request, contract_version_id)
        except Exception as exc:  # fail closed: never ELIGIBLE on an internal error
            return Assessment(
                request=request,
                contract=None,
                detector=None,
                unread=(),
                disposition=Disposition.REVIEW,
                reasons=(f"ERROR: {type(exc).__name__}: {exc}",),
                snapshot=None,
                error=(type(exc).__name__, str(exc)),
            )

    def _assess(self, request: DetectionRequest, contract_version_id: str | None) -> Assessment:
        pv = request.procedure_version_id
        known = self._repo.has_procedure_version(pv)
        records = self._repo.contract_versions(pv) if known else []

        detector_result = self._detector.check(request)
        closure = self._repo.closure(pv) if known else []

        if not records:
            contract = _no_contract_result()
            disposition, reason = decide(contract.verdict, detector_result.summary, 0)
            return Assessment(
                request=request,
                contract=contract,
                detector=detector_result,
                unread=(),
                disposition=disposition,
                reasons=(NO_CONTRACT, reason),
                snapshot=self._snapshot(request, None, None, closure),
            )

        if contract_version_id is None:
            record = max(records, key=lambda r: r.revision)
        else:
            matches = [r for r in records if r.contract_version_id == contract_version_id]
            if not matches:
                raise ValueError(
                    f"contract version {contract_version_id!r} does not belong to {pv!r}"
                )
            record = matches[0]

        revision = from_record(record)  # verifies READS and the Content_Hash
        contract = evaluate_contract(
            revision, request.observations, request.decision_time, self._config
        )
        unread = tuple(
            self._repo.unread(pv, contract_version_id=record.contract_version_id)
        )
        disposition, reason = decide(
            contract.verdict, detector_result.summary, len(detector_result.properties)
        )
        return Assessment(
            request=request,
            contract=contract,
            detector=detector_result,
            unread=unread,
            disposition=disposition,
            reasons=(reason,),
            snapshot=self._snapshot(request, record.contract_version_id, record.content_hash, closure),
        )

    def _snapshot(
        self,
        request: DetectionRequest,
        contract_version_id: str | None,
        contract_hash: str | None,
        closure,
    ) -> Snapshot:
        return build_snapshot(
            request,
            contract_version_id=contract_version_id,
            contract_hash=contract_hash,
            closure=closure,
            detector_version=DETECTOR_VERSION,
            detector_config=self._config.to_dict(),
        )

    # ------------------------------------------------------ simulated execution
    def simulate_execution(
        self, assessment: Assessment, authorization: SimulatedAuthorization | None
    ) -> ExecutionAttempt:
        """TEST mode only. Refuses without a test-mode authorization and an
        ELIGIBLE disposition; rechecks the captured state; fails closed."""
        if authorization is None or authorization.test_mode is not True:
            return ExecutionAttempt(
                ExecStatus.REFUSED, ("no test-mode simulated authorization supplied",), ()
            )
        if (
            assessment.error is not None
            or assessment.disposition is not Disposition.ELIGIBLE
            or assessment.snapshot is None
        ):
            return ExecutionAttempt(
                ExecStatus.REFUSED,
                (f"disposition is {assessment.disposition.value}, not eligible",),
                (),
            )
        snap = assessment.snapshot
        try:
            pv = snap.procedure_version_id
            changed: list[str] = []
            if not self._repo.has_procedure_version(pv):
                changed.append("procedure_version_id")
                records = []
                closure = []
            else:
                records = self._repo.contract_versions(pv)
                closure = self._repo.closure(pv)
            active = max(records, key=lambda r: r.revision) if records else None
            if active is None or active.contract_version_id != snap.contract_version_id:
                changed.append("contract_version_id")
            if active is None or active.content_hash != snap.contract_hash:
                changed.append("contract_hash")
            if active is not None:
                try:
                    from_record(active)  # recompute the hash, verify READS and text
                except ContractIntegrityError:
                    changed.append("contract_integrity")
                except Exception:
                    changed.append("recheck_error")
            if closure_fingerprint(closure) != snap.closure_fingerprint:
                changed.append("closure_fingerprint")
        except Exception as exc:
            return ExecutionAttempt(
                ExecStatus.FAILED_CLOSED,
                (f"recheck error: {type(exc).__name__}: {exc}",),
                ("recheck_error",),
            )
        if changed:
            return ExecutionAttempt(
                ExecStatus.FAILED_CLOSED,
                ("state changed since assessment",),
                tuple(changed),
            )
        # The supplied disposition is not trusted: recompute the assessment from the
        # store and the detector and require it to equal the supplied one.
        try:
            fresh = self.assess(
                assessment.request, contract_version_id=snap.contract_version_id
            )
        except Exception as exc:
            return ExecutionAttempt(
                ExecStatus.FAILED_CLOSED,
                (f"recheck error: {type(exc).__name__}",),
                ("recheck_error",),
            )
        if fresh.error is not None:
            return ExecutionAttempt(
                ExecStatus.FAILED_CLOSED,
                (f"recheck error: {fresh.error[0]}",),
                ("recheck_error",),
            )
        if (
            fresh.disposition is not Disposition.ELIGIBLE
            or fresh.snapshot is None
            or fresh.snapshot.snapshot_id != snap.snapshot_id
            or fresh != assessment
        ):
            return ExecutionAttempt(
                ExecStatus.FAILED_CLOSED,
                ("supplied assessment differs from a fresh assessment",),
                ("assessment_mismatch",),
            )
        return ExecutionAttempt(
            ExecStatus.SIMULATED_RAN, ("simulated run in TEST mode; nothing executed",), ()
        )


__all__ = ["Gateway", "NO_CONTRACT"]
