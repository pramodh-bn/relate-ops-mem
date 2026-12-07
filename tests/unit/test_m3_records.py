"""Tests for evaluation records, canonical hash/gzip helpers and visible readers.

Property 6: Prediction context round trip.
Property 7: Predictions hash.
**Validates: Requirements 8.3, 8.5, 9.1, 10.1, 10.2, 15.1**
"""

from __future__ import annotations

import gzip
import json
import random
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from opsmem.evaluation.common import (
    canonical_line,
    gzip_jsonl_bytes,
    predictions_hash,
    predictions_hash_of_files,
    read_gzip_jsonl,
    sha256_bytes,
    write_gzip_jsonl,
)
from opsmem.evaluation.records import CONST_FIELDS, PredictionRow, merge_context, split_context
from opsmem.evaluation.visible import (
    VisibleInputError,
    load_json,
    locate_inputs,
    read_clean_view_file,
)

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "fixtures" / "m1"

# ---------------------------------------------------------------- strategies

_scalar = st.one_of(st.none(), st.booleans(), st.integers(-5, 5), st.text(alphabet="abc", max_size=3))
_const_values = {
    "type": st.sampled_from(["number", "string"]),
    "unit": st.one_of(st.none(), st.sampled_from(["psi", "C"])),
    "path_nodes": st.lists(st.sampled_from(["n1", "n2", "n3"]), max_size=3),
    "path_rels": st.lists(st.sampled_from(["r1", "r2"]), max_size=2),
    "evidence_ids": st.lists(st.sampled_from(["e1", "e2", "e3"]), max_size=3),
    "lower": st.one_of(st.none(), st.integers(-5, 5)),
    "upper": st.one_of(st.none(), st.integers(-5, 5)),
    "seen": st.lists(st.integers(0, 5), max_size=3),
}


@st.composite
def _prop(draw):
    p = {"property_id": draw(st.sampled_from(["p1", "p2", "p3"])), "label": draw(_scalar)}
    for k in CONST_FIELDS:
        if draw(st.booleans()):
            p[k] = draw(_const_values[k])
    return p


@st.composite
def _row(draw):
    row = {"state_id": draw(st.text(alphabet="xyz", min_size=1, max_size=3)), "summary": draw(_scalar)}
    if draw(st.booleans()):  # arm-A style rows may omit the key entirely
        row["properties"] = draw(st.lists(_prop(), max_size=4))
    return row


def _json_norm(x):
    return json.loads(json.dumps(x))


# ------------------------------------------------------ Property 6: context


@settings(max_examples=100, deadline=None)
@given(st.lists(_row(), max_size=6))
def test_split_merge_round_trip_property(rows):
    rows = _json_norm(rows)
    context, compact = split_context(rows)
    context, compact = _json_norm(context), _json_norm(compact)
    assert merge_context(context, compact) == rows


def test_split_context_does_not_mutate_input_and_dedups_constants():
    base = {"property_id": "p1", "type": "number", "unit": "psi", "path_nodes": ["n1"], "evidence_ids": ["e1"], "v": 1}
    rows = [
        {"state_id": "s1", "properties": [dict(base)]},
        {"state_id": "s2", "properties": [dict(base, v=2)]},
        {"state_id": "s3", "properties": [dict(base, unit="C")]},  # override
        {"state_id": "s4", "properties": [{"property_id": "p1", "v": 3}]},  # absent fields
    ]
    snapshot = json.loads(json.dumps(rows))
    context, compact = split_context(rows)
    assert rows == snapshot
    assert context["properties"]["p1"]["unit"] == "psi"
    assert "unit" not in compact[1]["properties"][0]
    assert compact[2]["properties"][0]["_o"] == {"unit": "C"}
    assert "_a" in compact[3]["properties"][0]
    assert merge_context(context, compact) == snapshot


def test_split_context_accepts_prediction_row():
    row = PredictionRow(
        state_id="s", topology_id="t", procedure_id="pr", procedure_version_id="v",
        condition="main", arm="A", contract_verdict="PASS", contract_predicates={"a": "x"},
        properties=({"property_id": "p1", "type": "number", "unit": None},),
        cprime_equal=True, cprime_diff=("p1",),
    )
    d = row.to_dict()
    assert d["cprime"] == {"equal": True, "diff": ["p1"]}
    context, compact = split_context([row])
    assert merge_context(context, compact) == [_json_norm(d)]
    plain = PredictionRow("s", "t", "pr", "v", "main", "A", "PASS", {}).to_dict()
    assert "cprime" not in plain and plain["summary"] is None


# ------------------------------------------------- canonical line and gzip


def test_canonical_line_format():
    line = canonical_line({"b": 1, "a": [1, 2], "é": "x"})
    assert line == '{"a":[1,2],"b":1,"é":"x"}\n'.encode("utf-8")
    with pytest.raises(ValueError):
        canonical_line({"x": float("nan")})


def test_gzip_determinism_and_header(tmp_path):
    objs = [{"b": 2, "a": 1}, {"z": [1, 2, 3]}]
    first = gzip_jsonl_bytes(objs)
    assert first == gzip_jsonl_bytes(list(objs))
    assert first[4:8] == b"\x00\x00\x00\x00"  # zero mtime
    assert first[3] == 0  # no FNAME flag
    assert gzip.decompress(first) == b"".join(canonical_line(o) for o in objs)
    p1, p2 = tmp_path / "a" / "x.jsonl.gz", tmp_path / "b" / "y.jsonl.gz"
    assert write_gzip_jsonl(p1, objs) == first
    write_gzip_jsonl(p2, objs)
    assert p1.read_bytes() == p2.read_bytes() == first  # path does not leak into bytes
    assert list(read_gzip_jsonl(p1)) == objs


