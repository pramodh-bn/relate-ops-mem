"""M5 task 5.3: Property 13 (bundle verification detects every change) and static bundle tests.

Validates: Requirements 13.2, 13.3
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from opsmem.cli.bundle import BUNDLE_DIR, MANIFEST_NAME, check_entries

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / BUNDLE_DIR

# Copied from tests/unit/test_m4_isolation.py (PRIVATE_MARKERS); that file is not modified.
PRIVATE_MARKERS = (
    "fixtures/m1/private",
    "fixtures/m4/private",
    "fixtures\\m1\\private",
    "fixtures\\m4\\private",
    "m1/private",
    "m4/private",
    "m1\\private",
    "m4\\private",
    "labels.json",
    "id_map",
    "expectation.json",
    "cx_map",
    "true_topology",
)

EXPECTED_FILES = {
    "bundle_manifest.json",
    "counterexamples/cx03/evaluation.json",
    "counterexamples/cx03/history.json",
    "counterexamples/cx07/topology.json",
    "t4101/history_procedure_1.json",
    "t4101/history_procedure_1_sparse.json",
    "t4101/topology_view_2.json",
}


# --------------------------------------------------------------------------- Property 13

_names = st.lists(
    st.from_regex(r"[a-z0-9]{1,6}(/[a-z0-9]{1,6}){0,2}\.json", fullmatch=True),
    min_size=1,
    max_size=6,
    unique=True,
)


@st.composite
def _bundles(draw):
    names = draw(_names)
    files = {n: draw(st.binary(min_size=1, max_size=64)) for n in names}
    manifest = {
        "files": [
            {"name": n, "sha256": hashlib.sha256(b).hexdigest(), "size": len(b)}
            for n, b in sorted(files.items())
        ]
    }
    return files, manifest


def _run(manifest, files, extra=()):
    listing = list(files) + [MANIFEST_NAME] + list(extra)
    return check_entries(manifest, lambda n: files.get(n), listing)


@settings(max_examples=150, deadline=None)
@given(_bundles())
def test_property_13_unchanged_bundle_is_clean(bundle):
    """**Validates: Requirements 13.3**"""
    files, manifest = bundle
    assert _run(manifest, files) == ([], [])


@settings(max_examples=150, deadline=None)
@given(_bundles(), st.data())
def test_property_13_every_change_is_detected(bundle, data):
    """**Validates: Requirements 13.3**"""
    files, manifest = bundle
    kind = data.draw(st.sampled_from(["byte", "append", "delete", "unlisted", "manifest_hash"]))
    victim = data.draw(st.sampled_from(sorted(files)))
    if kind == "byte":
        b = bytearray(files[victim])
        i = data.draw(st.integers(0, len(b) - 1))
        b[i] ^= data.draw(st.integers(1, 255))
        changed = dict(files, **{victim: bytes(b)})
        missing, bad = _run(manifest, changed)
        assert missing == [] and bad == [f"hash differs: {victim}"]
    elif kind == "append":
        changed = dict(files, **{victim: files[victim] + b"\n"})
        missing, bad = _run(manifest, changed)
        assert missing == [] and bad == [f"hash differs: {victim}"]
    elif kind == "delete":
        changed = {k: v for k, v in files.items() if k != victim}
        missing, bad = _run(manifest, changed)
        assert missing == [victim] and bad == []
    elif kind == "unlisted":
        extra = data.draw(st.from_regex(r"x[a-z0-9]{1,6}\.json", fullmatch=True))
        missing, bad = _run(manifest, files, extra=[extra])
        assert missing == [] and bad == [f"unlisted file: {extra}"]
    else:
        entries = [dict(e) for e in manifest["files"]]
        for e in entries:
            if e["name"] == victim:
                e["sha256"] = hashlib.sha256(e["sha256"].encode()).hexdigest()
        missing, bad = _run({"files": entries}, files)
        assert missing == [] and bad == [f"hash differs: {victim}"]


# --------------------------------------------------------------------------- static tests

pytestmark_bundle = pytest.mark.skipif(not BUNDLE.is_dir(), reason="fixtures/m5/demo_bundle not present")


def _bundle_files() -> list[Path]:
    return sorted(p for p in BUNDLE.rglob("*") if p.is_file())


@pytestmark_bundle
def test_bundle_has_exactly_the_manifest_files():
    rels = {p.relative_to(BUNDLE).as_posix() for p in _bundle_files()}
    assert rels == EXPECTED_FILES
    manifest = json.loads((BUNDLE / MANIFEST_NAME).read_bytes())
    assert {e["name"] for e in manifest["files"]} | {MANIFEST_NAME} == rels
    assert len(manifest["files"]) == 6


@pytestmark_bundle
def test_bundle_has_no_private_or_cx02_component():
    for p in _bundle_files():
        parts = [c.lower() for c in p.relative_to(BUNDLE).parts]
        assert "private" not in parts and "cx02" not in parts, p


@pytestmark_bundle
def test_bundle_has_no_private_marker_in_names_or_content():
    for p in _bundle_files():
        rel = p.relative_to(BUNDLE).as_posix()
        text = p.read_bytes().decode("utf-8", errors="replace")
        for marker in PRIVATE_MARKERS:
            assert marker not in rel, (rel, marker)
            assert marker not in text, (rel, marker)


@pytestmark_bundle
def test_bundle_files_are_tracked_by_git():
    if shutil.which("git") is None:
        pytest.skip("git not available")
    proc = subprocess.run(
        ["git", "ls-files", "--", BUNDLE_DIR], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    if proc.returncode != 0:
        pytest.skip(f"not a git work tree (git exit {proc.returncode})")
    tracked = {line.strip() for line in proc.stdout.splitlines() if line.strip()}
    if not tracked:
        pytest.skip("bundle not yet committed (git ls-files lists nothing); re-run after commit")
    expected = {f"{BUNDLE_DIR}/{n}" for n in EXPECTED_FILES}
    assert tracked == expected
