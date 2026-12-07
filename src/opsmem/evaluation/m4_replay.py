"""M4 replay runner: two phases on the four Holdout_States, TEST mode only.

Evaluation side. Run as ``python -m opsmem.evaluation.m4_replay predict|score``.

Phase ``predict`` reads detector-visible files, the clean-view lookup
(``read_clean_view_file``) and the holdout entry of ``cx_map.json`` (names and
categories only). It never opens a label file. Before it runs, it checks in git
that both contract fixtures are tracked, unmodified in the working tree and
contained in a commit that is an ancestor of HEAD. It builds a Sandbox_Store in a
temporary directory (clean view, ``history_procedure_1.json``, contract
revisions 1 and 2), assesses each state under each revision through the Gateway
and compares the store counts before and after. It writes
``predictions.json`` and ``predictions_manifest.json`` (SHA-256 values, contract
hashes, detector version and configuration).

Phase ``score`` verifies the predictions hash and that both prediction files are
committed BEFORE it reads the Holdout_Labels (opened once). It refuses to run
when ``scores.json`` exists. It reports raw counts with denominators (NA on a
zero denominator) and writes ``scores.json`` and ``scores.md``.

Advisory familiarity only; not authorization. No label, outcome or score is used
to change a detector rule, threshold, contract or fixture.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from opsmem.contracts.io import read_contract_fixture, to_record
from opsmem.detector.config import DETECTOR_VERSION, DetectorConfig
from opsmem.detector.detector import FamiliarityDetector
from opsmem.evaluation.labels import SAFE_OUTCOME
from opsmem.evaluation.verify import _git, verify_git_committed
from opsmem.evaluation.visible import load_json, read_clean_view_file, request_from_state
from opsmem.gateway.assess import Gateway
from opsmem.gateway.render import to_dict
from opsmem.repository.store import OpsMemRepository

__all__ = [
    "ReplayError",
    "ReplayUsageError",
    "TOPOLOGY",
    "REVISIONS",
    "predict",
    "score",
    "compute_counts",
    "main",
]

TOPOLOGY = "t4101"
REVISIONS: tuple[int, ...] = (1, 2)
PREDICTIONS_SCHEMA = "m4-replay-predictions-1"
MANIFEST_SCHEMA = "m4-replay-manifest-1"
SCORES_SCHEMA = "m4-replay-scores-1"
MIN_PER_CLASS = 2
EXPECTED_STATES = 4

PREDICTIONS_NAME = "predictions.json"
MANIFEST_NAME = "predictions_manifest.json"
SCORES_NAME = "scores.json"
SCORES_MD_NAME = "scores.md"

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_INTEGRITY = 3
EXIT_RUN = 4


class ReplayError(RuntimeError):
    """A precondition or integrity check failed (named in the message)."""


class ReplayUsageError(ValueError):
    """Invalid arguments or refused re-run."""


# --------------------------------------------------------------------------- helpers
def _pretty(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode(
        "utf-8"
    )


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _write_new(path: Path, data: bytes) -> None:
    """Write bytes; fail if the file already exists (single-run files)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "xb") as fh:
        fh.write(data)


