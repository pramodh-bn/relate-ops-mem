"""Single-owner persistent Relate repository (store.py: OpsMemRepository)."""

from opsmem.repository.errors import (
    ContractChainError,
    DuplicateIdError,
    FixtureLoadError,
    PrivatePathError,
    RepositoryError,
    StoreClosedError,
    StoreLockedError,
    UnknownIdError,
)
from opsmem.repository.records import (
    ClosureEntry,
    ComponentRecord,
    ContractRecord,
    EdgeRecord,
    ExecutionRecord,
    HistoryStats,
    LoadSummary,
    ObservationRecord,
    PredicateRecord,
    ProcedureTargetRecord,
    PropertyOwnershipRecord,
    StatsGroup,
    TopologyData,
)

from opsmem.repository.store import OpsMemRepository  # noqa: E402

__all__ = [
    "OpsMemRepository",
    "ClosureEntry",
    "ComponentRecord",
    "ContractChainError",
    "ContractRecord",
    "DuplicateIdError",
    "PredicateRecord",
    "EdgeRecord",
    "ExecutionRecord",
    "FixtureLoadError",
    "HistoryStats",
    "LoadSummary",
    "ObservationRecord",
    "PrivatePathError",
    "ProcedureTargetRecord",
    "PropertyOwnershipRecord",
    "RepositoryError",
    "StatsGroup",
    "StoreClosedError",
    "StoreLockedError",
    "TopologyData",
    "UnknownIdError",
]
