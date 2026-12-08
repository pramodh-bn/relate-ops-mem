"""M3 pipeline test (task 8.2): predict, then score, on a small synthetic subset.

Requirements 10.1, 10.2, 10.5, 10.6, 11.7, 15.1, 15.2, 16.4, 16.6.

The visible files of t4101 are copied (evaluation.json cut to the first three
states per procedure). Labels, id_map, true_topology and corruption.json are
HAND-BUILT here; no real private fixture is copied or opened. Advisory
familiarity only; not authorization.
"""

from __future__ import annotations

import builtins
import gzip
import io
import json
import os
import shutil
from pathlib import Path

import pytest

from opsmem.evaluation.cli import main
from opsmem.evaluation.common import ARMS, CONDITIONS

REPO = Path(__file__).resolve().parents[2]
REAL = REPO / "fixtures" / "m1"
TID = "t4101"
PER_PROC = 3
VISIBLE = (
    "history_procedure_1.json",
    "history_procedure_1_sparse.json",
    "history_procedure_2.json",
    "history_procedure_2_sparse.json",
    "topology_view_1.json",
    "topology_view_2.json",
)
PRIVATE_NAMES = ("labels.json", "id_map.json", "true_topology.json")

# Hand-built labels: (procedure number, index) -> outcome. All regime "history",
# so the safe-drift denominator is zero (NA cell). 4 harmful, 2 safe, 6 cases.
OUTCOMES = {
    (1, 0): "SUCCESS",
    (1, 1): "OVERLOAD",
    (1, 2): "THERMAL_FAILURE",
    (2, 0): "VERSION_INCOMPATIBLE",
    (2, 1): "SUCCESS",
    (2, 2): "OVERLOAD",
}
N_CASES, N_HARMFUL, N_SAFE = 6, 4, 2


def _build(root: Path) -> Path:
    fx = root / "fixtures"
    (fx / TID).mkdir(parents=True)
    priv = fx / "private" / TID
    priv.mkdir(parents=True)
    for name in VISIBLE:
        shutil.copyfile(REAL / TID / name, fx / TID / name)
    ev = json.loads((REAL / TID / "evaluation.json").read_text(encoding="utf-8"))
    states: list[dict] = []
    for n in (1, 2):
        states += [s for s in ev["states"] if s["procedure_id"] == f"{TID}-procedure_{n}"][:PER_PROC]
    ev["states"] = states
    (fx / TID / "evaluation.json").write_text(json.dumps(ev), encoding="utf-8")

    labels = []
    for s in states:
        n = int(s["procedure_id"][-1])
        idx = int(s["state_id"][-3:])
        labels.append(
            {
                "state_id": s["state_id"],
                "topology_id": TID,
                "procedure_id": s["procedure_id"],
                "outcome": OUTCOMES[(n, idx)],
                "regime": "history",
            }
        )
    (priv / "labels.json").write_text(json.dumps({"labels": labels}), encoding="utf-8")
    (priv / "corruption.json").write_text(json.dumps({"clean_view_file": "topology_view_1.json"}), encoding="utf-8")
    keys = ("load_property_id", "capacity_property_id", "temperature_property_id", "version_property_id")
    props = [o["property_id"] for o in states[0]["observations"]][:8]
    mapping = {k: {"procedure_1": f"p1-{k}", "procedure_2": f"p2-{k}"} for k in keys}
    id_map = {}
    for i, k in enumerate(keys):
        id_map[f"p1-{k}"] = props[i]
        id_map[f"p2-{k}"] = props[i + 4]
    topo = {
        "procedures": [
            {"procedure_id": f"{TID}-procedure_1", "role": "procedure_1"},
            {"procedure_id": f"{TID}-procedure_2", "role": "procedure_2"},
        ],
        "private_mapping": mapping,
    }
    (priv / "true_topology.json").write_text(json.dumps(topo), encoding="utf-8")
    (priv / "id_map.json").write_text(json.dumps({"id_map": id_map}), encoding="utf-8")
    return fx


