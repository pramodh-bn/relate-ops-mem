"""Demo bundle: constants, manifest loading and SHA-256 verification (read only).

The bundle holds six detector-visible files copied from ``fixtures/m1`` plus
``bundle_manifest.json``. This module never imports ``opsmem.evaluation``.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Iterable

from opsmem.cli.common import InputError, IntegrityFailure, check_relative

__all__ = [
    "BUNDLE_DIR",
    "MANIFEST_NAME",
    "PATH_MAP",
    "load_manifest",
    "check_entries",
    "verify_bundle",
]

BUNDLE_DIR = "fixtures/m5/demo_bundle"
MANIFEST_NAME = "bundle_manifest.json"
PATH_MAP = {"fixtures/m1": BUNDLE_DIR}


def load_manifest(root: Path) -> dict[str, Any]:
    """Read the manifest; a missing or malformed manifest is an input error (exit 4)."""
    path = Path(root) / BUNDLE_DIR / MANIFEST_NAME
    try:
        doc = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise InputError(f"demo bundle manifest missing or unreadable: {BUNDLE_DIR}/{MANIFEST_NAME}") from exc
    files = doc.get("files") if isinstance(doc, dict) else None
    if (
        not isinstance(files, list)
        or not files
        or not all(
            isinstance(e, dict) and isinstance(e.get("name"), str) and isinstance(e.get("sha256"), str)
            for e in files
        )
    ):
        raise InputError(f"demo bundle manifest malformed: {BUNDLE_DIR}/{MANIFEST_NAME}")
    for entry in files:
        check_relative(entry["name"])  # InputError (exit 4) for rooted, drive, `..` or held-back names
    return doc


def check_entries(
    manifest: dict[str, Any],
    read_bytes: Callable[[str], bytes | None],
    listing: Iterable[str],
) -> tuple[list[str], list[str]]:
    """Pure check. Returns ``(missing, bad)``.

    ``read_bytes(name)`` returns the bytes of a bundle file or None when absent.
    ``listing`` holds every file name found in the bundle directory (relative, POSIX).
    ``missing`` lists absent manifest entries; ``bad`` lists hash mismatches and
    unlisted files. Both are sorted.
    """
    missing: list[str] = []
    bad: list[str] = []
    names = set()
    for entry in manifest["files"]:
        name = entry["name"]
        names.add(name)
        data = read_bytes(name)
        if data is None:
            missing.append(name)
        elif hashlib.sha256(data).hexdigest() != entry["sha256"]:
            bad.append(f"hash differs: {name}")
    for name in listing:
        if name != MANIFEST_NAME and name not in names:
            bad.append(f"unlisted file: {name}")
    return sorted(missing), sorted(bad)


def verify_bundle(root: Path) -> None:
    """Exit 3 (IntegrityFailure) on a hash mismatch or unlisted file, reported before exit 4\n    (InputError) for a missing or unreadable file or manifest (fail-closed precedence)."""
    root = Path(root)
    manifest = load_manifest(root)
    base = root / BUNDLE_DIR

    def read_bytes(name: str) -> bytes | None:
        p = base / name
        try:
            return p.read_bytes() if p.is_file() else None
        except OSError as exc:
            raise InputError(f"demo bundle file unreadable: {name}") from exc

    listing = [p.relative_to(base).as_posix() for p in sorted(base.rglob("*")) if p.is_file()]
    missing, bad = check_entries(manifest, read_bytes, listing)
    if bad:
        raise IntegrityFailure("demo bundle does not match its manifest: " + "; ".join(bad))
    if missing:
        raise InputError("demo bundle file missing: " + ", ".join(missing))
