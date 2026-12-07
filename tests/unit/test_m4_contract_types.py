"""Unit tests for opsmem.contracts.types (M4 task 3.2)."""

from __future__ import annotations

import dataclasses
import re

import pytest

from opsmem.contracts import types as T
from opsmem.contracts.types import (
    BoolPredicate,
    ContractChainError,
    ContractFormatError,
    ContractIntegrityError,
    ContractRevision,
    LinearPredicate,
    PredicateError,
    Provenance,
    canonical_json,
    contract_version_id_for,
)

PV = "t4101-procedure_1-v1"


def prov(**kw) -> Provenance:
    base = dict(
        author_role="implementer acting as the human operator",
        authored_on="2025-01-01",
        basis="PREREG section 3.1",
        id_source="operator knowledge",
        holdout_labels_viewed=False,
    )
    base.update(kw)
    return Provenance(**base)


def lin(pid="pr04", terms=(("cap", 1), ("load", -1)), threshold=45, unit="W"):
    return LinearPredicate(pid, terms, threshold, unit)


def rev1(preds=None):
    preds = preds or [BoolPredicate("pr02", "m", True), BoolPredicate("pr01", "a", True)]
    return ContractRevision.build(PV, 1, preds, prov())


# --- linear predicate validation names the field ---------------------------

@pytest.mark.parametrize(
    "kwargs, field",
    [
        (dict(pid=""), "predicate_id"),
        (dict(pid=3), "predicate_id"),
        (dict(terms=()), "terms"),
        (dict(terms=[("cap", 1)]), "terms"),
        (dict(terms=(("cap", 1, 2),)), "terms"),
        (dict(terms=(("", 1),)), "terms.property_id"),
        (dict(terms=(("cap", 0),)), "terms.coefficient"),
        (dict(terms=(("cap", 1.5),)), "terms.coefficient"),
        (dict(terms=(("cap", True),)), "terms.coefficient"),
        (dict(terms=(("cap", 1), ("cap", -1))), "terms.property_id"),
        (dict(threshold=True), "threshold"),
        (dict(threshold="45"), "threshold"),
        (dict(threshold=float("nan")), "threshold"),
        (dict(threshold=float("inf")), "threshold"),
        (dict(unit=""), "unit"),
        (dict(unit=None), "unit"),
    ],
)
def test_invalid_linear_predicate_names_field(kwargs, field):
    with pytest.raises(PredicateError) as ei:
        lin(**kwargs)
    assert ei.value.field == field
    assert str(ei.value).startswith(field + ":")


def test_valid_linear_predicate_accepts_int_and_float_threshold():
    assert lin(threshold=45).reads() == ("cap", "load")
    assert lin(threshold=45.5).threshold == 45.5


@pytest.mark.parametrize(
    "args, field",
    [
        (("", "p", True), "predicate_id"),
        (("x", "", True), "property_id"),
        (("x", "p", 1), "required"),
        (("x", "p", None), "required"),
    ],
)
def test_invalid_bool_predicate_names_field(args, field):
    with pytest.raises(PredicateError) as ei:
        BoolPredicate(*args)
    assert ei.value.field == field


def test_predicate_error_is_value_error():
    assert issubclass(PredicateError, ValueError)


# --- id formation -----------------------------------------------------------

def test_contract_id_formation():
    assert contract_version_id_for(PV, 3) == f"{PV}-contract-r3"
    r = rev1()
    assert r.contract_version_id == f"{PV}-contract-r1"
    assert r.contract_version_id != r.procedure_version_id


def test_wrong_contract_id_rejected():
    r = rev1()
    with pytest.raises(ContractFormatError):
        dataclasses.replace(r, contract_version_id="other-id")


def test_contract_id_equal_to_procedure_version_id_rejected():
    r = rev1()
    with pytest.raises(ContractFormatError):
        dataclasses.replace(r, contract_version_id=PV)


@pytest.mark.parametrize("bad", [0, -1, True, 1.0, "1"])
def test_bad_revision_number_rejected(bad):
    with pytest.raises(ContractFormatError):
        ContractRevision.build(PV, bad, [BoolPredicate("a", "p", True)], prov())


def test_empty_procedure_version_rejected():
    with pytest.raises(ContractFormatError):
        ContractRevision.build("", 1, [BoolPredicate("a", "p", True)], prov())


# --- supersedes chain -------------------------------------------------------

def test_revision_1_must_not_supersede():
    with pytest.raises(ContractChainError):
        ContractRevision.build(
            PV, 1, [BoolPredicate("a", "p", True)], prov(), supersedes=f"{PV}-contract-r0"
        )


def test_revision_2_supersedes_revision_1():
    r1 = rev1()
    r2 = ContractRevision.build(
        PV, 2, list(r1.predicates) + [lin()], prov(), supersedes=r1.contract_version_id
    )
    assert r2.supersedes == r1.contract_version_id
    assert r2.revision == 2


