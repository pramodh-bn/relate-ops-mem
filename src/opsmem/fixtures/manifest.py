"""Fixture_Manifest: reproducible content, runtime metadata, hashing, verification.

Requirements 7.6 to 7.11 and 6.10.

Structure
    A manifest is ``{"schema_version", "fixture_id", "reproducible", "runtime"}``.
    ``reproducible`` (``ReproducibleContent``) is identical across runs from the
    same inputs. ``runtime`` (``RuntimeMetadata``: generated_at, host_name,
    elapsed_seconds) is kept outside it and never enters
    ``reproducible_digest``.

Hashing rules
    * Fixture files: SHA-256 of the raw bytes, keyed by POSIX path relative to
      the output root. The manifest file itself (``private/manifest.json``) is
      excluded, so there is no self-reference.
    * Source files (``SOURCE_MODULES_HASHED``, schemas, ``docs/PREREG.md``,
      ``docs/EXPERIMENT_PROTOCOL.md``): SHA-256 over bytes with every
      ``b"\\r\\n"`` replaced by ``b"\\n"``. The Windows working copy may hold CRLF
      while git stores LF (``.gitattributes`` sets ``eol=lf``), so this
      normalization makes the hashes identical on both. The rule is recorded in
      the manifest as ``hash_normalization``.

Git
    ``input_commit`` is ``git rev-parse HEAD`` at generation time (the parent
    of any later commit). ``input_tree_dirty`` is true when
    ``git status --porcelain`` reports changes on the hashed source paths. A
    freezing commit id is never recorded here.
"""

from __future__ import annotations

import platform
import socket
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Mapping

from .canonical_json import canonical_dumps, sha256_bytes, sha256_file
from .io import write_fixture
from .streams import TOPOLOGY_SEEDS, stream_seeds

__all__ = [
    "MANIFEST_RELPATH",
    "SOURCE_MODULES_HASHED",
    "SOURCE_DIRS_HASHED",
    "DOC_FILES_HASHED",
    "HASH_NORMALIZATION",
    "FILE_CATEGORIES",
    "ManifestError",
    "ReproducibleContent",
    "RuntimeMetadata",
    "FixtureManifest",
    "hash_source_file",
    "list_source_files",
    "list_fixture_files",
    "classify_file",
    "build_manifest",
    "write_manifest",
    "export_reproducible",
    "verify_manifest",
    "reproducible_digest",
]

MANIFEST_RELPATH = "private/manifest.json"
SCHEMA_VERSION = "1"
HASH_NORMALIZATION = "source-files: sha256 over bytes with CRLF (0D 0A) replaced by LF (0A); fixture files: raw bytes"

# Directories whose every .py file is hashed (design: SOURCE_MODULES_HASHED).
SOURCE_DIRS_HASHED = (
    "src/opsmem/simulator",
    "src/opsmem/domain",
    "src/opsmem/fixtures",
)
SCHEMA_DIR_REL = "src/opsmem/fixtures/schemas"
DOC_FILES_HASHED = ("docs/PREREG.md", "docs/EXPERIMENT_PROTOCOL.md")

# Explicit list of the modules the design names; list_source_files() checks them
# and adds every other .py found under SOURCE_DIRS_HASHED plus the schemas.
SOURCE_MODULES_HASHED = (
    "src/opsmem/simulator/topology.py",
    "src/opsmem/simulator/oracle.py",
    "src/opsmem/simulator/clock.py",
    "src/opsmem/simulator/binding.py",
    "src/opsmem/domain/__init__.py",
    "src/opsmem/fixtures/generator.py",
    "src/opsmem/fixtures/corruption.py",
    "src/opsmem/fixtures/masking.py",
    "src/opsmem/fixtures/h0.py",
    "src/opsmem/fixtures/canonical_json.py",
    "src/opsmem/fixtures/manifest.py",
    "src/opsmem/fixtures/counterexamples.py",
    "src/opsmem/fixtures/streams.py",
    "src/opsmem/fixtures/io.py",
    "src/opsmem/fixtures/projection.py",
    "src/opsmem/fixtures/cli.py",
    "src/opsmem/fixtures/__main__.py",
)

FILE_CATEGORIES = (
    "primary",
    "counterexample",
    "holdout",
    "history",
    "topology",
    "label",
    "corruption",
)


class ManifestError(Exception):
    """Manifest could not be built or verified."""


@dataclass(frozen=True)
class ReproducibleContent:
    stream_seeds: dict[str, dict[str, int]]
    attempt_counts: dict[str, dict[str, int]]
    success_counts: dict[str, dict[str, int]]
    failure_counts: dict[str, dict[str, int]]
    evaluation_state_counts: dict[str, int]
    file_hashes: dict[str, str]
    file_categories: dict[str, str]
    source_hashes: dict[str, str]
    prereg_hash: str
    protocol_hash: str
    python_version: str
    jsonschema_version: str
    hypothesis_version: str
    input_commit: str
    input_tree_dirty: bool
    hash_normalization: str = HASH_NORMALIZATION
    corruption: dict[str, Any] = field(default_factory=dict)
    shortfall_flags: dict[str, dict[str, bool]] = field(default_factory=dict)
    naming_projection: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RuntimeMetadata:
    generated_at: str
    host_name: str
    elapsed_seconds: float


