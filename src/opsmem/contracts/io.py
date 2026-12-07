"""Contract fixture IO and repository record conversion.

Readers verify the Content_Hash. Fixture readers refuse any path with a
``private`` component (resolved-path check shared with the repository loader).
This module never reads an id map.
"""

from __future__ import annotations

import json
import os
from typing import Any

from opsmem.contracts.types import (
    BoolPredicate,
    ContractFormatError,
    ContractIntegrityError,
    ContractRevision,
    LinearPredicate,
    Predicate,
    Provenance,
    canonical_json,
)
from opsmem.repository.loader import check_not_private
from opsmem.repository.records import ContractRecord, PredicateRecord

SCHEMA_VERSION = "1"

_TOP_KEYS = frozenset(
    {
        "schema_version",
        "contract_version_id",
        "procedure_version_id",
        "revision",
        "supersedes",
        "predicates",
        "provenance",
        "content_hash",
    }
)
_PROV_KEYS = frozenset(
    {"author_role", "authored_on", "basis", "id_source", "holdout_labels_viewed"}
)
_BOOL_KEYS = frozenset({"predicate_id", "kind", "property_id", "required"})
_LINEAR_KEYS = frozenset({"predicate_id", "kind", "terms", "threshold", "unit"})


def _check_keys(where: str, obj: Any, allowed: frozenset[str]) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise ContractFormatError(f"{where} must be an object")
    unknown = sorted(set(obj) - allowed)
    if unknown:
        raise ContractFormatError(f"{where}: unknown keys {unknown}")
    missing = sorted(allowed - set(obj))
    if missing:
        raise ContractFormatError(f"{where}: missing keys {missing}")
    return obj


def _predicate_from_spec(spec: Any, where: str = "predicate") -> Predicate:
    if not isinstance(spec, dict):
        raise ContractFormatError(f"{where} must be an object")
    kind = spec.get("kind")
    if kind == "bool_equals":
        s = _check_keys(where, spec, _BOOL_KEYS)
        return BoolPredicate(
            predicate_id=s["predicate_id"],
            property_id=s["property_id"],
            required=s["required"],
        )
    if kind == "linear_ge":
        s = _check_keys(where, spec, _LINEAR_KEYS)
        raw_terms = s["terms"]
        if not isinstance(raw_terms, list):
            raise ContractFormatError(f"{where}.terms must be a list")
        terms: list[tuple[str, int]] = []
        for t in raw_terms:
            if not isinstance(t, list) or len(t) != 2:
                raise ContractFormatError(f"{where}.terms entries must be [property_id, coefficient]")
            terms.append((t[0], t[1]))
        return LinearPredicate(
            predicate_id=s["predicate_id"],
            terms=tuple(terms),
            threshold=s["threshold"],
            unit=s["unit"],
        )
    raise ContractFormatError(f"{where}: unknown predicate kind {kind!r}")


def _provenance_from_dict(obj: Any) -> Provenance:
    p = _check_keys("provenance", obj, _PROV_KEYS)
    return Provenance(
        author_role=p["author_role"],
        authored_on=p["authored_on"],
        basis=p["basis"],
        id_source=p["id_source"],
        holdout_labels_viewed=p["holdout_labels_viewed"],
    )


def _revision_from_parts(
    contract_version_id: Any,
    procedure_version_id: Any,
    revision: Any,
    supersedes: Any,
    predicates: tuple[Predicate, ...],
    provenance: Provenance,
    content_hash: Any,
) -> ContractRevision:
    if supersedes is not None and not isinstance(supersedes, str):
        raise ContractFormatError("supersedes must be a string or null")
    rev = ContractRevision(
        contract_version_id=contract_version_id,
        procedure_version_id=procedure_version_id,
        revision=revision,
        supersedes=supersedes,
        predicates=predicates,
        provenance=provenance,
        content_hash=content_hash,
    )
    rev.verify()
    return rev


