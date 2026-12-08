"""Phase 1 driver: write Prediction_Files and the Prediction_Manifest (no labels).

Reads detector-visible files and, per Topology, the ``clean_view_file`` value
of ``corruption.json`` through ``visible.read_clean_view_file`` only (the raw bytes of that file are
also hashed, never parsed, for ``inputs.corruption_files``). Output
goes to ``<out>/predictions/`` and ``<out>/predictions_manifest.json``. All
files are built in a temporary directory next to the target and swapped in
only after every Topology succeeded; on any error the old output is kept.

``<out>/predictions`` is owned by this command and replaced as a unit, so a
run with a Topology subset replaces the previous directory content.
Advisory familiarity only; not authorization.
"""

from __future__ import annotations

import importlib.metadata
import os
import platform
import re
import shutil
import tempfile
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Sequence

from opsmem.detector.config import DETECTOR_VERSION, DetectorConfig
from opsmem.evaluation.arms import run_condition
from opsmem.evaluation.common import (
    ARMS,
    CONDITIONS,
    canonical_line,
    gzip_jsonl_bytes,
    predictions_hash,
    sha256_bytes,
    sha256_file,
)
from opsmem.evaluation.records import PredictionRow, split_context
from opsmem.evaluation.verify import git_head, git_src_clean
from opsmem.evaluation.visible import (
    locate_inputs,
    read_clean_view_file,
)

__all__ = ["PredictUsageError", "discover_topologies", "predict"]

MANIFEST_SCHEMA = "m3-predictions-manifest-1"
_TOPOLOGY_RE = re.compile(r"^t\d{4}$")


class PredictUsageError(ValueError):
    """Invalid command arguments (unknown Topology id); nothing is written."""


def discover_topologies(fixtures: str | Path) -> list[str]:
    """Sorted Topology ids (``t####``) under the fixtures directory."""
    base = Path(fixtures)
    return sorted(
        d.name for d in base.iterdir() if d.is_dir() and _TOPOLOGY_RE.match(d.name) and (d / "evaluation.json").is_file()
    )


def _lines_for_file(rows: list[dict]) -> list[Any]:
    context, compact = split_context(rows)
    return [context, *compact]


