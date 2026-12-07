"""Command line interface for M1 fixture generation and verification.

    python -m opsmem.fixtures generate --out <dir> [--demo] [--allow-overwrite-frozen]
    python -m opsmem.fixtures verify   --out <dir>

Standard library only (argparse). No network, no key, no Relate store.

Pipeline (per topology seed 4101..4112, after the seed guard runs once):
topology -> streams -> history -> evaluation (+ one masking stream) ->
corruption -> counterexamples (once) -> write every file through
``write_fixture`` -> build and write the manifest last.

Safe output handling
    * Everything is written into a fresh temporary directory created next to
      the target (same parent, so the final rename stays on one volume).
    * Every file is re-read and re-validated against its schema, and every hash
      is re-verified against the manifest, before anything is swapped in.
    * Swap: a missing target is replaced by one atomic rename. Otherwise only
      the generated top-level entries (those named by the old manifest, plus
      ``private/``) are renamed aside, the new entries are renamed in, and the
      old ones are deleted. A FROZEN marker or any other file in the target is
      never touched. If a rename fails, the old entries are restored. On any
      failure the temporary directory is removed and the target is unchanged.
    * A target that contains a file named ``FROZEN`` is refused (exit 2) unless
      ``--allow-overwrite-frozen`` is given.
    * A non-empty target that holds no fixture manifest is refused (exit 2), so
      a mistyped ``--out`` cannot replace an unrelated directory.

Exit codes: 0 success, 1 generation or verification failure, 2 refused or
bad usage.

Naming (ADR-004): internal property ids are unchanged everywhere the simulator,
the generator and the private files use them. Every detector-visible file is
written through ``projection.project_visible``, which renames property ids to
opaque ``<topology_id>-pNN`` ids (contract inputs keep readable names).
Counterexample visible parts live under ``counterexamples/cx01..cx07``. The
internal-to-visible maps are private: ``private/<tid>/id_map.json`` and
``private/counterexamples/cx_map.json``.

Private (labels, true topology, corruption spec, counterexample expectations)
files live only under ``<out>/private/``. Counterexample private parts have no
published schema and are written as canonical JSON without schema validation.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from jsonschema import Draft202012Validator, FormatChecker

from .canonical_json import canonical_dumps, sha256_file, write_canonical
from .corruption import (
    VIEW_FILES,
    VIEW_FIXTURE_SUFFIXES,
    CorruptionError,
    corrupt_graph,
    view_assignment,
)
from .counterexamples import (
    CX_IDS,
    TOPOLOGY_SEED as CX_TOPOLOGY_SEED,
    CounterexampleError,
    build_all_counterexamples,
)
from .generator import OracleLabelError, generate_evaluation, generate_history
from .io import SchemaValidationError, load_schema, write_fixture
from .projection import SCHEME as ID_SCHEME, ProjectionError, build_id_map, id_map_file, project_visible
from .manifest import (
    MANIFEST_RELPATH,
    ManifestError,
    build_manifest,
    list_source_files,
    hash_source_file,
    verify_manifest,
    write_manifest,
)
from .streams import (
    TOPOLOGY_SEEDS,
    DuplicateStreamSeedError,
    check_seed_distinctness,
    make_streams,
    stream_seeds,
)
from opsmem.simulator.topology import (
    ROLES,
    TopologyGenerationError,
    TopologyGenerator,
)

__all__ = ["main", "generate", "verify", "FrozenTargetError", "DEMO_MANIFEST_NAME", "REPO_ROOT"]

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT = REPO_ROOT / "fixtures" / "m1"
DEMO_MANIFEST_NAME = "demo_manifest.json"
DEMO_SEED = 4101
FROZEN_MARKER = "FROZEN"

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_REFUSED = 2


class FrozenTargetError(Exception):
    """The target holds a FROZEN marker and overwrite was not allowed."""


class RefusedTargetError(Exception):
    """The target is not a safe place to write."""


def _listify(obj: Any) -> Any:
    if isinstance(obj, (tuple, list)):
        return [_listify(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _listify(v) for k, v in obj.items()}
    return obj


class _Writer:
    """Writes files under one root and remembers each file's schema."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.schemas: dict[str, str | None] = {}
        self.categories: dict[str, str] = {}

    def emit(self, rel: str, obj: Any, schema: str | None, category: str) -> None:
        path = self.root / rel
        if schema is None:
            path.parent.mkdir(parents=True, exist_ok=True)
            write_canonical(path, obj)
        else:
            write_fixture(path, obj, schema)
        self.schemas[rel] = schema
        self.categories[rel] = category


