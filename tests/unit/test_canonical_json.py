"""Unit tests for canonical JSON, tie-break ordering, schemas and write_fixture (task 6.4)."""

from __future__ import annotations

import copy
import itertools
import math
import random

import pytest
from jsonschema import Draft202012Validator

from opsmem.fixtures.canonical_json import (
    canonical_dumps,
    canonical_text,
    sort_conflict_group,
    write_canonical,
)
from opsmem.fixtures.io import (
    SCHEMA_DIR,
    SchemaValidationError,
    load_schema,
    write_fixture,
)

SCHEMA_NAMES = sorted(p.name[: -len(".schema.json")] for p in SCHEMA_DIR.glob("*.schema.json"))


def _topology() -> dict:
    return {
        "schema_version": "1",
        "fixture_id": "fx-1",
        "topology_id": "t1",
        "components": [{"component_id": "c1", "kind": "psu"}],
        "observed_graph": [{"from_id": "c1", "to_id": "c2"}],
        "procedure_targets": [
            {"procedure_id": "p1", "target_component_id": "c2", "version": "v1"}
        ],
        "property_ownership": [
            {"component_id": "c1", "property_id": "pr1", "type": "float", "unit": "W"}
        ],
    }


def _evaluation(value=1.5, masked=False) -> dict:
    return {
        "schema_version": "1",
        "fixture_id": "fx-2",
        "topology_id": "t1",
        "procedure_id": "p1",
        "states": [
            {
                "state_id": "s1",
                "topology_id": "t1",
                "procedure_version_id": "p1-v1",
                "procedure_id": "p1",
                "decision_time": "2026-01-02T00:00:00Z",
                "observations": [
                    {
                        "property_id": "pr1",
                        "type": "float",
                        "unit": "W",
                        "value": value,
                        "masked": masked,
                        "observed_at": "2026-01-01T23:59:55Z",
                    }
                ],
            }
        ],
    }


# ---- canonical serialization ------------------------------------------------


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_rejected(bad):
    with pytest.raises(ValueError):
        canonical_dumps({"a": [1, {"b": bad}]})


def test_key_order_independence():
    a = {"b": 1, "a": {"y": 2, "x": 3}, "c": [1, 2]}
    b = {"c": [1, 2], "a": {"x": 3, "y": 2}, "b": 1}
    assert canonical_dumps(a) == canonical_dumps(b)
    assert canonical_dumps(a) == b'{"a":{"x":3,"y":2},"b":1,"c":[1,2]}\n'


def test_trailing_newline_and_no_cr(tmp_path):
    obj = {"text": "line1\nline2\r\nline3", "k": [1, 2]}
    data = canonical_dumps(obj)
    assert data.endswith(b"\n") and not data.endswith(b"\n\n")
    assert b"\r" not in data  # CR inside strings is escaped
    p = tmp_path / "x.json"
    write_canonical(p, obj)
    assert b"\r" not in p.read_bytes()
    assert p.read_bytes() == data


def test_tiebreak_order_time_then_seq_then_value_text():
    recs = [
        {"observed_at": "2026-01-01T00:00:02Z", "seq": 0, "value": 1},
        {"observed_at": "2026-01-01T00:00:01Z", "seq": 5, "value": 9},
        {"observed_at": "2026-01-01T00:00:01Z", "seq": 2, "value": 7},
        {"observed_at": "2026-01-01T00:00:01Z", "seq": 2, "value": 3},
    ]
    expected = [recs[3], recs[2], recs[1], recs[0]]
    assert sort_conflict_group(recs) == expected


def test_tiebreak_stable_under_every_permutation():
    recs = [
        {"observed_at": "t1", "seq": 1, "value": "b"},
        {"observed_at": "t1", "seq": 1, "value": "a"},
        {"observed_at": "t0", "seq": 9, "value": 2.5},
        {"observed_at": "t1", "seq": 0, "value": True},
    ]
    reference = sort_conflict_group(recs)
    for perm in itertools.permutations(recs):
        assert sort_conflict_group(list(perm)) == reference
    # value text decides when time and seq tie
    assert canonical_text("a") < canonical_text("b")
    assert reference.index(recs[1]) < reference.index(recs[0])


# ---- schemas ----------------------------------------------------------------


def test_schema_files_present():
    assert len(SCHEMA_NAMES) == 8  # id_map added by ADR-004 (private id map)


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_every_schema_passes_check_schema(name):
    Draft202012Validator.check_schema(load_schema(name))


def test_valid_samples_accepted(tmp_path):
    write_fixture(tmp_path / "t.json", _topology(), "detector_topology")
    write_fixture(tmp_path / "e.json", _evaluation(), "evaluation")
    write_fixture(tmp_path / "m.json", _evaluation(value=None, masked=True), "evaluation")


@pytest.mark.parametrize("key", ["outcome", "oracle_record", "label"])
def test_evaluation_rejects_label_keys(tmp_path, key):
    obj = _evaluation()
    obj["states"][0][key] = "SUCCESS"
    path = tmp_path / "e.json"
    with pytest.raises(SchemaValidationError):
        write_fixture(path, obj, "evaluation")
    assert not path.exists()


def test_evaluation_rejects_masked_with_value(tmp_path):
    with pytest.raises(SchemaValidationError):
        write_fixture(tmp_path / "e.json", _evaluation(value=1.5, masked=True), "evaluation")


@pytest.mark.parametrize("key", ["relevant", "closure", "mapping"])
def test_detector_topology_rejects_private_keys(tmp_path, key):
    obj = _topology()
    obj[key] = []
    with pytest.raises(SchemaValidationError):
        write_fixture(tmp_path / "t.json", obj, "detector_topology")
    # also when nested inside a component
    obj2 = _topology()
    obj2["components"][0][key] = True
    with pytest.raises(SchemaValidationError):
        write_fixture(tmp_path / "t2.json", obj2, "detector_topology")


# ---- write_fixture ----------------------------------------------------------


def test_write_fixture_leaves_no_file_on_failure(tmp_path):
    target = tmp_path / "sub" / "t.json"
    bad = _topology()
    bad["closure"] = ["x"]
    with pytest.raises(SchemaValidationError) as ei:
        write_fixture(target, bad, "detector_topology")
    assert str(target) == ei.value.path
    assert not target.exists()
    assert list(tmp_path.rglob("*.tmp")) == []
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_write_fixture_failure_preserves_existing_file(tmp_path):
    target = tmp_path / "t.json"
    write_fixture(target, _topology(), "detector_topology")
    before = target.read_bytes()
    bad = _topology()
    del bad["fixture_id"]
    with pytest.raises(SchemaValidationError):
        write_fixture(target, bad, "detector_topology")
    assert target.read_bytes() == before
    assert list(tmp_path.glob("*.tmp")) == []


def test_write_fixture_bytes_canonical_lf(tmp_path):
    target = tmp_path / "t.json"
    data = write_fixture(target, _topology(), "detector_topology")
    raw = target.read_bytes()
    assert raw == data == canonical_dumps(_topology())
    assert raw.endswith(b"\n") and b"\r" not in raw