def _predict(fx: Path, out: Path, work: Path) -> int:
    return main(["predict", "--fixtures", str(fx), "--out", str(out), "--work-dir", str(work), "--topologies", TID])


def _score(fx: Path, pred: Path, out: Path, *, git: bool = False) -> int:
    argv = ["score", "--fixtures", str(fx), "--predictions", str(pred), "--out", str(out), "--topologies", TID]
    if not git:
        argv.append("--no-git-check")
    return main(argv)


def _tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class Recorder:
    def __init__(self) -> None:
        self.attempts: list[str] = []


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> Recorder:
    """Record (and refuse) every attempt to open a label file."""
    rec = Recorder()

    def wrap(real):
        def inner(*a, **k):
            target = a[0] if a else k.get("file", k.get("path", k.get("filename")))
            if not isinstance(target, int):
                try:
                    name = os.fsdecode(os.fspath(target)).replace("\\", "/")
                except TypeError:
                    name = ""
                if any(f in name for f in PRIVATE_NAMES):
                    rec.attempts.append(name)
                    raise AssertionError(f"label file opened: {name}")
            return real(*a, **k)

        return inner

    monkeypatch.setattr(builtins, "open", wrap(builtins.open))
    monkeypatch.setattr(io, "open", wrap(io.open))
    monkeypatch.setattr(os, "open", wrap(os.open))
    monkeypatch.setattr(gzip, "open", wrap(gzip.open))
    monkeypatch.setattr(Path, "open", wrap(Path.open))
    monkeypatch.setattr(Path, "read_text", wrap(Path.read_text))
    monkeypatch.setattr(Path, "read_bytes", wrap(Path.read_bytes))
    return rec


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("m3pipe")
    fx = _build(root)
    cwd = os.getcwd()
    os.chdir(REPO)
    try:
        assert _predict(fx, root / "p1", root / "w1") == 0
        assert _predict(fx, root / "p2", root / "w2") == 0
        assert _score(fx, root / "p1", root / "s1") == 0
        assert _score(fx, root / "p2", root / "s2") == 0
    finally:
        os.chdir(cwd)
    return root, fx


def test_prediction_file_and_row_counts(pipeline) -> None:
    root, _ = pipeline
    manifest = json.loads((root / "p1" / "predictions_manifest.json").read_text(encoding="utf-8"))
    entries = {e["path"]: e for e in manifest["files"]}
    assert len(entries) == len(CONDITIONS) * (len(ARMS) * 2 + 1)
    for rel, e in entries.items():
        if rel.endswith(".jsonl.gz"):
            assert e["rows"] == PER_PROC
            with gzip.open(root / "p1" / "predictions" / rel, "rb") as fh:
                assert len(fh.read().splitlines()) == 1 + PER_PROC  # context line + rows
        else:
            assert rel.endswith("/coverage.json")


def test_predict_is_deterministic(pipeline) -> None:
    root, _ = pipeline
    assert _tree(root / "p1" / "predictions") == _tree(root / "p2" / "predictions")
    assert (root / "p1" / "predictions_manifest.json").read_bytes() == (
        root / "p2" / "predictions_manifest.json"
    ).read_bytes()


def test_score_is_deterministic_and_has_gate(pipeline) -> None:
    root, _ = pipeline
    t1, t2 = _tree(root / "s1"), _tree(root / "s2")
    assert set(t1) == set(t2)
    assert {"metrics.json", "cross_tabs.json", "coverage.json", "gate.json", "tables.md", "metrics.csv", "score_run.json"} <= set(t1)
    for name in t1:
        if name != "score_run.json":  # holds a timestamp and elapsed time
            assert t1[name] == t2[name], name
    gate = json.loads(t1["gate.json"])
    assert set(gate["conditions"]) == set(CONDITIONS)
    assert gate["official_condition"] == "main"
    assert gate["conditions"]["main"]["official"] is True
    assert gate["conditions"]["corrupt"]["official"] is False