def _detector_topology(topo, gen: TopologyGenerator) -> dict[str, Any]:
    obj = _listify(gen.to_detector_visible(topo).to_dict())
    obj["fixture_id"] = f"{topo.topology_id}-{VIEW_FIXTURE_SUFFIXES[view_assignment(topo.seed)['clean']]}"
    obj["schema_version"] = "1"
    return obj


def _build(root: Path, demo: bool) -> tuple[dict[str, Any], _Writer, dict[str, Any]]:
    """Generate every fixture under ``root``. Returns (stats, writer, extras)."""
    check_seed_distinctness()  # 1. seed guard first
    gen = TopologyGenerator()
    seeds = [DEMO_SEED] if demo else list(TOPOLOGY_SEEDS)
    w = _Writer(root)
    attempts: dict[str, dict[str, int]] = {}
    successes: dict[str, dict[str, int]] = {}
    failures: dict[str, dict[str, int]] = {}
    eval_counts: dict[str, int] = {}
    shortfalls: dict[str, dict[str, bool]] = {}
    corruption_stats: dict[str, Any] = {}
    id_map_files: dict[str, str] = {}

    for seed in seeds:
        topo = gen.generate(seed)  # 2. may raise TopologyGenerationError(seed, constraint)
        tid = f"t{seed}"
        streams = make_streams(seed)  # 3.
        history, hstats = generate_history(topo, streams["history"])  # 4.
        evaluation, labels = generate_evaluation(  # 5.
            topo, streams["evaluation"], streams["masking"]
        )
        corr = corrupt_graph(  # 6.
            topo,
            streams["corruption"],
            seed=stream_seeds(seed)["corruption"],
            corruption_id=f"{topo.topology_id}-corruption",
            fixture_id=f"{topo.topology_id}-corruption-spec",
            detector_fixture_id=(
                f"{topo.topology_id}-{VIEW_FIXTURE_SUFFIXES[view_assignment(seed)['corrupted']]}"
            ),
        )

        slots = view_assignment(seed)
        id_map = build_id_map(topo)  # internal -> detector-visible property ids
        vis = lambda obj: project_visible(obj, id_map)  # noqa: E731 - the one projection step
        w.emit(f"{tid}/{VIEW_FILES[slots['clean']]}", vis(_detector_topology(topo, gen)), "detector_topology", "topology")
        w.emit(f"{tid}/{VIEW_FILES[slots['corrupted']]}", vis(corr.detector_topology), "detector_topology", "topology")
        for role in ROLES:
            w.emit(f"{tid}/history_{role}.json", vis(history["full"][role]), "history", "history")
            w.emit(f"{tid}/history_{role}_sparse.json", vis(history["sparse"][role]), "history", "history")
        w.emit(f"{tid}/evaluation.json", vis(evaluation), "evaluation", "primary")

        if not demo:
            true_obj = _listify(topo.to_dict())
            true_obj["fixture_id"] = f"{topo.topology_id}-true-topology"
            true_obj["schema_version"] = "1"
            w.emit(f"private/{tid}/true_topology.json", true_obj, "true_topology", "topology")
            w.emit(f"private/{tid}/labels.json", labels, "label", "label")
            w.emit(f"private/{tid}/corruption.json", corr.spec, "corruption", "corruption")
            id_map_rel = f"private/{tid}/id_map.json"
            w.emit(id_map_rel, id_map_file(topo, id_map), "id_map", "topology")
            id_map_files[tid] = id_map_rel

        key = str(seed)
        attempts[key] = {r: hstats[r]["attempts"] for r in ROLES}
        successes[key] = {r: hstats[r]["successes"] for r in ROLES}
        failures[key] = {r: hstats[r]["failures"] for r in ROLES}
        shortfalls[key] = {r: bool(hstats[r]["shortfall"]) for r in ROLES}
        eval_counts[key] = len(evaluation["states"])
        corruption_stats[key] = {
            "removed_count": corr.spec["removed_count"],
            "added_count": corr.spec["added_count"],
            "true_edge_count": corr.spec["true_edge_count"],
            "removal_rate_achieved": corr.spec["removal_rate_achieved"],
            "addition_rate_achieved": corr.spec["addition_rate_achieved"],
        }

    if not demo:  # 7. counterexamples, once (all on topology CX_TOPOLOGY_SEED)
        cx_id_map = build_id_map(gen.generate(CX_TOPOLOGY_SEED))
        cx_map: dict[str, Any] = {}
        for name, entry in build_all_counterexamples().items():
            cat = entry["category"]
            cx = entry["cx_id"]
            cx_map[cx] = {"name": name, "category": cat}
            for part, obj in entry["detector_visible"].items():
                w.emit(
                    f"counterexamples/{cx}/{part}",
                    project_visible(obj, cx_id_map),
                    entry["schemas"][part],
                    cat,
                )
            for part, obj in entry["private"].items():
                w.emit(f"private/counterexamples/{name}/{part}", obj, None, cat)
        cx_map_rel = "private/counterexamples/cx_map.json"
        w.emit(
            cx_map_rel,
            {
                "schema_version": "1",
                "fixture_id": "m1-cx-map",
                "topology_id": f"t{CX_TOPOLOGY_SEED}",
                "map": dict(sorted(cx_map.items())),
            },
            None,
            "counterexample",
        )

    stats = {
        "fixture_id": "m1",
        "attempt_counts": attempts,
        "success_counts": successes,
        "failure_counts": failures,
        "evaluation_state_counts": eval_counts,
        "shortfall_flags": shortfalls,
        "corruption": corruption_stats,
        "stream_seeds": {str(s): stream_seeds(s) for s in seeds},
        "file_categories": dict(w.categories),
    }
    if not demo:
        stats["naming_projection"] = {
            "scheme": ID_SCHEME,
            "id_map_files": dict(sorted(id_map_files.items())),
            "counterexample_map_file": cx_map_rel,
            "counterexample_ids": sorted(CX_IDS.values()),
        }
    return stats, w, {"seeds": seeds}


