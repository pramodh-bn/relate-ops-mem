"""Gateway types: protocols, Assessment and the simulated execution records.

``Snapshot`` lives in ``gateway/snapshot.py`` and is only referenced for typing,
so this module has no import dependency on it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Protocol

from opsmem.contracts.evaluate import ContractResult
from opsmem.detector.types import DetectionRequest, DetectionResult
from opsmem.gateway.disposition import Disposition
from opsmem.repository.records import ClosureEntry, ContractRecord

if TYPE_CHECKING:  # pragma: no cover
    from opsmem.gateway.snapshot import Snapshot

MODE = "TEST"

CLAIM_NOTICE = (
    "OpsMem is advisory procedure-specific familiarity. It is not safety certification "
    "and not authorization. Evidence is synthetic. In this synthetic setting, connected "
    "history added harm detection over contract-only checks and over other-procedure "
    "history (H0, with the asymmetric version-compatibility confound), at a high review "
    "burden. No familiarity result grants authorization. Mode: TEST."
)


class GatewayRepository(Protocol):
    """Read-only view of the store. Deliberately has no write methods."""

    def has_procedure_version(self, pv: str) -> bool: ...

    def closure(self, pv: str) -> list[ClosureEntry]: ...

    def contract_versions(self, pv: str) -> list[ContractRecord]: ...

    def unread(self, pv: str, *, contract_version_id: str | None = None) -> list[str]: ...


class DetectorLike(Protocol):
    def check(self, request: DetectionRequest) -> DetectionResult: ...


@dataclass(frozen=True)
class Assessment:
    request: DetectionRequest
    contract: ContractResult | None
    detector: DetectionResult | None
    unread: tuple[str, ...]
    disposition: Disposition
    reasons: tuple[str, ...]
    snapshot: "Snapshot | None"
    claim_notice: str = CLAIM_NOTICE
    mode: str = MODE
    error: tuple[str, str] | None = None  # (exception type, message)


@dataclass(frozen=True)
class SimulatedAuthorization:
    """Supplied by the caller, never by the Gateway. ``test_mode`` must be True."""

    granted_by: str
    test_mode: bool


class ExecStatus(str, Enum):
    REFUSED = "REFUSED"
    FAILED_CLOSED = "FAILED_CLOSED"
    SIMULATED_RAN = "SIMULATED_RAN"


@dataclass(frozen=True)
class ExecutionAttempt:
    status: ExecStatus
    reasons: tuple[str, ...]
    changed_fields: tuple[str, ...]
    mode: str = MODE