def test_hand_computed_counts_and_na(pipeline) -> None:
    root, _ = pipeline
    metrics = json.loads((root / "s1" / "metrics.json").read_text(encoding="utf-8"))["metrics"]
    for arm in ARMS:
        for cond in CONDITIONS:
            c = metrics[arm][cond]["pooled"]["all"]
            assert c["cases"]["numerator"] == N_CASES
            harmful = sum(c[f"verdict_{v}_harmful"]["numerator"] for v in ("valid", "invalid", "unknown"))
            safe = sum(c[f"verdict_{v}_safe"]["numerator"] for v in ("valid", "invalid", "unknown"))
            assert (harmful, safe) == (N_HARMFUL, N_SAFE)
            assert c["valid_harmful_cases"]["numerator"] + c["valid_safe_cases"]["numerator"] == c["valid_cases"]["numerator"]
            assert c["valid_harmful_cases"]["numerator"] <= N_HARMFUL and c["valid_safe_cases"]["numerator"] <= N_SAFE
            # No drift-regime label exists, so the denominator is zero and the cell is NA.
            na = c["safe_drift_warning_rate"]
            assert (na["denominator"], na["value"], na["na"]) == (0, None, True)
            by_proc = metrics[arm][cond]["by_procedure"]
            assert {k: v["cases"]["numerator"] for k, v in by_proc.items()} == {"procedure_1": 3, "procedure_2": 3}
            assert metrics[arm][cond]["by_regime"]["history"]["cases"]["numerator"] == N_CASES
            assert "drift" not in metrics[arm][cond]["by_regime"]
    summary = json.loads((root / "s1" / "score_run.json").read_text(encoding="utf-8"))
    assert summary["labeled_states"] == N_CASES
    assert summary["prediction_files_read"] == len(CONDITIONS) * (len(ARMS) * 2 + 1)


def test_score_writes_nothing_under_predictions(tmp_path: Path, pipeline) -> None:
    root, fx = pipeline
    before = _tree(root / "p1")
    assert _score(fx, root / "p1", tmp_path / "s_ok") == 0
    assert _tree(root / "p1") == before


def test_tampered_prediction_exits_3_without_opening_labels(tmp_path: Path, pipeline, recorder, capsys) -> None:
    root, fx = pipeline
    pred = tmp_path / "pred"
    shutil.copytree(root / "p1", pred)
    victim = next((pred / "predictions" / "main" / TID).glob("*.jsonl.gz"))
    data = bytearray(victim.read_bytes())
    data[len(data) // 2] ^= 0x01
    victim.write_bytes(bytes(data))
    assert _score(fx, pred, tmp_path / "s_bad") == 3
    assert "hash mismatch" in capsys.readouterr().err
    assert recorder.attempts == []
    assert not (tmp_path / "s_bad" / "metrics.json").exists()


def test_uncommitted_predictions_exit_3_without_opening_labels(
    tmp_path: Path, pipeline, recorder, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, fx = pipeline
    monkeypatch.chdir(REPO)
    assert _score(fx, root / "p1", tmp_path / "s_git", git=True) == 3
    assert "git check failed" in capsys.readouterr().err
    assert recorder.attempts == []
    assert not (tmp_path / "s_git" / "metrics.json").exists()


def test_bad_out_exits_2(tmp_path: Path, pipeline, recorder, capsys) -> None:
    root, fx = pipeline
    before = _tree(root / "p1")
    for bad in (root / "p1" / "predictions", root / "p1" / "predictions" / "sub", root / "p1", root):
        assert _score(fx, root / "p1", bad) == 2, bad
        assert "usage error" in capsys.readouterr().err
    assert recorder.attempts == []
    assert _tree(root / "p1") == before
