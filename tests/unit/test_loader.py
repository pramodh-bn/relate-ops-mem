"""Unit tests for the detector-visible fixture loader (no store involved)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from opsmem.repository.errors import FixtureLoadError, PrivatePathError
from opsmem.repository.loader import read_history, read_topology_view

ROOT = Path(__file__).resolve().parents[2]
T4101 = ROOT / "fixtures" / "m1" / "t4101"

TOPO = {
    "fixture_id": "tiny",
    "components": [
        {"component_id": "c1", "kind": "actuated"},
        {"component_id": "c2", "kind": "psu"},
    ],
    "observed_graph": [{"from_id": "c1", "to_id": "c2"}],
    "procedure_targets": [{"procedure_id": "p1", "target_component_id": "c1", "version": "p1-v1"}],
    "property_ownership": [
        {"component_id": "c1", "property_id": "a", "type": "bool", "unit": None},
        {"component_id": "c2", "property_id": "w", "type": "float", "unit": "W"},
        {"component_id": "c2", "property_id": "m", "type": "category", "unit": None},
    ],
}


def _obs(prop, value, typ, unit, conflict=False):
    return {
        "property_id": prop, "value": value, "type": typ, "unit": unit,
        "observed_at": "2026-01-01T00:00:00Z", "conflict": conflict,
    }


HIST = {
    "executions": [
        {
            "execution_id": "e1", "procedure_version_id": "p1-v1", "outcome": "SUCCESS",
            "action_time": "2026-01-01T00:00:05Z",
            "observations": [_obs("a", True, "bool", None), _obs("w", 3, "float", "W"),
                             _obs("m", "eco", "category", None)],
        }
    ]
}


def _write(tmp_path, name, doc):
    p = tmp_path / name
    p.write_text(doc if isinstance(doc, str) else json.dumps(doc), encoding="utf-8")
    return p


def _topo(tmp_path):
    return read_topology_view(_write(tmp_path, "topo.json", TOPO))


def test_valid_tiny_topology_and_history(tmp_path):
    topo = _topo(tmp_path)
    assert [c.component_id for c in topo.components] == ["c1", "c2"]
    assert [(e.from_id, e.to_id) for e in topo.edges] == [("c1", "c2")]
    hist = read_history(_write(tmp_path, "h.json", HIST), topo)
    assert [o.property_id for o in hist[0].observations] == ["a", "w", "m"]
    assert hist[0].observations[1].value == 3


def test_bad_json(tmp_path):
    with pytest.raises(FixtureLoadError, match="invalid JSON"):
        read_topology_view(_write(tmp_path, "bad.json", "{not json"))


def test_nan_constant_rejected(tmp_path):
    bad = json.dumps(HIST).replace("3", "NaN", 1)
    assert "NaN" in bad
    with pytest.raises(FixtureLoadError):
        read_history(_write(tmp_path, "nan.json", bad), _topo(tmp_path))


def test_missing_key(tmp_path):
    doc = copy.deepcopy(TOPO)
    del doc["observed_graph"]
    with pytest.raises(FixtureLoadError, match="observed_graph"):
        read_topology_view(_write(tmp_path, "t.json", doc))
    h = copy.deepcopy(HIST)
    del h["executions"][0]["outcome"]
    with pytest.raises(FixtureLoadError, match="outcome"):
        read_history(_write(tmp_path, "h.json", h), _topo(tmp_path))


def test_unknown_property_id(tmp_path):
    h = copy.deepcopy(HIST)
    h["executions"][0]["observations"][0]["property_id"] = "zzz"
    with pytest.raises(FixtureLoadError, match="unknown property id 'zzz'"):
        read_history(_write(tmp_path, "h.json", h), _topo(tmp_path))


def test_unknown_procedure_version(tmp_path):
    h = copy.deepcopy(HIST)
    h["executions"][0]["procedure_version_id"] = "nope"
    with pytest.raises(FixtureLoadError, match="unknown procedure version"):
        read_history(_write(tmp_path, "h.json", h), _topo(tmp_path))


def test_unknown_component_in_edge(tmp_path):
    doc = copy.deepcopy(TOPO)
    doc["observed_graph"].append({"from_id": "c1", "to_id": "ghost"})
    with pytest.raises(FixtureLoadError, match="ghost"):
        read_topology_view(_write(tmp_path, "t.json", doc))


@pytest.mark.parametrize(
    "prop,value,typ,unit",
    [
        ("a", 1, "bool", None),          # int is not bool
        ("w", True, "float", "W"),       # bool is not a number
        ("w", "3", "float", "W"),
        ("m", 5, "category", None),
    ],
)
def test_kind_mismatch(tmp_path, prop, value, typ, unit):
    h = copy.deepcopy(HIST)
    h["executions"][0]["observations"] = [_obs(prop, value, typ, unit)]
    with pytest.raises(FixtureLoadError, match="does not match declared type"):
        read_history(_write(tmp_path, "h.json", h), _topo(tmp_path))


# Reason: Requirement 4.2 preserves every raw observation, and assumption A5 says
# history whose type or unit differs from the declared property is excluded at
# query time (history_stats groups per (type, unit)), not rejected at load.
def test_unit_differing_from_declaration_loads_and_is_preserved(tmp_path):
    h = copy.deepcopy(HIST)
    h["executions"][0]["observations"] = [_obs("w", 3, "float", "kW")]
    hist = read_history(_write(tmp_path, "h.json", h), _topo(tmp_path))
    o = hist[0].observations[0]
    assert (o.property_id, o.value, o.type, o.unit) == ("w", 3, "float", "kW")


def test_type_label_differing_from_declaration_loads_and_is_preserved(tmp_path):
    h = copy.deepcopy(HIST)
    # "w" is declared float/W; this observation is self-consistent category/None.
    h["executions"][0]["observations"] = [_obs("w", "high", "category", None)]
    hist = read_history(_write(tmp_path, "h.json", h), _topo(tmp_path))
    o = hist[0].observations[0]
    assert (o.value, o.type, o.unit) == ("high", "category", None)


def test_mixed_units_in_one_file_load_without_topology(tmp_path):
    h = copy.deepcopy(HIST)
    h["executions"].append({
        "execution_id": "e2", "procedure_version_id": "p1-v1", "outcome": "SUCCESS",
        "action_time": "2026-01-01T00:01:00Z",
        "observations": [_obs("w", 4, "float", "kW"), _obs("w", 5, "float", None)],
    })
    hist = read_history(_write(tmp_path, "h.json", h))
    assert [o.unit for o in hist[1].observations] == ["kW", None]


def test_null_value_allowed(tmp_path):
    h = copy.deepcopy(HIST)
    h["executions"][0]["observations"] = [_obs("w", None, "float", "W")]
    hist = read_history(_write(tmp_path, "h.json", h), _topo(tmp_path))
    assert hist[0].observations[0].value is None


def test_duplicate_execution_id(tmp_path):
    h = copy.deepcopy(HIST)
    h["executions"].append(copy.deepcopy(h["executions"][0]))
    with pytest.raises(FixtureLoadError, match="duplicate execution_id"):
        read_history(_write(tmp_path, "h.json", h), _topo(tmp_path))


@pytest.mark.parametrize("sub", ["private", "PRIVATE"])
def test_private_path_refused_before_open(tmp_path, sub):
    # The file does not exist: refusal must come before any read.
    with pytest.raises(PrivatePathError):
        read_topology_view(tmp_path / sub / "x.json")
    with pytest.raises(PrivatePathError):
        read_history(str(tmp_path / sub / "h.json"))


def test_private_fixture_dir_refused():
    with pytest.raises(PrivatePathError):
        read_history(ROOT / "fixtures" / "m1" / "private" / "t4101" / "anything.json")


def test_real_t4101_view_and_sparse_history():
    topo = read_topology_view(T4101 / "topology_view_1.json")
    assert {t.version for t in topo.procedure_targets} == {
        "t4101-procedure_1-v1", "t4101-procedure_2-v1"}
    hist = read_history(T4101 / "history_procedure_1_sparse.json", topo)
    assert len(hist) > 0
    assert all(e.procedure_version_id == "t4101-procedure_1-v1" for e in hist)
    assert hist[0].execution_id == "t4101-procedure_1-x0000"


def test_real_t4101_full_histories_and_both_views():
    for view in ("topology_view_1.json", "topology_view_2.json"):
        topo = read_topology_view(T4101 / view)
        for h in ("history_procedure_1.json", "history_procedure_2.json"):
            assert len(read_history(T4101 / h, topo)) > 0


def _make_dir_alias(link: Path, target: Path) -> str | None:
    """Create a directory alias; return None on success or the reason it was impossible."""
    import os
    import subprocess

    try:
        os.symlink(target, link, target_is_directory=True)
        return None
    except (OSError, NotImplementedError) as exc:
        sym_reason = f"symlink failed: {exc}"
    if os.name == "nt":
        proc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True
        )
        if proc.returncode == 0:
            return None
        return f"{sym_reason}; junction failed: {proc.stdout.strip()} {proc.stderr.strip()}"
    return sym_reason


def test_alias_to_private_directory_refused(tmp_path):
    private = tmp_path / "private"
    private.mkdir()
    (private / "h.json").write_text('{"executions": []}', encoding="utf-8")
    alias = tmp_path / "innocent"
    reason = _make_dir_alias(alias, private)
    if reason is not None:
        pytest.skip(f"cannot create a directory alias: {reason}")
    with pytest.raises(PrivatePathError):
        read_history(alias / "h.json")
    with pytest.raises(PrivatePathError):
        read_topology_view(alias / "h.json")


def test_dotdot_path_resolving_into_private_refused(tmp_path):
    (tmp_path / "private").mkdir()
    (tmp_path / "private" / "h.json").write_text('{"executions": []}', encoding="utf-8")
    (tmp_path / "open").mkdir()
    sneaky = tmp_path / "open" / ".." / "private" / "h.json"
    with pytest.raises(PrivatePathError):
        read_history(sneaky)
    # Also when the visible spelling has no 'private' at all: a relative '..' hop via an alias dir name.
    (tmp_path / "a").mkdir()
    with pytest.raises(PrivatePathError):
        read_history(tmp_path / "a" / ".." / "PrIvAtE" / "h.json")
