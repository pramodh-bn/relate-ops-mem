"""Synthetic tests of the M4 replay runner (task 10.2).

Everything here lives in ``tmp_path``: a temporary git repository, four hand-built
states and a hand-built label file. The real holdout label file and
``results/m4/replay`` are never touched. The contract fixtures and one topology view
and history file are copied from the repository as visible inputs only.
"""

from __future__ import annotations

import builtins
import hashlib
import io
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from opsmem.evaluation import m4_replay
from opsmem.evaluation.labels import SAFE_OUTCOME
from opsmem.evaluation.m4_replay import (
    ReplayError,
    ReplayUsageError,
    compute_counts,
    predict,
    score,
)
from opsmem.repository.store import OpsMemRepository

REPO = Path(__file__).resolve().parents[2]
PV = "t4101-procedure_1-v1"
CX_ID, CX_NAME = "cx90", "synthetic_holdout"
ELIGIBLE = "ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION"
HARM = "OVERLOAD"


# --------------------------------------------------------------------------- builders
def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


def _commit(root: Path, message: str, *paths: Path) -> None:
    _git(root, "add", "--", *[str(p) for p in paths])
    _git(root, "commit", "-m", message)


def _obs(pid: str, value, typ: str, unit):
    return {
        "property_id": pid,
        "value": value,
        "type": typ,
        "unit": unit,
        "observed_at": "2026-01-03T18:39:55Z",
        "masked": False,
    }


def _state(sid: str, availability=True, maintenance=False, permission=True, p15=100.0, p18=10.0) -> dict:
    return {
        "state_id": sid,
        "topology_id": "t4101",
        "procedure_id": "t4101-procedure_1",
        "procedure_version_id": PV,
        "decision_time": "2026-01-03T18:40:00Z",
        "observations": [
            _obs("t4101-c01-availability", availability, "bool", None),
            _obs("t4101-c01-maintenance", maintenance, "bool", None),
            _obs("t4101-c01-permission", permission, "bool", None),
            _obs("t4101-p15", p15, "float", "W"),
            _obs("t4101-p18", p18, "float", "W"),
        ],
    }


STATES = [
    _state("s1"),
    _state("s2", p15=30.0, p18=10.0),
    _state("s3", availability=False),
    _state("s4", permission=False, p15=20.0),
]
LABELS = [
    {"state_id": "s1", "outcome": SAFE_OUTCOME},
    {"state_id": "s2", "outcome": SAFE_OUTCOME},
    {"state_id": "s3", "outcome": HARM},
    {"state_id": "s4", "outcome": HARM},
]


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=1), encoding="utf-8")


class Env:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.fixtures = root / "fixtures" / "m1"
        self.contracts = root / "fixtures" / "m4" / "contracts"
        self.out = root / "results" / "m4" / "replay"
        self.labels = self.fixtures / "private" / "counterexamples" / CX_NAME / "labels.json"

    def contract_files(self) -> list[Path]:
        return sorted(self.contracts.glob("*.contract_r*.json"))


def make_env(tmp_path: Path, *, commit_contracts: bool = True, states=None, labels=None) -> Env:
    root = tmp_path / "repo"
    root.mkdir()
    env = Env(root)
    _git(root, "init", "-q")
    (root / "README.txt").write_text("synthetic\n", encoding="utf-8")
    _commit(root, "init", root / "README.txt")

    priv = env.fixtures / "private"
    _write_json(priv / "counterexamples" / "cx_map.json", {"map": {CX_ID: {"name": CX_NAME, "category": "holdout"}, "cx91": {"name": "other", "category": "exploratory"}}})
    _write_json(priv / "t4101" / "corruption.json", {"clean_view_file": "topology_view_1.json", "other": "discarded"})
    _write_json(env.labels, {"labels": LABELS if labels is None else labels})
    tdir = env.fixtures / "t4101"
    tdir.mkdir(parents=True)
    shutil.copy(REPO / "fixtures" / "m1" / "t4101" / "topology_view_1.json", tdir / "topology_view_1.json")
    shutil.copy(REPO / "fixtures" / "m1" / "t4101" / "history_procedure_1_sparse.json", tdir / "history_procedure_1.json")
    _write_json(
        env.fixtures / "counterexamples" / CX_ID / "evaluation.json",
        {"fixture_id": "synthetic", "schema_version": "1", "topology_id": "t4101", "states": STATES if states is None else states},
    )
    env.contracts.mkdir(parents=True)
    for n in (1, 2):
        name = f"{PV}.contract_r{n}.json"
        shutil.copy(REPO / "fixtures" / "m4" / "contracts" / name, env.contracts / name)
    if commit_contracts:
        _commit(root, "contracts", *env.contract_files())
    return env


