"""Authoring_Script isolation (M4 task 8.2).

Runs the script on a temporary root holding copies of the visible t4101 files
and a HAND-BUILT id map. No real private file is opened. `open` and
`Path.read_text/read_bytes` are patched to record every path touched.
"""

from __future__ import annotations

import builtins
import json
import shutil
from pathlib import Path

import pytest

from opsmem.contracts.io import read_contract_fixture
from opsmem.evaluation import m4_authoring
from opsmem.evaluation.m4_authoring import AuthoringError, run

REPO = Path(__file__).resolve().parents[2]
VISIBLE = REPO / "fixtures" / "m1" / "t4101"
FILES = ("topology_view_1.json", "topology_view_2.json", "history_procedure_1.json")
CAP, LOAD = "t4101-p15", "t4101-p18"


def _make_root(tmp_path: Path, id_map: dict | None = None) -> Path:
    root = tmp_path / "root"
    dst = root / "fixtures" / "m1" / "t4101"
    dst.mkdir(parents=True)
    for f in FILES:
        shutil.copyfile(VISIBLE / f, dst / f)
    priv = root / "fixtures" / "m1" / "private" / "t4101"
    priv.mkdir(parents=True)
    if id_map is None:
        id_map = {"t4101-psu02-capacity_w": CAP, "t4101-c01-load_w": LOAD, "t4101-c01-temp": "t4101-p04"}
    (priv / "id_map.json").write_text(json.dumps({"id_map": id_map}), encoding="utf-8")
    # decoys that must never be opened
    for name in ("labels.json", "corruption.json", "true_topology.json"):
        (priv / name).write_text("{}", encoding="utf-8")
    return root


def _record_opens(monkeypatch, sink: list[str]) -> None:
    real_open = builtins.open
    real_rt, real_rb = Path.read_text, Path.read_bytes

    def fake_open(file, *a, **k):
        sink.append(str(file))
        return real_open(file, *a, **k)

    def fake_rt(self, *a, **k):
        sink.append(str(self))
        return real_rt(self, *a, **k)

    def fake_rb(self, *a, **k):
        sink.append(str(self))
        return real_rb(self, *a, **k)

    monkeypatch.setattr(builtins, "open", fake_open)
    monkeypatch.setattr(Path, "read_text", fake_rt)
    monkeypatch.setattr(Path, "read_bytes", fake_rb)


def test_only_id_map_is_opened_among_private_files(tmp_path, monkeypatch):
    root = _make_root(tmp_path)
    opened: list[str] = []
    _record_opens(monkeypatch, opened)
    summary = run(root, authored_on="2026-01-01")
    monkeypatch.undo()
    norm = [o.replace("\\", "/") for o in opened]
    priv = [o for o in norm if "/private/" in o]
    assert priv == [str(root / "fixtures/m1/private/t4101/id_map.json").replace("\\", "/")]
    assert not any(n.endswith(("labels.json", "corruption.json", "cx_map.json", "true_topology.json")) for n in norm)
    assert not any(n.endswith("expectation.json") or n.endswith("evaluation.json") for n in norm)
    assert summary["capacity_id"] == CAP and summary["load_id"] == LOAD


def test_written_revisions_match_the_law(tmp_path):
    root = _make_root(tmp_path)
    run(root, authored_on="2026-01-01")
    c = root / "fixtures/m4/contracts"
    r1 = read_contract_fixture(c / "t4101-procedure_1-v1.contract_r1.json")
    r2 = read_contract_fixture(c / "t4101-procedure_1-v1.contract_r2.json")
    assert r2.supersedes == r1.contract_version_id
    assert len(r1.predicates) == 3 and len(r2.predicates) == 4
    lin = r2.predicates[3]
    assert lin.terms == ((CAP, 1), (LOAD, -1)) and lin.threshold == 45 and lin.unit == "W"
    assert r2.provenance.holdout_labels_viewed is False
    assert r2.provenance.id_source == "private id_map (operator knowledge)"


def test_failed_cross_check_writes_nothing(tmp_path):
    # swapped binding: the 'capacity' role points at the load id
    root = _make_root(tmp_path, {"t4101-psu02-capacity_w": LOAD, "t4101-c01-load_w": CAP})
    with pytest.raises(AuthoringError):
        run(root, authored_on="2026-01-01")
    assert not (root / "fixtures" / "m4").exists()


def test_second_run_is_refused(tmp_path):
    root = _make_root(tmp_path)
    run(root, authored_on="2026-01-01")
    with pytest.raises(AuthoringError):
        run(root, authored_on="2026-01-01")


def test_script_names_no_forbidden_private_files_except_id_map():
    src = Path(m4_authoring.__file__).read_text(encoding="utf-8")
    code = [l for l in src.splitlines() if not l.lstrip().startswith(("#", '"', "'"))]
    assert "id_map.json" in src
    for opener in ("open(m1", "labels.json\")", "cx_map.json\")"):
        assert opener not in "\n".join(code)