def _validate_written(root: Path, writer: _Writer) -> None:
    """Re-read every file, check it parses and validates against its schema."""
    validators: dict[str, Draft202012Validator] = {}
    for rel, schema in sorted(writer.schemas.items()):
        path = root / rel
        data = path.read_bytes()
        if not data.endswith(b"\n"):
            raise SchemaValidationError(path, "$", "file does not end with a newline", schema or "")
        obj = json.loads(data.decode("utf-8"))
        if schema is None:
            continue
        if schema not in validators:
            validators[schema] = Draft202012Validator(
                load_schema(schema), format_checker=FormatChecker()
            )
        errors = list(validators[schema].iter_errors(obj))
        if errors:
            raise SchemaValidationError(path, "$", errors[0].message, schema)


def _list_files(root: Path, exclude: set[str]) -> list[str]:
    out = []
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            if rel not in exclude and rel != FROZEN_MARKER and not p.name.endswith(".tmp"):
                out.append(rel)
    return sorted(out)


def _build_demo_manifest(root: Path, seeds: list[int]) -> dict[str, Any]:
    """Reproducible demo manifest: file hashes, seeds, source hashes. No labels."""
    file_hashes = {rel: sha256_file(root / rel) for rel in _list_files(root, {DEMO_MANIFEST_NAME})}
    sources = {rel: hash_source_file(REPO_ROOT / rel) for rel in list_source_files(REPO_ROOT)}
    return {
        "schema_version": "1",
        "fixture_id": "m1_demo",
        "kind": "demo",
        "topology_seeds": seeds,
        "stream_seeds": {str(s): stream_seeds(s) for s in seeds},
        "file_hashes": file_hashes,
        "source_hashes": sources,
        "hash_normalization": "source-files: sha256 over bytes with CRLF replaced by LF; fixture files: raw bytes",
    }