@dataclass(frozen=True)
class FixtureManifest:
    fixture_id: str
    reproducible: ReproducibleContent
    runtime: RuntimeMetadata
    schema_version: str = SCHEMA_VERSION

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------
# hashing and file discovery
# --------------------------------------------------------------------------

def hash_source_file(path: str | Path) -> str:
    """SHA-256 of a source file with CRLF normalized to LF."""
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return sha256_bytes(data)


def list_source_files(repo_root: str | Path) -> list[str]:
    """Repo-relative POSIX paths of every hashed source file, sorted.

    Includes all .py under SOURCE_DIRS_HASHED and every schema .json. Raises
    ManifestError if a module named in SOURCE_MODULES_HASHED does not exist.
    """
    root = Path(repo_root)
    found: set[str] = set()
    for d in SOURCE_DIRS_HASHED:
        base = root / d
        if not base.is_dir():
            raise ManifestError(f"source directory missing: {d}")
        for p in base.rglob("*.py"):
            if "__pycache__" in p.parts:
                continue
            found.add(p.relative_to(root).as_posix())
    schemas = root / SCHEMA_DIR_REL
    if schemas.is_dir():
        for p in schemas.glob("*.json"):
            found.add(p.relative_to(root).as_posix())
    missing = [m for m in SOURCE_MODULES_HASHED if m not in found]
    if missing:
        raise ManifestError(f"SOURCE_MODULES_HASHED entries not found: {missing}")
    return sorted(found)


def list_fixture_files(output_root: str | Path) -> list[str]:
    """Relative POSIX paths of every file under output_root, excluding the manifest
    file itself, a root ``FROZEN`` marker and leftover temporary files. Sorted."""
    root = Path(output_root)
    out = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if rel in (MANIFEST_RELPATH, "FROZEN") or p.name.endswith(".tmp"):
            continue
        out.append(rel)
    return sorted(out)


def classify_file(rel_path: str) -> str:
    """Default category from the relative path; stats['file_categories'] overrides."""
    low = rel_path.lower()
    if "counterexample" in low:
        return "counterexample"
    if "holdout" in low:
        return "holdout"
    if "corruption" in low:
        return "corruption"
    if "label" in low:
        return "label"
    if "history" in low:
        return "history"
    if "topology" in low:
        return "topology"
    return "primary"


# --------------------------------------------------------------------------
# git and versions
# --------------------------------------------------------------------------

