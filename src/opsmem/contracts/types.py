"""Typed, immutable contract records (stdlib only).

A Contract_Revision is a frozen record with a Content_Hash over its canonical
JSON. There is no function here that edits or removes a stored revision; a
change is a new revision that supersedes the previous one.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Any, Literal, Union

Number = Union[int, float]


class PredicateError(ValueError):
    """Invalid predicate field; the message names the field."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field


class ContractIntegrityError(ValueError):
    """Stored or read content does not match its Content_Hash or READS edges."""


class ContractFormatError(ValueError):
    """Malformed revision, fixture or id."""


class ContractChainError(ValueError):
    """The supersedes chain of a revision is wrong."""


def canonical_json(obj: Any) -> str:
    """Sorted keys, compact separators, no NaN or infinity, non-ASCII kept."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False
    )


def _is_number(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _require_id(field: str, value: object) -> None:
    if not isinstance(value, str) or not value:
        raise PredicateError(field, "must be a non-empty string")


@dataclass(frozen=True)
class BoolPredicate:
    predicate_id: str
    property_id: str
    required: bool
    kind: Literal["bool_equals"] = "bool_equals"

    def __post_init__(self) -> None:
        _require_id("predicate_id", self.predicate_id)
        _require_id("property_id", self.property_id)
        if not isinstance(self.required, bool):
            raise PredicateError("required", "must be a bool")

    def reads(self) -> tuple[str, ...]:
        return (self.property_id,)

    def to_spec(self) -> dict[str, Any]:
        return {
            "predicate_id": self.predicate_id,
            "kind": self.kind,
            "property_id": self.property_id,
            "required": self.required,
        }


@dataclass(frozen=True)
class LinearPredicate:
    predicate_id: str
    terms: tuple[tuple[str, int], ...]
    threshold: Number
    unit: str
    kind: Literal["linear_ge"] = "linear_ge"

    def __post_init__(self) -> None:
        _require_id("predicate_id", self.predicate_id)
        if not isinstance(self.terms, tuple) or len(self.terms) == 0:
            raise PredicateError("terms", "at least one term is required")
        seen: set[str] = set()
        for term in self.terms:
            if not isinstance(term, tuple) or len(term) != 2:
                raise PredicateError("terms", "each term must be (property_id, coefficient)")
            pid, coef = term
            _require_id("terms.property_id", pid)
            if isinstance(coef, bool) or not isinstance(coef, int) or coef == 0:
                raise PredicateError("terms.coefficient", "must be a non-zero integer")
            if pid in seen:
                raise PredicateError("terms.property_id", f"repeated property id {pid!r}")
            seen.add(pid)
        if not _is_number(self.threshold):
            raise PredicateError("threshold", "must be a finite number, not a bool")
        if not isinstance(self.unit, str) or not self.unit:
            raise PredicateError("unit", "must be a non-empty string")

    def reads(self) -> tuple[str, ...]:
        return tuple(p for p, _ in self.terms)

    def to_spec(self) -> dict[str, Any]:
        return {
            "predicate_id": self.predicate_id,
            "kind": self.kind,
            "terms": [[p, c] for p, c in self.terms],
            "threshold": self.threshold,
            "unit": self.unit,
        }


Predicate = Union[BoolPredicate, LinearPredicate]


@dataclass(frozen=True)
class Provenance:
    author_role: str
    authored_on: str
    basis: str
    id_source: str
    holdout_labels_viewed: bool

    def __post_init__(self) -> None:
        for name in ("author_role", "authored_on", "basis", "id_source"):
            if not isinstance(getattr(self, name), str):
                raise ContractFormatError(f"provenance.{name} must be a string")
        if not isinstance(self.holdout_labels_viewed, bool):
            raise ContractFormatError("provenance.holdout_labels_viewed must be a bool")

    def to_dict(self) -> dict[str, Any]:
        return {
            "author_role": self.author_role,
            "authored_on": self.authored_on,
            "basis": self.basis,
            "id_source": self.id_source,
            "holdout_labels_viewed": self.holdout_labels_viewed,
        }


def contract_version_id_for(procedure_version_id: str, revision: int) -> str:
    return f"{procedure_version_id}-contract-r{revision}"


def _hash_payload(
    contract_version_id: str,
    procedure_version_id: str,
    revision: int,
    supersedes: str | None,
    predicates: tuple[Predicate, ...],
    provenance: Provenance,
) -> str:
    payload = {
        "contract_version_id": contract_version_id,
        "procedure_version_id": procedure_version_id,
        "revision": revision,
        "supersedes": supersedes,
        "predicates": [p.to_spec() for p in predicates],
        "provenance": provenance.to_dict(),
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ContractRevision:
    contract_version_id: str
    procedure_version_id: str
    revision: int
    supersedes: str | None
    predicates: tuple[Predicate, ...]
    provenance: Provenance
    content_hash: str

    def __post_init__(self) -> None:
        if not isinstance(self.procedure_version_id, str) or not self.procedure_version_id:
            raise ContractFormatError("procedure_version_id must be a non-empty string")
        if (
            isinstance(self.revision, bool)
            or not isinstance(self.revision, int)
            or self.revision < 1
        ):
            raise ContractFormatError("revision must be an integer >= 1")
        expected = contract_version_id_for(self.procedure_version_id, self.revision)
        if self.contract_version_id != expected:
            raise ContractFormatError(
                f"contract_version_id must be {expected!r}, got {self.contract_version_id!r}"
            )
        if self.contract_version_id == self.procedure_version_id:
            raise ContractFormatError("contract_version_id must differ from procedure_version_id")
        if self.revision == 1:
            if self.supersedes is not None:
                raise ContractChainError("revision 1 must not supersede another revision")
        else:
            prev = contract_version_id_for(self.procedure_version_id, self.revision - 1)
            if self.supersedes != prev:
                raise ContractChainError(
                    f"revision {self.revision} must supersede {prev!r}, got {self.supersedes!r}"
                )
        if not isinstance(self.predicates, tuple) or len(self.predicates) == 0:
            raise ContractFormatError("a contract revision needs at least one predicate")
        ids = [p.predicate_id for p in self.predicates]
        if len(set(ids)) != len(ids):
            raise ContractFormatError("predicate ids must be unique")
        if ids != sorted(ids):
            raise ContractFormatError("predicates must be sorted by predicate_id")
        if not isinstance(self.provenance, Provenance):
            raise ContractFormatError("provenance must be a Provenance record")
        if not isinstance(self.content_hash, str) or not self.content_hash:
            raise ContractFormatError("content_hash must be a non-empty string")

    @classmethod
    def build(
        cls,
        procedure_version_id: str,
        revision: int,
        predicates: Union[tuple[Predicate, ...], list[Predicate]],
        provenance: Provenance,
        supersedes: str | None = None,
    ) -> "ContractRevision":
        """Sort the predicates, form the id and compute the Content_Hash."""
        if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1:
            raise ContractFormatError("revision must be an integer >= 1")
        cv_id = contract_version_id_for(procedure_version_id, revision)
        preds = tuple(sorted(predicates, key=lambda p: p.predicate_id))
        digest = _hash_payload(
            cv_id, procedure_version_id, revision, supersedes, preds, provenance
        )
        return cls(
            contract_version_id=cv_id,
            procedure_version_id=procedure_version_id,
            revision=revision,
            supersedes=supersedes,
            predicates=preds,
            provenance=provenance,
            content_hash=digest,
        )

    def compute_hash(self) -> str:
        return _hash_payload(
            self.contract_version_id,
            self.procedure_version_id,
            self.revision,
            self.supersedes,
            self.predicates,
            self.provenance,
        )

    def verify(self) -> None:
        """Raise ContractIntegrityError when the stored hash differs from the content."""
        actual = self.compute_hash()
        if actual != self.content_hash:
            raise ContractIntegrityError(
                f"content hash mismatch for {self.contract_version_id}: "
                f"stored {self.content_hash}, computed {actual}"
            )

    def read_property_ids(self) -> tuple[str, ...]:
        """Sorted distinct property ids read by all predicates."""
        return tuple(sorted({pid for p in self.predicates for pid in p.reads()}))