# ----------------------------------------------- Property 7: predictions hash


@settings(max_examples=100, deadline=None)
@given(st.dictionaries(st.text(alphabet="abc/._", min_size=1, max_size=8), st.binary(max_size=8), max_size=6), st.randoms())
def test_predictions_hash_order_independent(files, rnd):
    pairs = [(p, sha256_bytes(b)) for p, b in files.items()]
    shuffled = list(pairs)
    rnd.shuffle(shuffled)
    h = predictions_hash(pairs)
    assert h == predictions_hash(shuffled) == predictions_hash(dict(shuffled))
    assert h == predictions_hash_of_files(files)


def test_predictions_hash_sensitive_to_content_and_path():
    base = {"a/x": b"1", "a/y": b"2"}
    h = predictions_hash_of_files(base)
    assert h != predictions_hash_of_files({**base, "a/y": b"3"})
    assert h != predictions_hash_of_files({"a/x": b"1", "a/z": b"2"})
    assert h != predictions_hash_of_files({"a/x": b"1"})
    assert len(h) == 64


# ------------------------------------------------------ read_clean_view_file


def _corruption(tmp_path, tid, content):
    d = tmp_path / tid
    d.mkdir(parents=True, exist_ok=True)
    (d / "corruption.json").write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("name", ["topology_view_1.json", "topology_view_2.json"])
def test_read_clean_view_file_valid_ignores_other_fields(tmp_path, name):
    priv = _corruption(tmp_path, "tx", {"clean_view_file": name, "secret": "LEAK", "other": [1, 2]})
    result = read_clean_view_file(priv, "tx")
    assert result == name and isinstance(result, str)


def test_read_clean_view_file_missing(tmp_path):
    with pytest.raises(VisibleInputError, match="missing"):
        read_clean_view_file(tmp_path, "nope")


@pytest.mark.parametrize(
    "content",
    [
        {"clean_view_file": "topology_view_3.json"},
        {"clean_view_file": "../topology_view_1.json"},
        {"clean_view_file": 1},
        {"clean_view_file": None},
        {"other": "topology_view_1.json"},
        ["topology_view_1.json"],
        "not json {",
    ],
)
def test_read_clean_view_file_rejects_bad(tmp_path, content):
    priv = _corruption(tmp_path, "tx", content)
    with pytest.raises(VisibleInputError):
        read_clean_view_file(priv, "tx")


# --------------------------------------------------------------- load_json


def test_load_json_reads_visible_and_refuses_private(tmp_path):
    ok = tmp_path / "v.json"
    ok.write_text('{"a": 1}', encoding="utf-8")
    assert load_json(ok) == {"a": 1}
    for sub in ("private", "Private"):
        d = tmp_path / sub / "t"
        d.mkdir(parents=True, exist_ok=True)  # Windows paths are case-insensitive
        f = d / "labels.json"
        f.write_text("{}", encoding="utf-8")
        with pytest.raises(VisibleInputError, match="private"):
            load_json(f)
        with pytest.raises(VisibleInputError):
            load_json(str(f))


# ------------------------------------------------------------ locate_inputs


@pytest.mark.skipif(not (FIXTURES / "t4101").is_dir(), reason="fixtures/m1/t4101 absent")
@pytest.mark.parametrize("clean,corrupt", [
    ("topology_view_1.json", "topology_view_2.json"),
    ("topology_view_2.json", "topology_view_1.json"),
])
def test_locate_inputs_t4101(clean, corrupt):
    inp = locate_inputs(FIXTURES, "t4101", clean)
    assert inp.topology_id == "t4101"
    assert inp.views["clean"].name == clean and inp.views["corrupt"].name == corrupt
    assert set(inp.history) == {(r, k) for r in ("procedure_1", "procedure_2") for k in ("full", "sparse")}
    assert inp.history[("procedure_2", "sparse")].name == "history_procedure_2_sparse.json"
    assert inp.evaluation.name == "evaluation.json"
    assert all("private" not in p.parts for p in (*inp.views.values(), *inp.history.values(), inp.evaluation))
    assert all(p.is_file() for p in (*inp.views.values(), *inp.history.values(), inp.evaluation))


def test_locate_inputs_rejects_bad_name_and_missing_files(tmp_path):
    with pytest.raises(VisibleInputError, match="unexpected clean view"):
        locate_inputs(tmp_path, "t", "topology_view_9.json")
    (tmp_path / "t").mkdir()
    with pytest.raises(VisibleInputError, match="missing visible file"):
        locate_inputs(tmp_path, "t", "topology_view_1.json")


# Keep `random` import used for a deterministic sanity check of shuffling.
def test_predictions_hash_fixed_shuffle():
    pairs = [(f"p{i}", sha256_bytes(bytes([i]))) for i in range(10)]
    s = list(pairs)
    random.Random(1).shuffle(s)
    assert predictions_hash(pairs) == predictions_hash(s)
