"""Demo bundle build script (M5 task 5.1). Evaluation side, build time only.

Run as ``python -m opsmem.evaluation.demo_bundle build|check``.

Reads only the six ``fixtures/m1/`` paths named by ``fixtures/m4/demo/scenarios.json``
(allowed: ``fixtures/m1/t4101`` and ``fixtures/m1/counterexamples/cx03|cx07``), refuses any
path with a ``private`` component, copies the bytes unchanged into
``fixtures/m5/demo_bundle`` and writes ``bundle_manifest.json`` (sorted keys, LF, no
timestamp, no host name). ``build`` refuses to overwrite an existing bundle without
``--allow-overwrite``. ``check`` recomputes everything from ``fixtures/m1`` and compares.

Exit codes: 0 ok, 2 usage, 3 check mismatch, 4 input or refusal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

BUNDLE_DIR = "fixtures/m5/demo_bundle"
MANIFEST_NAME = "bundle_manifest.json"
CATALOG = "fixtures/m4/demo/scenarios.json"
SOURCE_PREFIX = "fixtures/m1/"
ALLOWED_PREFIXES = (
    "fixtures/m1/t4101/",
    "fixtures/m1/counterexamples/cx03/",
    "fixtures/m1/counterexamples/cx07/",
)


class BundleError(Exception):
    def __init__(self, message: str, code: int = 4) -> None:
        super().__init__(message)
        self.code = code


def _guard(rel: str) -> None:
    parts = rel.split("/")
    if rel.startswith("/") or ".." in parts or "\\" in rel or ":" in rel:
        raise BundleError(f"unsafe path: {rel}")
    if any(p.lower() == "private" for p in parts):
        raise BundleError(f"private path refused: {rel}")
    if not rel.startswith(ALLOWED_PREFIXES):
        raise BundleError(f"path outside the allowed sources: {rel}")


def catalog_sources(root: Path) -> list[str]:
    """The sorted, de-duplicated ``fixtures/m1/`` paths named by the catalog."""
    path = root / CATALOG
    if not path.is_file():
        raise BundleError(f"missing catalog: {CATALOG}")
    doc = json.loads(path.read_bytes().decode("utf-8"))
    found: set[str] = set()
    for sc in doc["scenarios"]:
        names = [sc.get("state_file", "")] + list(sc.get("history_files", []))
        names += [r.get("topology_view", "") for r in sc.get("runs", [])]
        for n in names:
            if isinstance(n, str) and n.startswith(SOURCE_PREFIX):
                found.add(n)
    out = sorted(found)
    for rel in out:
        _guard(rel)
    if len(out) != 6:
        raise BundleError(f"expected 6 catalog paths under fixtures/m1, found {len(out)}")
    return out


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute(root: Path) -> tuple[dict[str, bytes], dict]:
    """Return ({bundle name: bytes}, manifest) computed from ``fixtures/m1``."""
    blobs: dict[str, bytes] = {}
    entries = []
    for rel in catalog_sources(root):
        src = root / rel
        if not src.is_file():
            raise BundleError(f"missing source: {rel}")
        data = src.read_bytes()
        name = rel[len(SOURCE_PREFIX):]
        blobs[name] = data
        entries.append({"name": name, "sha256": _sha(data), "size": len(data), "source": rel})
    entries.sort(key=lambda e: e["name"])
    manifest = {"schema_version": "1", "kind": "demo_bundle", "files": entries}
    return blobs, manifest


def manifest_bytes(manifest: dict) -> bytes:
    return (json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode("ascii")


def build(root: Path, allow_overwrite: bool = False) -> list[str]:
    blobs, manifest = compute(root)
    target = root / BUNDLE_DIR
    if target.exists() and any(target.iterdir()) and not allow_overwrite:
        raise BundleError(f"bundle exists: {BUNDLE_DIR} (use --allow-overwrite)")
    written = []
    for name, data in sorted(blobs.items()):
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        written.append(name)
    (target / MANIFEST_NAME).write_bytes(manifest_bytes(manifest))
    written.append(MANIFEST_NAME)
    return written


def check(root: Path) -> list[str]:
    """Problems found; empty when the bundle equals its sources and manifest."""
    blobs, manifest = compute(root)
    target = root / BUNDLE_DIR
    problems: list[str] = []
    mpath = target / MANIFEST_NAME
    if not mpath.is_file():
        return [f"missing {MANIFEST_NAME}"]
    if mpath.read_bytes() != manifest_bytes(manifest):
        problems.append(f"{MANIFEST_NAME} differs from the recomputed manifest")
    for name, data in sorted(blobs.items()):
        p = target / name
        if not p.is_file():
            problems.append(f"missing {name}")
        elif p.read_bytes() != data:
            problems.append(f"differs from source: {name}")
    listed = set(blobs) | {MANIFEST_NAME}
    for p in sorted(target.rglob("*")):
        if p.is_file() and p.relative_to(target).as_posix() not in listed:
            problems.append(f"unlisted file: {p.relative_to(target).as_posix()}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m opsmem.evaluation.demo_bundle")
    ap.add_argument("command", choices=["build", "check"])
    ap.add_argument("--root", default=None)
    ap.add_argument("--allow-overwrite", action="store_true")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    root = Path(args.root) if args.root else Path(__file__).resolve().parents[3]
    try:
        if args.command == "build":
            for name in build(root, args.allow_overwrite):
                data = (root / BUNDLE_DIR / name).read_bytes()
                print(f"wrote {BUNDLE_DIR}/{name} size={len(data)} sha256={_sha(data)}")
            return 0
        problems = check(root)
        for p in problems:
            print(f"problem: {p}")
        print("bundle check: " + ("OK" if not problems else "FAILED"))
        return 0 if not problems else 3
    except BundleError as e:
        print(f"error: {e}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    raise SystemExit(main())