def _git(repo_root: Path, *args: str) -> str:
    try:
        res = subprocess.run(
            ["git", *args], cwd=repo_root, capture_output=True, text=True, timeout=60
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ManifestError(f"git unavailable: {exc}") from exc
    if res.returncode != 0:
        raise ManifestError(f"git {' '.join(args)} failed ({res.returncode}): {res.stderr.strip()}")
    return res.stdout


def _git_state(repo_root: Path) -> tuple[str, bool]:
    commit = _git(repo_root, "rev-parse", "HEAD").strip()
    paths = [*SOURCE_DIRS_HASHED, *DOC_FILES_HASHED]
    dirty = bool(_git(repo_root, "status", "--porcelain", "--", *paths).strip())
    return commit, dirty


# --------------------------------------------------------------------------
# build / write / verify
# --------------------------------------------------------------------------

def build_manifest(output_root: str | Path, stats: Mapping[str, Any], repo_root: str | Path) -> dict:
    """Build a manifest dict for the fixtures under ``output_root``.

    ``stats`` keys: ``fixture_id`` (default "m1"), ``attempt_counts``,
    ``success_counts``, ``failure_counts`` ({topology: {procedure: n}}),
    ``evaluation_state_counts`` ({topology: n}), ``corruption`` (achieved
    removal/addition rates per topology), and optionally ``stream_seeds``
    (default: the documented formulas for the 12 Topologies),
    ``shortfall_flags``, ``naming_projection`` (ADR-004: id-projection scheme and
    the private id-map file paths; the files themselves are in ``file_hashes``),
    ``file_categories`` (relative path -> category),
    ``elapsed_seconds``, ``host_name``, ``generated_at`` (runtime only).
    """
    out = Path(output_root)
    root = Path(repo_root)
    if not out.is_dir():
        raise ManifestError(f"output root is not a directory: {out}")

    required = ("attempt_counts", "success_counts", "failure_counts", "evaluation_state_counts", "corruption")
    missing = [k for k in required if k not in stats]
    if missing:
        raise ManifestError(f"stats missing keys: {missing}")

    file_hashes = {rel: sha256_file(out / rel) for rel in list_fixture_files(out)}
    overrides = dict(stats.get("file_categories", {}))
    categories = {rel: overrides.get(rel) or classify_file(rel) for rel in file_hashes}
    bad = {r: c for r, c in categories.items() if c not in FILE_CATEGORIES}
    if bad:
        raise ManifestError(f"unknown file categories: {bad}")

    source_hashes = {rel: hash_source_file(root / rel) for rel in list_source_files(root)}
    for doc in DOC_FILES_HASHED:
        if not (root / doc).is_file():
            raise ManifestError(f"missing hashed document: {doc}")

    seeds = stats.get("stream_seeds")
    if seeds is None:
        seeds = {str(t): stream_seeds(t) for t in TOPOLOGY_SEEDS}
    commit, dirty = _git_state(root)

    rc = ReproducibleContent(
        stream_seeds={str(k): dict(v) for k, v in seeds.items()},
        attempt_counts=_nested(stats["attempt_counts"]),
        success_counts=_nested(stats["success_counts"]),
        failure_counts=_nested(stats["failure_counts"]),
        evaluation_state_counts={str(k): int(v) for k, v in stats["evaluation_state_counts"].items()},
        file_hashes=file_hashes,
        file_categories=categories,
        source_hashes=source_hashes,
        prereg_hash=hash_source_file(root / "docs/PREREG.md"),
        protocol_hash=hash_source_file(root / "docs/EXPERIMENT_PROTOCOL.md"),
        python_version=platform.python_version(),
        jsonschema_version=metadata.version("jsonschema"),
        hypothesis_version=metadata.version("hypothesis"),
        input_commit=commit,
        input_tree_dirty=dirty,
        corruption=dict(stats.get("corruption", {})),
        shortfall_flags={str(k): dict(v) for k, v in stats.get("shortfall_flags", {}).items()},
        naming_projection=dict(stats.get("naming_projection", {})),
    )
    runtime = RuntimeMetadata(
        generated_at=stats.get("generated_at")
        or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        host_name=stats.get("host_name") or socket.gethostname() or "unknown",
        elapsed_seconds=float(stats.get("elapsed_seconds", 0.0)),
    )
    return FixtureManifest(
        fixture_id=str(stats.get("fixture_id", "m1")), reproducible=rc, runtime=runtime
    ).to_dict()


def _nested(d: Mapping[str, Mapping[str, int]]) -> dict[str, dict[str, int]]:
    return {str(k): {str(p): int(n) for p, n in v.items()} for k, v in d.items()}


def write_manifest(path: str | Path, manifest: Mapping[str, Any]) -> bytes:
    """Validate against manifest.schema.json and write canonical bytes."""
    return write_fixture(path, dict(manifest), "manifest")


def export_reproducible(path: str | Path, manifest: Mapping[str, Any]) -> bytes:
    """Write only the reproducible part (no runtime metadata, no labels) canonically.

    Intended for the committed copy under results/m1/.
    """
    data = canonical_dumps(
        {
            "schema_version": manifest["schema_version"],
            "fixture_id": manifest["fixture_id"],
            "reproducible": manifest["reproducible"],
        }
    )
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return data


def reproducible_digest(manifest: Mapping[str, Any]) -> str:
    """SHA-256 of the canonical JSON of the reproducible part only."""
    return sha256_bytes(canonical_dumps(manifest["reproducible"]))


def verify_manifest(
    output_root: str | Path,
    manifest: Mapping[str, Any],
    repo_root: str | Path | None = None,
) -> list[str]:
    """Return mismatches between the manifest and the files on disk.

    Each entry reads ``missing: <path>``, ``extra: <path>`` or
    ``changed: <path>``. With ``repo_root``, source and document hashes are
    also checked (``source-missing``, ``source-extra``, ``source-changed``).
    An empty list means everything matches.
    """
    out = Path(output_root)
    rc = manifest["reproducible"]
    expected: Mapping[str, str] = rc["file_hashes"]
    actual = set(list_fixture_files(out)) if out.is_dir() else set()
    problems: list[str] = []
    for rel in sorted(expected):
        if rel not in actual:
            problems.append(f"missing: {rel}")
        elif sha256_file(out / rel) != expected[rel]:
            problems.append(f"changed: {rel}")
    for rel in sorted(actual - set(expected)):
        problems.append(f"extra: {rel}")

    if repo_root is not None:
        root = Path(repo_root)
        exp_src: Mapping[str, str] = rc["source_hashes"]
        cur = set(list_source_files(root))
        for rel in sorted(exp_src):
            f = root / rel
            if not f.is_file():
                problems.append(f"source-missing: {rel}")
            elif hash_source_file(f) != exp_src[rel]:
                problems.append(f"source-changed: {rel}")
        for rel in sorted(cur - set(exp_src)):
            problems.append(f"source-extra: {rel}")
        for key, doc in (("prereg_hash", "docs/PREREG.md"), ("protocol_hash", "docs/EXPERIMENT_PROTOCOL.md")):
            if hash_source_file(root / doc) != rc[key]:
                problems.append(f"source-changed: {doc}")
    return problems
