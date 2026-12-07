"""Phase 2 preconditions: prediction hashes and git state (no label access).

``verify_predictions`` recomputes file hashes and the Predictions_Hash.
``verify_git_committed`` checks the predictions are tracked and unchanged,
using ``subprocess`` with an argument list (no shell). This module opens no
Private_File.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Sequence

from opsmem.evaluation.common import predictions_hash, sha256_file

__all__ = ["verify_predictions", "verify_git_committed", "git_head", "git_src_clean"]


def _git(repo_root: str | Path, args: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        shell=False,
        check=False,
    )


def git_head(repo_root: str | Path) -> str | None:
    """HEAD commit id, or None when git is unavailable."""
    try:
        cp = _git(repo_root, ["rev-parse", "HEAD"])
    except OSError:
        return None
    return cp.stdout.strip() if cp.returncode == 0 else None


def git_src_clean(repo_root: str | Path, path: str = "src") -> bool | None:
    """True when ``git status --porcelain -- src`` is empty; None when git fails."""
    try:
        cp = _git(repo_root, ["status", "--porcelain", "--", path])
    except OSError:
        return None
    if cp.returncode != 0:
        return None
    return cp.stdout.strip() == ""


def verify_predictions(predictions_dir: str | Path, manifest_path: str | Path) -> list[str]:
    """Return the list of problems (empty when the predictions match the manifest)."""
    pred_dir = Path(predictions_dir)
    try:
        manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"manifest unreadable: {exc}"]
    problems: list[str] = []
    listed: dict[str, str] = {}
    for entry in manifest.get("files", []):
        rel = entry["path"]
        listed[rel] = entry["sha256"]
        fp = pred_dir / rel
        if not fp.is_file():
            problems.append(f"missing file: {rel}")
            continue
        actual = sha256_file(fp)
        if actual != entry["sha256"]:
            problems.append(f"hash mismatch: {rel}")
        elif fp.stat().st_size != entry.get("bytes", fp.stat().st_size):
            problems.append(f"size mismatch: {rel}")
    if pred_dir.is_dir():
        for fp in sorted(pred_dir.rglob("*")):
            if fp.is_file():
                rel = fp.relative_to(pred_dir).as_posix()
                if rel not in listed:
                    problems.append(f"unlisted file: {rel}")
    if predictions_hash(listed) != manifest.get("predictions_hash"):
        problems.append("predictions_hash mismatch")
    return problems


def verify_git_committed(repo_root: str | Path, paths: Sequence[str | Path]) -> tuple[bool, str]:
    """Check that ``paths`` are tracked and unchanged relative to HEAD.

    Returns ``(True, head_commit_id)`` or ``(False, message)``.
    """
    path_args = [str(p) for p in paths]
    try:
        head = _git(repo_root, ["rev-parse", "HEAD"])
        if head.returncode != 0:
            return False, f"git rev-parse failed: {head.stderr.strip()}"
        for p in path_args:
            tracked = _git(repo_root, ["ls-files", "--error-unmatch", "--", p])
            if tracked.returncode != 0:
                return False, f"not tracked by git: {p}"
        status = _git(repo_root, ["status", "--porcelain", "--", *path_args])
    except OSError as exc:
        return False, f"git unavailable: {exc}"
    if status.returncode != 0:
        return False, f"git status failed: {status.stderr.strip()}"
    if status.stdout.strip():
        first = status.stdout.strip().splitlines()[0]
        return False, f"uncommitted change: {first}"
    return True, head.stdout.strip()