def _check_target(target: Path, allow_frozen: bool) -> None:
    if target.exists() and not target.is_dir():
        raise RefusedTargetError(f"target exists and is not a directory: {target}")
    if not target.exists():
        return
    resolved = target.resolve()
    if resolved == REPO_ROOT or resolved in REPO_ROOT.parents or resolved == Path(resolved.anchor):
        raise RefusedTargetError(f"refusing to replace {resolved}: it contains the repository")
    frozen = sorted(p for p in target.rglob(FROZEN_MARKER) if p.is_file())
    if frozen and not allow_frozen:
        raise FrozenTargetError(
            f"target contains FROZEN marker {frozen[0]}; "
            "pass --allow-overwrite-frozen to replace it"
        )
    if any(p.name != FROZEN_MARKER for p in target.iterdir()):
        has_manifest = (target / MANIFEST_RELPATH).is_file() or (target / DEMO_MANIFEST_NAME).is_file()
        if not has_manifest:
            raise RefusedTargetError(
                f"target {target} is not empty and holds no fixture manifest; "
                "refusing to replace it"
            )


def _generated_names(target: Path) -> set[str]:
    """Top-level names in ``target`` that an earlier generation produced.

    Derived from the old manifest's file list (first path component of every
    hashed file) plus ``private`` and the manifest files themselves. Anything
    else in the target (a FROZEN marker, user files) is not a generated
    artifact and is never touched.
    """
    names: set[str] = set()
    full = target / MANIFEST_RELPATH
    demo = target / DEMO_MANIFEST_NAME
    try:
        if full.is_file():
            names.add("private")
            hashes = json.loads(full.read_text(encoding="utf-8"))["reproducible"]["file_hashes"]
            names.update(k.split("/", 1)[0] for k in hashes)
        if demo.is_file():
            names.add(DEMO_MANIFEST_NAME)
            hashes = json.loads(demo.read_text(encoding="utf-8"))["file_hashes"]
            names.update(k.split("/", 1)[0] for k in hashes)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return names


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()


def _swap(tmp: Path, target: Path) -> None:
    """Replace only the generated artifacts of ``target`` with those in ``tmp``.

    A missing target is replaced by one atomic rename of ``tmp``. Otherwise each
    old generated top-level entry is renamed into an aside directory, each new
    entry is renamed in, then the aside directory is deleted. If any rename
    fails, new entries are removed and old ones restored.
    """
    if not target.exists():
        os.replace(tmp, target)
        return
    new_names = {p.name for p in tmp.iterdir()}
    names = sorted(_generated_names(target) | new_names)
    aside = target.parent / f".{target.name}.old-{uuid.uuid4().hex[:8]}"
    aside.mkdir()
    moved_old: list[str] = []
    placed: list[str] = []
    try:
        for name in names:
            if (target / name).exists():
                os.rename(target / name, aside / name)
                moved_old.append(name)
        for name in sorted(new_names):
            os.rename(tmp / name, target / name)
            placed.append(name)
    except BaseException:
        for name in placed:
            _remove(target / name)
        for name in moved_old:
            os.rename(aside / name, target / name)
        shutil.rmtree(aside, ignore_errors=True)
        raise
    shutil.rmtree(aside, ignore_errors=True)
    shutil.rmtree(tmp, ignore_errors=True)


