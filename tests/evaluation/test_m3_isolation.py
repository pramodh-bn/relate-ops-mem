"""M3 phase 1 label isolation (task 7.2).

Requirements 1.4, 1.5, 7.2, 8.1, 16.5. Runs ``predict`` on a copy of one
Topology (t4101) with every file-open path patched to raise on a label file
name and to record each ``corruption.json`` open with its calling function.
A positive control proves the patch fires; a static scan checks the phase 1
sources. Advisory familiarity only; not authorization.
"""

from __future__ import annotations

import ast
import builtins
import gzip
import io
import os
import shutil
import sys
from pathlib import Path

import pytest

from opsmem.evaluation.predict import predict

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "fixtures" / "m1"
TOPOLOGY = "t4101"
FORBIDDEN = ("labels.json", "id_map.json", "true_topology.json")
VISIBLE = (
    "evaluation.json",
    "history_procedure_1.json",
    "history_procedure_1_sparse.json",
    "history_procedure_2.json",
    "history_procedure_2_sparse.json",
    "topology_view_1.json",
    "topology_view_2.json",
)
OPSMEM_SRC = str(REPO / "src" / "opsmem")


class ForbiddenOpen(AssertionError):
    pass


def _caller() -> str:
    """Name of the innermost opsmem function on the stack (empty when none)."""
    frame = sys._getframe(1)
    while frame is not None:
        if frame.f_code.co_filename.startswith(OPSMEM_SRC):
            return f"{Path(frame.f_code.co_filename).stem}.{frame.f_code.co_name}"
        frame = frame.f_back
    return ""


class Recorder:
    def __init__(self) -> None:
        self.attempts: list[str] = []  # forbidden paths attempted
        self.corruption: list[str] = []  # caller of each outermost corruption.json open
        self.depth = 0  # patched-call nesting (Path.read_text -> io.open ...)

    def check(self, target) -> None:
        if isinstance(target, int):  # file descriptor, no path
            return
        try:
            name = os.fspath(target)
        except TypeError:
            return
        if isinstance(name, bytes):
            name = os.fsdecode(name)
        norm = name.replace("\\", "/")
        base = norm.rsplit("/", 1)[-1]
        if any(f in norm for f in FORBIDDEN):
            self.attempts.append(norm)
            raise ForbiddenOpen(f"forbidden path opened: {norm}")
        if base == "corruption.json" and self.depth == 1:
            self.corruption.append(_caller())


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> Recorder:
    rec = Recorder()

    def wrap(real, is_method: bool = False):
        # Nested patched calls (Path.read_text -> io.open) are recorded once, at the outermost level.
        def inner(*a, **k):
            target = a[0] if a else k.get("file", k.get("path", k.get("filename")))
            rec.depth += 1
            try:
                rec.check(target)
                return real(*a, **k)
            finally:
                rec.depth -= 1

        return inner

    monkeypatch.setattr(builtins, "open", wrap(builtins.open))
    monkeypatch.setattr(io, "open", wrap(io.open))
    monkeypatch.setattr(os, "open", wrap(os.open))
    monkeypatch.setattr(gzip, "open", wrap(gzip.open))
    monkeypatch.setattr(Path, "open", wrap(Path.open))
    monkeypatch.setattr(Path, "read_text", wrap(Path.read_text))
    monkeypatch.setattr(Path, "read_bytes", wrap(Path.read_bytes))
    return rec

def _build_fixtures(root: Path) -> Path:
    """Visible files of t4101 plus corruption.json only; no other private file."""
    fx = root / "fixtures"
    (fx / TOPOLOGY).mkdir(parents=True)
    (fx / "private" / TOPOLOGY).mkdir(parents=True)
    for name in VISIBLE:
        shutil.copyfile(FIXTURES / TOPOLOGY / name, fx / TOPOLOGY / name)
    shutil.copyfile(FIXTURES / "private" / TOPOLOGY / "corruption.json", fx / "private" / TOPOLOGY / "corruption.json")
    return fx


def test_positive_control_patch_fires(recorder: Recorder, tmp_path: Path) -> None:
    for name in FORBIDDEN:
        p = tmp_path / name
        with pytest.raises(ForbiddenOpen):
            builtins.open(p)
        with pytest.raises(ForbiddenOpen):
            io.open(p)
        with pytest.raises(ForbiddenOpen):
            os.open(p, os.O_RDONLY)
        with pytest.raises(ForbiddenOpen):
            gzip.open(p)
        with pytest.raises(ForbiddenOpen):
            p.open()
        with pytest.raises(ForbiddenOpen):
            p.read_text()
        with pytest.raises(ForbiddenOpen):
            p.read_bytes()
    assert len(recorder.attempts) == 7 * len(FORBIDDEN)
    # A permitted path passes through and corruption.json is recorded.
    (tmp_path / "corruption.json").write_text("{}")
    recorder.corruption.clear()
    (tmp_path / "corruption.json").read_text()
    assert len(recorder.corruption) == 1


def test_predict_never_opens_label_files(recorder: Recorder, tmp_path: Path) -> None:
    fx = _build_fixtures(tmp_path)
    recorder.corruption.clear()  # drop the setup copy
    out = tmp_path / "out"
    summary = predict(
        fx,
        out,
        tmp_path / "stores",
        topologies=[TOPOLOGY],
        max_states_per_procedure=2,
        repo_root=REPO,
    )
    assert summary["topologies"] == [TOPOLOGY]
    assert summary["files"] > 0 and summary["rows"] > 0
    assert (out / "predictions_manifest.json").is_file()
    assert recorder.attempts == []
    # corruption.json: parsed only by read_clean_view_file, hashed (bytes) by sha256_file.
    assert recorder.corruption, "corruption.json was never opened"
    parsers = [c for c in recorder.corruption if not c.endswith(".sha256_file")]
    hashers = [c for c in recorder.corruption if c.endswith(".sha256_file")]
    assert parsers == ["visible.read_clean_view_file"]  # one Clean_View_Lookup call for one Topology
    assert len(hashers) == 1  # raw-byte hash for the manifest, content not parsed

PHASE1 = ("predict", "arms", "visible", "cli", "common", "contract", "cprime", "matching", "records", "verify")
FORBIDDEN_STRINGS = ("labels.json", "id_map", "true_topology")
FORBIDDEN_IMPORT_PARTS = {"labels", "score"}
# cli.py may import the score subcommand lazily once it exists; only its strings are scanned.
IMPORT_SCAN_EXEMPT = {"cli"}


@pytest.mark.parametrize("module", PHASE1)
def test_phase1_static_scan(module: str) -> None:
    path = REPO / "src" / "opsmem" / "evaluation" / f"{module}.py"
    text = path.read_text(encoding="utf-8")
    for s in FORBIDDEN_STRINGS:
        assert s not in text, f"{module}.py contains {s!r}"
    if module in IMPORT_SCAN_EXEMPT:
        return
    for node in ast.walk(ast.parse(text)):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""] + [a.name for a in node.names]
        for n in names:
            assert not (set(n.split(".")) & FORBIDDEN_IMPORT_PARTS), f"{module}.py imports {n!r}"