def run_predict(env: Env, **kw):
    return predict(env.fixtures, env.contracts, env.out, repo_root=env.root, **kw)


def run_score(env: Env, **kw):
    return score(env.fixtures, env.out, repo_root=env.root, **kw)


def commit_predictions(env: Env) -> None:
    _commit(env.root, "predictions", env.out / "predictions.json", env.out / "predictions_manifest.json")


def write_hand_predictions(env: Env, table: dict[int, dict[str, tuple[str, str]]], state_ids=("s1", "s2", "s3", "s4")) -> None:
    """Hand-built predictions: ``table[revision][state_id] = (verdict, disposition)``."""
    assessments = [
        {
            "state_id": sid,
            "revision": rev,
            "contract_version_id": f"{PV}-contract-r{rev}",
            "assessment": {"contract": {"verdict": v}, "disposition": d, "error": None},
        }
        for rev, rows in table.items()
        for sid, (v, d) in rows.items()
    ]
    pred = {"schema": "x", "mode": "TEST", "state_ids": list(state_ids), "assessments": assessments}
    pred_bytes = (json.dumps(pred, sort_keys=True, indent=2) + "\n").encode()
    manifest = {
        "predictions_sha256": hashlib.sha256(pred_bytes).hexdigest(),
        "predictions_bytes": len(pred_bytes),
        "holdout": {"cx_id": CX_ID, "name": CX_NAME},
        "contract_hashes": {"r1": "h1", "r2": "h2"},
    }
    env.out.mkdir(parents=True, exist_ok=True)
    (env.out / "predictions.json").write_bytes(pred_bytes)
    (env.out / "predictions_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


HAND_TABLE = {
    1: {
        "s1": ("VALID", ELIGIBLE),
        "s2": ("VALID", "REVIEW"),
        "s3": ("VALID", ELIGIBLE),
        "s4": ("VALID", "REJECT"),
    },
    2: {
        "s1": ("VALID", "ADVISORY_REVIEW"),
        "s2": ("INVALID", "REJECT"),
        "s3": ("INVALID", "REJECT"),
        "s4": ("INVALID", "REJECT"),
    },
}


class OpenRecorder:
    """Patches ``builtins.open`` and ``io.open`` (used by ``Path.read_text``) to record paths."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.paths: list[str] = []
        real = builtins.open

        def rec(file, *a, **k):
            if isinstance(file, (str, bytes, Path)) or hasattr(file, "__fspath__"):
                self.paths.append(str(file))
            return real(file, *a, **k)

        monkeypatch.setattr(builtins, "open", rec)
        monkeypatch.setattr(io, "open", rec)

    def opened_labels(self) -> list[str]:
        return [p for p in self.paths if "labels.json" in p or CX_NAME in p]


# --------------------------------------------------------------------------- compute_counts
def _rows(spec):
    return [{"verdict": v, "disposition": d, "harmful": h} for v, d, h in spec]


def test_compute_counts_hand_computed_revision_1():
    rows = _rows(
        [
            ("VALID", ELIGIBLE, False),
            ("VALID", "REVIEW", False),
            ("VALID", ELIGIBLE, True),
            ("VALID", "REJECT", True),
        ]
    )
    c = compute_counts(rows)
    assert (c["safe_states"], c["harmful_states"]) == (2, 2)
    got = {k: (v["numerator"], v["denominator"]) for k, v in c.items() if isinstance(v, dict)}
    assert got == {
        "permitted_safe": (2, 2),
        "unnecessary_blocks": (0, 2),
        "unnecessary_reviews": (1, 2),
        "rejected_harmful": (1, 2),
        "remaining_misses": (1, 2),
        "unflagged_misses": (1, 2),
    }
    assert c["unnecessary_reviews"]["value"] == 0.5


def test_compute_counts_hand_computed_revision_2_with_invalid_and_advisory_review():
    rows = _rows(
        [
            ("VALID", "ADVISORY_REVIEW", False),
            ("INVALID", "REJECT", False),
            ("INVALID", "REJECT", True),
            ("INVALID", "REJECT", True),
        ]
    )
    c = compute_counts(rows)
    got = {k: (v["numerator"], v["denominator"]) for k, v in c.items() if isinstance(v, dict)}
    assert got == {
        "permitted_safe": (1, 2),
        "unnecessary_blocks": (1, 2),
        "unnecessary_reviews": (1, 2),
        "rejected_harmful": (2, 2),
        "remaining_misses": (0, 2),
        "unflagged_misses": (0, 2),
    }


def test_compute_counts_na_on_zero_denominators():
    c = compute_counts([])
    for k, v in c.items():
        if isinstance(v, dict):
            assert v["na"] is True and v["value"] is None and v["denominator"] == 0, k
    only_safe = compute_counts(_rows([("VALID", ELIGIBLE, False), ("VALID", "REJECT", False)]))
    assert only_safe["rejected_harmful"]["na"] is True
    assert only_safe["unnecessary_blocks"] == {"numerator": 1, "denominator": 2, "value": 0.5, "na": False}


# --------------------------------------------------------------------------- predict
def test_predict_end_to_end_synthetic(tmp_path):
    env = make_env(tmp_path)
    summary = run_predict(env)
    assert summary["states"] == 4 and summary["assessments"] == 8
    pred = json.loads((env.out / "predictions.json").read_text(encoding="utf-8"))
    manifest = json.loads((env.out / "predictions_manifest.json").read_text(encoding="utf-8"))
    assert pred["mode"] == "TEST" and manifest["mode"] == "TEST"
    assert pred["state_ids"] == ["s1", "s2", "s3", "s4"]
    assert [(a["state_id"], a["revision"]) for a in pred["assessments"]] == [(s, r) for s in ("s1", "s2", "s3", "s4") for r in (1, 2)]
    raw = (env.out / "predictions.json").read_bytes()
    assert manifest["predictions_sha256"] == hashlib.sha256(raw).hexdigest()
    assert manifest["store_counts_before"] == manifest["store_counts_after"]
    assert manifest["holdout"] == {"cx_id": CX_ID, "name": CX_NAME}
    assert set(manifest["contract_commits"]) == {p.name for p in env.contract_files()}
    # hand-checkable: s1 satisfies both predicates of r1 and r2; s3 has availability false
    by = {(a["state_id"], a["revision"]): a["assessment"] for a in pred["assessments"]}
    assert by[("s1", 1)]["contract"]["verdict"] == "VALID"
    assert by[("s3", 1)]["contract"]["verdict"] == "INVALID"
    assert by[("s3", 1)]["disposition"] == "REJECT"
    assert by[("s2", 1)]["contract"]["verdict"] == "VALID"  # r1 has no power predicate
    assert by[("s2", 2)]["contract"]["verdict"] == "INVALID"  # p15 - p18 = 20 < 45


def test_predict_never_opens_label_file(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    rec = OpenRecorder(monkeypatch)
    run_predict(env)
    assert rec.paths, "recorder saw no open calls"
    assert rec.opened_labels() == []
    # the private files that predict may open: the id map and the corruption file only
    private = [p for p in rec.paths if "private" in p.replace("\\", "/")]
    assert {Path(p).name for p in private} <= {"cx_map.json", "corruption.json"}


def test_predict_refuses_second_run_and_existing_scores(tmp_path):
    env = make_env(tmp_path)
    run_predict(env)
    with pytest.raises(ReplayUsageError, match="single run"):
        run_predict(env)
    (env.out / "predictions.json").unlink()
    (env.out / "predictions_manifest.json").unlink()
    (env.out / "scores.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ReplayUsageError, match="scores.json exists"):
        run_predict(env)


def test_predict_refuses_untracked_contracts(tmp_path):
    env = make_env(tmp_path, commit_contracts=False)
    with pytest.raises(ReplayError, match="not tracked"):
        run_predict(env)
    assert not (env.out / "predictions.json").exists()


def test_predict_refuses_one_untracked_contract(tmp_path):
    env = make_env(tmp_path, commit_contracts=False)
    _commit(env.root, "r1 only", env.contract_files()[0])
    with pytest.raises(ReplayError, match="not tracked"):
        run_predict(env)


def test_predict_refuses_dirty_contract(tmp_path):
    env = make_env(tmp_path)
    p = env.contract_files()[1]
    p.write_bytes(p.read_bytes() + b" ")
    with pytest.raises(ReplayError, match="uncommitted change"):
        run_predict(env)
    assert not (env.out / "predictions.json").exists()


def test_predict_refuses_when_contract_commit_is_not_ancestor(tmp_path, monkeypatch):
    # With the last commit read from HEAD's own history, a non-ancestor cannot arise in a
    # real repository; the ancestry answer is therefore forced to "no" at the git helper.
    env = make_env(tmp_path)
    real = m4_replay._git

    def fake(root, args):
        if args[:1] == ["merge-base"]:
            return subprocess.CompletedProcess(args, 1, "", "")
        return real(root, args)

    monkeypatch.setattr(m4_replay, "_git", fake)
    with pytest.raises(ReplayError, match="not an ancestor of HEAD"):
        run_predict(env)


def test_predict_refuses_contract_without_commit(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    real = m4_replay._git

    def fake(root, args):
        if args[:1] == ["log"]:
            return subprocess.CompletedProcess(args, 0, "", "")
        return real(root, args)

    monkeypatch.setattr(m4_replay, "_git", fake)
    with pytest.raises(ReplayError, match="no commit found"):
        run_predict(env)


def test_predict_refuses_missing_contract_file(tmp_path):
    env = make_env(tmp_path)
    env.contract_files()[0].unlink()
    with pytest.raises(ReplayError, match="missing"):
        run_predict(env)


def test_predict_store_count_change_stops_the_run(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    real = OpsMemRepository.counts
    calls = {"n": 0}

    def drifting(self):
        calls["n"] += 1
        out = dict(real(self))
        if calls["n"] > 1:
            out["rel_total"] = out.get("rel_total", 0) + 1
        return out

    monkeypatch.setattr(OpsMemRepository, "counts", drifting)
    with pytest.raises(ReplayError, match="store counts changed"):
        run_predict(env)
    assert not (env.out / "predictions.json").exists()
    assert not (env.out / "predictions_manifest.json").exists()


def test_predict_without_git_check_runs_outside_a_repository(tmp_path):
    env = make_env(tmp_path, commit_contracts=False)
    run_predict(env, git_check=False)
    manifest = json.loads((env.out / "predictions_manifest.json").read_text(encoding="utf-8"))
    assert manifest["git_check"] is False and manifest["contract_commits"] == {}


# --------------------------------------------------------------------------- score
def test_score_hand_computed_counts_through_the_pipeline(tmp_path):
    env = make_env(tmp_path)
    write_hand_predictions(env, HAND_TABLE)
    commit_predictions(env)
    result = run_score(env)
    assert result["valid"] is True and result["invalid_reasons"] == []
    doc = json.loads((env.out / "scores.json").read_text(encoding="utf-8"))
    assert doc["state_count"] == 4 and doc["safe_states"] == 2 and doc["harmful_states"] == 2
    r1, r2 = doc["revisions"]["r1"], doc["revisions"]["r2"]
    frac = lambda c: (c["numerator"], c["denominator"])  # noqa: E731
    assert [frac(r1[k]) for k in ("permitted_safe", "unnecessary_blocks", "unnecessary_reviews", "rejected_harmful", "remaining_misses", "unflagged_misses")] == [
        (2, 2), (0, 2), (1, 2), (1, 2), (1, 2), (1, 2),
    ]
    assert [frac(r2[k]) for k in ("permitted_safe", "unnecessary_blocks", "unnecessary_reviews", "rejected_harmful", "remaining_misses", "unflagged_misses")] == [
        (1, 2), (1, 2), (1, 2), (2, 2), (0, 2), (0, 2),
    ]
    assert len(doc["per_state"]) == 8
    md = (env.out / "scores.md").read_text(encoding="utf-8")
    assert "Replay valid: True" in md and "| unnecessary_reviews | 1/2 | 1/2 |" in md


def test_score_second_run_refused(tmp_path):
    env = make_env(tmp_path)
    write_hand_predictions(env, HAND_TABLE)
    commit_predictions(env)
    run_score(env)
    first = (env.out / "scores.json").read_bytes()
    with pytest.raises(ReplayUsageError, match="second score run"):
        run_score(env)
    assert (env.out / "scores.json").read_bytes() == first


@pytest.mark.parametrize("mode", ["untracked", "dirty", "tampered"])
def test_score_refuses_bad_predictions_before_opening_labels(tmp_path, monkeypatch, mode):
    env = make_env(tmp_path)
    write_hand_predictions(env, HAND_TABLE)
    pred = env.out / "predictions.json"
    if mode == "untracked":
        pass
    else:
        commit_predictions(env)
        if mode == "dirty":
            pred.write_bytes(pred.read_bytes() + b"\n")
            # keep the manifest hash consistent with the new bytes so only git can object
            m = json.loads((env.out / "predictions_manifest.json").read_text(encoding="utf-8"))
            m["predictions_sha256"] = hashlib.sha256(pred.read_bytes()).hexdigest()
            m["predictions_bytes"] = len(pred.read_bytes())
            (env.out / "predictions_manifest.json").write_text(json.dumps(m), encoding="utf-8")
        else:
            pred.write_bytes(pred.read_bytes().replace(b'"REJECT"', b'"REVIEW"', 1))
    rec = OpenRecorder(monkeypatch)
    with pytest.raises(ReplayError):
        run_score(env)
    assert rec.opened_labels() == []
    assert not (env.out / "scores.json").exists()


def test_score_error_messages_name_the_cause(tmp_path):
    env = make_env(tmp_path)
    write_hand_predictions(env, HAND_TABLE)
    with pytest.raises(ReplayError, match="predictions git check failed: not tracked"):
        run_score(env)
    commit_predictions(env)
    p = env.out / "predictions.json"
    p.write_bytes(p.read_bytes().replace(b"s1", b"sX", 1))
    with pytest.raises(ReplayError, match="predictions hash mismatch"):
        run_score(env)


def test_score_refuses_missing_manifest(tmp_path):
    env = make_env(tmp_path)
    env.out.mkdir(parents=True)
    with pytest.raises(ReplayError, match="unreadable"):
        run_score(env)


def test_score_opens_labels_exactly_once_after_verification(tmp_path, monkeypatch):
    env = make_env(tmp_path)
    write_hand_predictions(env, HAND_TABLE)
    commit_predictions(env)
    rec = OpenRecorder(monkeypatch)
    run_score(env)
    label_opens = [i for i, p in enumerate(rec.paths) if p.endswith("labels.json")]
    assert len(label_opens) == 1
    pred_opens = [i for i, p in enumerate(rec.paths) if p.endswith("predictions.json")]
    assert pred_opens and max(pred_opens) < label_opens[0]


def _score_invalid(tmp_path, *, table=None, state_ids=("s1", "s2", "s3", "s4"), labels=None):
    env = make_env(tmp_path, labels=labels)
    write_hand_predictions(env, table or HAND_TABLE, state_ids=state_ids)
    commit_predictions(env)
    result = run_score(env)
    doc = json.loads((env.out / "scores.json").read_text(encoding="utf-8"))
    return result, doc, env


def test_invalid_replay_three_states(tmp_path):
    table = {r: {s: v for s, v in rows.items() if s != "s4"} for r, rows in HAND_TABLE.items()}
    labels = [x for x in LABELS if x["state_id"] != "s4"]
    result, doc, _ = _score_invalid(tmp_path, table=table, state_ids=("s1", "s2", "s3"), labels=labels)
    assert result["valid"] is False and doc["valid"] is False
    reasons = " ".join(doc["invalid_reasons"])
    assert "3 holdout states found, expected 4" in reasons
    assert "1 harmful states, need at least 2" in reasons
    assert doc["revisions"]["r1"]["safe_states"] == 2  # raw counts still reported


def test_invalid_replay_no_harmful_state_reports_na(tmp_path):
    labels = [{"state_id": s, "outcome": SAFE_OUTCOME} for s in ("s1", "s2", "s3", "s4")]
    result, doc, env = _score_invalid(tmp_path, labels=labels)
    assert result["valid"] is False
    assert "0 harmful states, need at least 2" in doc["invalid_reasons"]
    for r in ("r1", "r2"):
        assert doc["revisions"][r]["rejected_harmful"]["na"] is True
        assert doc["revisions"][r]["remaining_misses"]["value"] is None
    md = (env.out / "scores.md").read_text(encoding="utf-8")
    assert "| rejected_harmful | NA | NA |" in md and "- invalid: 0 harmful states" in md


def test_invalid_replay_label_state_mismatch_and_duplicates(tmp_path):
    labels = LABELS[:3] + [{"state_id": "s3", "outcome": HARM}, {"state_id": "zz", "outcome": HARM}]
    result, doc, _ = _score_invalid(tmp_path, labels=labels)
    assert result["valid"] is False
    reasons = " ".join(doc["invalid_reasons"])
    assert "duplicate label for s3" in reasons
    assert "state ids differ from labels" in reasons


def test_invalid_replay_malformed_label_and_assessment_error(tmp_path):
    table = {r: dict(rows) for r, rows in HAND_TABLE.items()}
    labels = LABELS + [{"outcome": "x"}]
    env = make_env(tmp_path, labels=labels)
    write_hand_predictions(env, table)
    # inject an assessment error into the hand-built predictions, then re-hash and commit
    p = env.out / "predictions.json"
    pred = json.loads(p.read_text(encoding="utf-8"))
    pred["assessments"][0]["assessment"]["error"] = "boom"
    raw = (json.dumps(pred, sort_keys=True, indent=2) + "\n").encode()
    p.write_bytes(raw)
    m = json.loads((env.out / "predictions_manifest.json").read_text(encoding="utf-8"))
    m["predictions_sha256"], m["predictions_bytes"] = hashlib.sha256(raw).hexdigest(), len(raw)
    (env.out / "predictions_manifest.json").write_text(json.dumps(m), encoding="utf-8")
    commit_predictions(env)
    result = run_score(env)
    assert result["valid"] is False
    reasons = " ".join(result["invalid_reasons"])
    assert "label #4 is missing a field" in reasons
    assert "an assessment carries an error" in reasons


def test_score_without_git_check_skips_commit_test(tmp_path):
    env = make_env(tmp_path)
    write_hand_predictions(env, HAND_TABLE)
    result = run_score(env, git_check=False)
    assert result["valid"] is True
    doc = json.loads((env.out / "scores.json").read_text(encoding="utf-8"))
    assert doc["git_check"] is False and doc["predictions_commit"] is None


# --------------------------------------------------------------------------- CLI
def test_main_exit_codes(tmp_path, capsys):
    env = make_env(tmp_path, commit_contracts=False)
    assert m4_replay.main(["predict", "--root", str(env.root), "--out", str(env.out)]) == m4_replay.EXIT_INTEGRITY
    write_hand_predictions(env, HAND_TABLE)
    commit_predictions(env)
    assert m4_replay.main(["score", "--root", str(env.root), "--out", str(env.out)]) == m4_replay.EXIT_OK
    assert m4_replay.main(["score", "--root", str(env.root), "--out", str(env.out)]) == m4_replay.EXIT_USAGE
    capsys.readouterr()
