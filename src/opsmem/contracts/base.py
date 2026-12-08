"""Base_Contract builder (revision 1, the three PREREG 11.1 predicates).

availability is true, maintenance is false, permission is true, each read from
the readable contract-input property ``<target_component_id>-<name>``.
Stdlib and ``opsmem.contracts`` only; no private file is named here.
"""

from __future__ import annotations

from opsmem.contracts.types import (
    BoolPredicate,
    ContractFormatError,
    ContractRevision,
    Provenance,
    contract_version_id_for,
)

__all__ = ["BASE_PREDICATES", "base_contract"]

# (suffix of the property id, required value), in predicate order pr01..pr03.
BASE_PREDICATES: tuple[tuple[str, bool], ...] = (
    ("availability", True),
    ("maintenance", False),
    ("permission", True),
)


def base_contract(
    procedure_version_id: str, target_component_id: str, provenance: Provenance
) -> ContractRevision:
    """Build revision 1 of the contract for one Procedure_Version."""
    if not isinstance(target_component_id, str) or not target_component_id:
        raise ContractFormatError("target_component_id must be a non-empty string")
    if not isinstance(procedure_version_id, str) or not procedure_version_id:
        raise ContractFormatError("procedure_version_id must be a non-empty string")
    cv_id = contract_version_id_for(procedure_version_id, 1)
    predicates = tuple(
        BoolPredicate(
            predicate_id=f"{cv_id}-pr{n:02d}",
            property_id=f"{target_component_id}-{name}",
            required=required,
        )
        for n, (name, required) in enumerate(BASE_PREDICATES, start=1)
    )
    return ContractRevision.build(
        procedure_version_id=procedure_version_id,
        revision=1,
        predicates=predicates,
        provenance=provenance,
        supersedes=None,
    )
