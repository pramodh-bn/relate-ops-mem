"""Property 5 and unit tests: contract hash round trip and tamper detection.

Feature: m4-gateway-refinement, Property 5: Contract content hash round trip
and tamper detection

**Validates: Requirements 4.3, 4.6**
"""

from __future__ import annotations

import copy
import itertools
import json

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from opsmem.contracts.io import (
    from_record,
    read_contract_fixture,
    to_record,
    write_contract_fixture,
)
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
)

PBT = settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)

# "~" is never generated, so appending it always yields a new distinct string.
_ident = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789-_", min_size=1, max_size=12)
_text = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=20)
_number = st.one_of(
    st.integers(min_value=-10**6, max_value=10**6),
    st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
)

_provenance = st.builds(
    Provenance,
    author_role=_text,
    authored_on=_text,
    basis=_text,
    id_source=_text,
    holdout_labels_viewed=st.booleans(),
)

_coef = st.integers(min_value=-5, max_value=5).filter(lambda c: c != 0)


@st.composite
def revisions(draw):
    pv = draw(_ident)
    revision = draw(st.integers(min_value=1, max_value=4))
    supersedes = None if revision == 1 else f"{pv}-contract-r{revision - 1}"
    n = draw(st.integers(min_value=1, max_value=4))
    pids = draw(st.lists(_ident, min_size=n, max_size=n, unique=True))
    preds = []
    for i, pid in enumerate(pids):
        pr_id = f"{pv}-contract-r{revision}-pr{i:02d}"
        if draw(st.booleans()):
            preds.append(BoolPredicate(pr_id, pid, draw(st.booleans())))
        else:
            props = draw(st.lists(_ident, min_size=1, max_size=3, unique=True))
            terms = tuple((p, draw(_coef)) for p in props)
            preds.append(LinearPredicate(pr_id, terms, draw(_number), draw(_ident)))
    return ContractRevision.build(pv, revision, preds, draw(_provenance), supersedes)


_counter = itertools.count()


def _write(tmp_path, rev):
    path = tmp_path / f"c{next(_counter)}.json"
    write_contract_fixture(rev, path)
    return path


def _leaf_paths(node, prefix=()):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _leaf_paths(v, prefix + (k,))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _leaf_paths(v, prefix + (i,))
    else:
        yield prefix


# Fields whose change alters content but not the structural validity of the
# document. Id, revision and supersedes changes are checked separately because
# they are rejected earlier as format or chain errors.
def _is_content_path(path):
    if path[0] == "provenance":
        return True
    if path[0] != "predicates":
        return False
    return path[2] not in ("predicate_id", "kind")


def _tamper(node, path):
    for key in path[:-1]:
        node = node[key]
    old = node[path[-1]]
    if isinstance(old, bool):
        new = not old
    elif isinstance(old, str):
        new = old + "~"
    elif isinstance(old, int):
        # Moves away from zero so a coefficient never becomes 0.
        new = old + 1 if old >= 0 else old - 1
    elif isinstance(old, float):
        new = old + 1.0
    else:
        raise AssertionError(f"unexpected leaf {old!r}")
    node[path[-1]] = new


@PBT
@given(rev=revisions())
def test_fixture_round_trip_preserves_revision_and_hash(tmp_path, rev):
    # Feature: m4-gateway-refinement, Property 5: round trip
    rev.verify()
    back = read_contract_fixture(_write(tmp_path, rev))
    assert back == rev
    assert back.content_hash == rev.content_hash


@PBT
@given(rev=revisions())
def test_record_round_trip_preserves_revision(rev):
    # Feature: m4-gateway-refinement, Property 5: record round trip
    assert from_record(to_record(rev)) == rev