def _swap_dir(tmp_dir: Path, target: Path) -> None:
    """Replace ``target`` by ``tmp_dir``; restore the old directory when the rename fails."""
    backup = None
    if target.exists():
        backup = target.with_name(target.name + ".old")
        if backup.exists():
            shutil.rmtree(backup)
        os.replace(target, backup)
    try:
        os.replace(tmp_dir, target)
    except BaseException:
        if backup is not None:
            os.replace(backup, target)
        raise
    if backup is not None:
        shutil.rmtree(backup)


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def predict(
    fixtures: str | Path,
    out: str | Path,
    work_dir: str | Path,
    *,
    topologies: Sequence[str] | None = None,
    force: bool = False,
    memoize: bool = False,
    max_states_per_procedure: int | None = None,
    repo_root: str | Path | None = None,
    config: DetectorConfig | None = None,
) -> dict:
    """Run all Arms for the selected Topologies and Conditions; return a summary dict.

    ``max_states_per_procedure`` is for smoke runs only. Raises ``PredictUsageError``
    for an unknown Topology id before anything is written, ``ArmRunError`` or
    ``VisibleInputError`` on a detector or input error (previous output untouched).
    """
    started = time.perf_counter()
    fixtures = Path(fixtures)
    out = Path(out)
    config = config or DetectorConfig()
    available = discover_topologies(fixtures)
    selected = list(available) if topologies is None else list(topologies)
    unknown = [t for t in selected if t not in available]
    if unknown or not selected:
        raise PredictUsageError(f"unknown topology id(s): {', '.join(unknown) or '(none selected)'}")
    selected = sorted(set(selected))
    private_dir = fixtures / "private"

    out.mkdir(parents=True, exist_ok=True)
    target = out / "predictions"
    manifest_path = out / "predictions_manifest.json"
    tmp_dir = Path(tempfile.mkdtemp(prefix=".predictions.tmp-", dir=out))
    try:
        files: dict[str, bytes] = {}
        file_rows: dict[str, int] = {}
        visible_hashes: dict[str, str] = {}
        clean_lookup: dict[str, str] = {}
        corruption_hashes: dict[str, str] = {}
        cprime = {c: {"checks": 0, "mismatches": 0} for c in CONDITIONS}
        coverage_all: dict[str, dict[str, list[dict]]] = {c: {} for c in CONDITIONS}

        for tid in selected:
            clean_view = read_clean_view_file(private_dir, tid)
            clean_lookup[tid] = clean_view
            # Hash only (raw bytes, content not exposed); content read stays read_clean_view_file.
            corruption_hashes[tid] = sha256_file(private_dir / tid / "corruption.json")
            inputs = locate_inputs(fixtures, tid, clean_view)
            for p in sorted({*inputs.views.values(), *inputs.history.values(), inputs.evaluation}):
                visible_hashes[f"{tid}/{p.name}"] = sha256_file(p)
            for condition in CONDITIONS:
                groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
                coverage: list[dict] = []
                for item in run_condition(
                    inputs,
                    condition,
                    config,
                    work_dir,
                    memoize=memoize,
                    max_states_per_procedure=max_states_per_procedure,
                ):
                    if isinstance(item, PredictionRow):
                        d = item.to_dict()
                        groups[(item.arm, item.procedure_id)].append(d)
                        if item.arm == "C-prime":
                            cprime[condition]["checks"] += 1
                            if not item.cprime_equal:
                                cprime[condition]["mismatches"] += 1
                    else:
                        coverage.append(item)
                coverage_all[condition][tid] = coverage
                base = f"{condition}/{tid}"
                for (arm, proc), rows in sorted(groups.items()):
                    rel = f"{base}/{arm}__{proc}.jsonl.gz"
                    files[rel] = gzip_jsonl_bytes(_lines_for_file(rows))
                    file_rows[rel] = len(rows)
                rel = f"{base}/coverage.json"
                files[rel] = canonical_line(coverage)
                file_rows[rel] = len(coverage)

        # Write the new tree into the temporary directory.
        for rel, data in files.items():
            fp = tmp_dir / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(data)

        written = 0
        for rel, data in files.items():
            old = target / rel
            if force or not old.is_file() or old.read_bytes() != data:
                written += 1

        file_entries = [
            {"path": rel, "sha256": sha256_bytes(files[rel]), "rows": file_rows[rel], "bytes": len(files[rel])}
            for rel in sorted(files)
        ]
        root = Path(repo_root) if repo_root is not None else Path.cwd()
        manifest = {
            "schema": MANIFEST_SCHEMA,
            "predictions_hash": predictions_hash({e["path"]: e["sha256"] for e in file_entries}),
            "files": file_entries,
            "detector_version": DETECTOR_VERSION,
            "detector_config": config.to_dict(),
            "conditions": list(CONDITIONS),
            "arms": list(ARMS),
            "topologies": selected,
            "inputs": {
                "visible_files": dict(sorted(visible_hashes.items())),
                "corruption_files": dict(sorted(corruption_hashes.items())),
            },
            "clean_view_lookup": clean_lookup,
            "cprime": cprime,
            "coverage": coverage_all,
            "environment": {
                "python": platform.python_version(),
                "relate_db": importlib.metadata.version("relate-db"),
                "git_head": git_head(root),
                "src_clean": git_src_clean(root),
            },
        }

        if written == 0 and manifest_path.is_file() and manifest_path.read_bytes() == canonical_line(manifest):
            shutil.rmtree(tmp_dir)  # identical output: leave everything untouched
        else:
            _swap_dir(tmp_dir, target)
            _atomic_write(manifest_path, canonical_line(manifest))
    except BaseException:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

    return {
        "topologies": selected,
        "files": len(files),
        "files_written": written,
        "rows": sum(n for rel, n in file_rows.items() if rel.endswith(".jsonl.gz")),
        "bytes": sum(len(b) for b in files.values()),
        "predictions_hash": manifest["predictions_hash"],
        "cprime": cprime,
        "manifest": str(manifest_path),
        "predictions_dir": str(target),
        "elapsed_seconds": time.perf_counter() - started,
    }