def read_contract_fixture(path: str | os.PathLike) -> ContractRevision:
    """Read a fixture, reject unknown keys and schema, verify the hash."""
    check_not_private(path)
    name = os.fspath(path)
    try:
        with open(name, "rb") as fh:
            data = json.loads(fh.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise ContractFormatError(f"cannot read contract fixture {name}: {exc}") from exc
    top = _check_keys("fixture", data, _TOP_KEYS)
    if top["schema_version"] != SCHEMA_VERSION:
        raise ContractFormatError(
            f"unsupported schema_version {top['schema_version']!r}, expected {SCHEMA_VERSION!r}"
        )
    raw_preds = top["predicates"]
    if not isinstance(raw_preds, list):
        raise ContractFormatError("predicates must be a list")
    preds = tuple(
        _predicate_from_spec(s, f"predicates[{i}]") for i, s in enumerate(raw_preds)
    )
    return _revision_from_parts(
        top["contract_version_id"],
        top["procedure_version_id"],
        top["revision"],
        top["supersedes"],
        preds,
        _provenance_from_dict(top["provenance"]),
        top["content_hash"],
    )


def write_contract_fixture(rev: ContractRevision, path: str | os.PathLike) -> None:
    """Write canonical JSON as UTF-8 bytes with a single trailing LF."""
    doc = {
        "schema_version": SCHEMA_VERSION,
        "contract_version_id": rev.contract_version_id,
        "procedure_version_id": rev.procedure_version_id,
        "revision": rev.revision,
        "supersedes": rev.supersedes,
        "predicates": [p.to_spec() for p in rev.predicates],
        "provenance": rev.provenance.to_dict(),
        "content_hash": rev.content_hash,
    }
    data = (canonical_json(doc) + "\n").encode("utf-8")
    with open(os.fspath(path), "wb") as fh:
        fh.write(data)


def to_record(rev: ContractRevision) -> ContractRecord:
    """Convert a revision to the repository's generic record."""
    preds = tuple(
        PredicateRecord(
            predicate_id=p.predicate_id,
            kind=p.kind,
            spec_json=canonical_json(p.to_spec()),
            ordinal=i,
            reads=tuple(sorted(set(p.reads()))),
        )
        for i, p in enumerate(rev.predicates)
    )
    return ContractRecord(
        contract_version_id=rev.contract_version_id,
        procedure_version_id=rev.procedure_version_id,
        revision=rev.revision,
        supersedes=rev.supersedes,
        content_hash=rev.content_hash,
        provenance_json=canonical_json(rev.provenance.to_dict()),
        predicates=preds,
    )


def _parse_predicate_text(pr: PredicateRecord) -> Predicate:
    try:
        spec = json.loads(pr.spec_json)
    except ValueError as exc:
        raise ContractIntegrityError(
            f"predicate {pr.predicate_id}: stored text is not JSON: {exc}"
        ) from exc
    try:
        pred = _predicate_from_spec(spec, f"predicate {pr.predicate_id}")
    except ContractFormatError as exc:
        raise ContractIntegrityError(str(exc)) from exc
    if pred.predicate_id != pr.predicate_id or pred.kind != pr.kind:
        raise ContractIntegrityError(
            f"predicate {pr.predicate_id}: stored id or kind differs from its text"
        )
    return pred


def verify_reads(record: ContractRecord) -> None:
    """Raise ContractIntegrityError unless each predicate's READS ids equal the
    property ids read by its text."""
    for pr in record.predicates:
        pred = _parse_predicate_text(pr)
        if sorted(pr.reads) != sorted(set(pred.reads())) or len(pr.reads) != len(set(pr.reads)):
            raise ContractIntegrityError(
                f"READS mismatch for predicate {pr.predicate_id}: "
                f"edges {sorted(pr.reads)}, text reads {sorted(set(pred.reads()))}"
            )


def from_record(record: ContractRecord) -> ContractRevision:
    """Rebuild a revision from a stored record; verify READS and the hash."""
    verify_reads(record)
    ordered = sorted(record.predicates, key=lambda p: p.ordinal)
    preds = tuple(_parse_predicate_text(p) for p in ordered)
    try:
        prov = _provenance_from_dict(json.loads(record.provenance_json))
    except ValueError as exc:
        raise ContractIntegrityError(f"stored provenance is not JSON: {exc}") from exc
    return _revision_from_parts(
        record.contract_version_id,
        record.procedure_version_id,
        record.revision,
        record.supersedes,
        preds,
        prov,
        record.content_hash,
    )


__all__ = [
    "SCHEMA_VERSION",
    "from_record",
    "read_contract_fixture",
    "to_record",
    "verify_reads",
    "write_contract_fixture",
]
