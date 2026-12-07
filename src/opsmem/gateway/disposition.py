"""Advisory disposition table (frozen rule, MASTER_SPEC "Disposition").

Contract INVALID -> REJECT; contract UNKNOWN -> REVIEW (no automatic
execution); contract VALID and all properties FAMILIAR -> eligible for a
separate normal authorization; anything else -> advisory review. No
familiarity verdict grants authorization.
"""

from __future__ import annotations

from enum import Enum

from opsmem.contracts.evaluate import ContractVerdict
from opsmem.detector.types import Status


class Disposition(str, Enum):
    REJECT = "REJECT"
    REVIEW = "REVIEW"  # contract UNKNOWN: no automatic execution
    ELIGIBLE = "ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION"
    ADVISORY_REVIEW = "ADVISORY_REVIEW"


def decide(
    verdict: ContractVerdict, summary: Status, n_property_results: int
) -> tuple[Disposition, str]:
    """Return the disposition and its reason. Total over all inputs."""
    if verdict is ContractVerdict.INVALID:
        return Disposition.REJECT, "contract INVALID"
    if verdict is ContractVerdict.UNKNOWN:
        return Disposition.REVIEW, "contract UNKNOWN: no automatic execution"
    if verdict is ContractVerdict.VALID and summary is Status.FAMILIAR and n_property_results >= 1:
        return (
            Disposition.ELIGIBLE,
            "contract VALID and all properties FAMILIAR: separate normal authorization still required",
        )
    return Disposition.ADVISORY_REVIEW, f"contract VALID, detector summary {summary.value}"