@pytest.mark.parametrize("sup", [None, f"{PV}-contract-r2", "unrelated"])
def test_revision_2_wrong_supersedes_rejected(sup):
    with pytest.raises(ContractChainError):
        ContractRevision.build(PV, 2, [BoolPredicate("a", "p", True)], prov(), supersedes=sup)


def test_revision_3_cannot_skip_to_revision_1():
    with pytest.raises(ContractChainError):
        ContractRevision.build(
            PV, 3, [BoolPredicate("a", "p", True)], prov(), supersedes=f"{PV}-contract-r1"
        )


# --- predicate set rules ----------------------------------------------------

def test_zero_predicates_rejected():
    with pytest.raises(ContractFormatError):
        ContractRevision.build(PV, 1, [], prov())


def test_duplicate_predicate_ids_rejected():
    with pytest.raises(ContractFormatError):
        ContractRevision.build(
            PV, 1, [BoolPredicate("a", "p", True), BoolPredicate("a", "q", True)], prov()
        )


def test_build_sorts_predicates_and_direct_unsorted_is_rejected():
    r = rev1()
    assert [p.predicate_id for p in r.predicates] == ["pr01", "pr02"]
    with pytest.raises(ContractFormatError):
        dataclasses.replace(r, predicates=tuple(reversed(r.predicates)))


def test_build_order_does_not_change_hash():
    a = BoolPredicate("pr01", "a", True)
    b = BoolPredicate("pr02", "m", True)
    assert (
        ContractRevision.build(PV, 1, [a, b], prov()).content_hash
        == ContractRevision.build(PV, 1, [b, a], prov()).content_hash
    )


def test_read_property_ids_sorted_distinct():
    r = ContractRevision.build(
        PV, 1, [BoolPredicate("a", "z", True), lin(terms=(("z", 1), ("b", -1)))], prov()
    )
    assert r.read_property_ids() == ("b", "z")


# --- immutability -----------------------------------------------------------

@pytest.mark.parametrize(
    "obj, attr, val",
    [
        (BoolPredicate("a", "p", True), "required", False),
        (lin(), "threshold", 1),
        (prov(), "basis", "x"),
        (rev1(), "content_hash", "x"),
        (rev1(), "revision", 9),
    ],
)
def test_frozen_records_reject_mutation(obj, attr, val):
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(obj, attr, val)


def test_no_edit_or_remove_function_in_namespace():
    pat = re.compile(r"(edit|remove|delete|update|mutate|modify|set_)", re.I)
    names = [n for n, v in vars(T).items() if callable(v) and not n.startswith("__")]
    assert [n for n in names if pat.search(n)] == []


# --- provenance -------------------------------------------------------------

def test_provenance_fields_present_and_in_hash():
    d = prov().to_dict()
    assert set(d) == {
        "author_role", "authored_on", "basis", "id_source", "holdout_labels_viewed"
    }
    assert d["holdout_labels_viewed"] is False
    assert rev1().content_hash != ContractRevision.build(
        PV, 1, list(rev1().predicates), prov(basis="other")
    ).content_hash


def test_provenance_validation():
    with pytest.raises(ContractFormatError):
        prov(holdout_labels_viewed="no")
    with pytest.raises(ContractFormatError):
        prov(basis=None)


# --- hash determinism and tamper detection ----------------------------------

def test_hash_deterministic_and_verifies():
    a, b = rev1(), rev1()
    assert a == b and a.content_hash == b.content_hash
    assert re.fullmatch(r"[0-9a-f]{64}", a.content_hash)
    a.verify()
    assert a.compute_hash() == a.content_hash


def test_tampered_hash_detected():
    r = rev1()
    bad = dataclasses.replace(r, content_hash="0" * 64)
    with pytest.raises(ContractIntegrityError):
        bad.verify()


def test_tampered_content_detected():
    r = ContractRevision.build(PV, 1, [BoolPredicate("a", "p", True), lin()], prov())
    changed_pred = dataclasses.replace(
        r, predicates=(r.predicates[0], dataclasses.replace(r.predicates[1], threshold=46))
    )
    with pytest.raises(ContractIntegrityError):
        changed_pred.verify()
    changed_prov = dataclasses.replace(r, provenance=prov(holdout_labels_viewed=True))
    with pytest.raises(ContractIntegrityError):
        changed_prov.verify()


def test_canonical_json_rules():
    assert canonical_json({"b": 1, "a": [1, 2]}) == '{"a":[1,2],"b":1}'
    assert canonical_json({"k": "é"}) == '{"k":"é"}'
    with pytest.raises(ValueError):
        canonical_json({"x": float("nan")})