@PBT
@given(rev=revisions(), data=st.data())
def test_changing_any_content_field_raises_integrity_error(tmp_path, rev, data):
    # Feature: m4-gateway-refinement, Property 5: tamper detection
    path = _write(tmp_path, rev)
    doc = json.loads(path.read_text(encoding="utf-8"))
    paths = [p for p in _leaf_paths(doc) if _is_content_path(p)]
    target = data.draw(st.sampled_from(paths))
    bad = copy.deepcopy(doc)
    _tamper(bad, target)
    assert bad != doc
    path.write_bytes((canonical_json(bad) + "\n").encode("utf-8"))
    with pytest.raises(ContractIntegrityError):
        read_contract_fixture(path)


@PBT
@given(rev=revisions(), data=st.data())
def test_changing_any_non_hash_field_never_loads(tmp_path, rev, data):
    # Feature: m4-gateway-refinement, Property 5: any non-hash field change is rejected
    path = _write(tmp_path, rev)
    doc = json.loads(path.read_text(encoding="utf-8"))
    paths = [
        p
        for p in _leaf_paths(doc)
        if p[0] not in ("content_hash", "schema_version")
    ]
    target = data.draw(st.sampled_from(paths))
    bad = copy.deepcopy(doc)
    node = bad
    for key in target[:-1]:
        node = node[key]
    old = node[target[-1]]
    if old is None:
        node[target[-1]] = "x~"
    else:
        _tamper(bad, target)
    path.write_bytes((canonical_json(bad) + "\n").encode("utf-8"))
    with pytest.raises(
        (ContractIntegrityError, ContractFormatError, ContractChainError, PredicateError)
    ):
        read_contract_fixture(path)


# ---------------------------------------------------------------- unit tests


def _example() -> ContractRevision:
    prov = Provenance("operator", "2025-01-01", "basis", "id map", False)
    preds = [
        BoolPredicate("pv-contract-r1-pr01", "pv-avail", True),
        LinearPredicate("pv-contract-r1-pr02", (("cap", 1), ("load", -1)), 45, "W"),
    ]
    return ContractRevision.build("pv", 1, preds, prov)


def _load_doc(tmp_path):
    path = tmp_path / "example.json"
    write_contract_fixture(_example(), path)
    return path, json.loads(path.read_text(encoding="utf-8"))


def _rewrite(path, doc):
    path.write_bytes((canonical_json(doc) + "\n").encode("utf-8"))


def test_unmodified_fixture_reads_back_equal(tmp_path):
    path, _ = _load_doc(tmp_path)
    assert read_contract_fixture(path) == _example()
    raw = path.read_bytes()
    assert raw.endswith(b"\n") and not raw.endswith(b"\n\n") and b"\r" not in raw


def test_changed_threshold_is_integrity_error(tmp_path):
    path, doc = _load_doc(tmp_path)
    doc["predicates"][1]["threshold"] = 44
    _rewrite(path, doc)
    with pytest.raises(ContractIntegrityError):
        read_contract_fixture(path)


def test_wrong_hash_is_integrity_error(tmp_path):
    path, doc = _load_doc(tmp_path)
    doc["content_hash"] = "0" * 64
    _rewrite(path, doc)
    with pytest.raises(ContractIntegrityError):
        read_contract_fixture(path)


def test_unknown_top_level_key_is_format_error(tmp_path):
    path, doc = _load_doc(tmp_path)
    doc["extra"] = 1
    _rewrite(path, doc)
    with pytest.raises(ContractFormatError, match="unknown keys"):
        read_contract_fixture(path)


def test_unknown_predicate_key_is_format_error(tmp_path):
    path, doc = _load_doc(tmp_path)
    doc["predicates"][0]["extra"] = 1
    _rewrite(path, doc)
    with pytest.raises(ContractFormatError, match="unknown keys"):
        read_contract_fixture(path)


def test_wrong_schema_version_is_format_error(tmp_path):
    path, doc = _load_doc(tmp_path)
    doc["schema_version"] = "2"
    _rewrite(path, doc)
    with pytest.raises(ContractFormatError, match="schema_version"):
        read_contract_fixture(path)