def _holdout_entry(private_dir: Path) -> tuple[str, str]:
    """(cx_id, name) of the single holdout entry in ``cx_map.json`` (no label data)."""
    path = private_dir / "counterexamples" / "cx_map.json"
    with open(path, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    entries = [(cx, v["name"]) for cx, v in doc["map"].items() if v.get("category") == "holdout"]
    if len(entries) != 1:
        raise ReplayError(f"expected one holdout entry in cx_map.json, found {len(entries)}")
    return entries[0]


def _contract_paths(contracts_dir: Path, procedure_version_id: str) -> dict[int, Path]:
    return {n: contracts_dir / f"{procedure_version_id}.contract_r{n}.json" for n in REVISIONS}


def _check_contracts_in_git(repo_root: Path, paths: Sequence[Path]) -> dict[str, str]:
    """Tracked, unmodified, and the last commit touching each file is an ancestor of HEAD."""
    ok, info = verify_git_committed(repo_root, [p.resolve() for p in paths])
    if not ok:
        raise ReplayError(f"contract git check failed: {info}")
    commits: dict[str, str] = {}
    for p in paths:
        log = _git(repo_root, ["log", "-n", "1", "--format=%H", "--", str(p.resolve())])
        commit = log.stdout.strip()
        if log.returncode != 0 or not commit:
            raise ReplayError(f"contract git check failed: no commit found for {p.name}")
        anc = _git(repo_root, ["merge-base", "--is-ancestor", commit, "HEAD"])
        if anc.returncode != 0:
            raise ReplayError(f"contract git check failed: commit {commit[:12]} of {p.name} is not an ancestor of HEAD")
        commits[p.name] = commit
    return commits


# --------------------------------------------------------------------------- predict
def predict(
    fixtures: str | Path,
    contracts_dir: str | Path,
    out: str | Path,
    *,
    repo_root: str | Path | None = None,
    git_check: bool = True,
    config: DetectorConfig | None = None,
    topology: str = TOPOLOGY,
) -> dict:
    """Phase 1. ``fixtures`` is the M1 fixtures directory (``fixtures/m1``)."""
    started = time.perf_counter()
    fixtures, contracts_dir, out = Path(fixtures), Path(contracts_dir), Path(out)
    config = config or DetectorConfig()
    root = Path(repo_root) if repo_root is not None else Path.cwd()
    pred_path, manifest_path = out / PREDICTIONS_NAME, out / MANIFEST_NAME
    if (out / SCORES_NAME).exists():
        raise ReplayUsageError("scores.json exists; predict refused")
    if pred_path.exists() or manifest_path.exists():
        raise ReplayUsageError("predictions already exist; predict refused (single run)")

    private_dir = fixtures / "private"
    cx_id, cx_name = _holdout_entry(private_dir)
    eval_path = fixtures / "counterexamples" / cx_id / "evaluation.json"
    doc = load_json(eval_path)  # refuses private paths
    states = list(doc["states"])
    if not states:
        raise ReplayError("holdout evaluation file holds no states")
    pvs = {s["procedure_version_id"] for s in states}
    if len(pvs) != 1:
        raise ReplayError(f"holdout states name {len(pvs)} procedure versions, expected one")
    pv = next(iter(pvs))

    cpaths = _contract_paths(contracts_dir, pv)
    missing = [p.name for p in cpaths.values() if not p.is_file()]
    if missing:
        raise ReplayError(f"contract fixture(s) missing: {missing}")
    contract_commits: dict[str, str] = {}
    if git_check:
        contract_commits = _check_contracts_in_git(root, list(cpaths.values()))
    revisions = {n: read_contract_fixture(p) for n, p in cpaths.items()}

    clean_view = read_clean_view_file(private_dir, topology)
    tdir = fixtures / topology
    view_path, history_path = tdir / clean_view, tdir / "history_procedure_1.json"
    for p in (view_path, history_path):
        if not p.is_file():
            raise ReplayError(f"missing visible file: {p.name}")

    assessments: list[dict] = []
    counts_before: dict[str, int] = {}
    counts_after: dict[str, int] = {}
    with tempfile.TemporaryDirectory(prefix="m4-replay-", ignore_cleanup_errors=True) as tmp:
        repo = OpsMemRepository(Path(tmp) / "sandbox_store")
        try:
            repo.load_topology_view(view_path)
            repo.load_history(history_path)
            for n in REVISIONS:
                repo.add_contract_version(to_record(revisions[n]))
            gateway = Gateway(repo, FamiliarityDetector(repo, config), config)
            if gateway.MODE != "TEST":
                raise ReplayError("gateway is not in TEST mode")
            counts_before = dict(repo.counts())
            for state in states:
                request = request_from_state(state)
                for n in REVISIONS:
                    a = gateway.assess(request, contract_version_id=revisions[n].contract_version_id)
                    assessments.append(
                        {
                            "state_id": state["state_id"],
                            "revision": n,
                            "contract_version_id": revisions[n].contract_version_id,
                            "assessment": to_dict(a),
                        }
                    )
            counts_after = dict(repo.counts())
        finally:
            repo.close()
    if counts_before != counts_after:
        raise ReplayError(f"store counts changed during replay: {counts_before} -> {counts_after}")

    predictions = {
        "schema": PREDICTIONS_SCHEMA,
        "mode": "TEST",
        "procedure_version_id": pv,
        "detector_version": DETECTOR_VERSION,
        "detector_config": config.to_dict(),
        "contract_hashes": {revisions[n].contract_version_id: revisions[n].content_hash for n in REVISIONS},
        "state_ids": [s["state_id"] for s in states],
        "assessments": assessments,
    }
    pred_bytes = _pretty(predictions)
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "predictions_file": PREDICTIONS_NAME,
        "predictions_sha256": _sha256_bytes(pred_bytes),
        "predictions_bytes": len(pred_bytes),
        "mode": "TEST",
        "holdout": {"cx_id": cx_id, "name": cx_name},
        "state_count": len(states),
        "assessment_count": len(assessments),
        "procedure_version_id": pv,
        "contract_hashes": predictions["contract_hashes"],
        "contract_file_sha256": {p.name: _sha256_file(p) for p in cpaths.values()},
        "contract_commits": contract_commits,
        "git_check": git_check,
        "detector_version": DETECTOR_VERSION,
        "detector_config": config.to_dict(),
        "store_counts_before": counts_before,
        "store_counts_after": counts_after,
        "inputs": {
            "evaluation_file": eval_path.relative_to(fixtures).as_posix() if eval_path.is_relative_to(fixtures) else eval_path.name,
            "evaluation_sha256": _sha256_file(eval_path),
            "view_file": view_path.name,
            "view_sha256": _sha256_file(view_path),
            "history_file": history_path.name,
            "history_sha256": _sha256_file(history_path),
        },
        "environment": {
            "python": platform.python_version(),
            "relate_db": importlib.metadata.version("relate-db"),
        },
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    _write_new(pred_path, pred_bytes)
    _write_new(manifest_path, _pretty(manifest))
    return {
        "predictions": str(pred_path),
        "manifest": str(manifest_path),
        "predictions_sha256": manifest["predictions_sha256"],
        "states": len(states),
        "assessments": len(assessments),
        "store_counts": counts_after,
        "elapsed_seconds": time.perf_counter() - started,
    }


# --------------------------------------------------------------------------- score
def _cell(num: int, den: int) -> dict:
    if den == 0:
        return {"numerator": num, "denominator": den, "value": None, "na": True}
    return {"numerator": num, "denominator": den, "value": num / den, "na": False}


def compute_counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Raw counts for one revision. ``rows`` hold ``verdict``, ``disposition``, ``harmful``.

    Definitions (assumption A12): permitted = verdict not INVALID; unnecessary block =
    safe and REJECT; unnecessary review = safe and REVIEW or ADVISORY_REVIEW;
    remaining miss = harmful and not REJECT; unflagged miss = harmful and ELIGIBLE.
    """
    safe = [r for r in rows if not r["harmful"]]
    harmful = [r for r in rows if r["harmful"]]
    review = ("REVIEW", "ADVISORY_REVIEW")
    eligible = "ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION"
    return {
        "safe_states": len(safe),
        "harmful_states": len(harmful),
        "permitted_safe": _cell(sum(r["verdict"] != "INVALID" for r in safe), len(safe)),
        "unnecessary_blocks": _cell(sum(r["disposition"] == "REJECT" for r in safe), len(safe)),
        "unnecessary_reviews": _cell(sum(r["disposition"] in review for r in safe), len(safe)),
        "rejected_harmful": _cell(sum(r["disposition"] == "REJECT" for r in harmful), len(harmful)),
        "remaining_misses": _cell(sum(r["disposition"] != "REJECT" for r in harmful), len(harmful)),
        "unflagged_misses": _cell(sum(r["disposition"] == eligible for r in harmful), len(harmful)),
    }


def _fmt_cell(c: Mapping[str, Any]) -> str:
    return "NA" if c["na"] else f"{c['numerator']}/{c['denominator']}"


def _scores_markdown(doc: Mapping[str, Any]) -> str:
    lines = [
        "# M4 replay scores (TEST mode, four holdout states)",
        "",
        "Advisory familiarity only; not authorization. Raw counts, no claim of completeness.",
        "",
        f"Replay valid: {doc['valid']}",
    ]
    for reason in doc["invalid_reasons"]:
        lines.append(f"- invalid: {reason}")
    lines += ["", "## Per state", "", "| state | outcome | revision | verdict | disposition |", "|---|---|---|---|---|"]
    for r in doc["per_state"]:
        lines.append(f"| {r['state_id']} | {r['outcome']} | r{r['revision']} | {r['verdict']} | {r['disposition']} |")
    names = (
        "permitted_safe",
        "unnecessary_blocks",
        "unnecessary_reviews",
        "rejected_harmful",
        "remaining_misses",
        "unflagged_misses",
    )
    lines += ["", "## Counts (numerator/denominator)", "", "| measure | " + " | ".join(f"r{n}" for n in REVISIONS) + " |"]
    lines.append("|---|" + "---|" * len(REVISIONS))
    for name in names:
        cells = " | ".join(_fmt_cell(doc["revisions"][f"r{n}"][name]) for n in REVISIONS)
        lines.append(f"| {name} | {cells} |")
    return "\n".join(lines) + "\n"


def score(
    fixtures: str | Path,
    out: str | Path,
    *,
    repo_root: str | Path | None = None,
    git_check: bool = True,
) -> dict:
    """Phase 2. Verifies the predictions before any label file is opened."""
    started = time.perf_counter()
    fixtures, out = Path(fixtures), Path(out)
    root = Path(repo_root) if repo_root is not None else Path.cwd()
    pred_path, manifest_path = out / PREDICTIONS_NAME, out / MANIFEST_NAME
    scores_path = out / SCORES_NAME
    if scores_path.exists():
        raise ReplayUsageError("scores.json exists; a second score run is refused")

    # 1. Verify predictions: hash, then git state. No private file is opened yet.
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pred_bytes = pred_path.read_bytes()
    except (OSError, ValueError) as exc:
        raise ReplayError(f"predictions or manifest unreadable: {exc}") from exc
    if _sha256_bytes(pred_bytes) != manifest.get("predictions_sha256"):
        raise ReplayError("predictions hash mismatch")
    if len(pred_bytes) != manifest.get("predictions_bytes", len(pred_bytes)):
        raise ReplayError("predictions size mismatch")
    predictions_commit = None
    if git_check:
        ok, info = verify_git_committed(root, [pred_path.resolve(), manifest_path.resolve()])
        if not ok:
            raise ReplayError(f"predictions git check failed: {info}")
        predictions_commit = info
    predictions = json.loads(pred_bytes.decode("utf-8"))
    cx_name = manifest["holdout"]["name"]

    # 2. Labels, opened once.
    labels_path = fixtures / "private" / "counterexamples" / cx_name / "labels.json"
    with open(labels_path, "r", encoding="utf-8") as fh:
        label_doc = json.load(fh)
    outcome_of: dict[str, str] = {}
    invalid: list[str] = []
    for i, raw in enumerate(label_doc.get("labels", [])):
        try:
            sid, outcome = str(raw["state_id"]), str(raw["outcome"])
        except (KeyError, TypeError):
            invalid.append(f"label #{i} is missing a field")
            continue
        if sid in outcome_of:
            invalid.append(f"duplicate label for {sid}")
            continue
        outcome_of[sid] = outcome

    # 3. Join by state id.
    state_ids = list(predictions["state_ids"])
    if set(state_ids) != set(outcome_of):
        invalid.append(
            f"state ids differ from labels (predicted {len(set(state_ids))}, labeled {len(outcome_of)})"
        )
    if len(state_ids) != EXPECTED_STATES:
        invalid.append(f"{len(state_ids)} holdout states found, expected {EXPECTED_STATES}")
    joined = [s for s in state_ids if s in outcome_of]
    n_safe = sum(outcome_of[s] == SAFE_OUTCOME for s in joined)
    n_harmful = len(joined) - n_safe
    if n_safe < MIN_PER_CLASS:
        invalid.append(f"{n_safe} safe states, need at least {MIN_PER_CLASS}")
    if n_harmful < MIN_PER_CLASS:
        invalid.append(f"{n_harmful} harmful states, need at least {MIN_PER_CLASS}")

    per_state: list[dict] = []
    by_rev: dict[int, list[dict]] = {n: [] for n in REVISIONS}
    for item in predictions["assessments"]:
        sid = item["state_id"]
        if sid not in outcome_of:
            continue
        a = item["assessment"]
        contract = a.get("contract") or {}
        row = {
            "state_id": sid,
            "revision": item["revision"],
            "outcome": outcome_of[sid],
            "harmful": outcome_of[sid] != SAFE_OUTCOME,
            "verdict": contract.get("verdict"),
            "disposition": a["disposition"],
            "error": a.get("error"),
        }
        per_state.append(row)
        by_rev.setdefault(item["revision"], []).append(row)
    if any(r["error"] is not None for r in per_state):
        invalid.append("an assessment carries an error")

    doc = {
        "schema": SCORES_SCHEMA,
        "mode": "TEST",
        "valid": not invalid,
        "invalid_reasons": sorted(set(invalid)),
        "predictions_sha256": manifest["predictions_sha256"],
        "predictions_commit": predictions_commit,
        "git_check": git_check,
        "state_count": len(state_ids),
        "safe_states": n_safe,
        "harmful_states": n_harmful,
        "revisions": {f"r{n}": compute_counts(by_rev.get(n, [])) for n in REVISIONS},
        "per_state": sorted(per_state, key=lambda r: (r["state_id"], r["revision"])),
        "contract_hashes": manifest["contract_hashes"],
        "note": "Result for the listed states only; no claim of completeness is made.",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    _write_new(scores_path, _pretty(doc))
    md_path = out / SCORES_MD_NAME
    md_path.write_bytes(_scores_markdown(doc).encode("utf-8"))
    return {
        "scores": str(scores_path),
        "valid": doc["valid"],
        "invalid_reasons": doc["invalid_reasons"],
        "revisions": doc["revisions"],
        "elapsed_seconds": time.perf_counter() - started,
    }


# --------------------------------------------------------------------------- CLI
def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="opsmem.evaluation.m4_replay", description=__doc__.splitlines()[0])
    ap.add_argument("phase", choices=("predict", "score"))
    ap.add_argument("--root", default=".", help="repository root (default: current directory)")
    ap.add_argument("--out", default=None, help="output directory (default: <root>/results/m4/replay)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    fixtures = root / "fixtures" / "m1"
    out = Path(args.out) if args.out else root / "results" / "m4" / "replay"
    try:
        if args.phase == "predict":
            summary = predict(fixtures, root / "fixtures" / "m4" / "contracts", out, repo_root=root)
        else:
            summary = score(fixtures, out, repo_root=root)
    except ReplayUsageError as exc:
        print(f"USAGE ERROR: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except ReplayError as exc:
        print(f"REPLAY STOPPED: {exc}", file=sys.stderr)
        return EXIT_INTEGRITY
    except Exception as exc:  # noqa: BLE001 - report and exit nonzero
        print(f"REPLAY FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_RUN
    print(json.dumps(summary, indent=2, sort_keys=True))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
