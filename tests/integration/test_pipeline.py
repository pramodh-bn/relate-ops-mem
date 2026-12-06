"""Integration tests for the M1 fixture pipeline (task 9.4).

Two full generations are shared by the module. Every run writes under pytest
``tmp_path_factory`` directories, never ``fixtures/m1``.

Feature: m1-simulator-fixtures, Property 22: Generation is fully reproducible
except for runtime metadata.
**Validates: Requirements 5.2, 7.6, 7.7, 7.8, 7.9, 7.10, 7.11, 8.15, 8.16, 8.24, 8.26**
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest

from opsmem.fixtures import cli
from opsmem.fixtures.io import SchemaValidationError
from opsmem.fixtures.manifest import (
    MANIFEST_RELPATH,
    SOURCE_MODULES_HASHED,
    reproducible_digest,
)
from opsmem.fixtures.streams import TOPOLOGY_SEEDS

SMALL_SEED = 4101


def _tree(root: Path) -> dict[str, str]:
    """Relative path -> sha256 for every file under root."""
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _manifest(root: Path) -> dict:
    return json.loads((root / MANIFEST_RELPATH).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def full_runs(tmp_path_factory):
    base = tmp_path_factory.mktemp("full")
    a, b = base / "run_a" / "m1", base / "run_b" / "m1"
    assert cli.main(["generate", "--out", str(a)]) == 0
    assert cli.main(["generate", "--out", str(b)]) == 0
    return a, b


@pytest.fixture(scope="module")
def small_template(tmp_path_factory):
    """One small single-Topology generation, copied per test."""
    mp = pytest.MonkeyPatch()
    mp.setattr(cli, "TOPOLOGY_SEEDS", (SMALL_SEED,))
    try:
        out = tmp_path_factory.mktemp("small") / "m1"
        assert cli.main(["generate", "--out", str(out)]) == 0
    finally:
        mp.undo()
    return out


@pytest.fixture
def small_target(small_template, tmp_path):
    target = tmp_path / "target" / "m1"
    shutil.copytree(small_template, target)
    return target


@pytest.fixture
def one_topology(monkeypatch):
    monkeypatch.setattr(cli, "TOPOLOGY_SEEDS", (SMALL_SEED,))


def test_generated_naming_projection_files_and_manifest_record(small_template):
    """ADR-004: private id map and cx map exist, are hashed and recorded; visible names are neutral."""
    tid = f"t{SMALL_SEED}"
    rc = _manifest(small_template)["reproducible"]
    np_ = rc["naming_projection"]
    assert np_["scheme"] == "sha256-sorted-opaque-v1"
    assert np_["id_map_files"] == {tid: f"private/{tid}/id_map.json"}
    assert np_["counterexample_map_file"] == "private/counterexamples/cx_map.json"
    assert np_["counterexample_ids"] == [f"cx{i:02d}" for i in range(1, 8)]
    for rel in (*np_["id_map_files"].values(), np_["counterexample_map_file"]):
        assert rel in rc["file_hashes"]
    id_map = json.loads((small_template / np_["id_map_files"][tid]).read_text(encoding="utf-8"))
    cx_map = json.loads((small_template / np_["counterexample_map_file"]).read_text(encoding="utf-8"))
    assert len(id_map["id_map"]) == 28 and id_map["opaque_count"] == 22
    assert sorted(cx_map["map"]) == np_["counterexample_ids"]
    assert {v["name"] for v in cx_map["map"].values()} >= {"holdouts", "mixed_regime", "unknown_version"}
    # visible counterexample directories are exactly the cx ids that have visible parts
    visible_dirs = sorted(p.name for p in (small_template / "counterexamples").iterdir())
    assert visible_dirs and all(d in cx_map["map"] for d in visible_dirs)
    assert cx_map["map"][sorted(set(cx_map["map"]) - set(visible_dirs))[0]]["name"] == "zero_relevant_property"
    # every visible property id maps back through the private id map
    visible_to_internal = {v: k for k, v in id_map["id_map"].items()}
    for p in small_template.rglob("*.json"):
        rel = p.relative_to(small_template).parts
        if "private" in rel:
            continue
        text = p.read_text(encoding="utf-8")
        for pid in set(re.findall(r'"property_id":"([^"]+)"', text)):
            assert pid in visible_to_internal, (p.name, pid)


def test_generated_detector_visible_names_and_ids_are_neutral(small_template):
    """No detector-visible path or fixture_id contains "corrupt"; private names may."""
    detector_files = [
        p for p in small_template.rglob("*.json")
        if "private" not in p.relative_to(small_template).parts
    ]
    assert detector_files
    for p in detector_files:
        rel = p.relative_to(small_template).as_posix()
        assert "corrupt" not in rel.lower(), rel
        fid = json.loads(p.read_text(encoding="utf-8")).get("fixture_id", "")
        assert "corrupt" not in fid.lower(), (rel, fid)
    views = sorted(p.name for p in (small_template / f"t{SMALL_SEED}").glob("topology_view_*.json"))
    assert views == ["topology_view_1.json", "topology_view_2.json"]


# ---------------------------------------------------------------- full runs


def test_two_clean_runs_are_reproducible(full_runs):
    """Property 22."""
    a, b = full_runs
    ma, mb = _manifest(a), _manifest(b)
    assert ma["reproducible"] == mb["reproducible"]
    assert reproducible_digest(ma) == reproducible_digest(mb)
    # Runtime metadata is the only part allowed to differ; exclude it.
    assert set(ma) == set(mb) == {"schema_version", "fixture_id", "reproducible", "runtime"}
    ta, tb = _tree(a), _tree(b)
    ta.pop(MANIFEST_RELPATH)
    tb.pop(MANIFEST_RELPATH)
    assert ta == tb
    assert ta == ma["reproducible"]["file_hashes"]


def test_exactly_2400_primary_states(full_runs):
    a, _ = full_runs
    rc = _manifest(a)["reproducible"]
    assert set(rc["evaluation_state_counts"]) == {str(s) for s in TOPOLOGY_SEEDS}
    assert sum(rc["evaluation_state_counts"].values()) == 2400
    actual = 0
    for p in a.glob("t*/evaluation.json"):
        actual += len(json.loads(p.read_text(encoding="utf-8"))["states"])
    assert actual == 2400


def test_manifest_hashes_and_self_reference(full_runs):
    a, _ = full_runs
    rc = _manifest(a)["reproducible"]
    assert MANIFEST_RELPATH not in rc["file_hashes"]
    assert MANIFEST_RELPATH not in rc["file_categories"]
    for mod in SOURCE_MODULES_HASHED:
        assert mod in rc["source_hashes"], mod
        assert len(rc["source_hashes"][mod]) == 64
    assert rc["prereg_hash"] and rc["protocol_hash"]
    assert "generated_at" not in rc and "host_name" not in rc


def test_manifest_records_five_seeds_per_topology(full_runs):
    a, _ = full_runs
    seeds = _manifest(a)["reproducible"]["stream_seeds"]
    assert set(seeds) == {str(s) for s in TOPOLOGY_SEEDS}
    assert len(TOPOLOGY_SEEDS) == 12
    values = []
    for per_topology in seeds.values():
        assert len(per_topology) == 5
        values.extend(per_topology.values())
    assert len(set(values)) == 60


def test_verify_passes_then_fails_after_alteration(full_runs, tmp_path):
    a, _ = full_runs
    copy = tmp_path / "copy"
    shutil.copytree(a, copy)
    assert cli.main(["verify", "--out", str(copy)]) == 0
    victim = copy / f"t{TOPOLOGY_SEEDS[0]}" / "evaluation.json"
    victim.write_bytes(victim.read_bytes() + b" ")
    assert cli.main(["verify", "--out", str(copy)]) != 0
    # The original is untouched.
    assert cli.main(["verify", "--out", str(a)]) == 0


# ------------------------------------------------------------ CLI safety


def test_output_goes_to_out_directory_only(one_topology, tmp_path):
    out = tmp_path / "work" / "m1"
    before = set(tmp_path.rglob("*"))
    assert cli.main(["generate", "--out", str(out)]) == 0
    created = set(tmp_path.rglob("*")) - before
    assert all(out == p or out in p.parents or p == out.parent for p in created)
    # No leftover temporary or aside directories next to the target.
    assert [p.name for p in out.parent.iterdir()] == ["m1"]
    assert cli.DEFAULT_OUT not in out.parents and out != cli.DEFAULT_OUT


def test_failure_after_temp_write_leaves_target_unchanged(
    small_target, monkeypatch, capsys
):
    before = _tree(small_target)

    def boom(root, writer):
        raise SchemaValidationError(Path(root) / "x.json", "$", "injected violation", "evaluation")

    monkeypatch.setattr(cli, "_validate_written", boom)
    assert cli.main(["generate", "--out", str(small_target)]) == 1
    assert "injected violation" in capsys.readouterr().err
    assert _tree(small_target) == before
    assert [p.name for p in small_target.parent.iterdir()] == ["m1"]


def test_frozen_target_refused_and_unchanged(small_target, one_topology, capsys):
    (small_target / "FROZEN").write_text("frozen\n", encoding="utf-8")
    before = _tree(small_target)
    assert cli.main(["generate", "--out", str(small_target)]) != 0
    assert "FROZEN" in capsys.readouterr().err
    assert _tree(small_target) == before
    assert [p.name for p in small_target.parent.iterdir()] == ["m1"]


def test_frozen_target_overwritten_only_with_flag(small_target, one_topology):
    (small_target / "FROZEN").write_text("frozen\n", encoding="utf-8")
    victim = small_target / f"t{SMALL_SEED}" / "evaluation.json"
    original = victim.read_bytes()
    victim.write_bytes(original + b" ")
    assert cli.main(["generate", "--out", str(small_target), "--allow-overwrite-frozen"]) == 0
    assert victim.read_bytes() == original
    assert (small_target / "FROZEN").is_file()
    assert cli.main(["verify", "--out", str(small_target)]) == 0


def test_demo_has_one_topology_and_no_private(tmp_path):
    out = tmp_path / "demo"
    assert cli.main(["generate", "--out", str(out), "--demo"]) == 0
    assert not (out / "private").exists()
    assert [p.name for p in out.glob("t*") if p.is_dir()] == [f"t{SMALL_SEED}"]
    assert (out / cli.DEMO_MANIFEST_NAME).is_file()
    assert not list(out.rglob("labels*")) and not list(out.rglob("true_topology*"))
    assert cli.main(["verify", "--out", str(out)]) == 0


def test_gitattributes_sets_lf_eol():
    text = (cli.REPO_ROOT / ".gitattributes").read_text(encoding="utf-8")
    lines = [ln.split() for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    rules = {ln[0]: ln[1:] for ln in lines}
    for pattern in ("*.py", "*.json", "*.md"):
        assert "eol=lf" in rules[pattern], pattern