def generate(out: Path, demo: bool = False, allow_frozen: bool = False) -> dict[str, Any]:
    """Generate fixtures into ``out`` safely. Returns a summary dict."""
    t0 = time.monotonic()
    target = Path(out).absolute()
    _check_target(target, allow_frozen)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=target.parent, prefix=f".{target.name}.tmp-"))
    try:
        stats, writer, extras = _build(tmp, demo)
        if demo:
            dm = _build_demo_manifest(tmp, extras["seeds"])
            write_canonical(tmp / DEMO_MANIFEST_NAME, dm)
            _validate_written(tmp, writer)
            problems = _compare(tmp, dm["file_hashes"], {DEMO_MANIFEST_NAME})
        else:
            stats["elapsed_seconds"] = round(time.monotonic() - t0, 3)
            manifest = build_manifest(tmp, stats, REPO_ROOT)  # 9. manifest last
            write_manifest(tmp / MANIFEST_RELPATH, manifest)
            _validate_written(tmp, writer)
            reread = json.loads((tmp / MANIFEST_RELPATH).read_text(encoding="utf-8"))
            problems = verify_manifest(tmp, reread, REPO_ROOT)
        if problems:
            raise ManifestError("post-write verification failed: " + "; ".join(problems[:10]))
        files = _list_files(tmp, set())
        size = sum((tmp / f).stat().st_size for f in files)
        _swap(tmp, target)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return {"target": str(target), "files": len(files), "bytes": size, "demo": demo,
            "elapsed_seconds": round(time.monotonic() - t0, 3)}


def _compare(root: Path, expected: dict[str, str], exclude: set[str]) -> list[str]:
    actual = set(_list_files(root, exclude)) if root.is_dir() else set()
    problems = []
    for rel in sorted(expected):
        if rel not in actual:
            problems.append(f"missing: {rel}")
        elif sha256_file(root / rel) != expected[rel]:
            problems.append(f"changed: {rel}")
    for rel in sorted(actual - set(expected)):
        problems.append(f"extra: {rel}")
    return problems


def verify(out: Path, check_sources: bool = False) -> tuple[list[str], str]:
    """Re-hash ``out`` against its manifest. Returns (problems, manifest kind)."""
    root = Path(out)
    full = root / MANIFEST_RELPATH
    demo = root / DEMO_MANIFEST_NAME
    if full.is_file():
        manifest = json.loads(full.read_text(encoding="utf-8"))
        return verify_manifest(root, manifest, REPO_ROOT if check_sources else None), "full"
    if demo.is_file():
        dm = json.loads(demo.read_text(encoding="utf-8"))
        problems = _compare(root, dm["file_hashes"], {DEMO_MANIFEST_NAME})
        if check_sources:
            for rel, h in sorted(dm["source_hashes"].items()):
                f = REPO_ROOT / rel
                if not f.is_file():
                    problems.append(f"source-missing: {rel}")
                elif hash_source_file(f) != h:
                    problems.append(f"source-changed: {rel}")
        return problems, "demo"
    return [f"missing: no manifest ({MANIFEST_RELPATH} or {DEMO_MANIFEST_NAME}) under {root}"], "none"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m opsmem.fixtures", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate", help="generate fixtures")
    g.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory (default: fixtures/m1)")
    g.add_argument("--demo", action="store_true", help="one topology (4101), detector-visible files only")
    g.add_argument("--allow-overwrite-frozen", action="store_true",
                   help="allow replacing a target that contains a FROZEN marker")
    v = sub.add_parser("verify", help="re-hash fixtures against the manifest")
    v.add_argument("--out", type=Path, default=DEFAULT_OUT)
    v.add_argument("--check-sources", action="store_true",
                   help="also compare source, schema and document hashes")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "verify":
        problems, kind = verify(args.out, args.check_sources)
        if problems:
            for line in problems:
                print(f"MISMATCH {line}")
            print(f"verify FAILED ({kind} manifest): {len(problems)} problem(s)")
            return EXIT_FAIL
        print(f"verify OK ({kind} manifest): {args.out}")
        return EXIT_OK

    try:
        summary = generate(args.out, demo=args.demo, allow_frozen=args.allow_overwrite_frozen)
    except FrozenTargetError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    except RefusedTargetError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    except TopologyGenerationError as exc:
        print(f"ERROR: topology generation failed: seed={exc.seed} constraint={exc.constraint}", file=sys.stderr)
        return EXIT_FAIL
    except (
        DuplicateStreamSeedError, OracleLabelError, SchemaValidationError, CorruptionError,
        CounterexampleError, ManifestError, ProjectionError, OSError, ValueError,
    ) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_FAIL
    print(
        f"generated {'demo ' if summary['demo'] else ''}fixtures: {summary['files']} files, "
        f"{summary['bytes']} bytes, {summary['elapsed_seconds']} s -> {summary['target']}"
    )
    return EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
