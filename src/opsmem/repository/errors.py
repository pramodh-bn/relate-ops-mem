"""Repository error hierarchy."""

from __future__ import annotations


class RepositoryError(Exception):
    """Base class for every repository failure."""


class StoreLockedError(RepositoryError):
    """Another process owns the store for writing."""

    def __init__(self, path: object) -> None:
        self.path = str(path)
        super().__init__(f"store is locked by another owner: {self.path}")


class StoreClosedError(RepositoryError):
    """An operation was attempted after close()."""

    def __init__(self, message: str = "repository is closed") -> None:
        super().__init__(message)


class FixtureLoadError(RepositoryError):
    """A fixture file is invalid; nothing was written."""


class PrivatePathError(RepositoryError):
    """A path with a `private` component was refused."""


class UnknownIdError(RepositoryError):
    """A procedure version, component or property id is not in the store."""


class DuplicateIdError(RepositoryError):
    """An id (or a whole file) is already present in the store."""


class ContractChainError(RepositoryError):
    """A contract revision does not extend its procedure version's chain correctly."""
