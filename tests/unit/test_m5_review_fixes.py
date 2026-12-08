"""M5 task 15.3: tests for the review dispositions (findings 1-7 of results/m5/review_agy.md).

Feature: m5-cli-demo.
Validates: Requirements 1.5, 3.9, 3.10, 13.4 and the design error table.
Every test runs real code on copies in tmp_path; nothing under the repository is written.
"""

from __future__ import annotations

import io
import json
import shutil
from pathlib import Path

import pytest

from opsmem.cli import bundle
from opsmem.cli.bundle import BUNDLE_DIR, MANIFEST_NAME, load_manifest, verify_bundle
from opsmem.cli.common import InputError, IntegrityFailure, check_user_path
from opsmem.cli.main import main
from opsmem.gateway.demo import DemoError, _resolve

REPO = Path(__file__).resolve().parents[2]
LAYOUT_DIRS = ("fixtures/m4/demo", "fixtures/m4/contracts", "fixtures/m5/demo_bundle")
VALID_STATE = REPO / "fixtures" / "m4" / "demo" / "states" / "familiar_success.json"
HELD_BACK = "priv" + "ate"  # built from fragments like common._HELD_BACK


def cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(list(argv), stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture()
def layout(tmp_path) -> Path:
    for rel in LAYOUT_DIRS:
        shutil.copytree(REPO / rel, tmp_path / "layout" / rel)
    return tmp_path / "layout"


def _write_manifest(root: Path, doc: dict) -> None:
    (root / BUNDLE_DIR / MANIFEST_NAME).write_text(json.dumps(doc), encoding="utf-8")


def _manifest(root: Path) -> dict:
    return json.loads((root / BUNDLE_DIR / MANIFEST_NAME).read_text(encoding="utf-8"))


# --- finding 1: manifest entry names ----------------------------------------------------


@pytest.mark.parametrize(
    "bad_name",
    ["../escape.json", "/abs.json", "\\rooted.json", "C:drive.json", "t4101/../../x.json", f"{HELD_BACK}/x.json", f"a/{HELD_BACK.upper()}/x.json"],
)
def test_manifest_entry_name_is_validated(layout, bad_name):
    doc = _manifest(layout)
    doc["files"][0]["name"] = bad_name
    _write_manifest(layout, doc)
    with pytest.raises(InputError):
        load_manifest(layout)
    with pytest.raises(InputError):
        verify_bundle(layout)


def test_unreadable_bundle_file_is_input_error(layout, monkeypatch):
    target = (layout / BUNDLE_DIR / _manifest(layout)["files"][0]["name"]).resolve()
    real = Path.read_bytes

    def flaky(self):
        if self.resolve() == target:
            raise PermissionError("denied")
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", flaky)
    with pytest.raises(InputError, match="unreadable"):
        verify_bundle(layout)


def test_cli_demo_with_bad_manifest_name_exits_4(layout):
    doc = _manifest(layout)
    doc["files"][0]["name"] = "../escape.json"
    _write_manifest(layout, doc)
    code, out, err = cli("demo", "--root", str(layout))
    assert code == 4 and out == "" and err.startswith("error:")


# --- finding 6: hash mismatch is reported before a missing file --------------------------


def test_hash_mismatch_precedes_missing_file(layout):
    files = _manifest(layout)["files"]
    changed, removed = files[0]["name"], files[1]["name"]
    p = layout / BUNDLE_DIR / changed
    p.write_bytes(p.read_bytes() + b" ")
    (layout / BUNDLE_DIR / removed).unlink()
    with pytest.raises(IntegrityFailure, match="hash differs"):
        verify_bundle(layout)
    code, out, _ = cli("demo", "--root", str(layout))
    assert code == 3 and out == ""


def test_missing_file_alone_is_still_exit_4(layout):
    (layout / BUNDLE_DIR / _manifest(layout)["files"][1]["name"]).unlink()
    with pytest.raises(InputError, match="missing"):
        verify_bundle(layout)


def test_check_entries_unchanged_returns_both_lists():
    manifest = {"files": [{"name": "a", "sha256": "0" * 64}, {"name": "b", "sha256": "0" * 64}]}
    missing, bad = bundle.check_entries(manifest, lambda n: b"x" if n == "a" else None, ["a"])
    assert missing == ["b"] and bad == ["hash differs: a"]


# --- findings 2 and 7: gateway.demo path guards -----------------------------------------


@pytest.mark.parametrize("rel", ["/x/y.json", "\\x\\y.json", "C:x/y.json", "C:\\x\\y.json", "../y.json", "a/../../y.json"])
def test_resolve_rejects_non_relative_catalog_paths(tmp_path, rel):
    with pytest.raises(DemoError):
        _resolve(tmp_path, rel)


@pytest.mark.parametrize("target", ["/abs", "\\rooted", "C:drive", "C:\\abs", "../up"])
def test_resolve_rejects_non_relative_map_targets(tmp_path, target):
    with pytest.raises(DemoError):
        _resolve(tmp_path, "fixtures/m1/a.json", {"fixtures/m1": target})


@pytest.mark.parametrize("prefix", ["", "."])
def test_resolve_rejects_empty_or_dot_prefix(tmp_path, prefix):
    with pytest.raises(ValueError):
        _resolve(tmp_path, "fixtures/m1/a.json", {prefix: "somewhere"})
    assert issubclass(DemoError, ValueError)


def test_resolve_valid_mapping_still_works(tmp_path):
    got = _resolve(tmp_path, "fixtures/m1/t/a.json", {"fixtures/m1": "fixtures/m5/demo_bundle"})
    assert got == tmp_path / "fixtures" / "m5" / "demo_bundle" / "t" / "a.json"


# --- finding 3: held-back component in --state and --store -------------------------------


def test_check_user_path_allows_absolute_and_refuses_held_back(tmp_path):
    assert check_user_path(str(tmp_path / "store")) == tmp_path / "store"
    for bad in (f"x/{HELD_BACK}/s", f"X\\{HELD_BACK.title()}\\s", HELD_BACK):
        with pytest.raises(InputError):
            check_user_path(bad)


@pytest.mark.parametrize("command", ["check", "inspect"])
def test_store_with_held_back_component_exits_4(tmp_path, command):
    store = tmp_path / HELD_BACK / "store"
    store.mkdir(parents=True)
    argv = [command, "--store", str(store), "--procedure-version", "t4101-procedure_1-v1"]
    if command == "check":
        argv += ["--state", str(VALID_STATE), "--contract-revision", "1"]
    code, out, err = cli(*argv)
    assert code == 4 and out == "" and "held-back" in err


def test_state_with_held_back_component_exits_4(tmp_path):
    state = tmp_path / HELD_BACK.title() / "state.json"
    state.parent.mkdir()
    state.write_text('{"states": []}', encoding="utf-8")
    code, out, err = cli(
        "check", "--store", str(tmp_path), "--state", str(state),
        "--procedure-version", "p", "--contract-revision", "1",
    )
    assert code == 4 and out == "" and "held-back" in err


# --- finding 5: consistent store checks --------------------------------------------------


@pytest.mark.parametrize("command", ["check", "inspect"])
def test_store_that_is_a_file_exits_4(tmp_path, command):
    f = tmp_path / "not_a_store"
    f.write_text("x", encoding="utf-8")
    argv = [command, "--store", str(f), "--procedure-version", "t4101-procedure_1-v1"]
    if command == "check":
        argv += ["--state", str(VALID_STATE), "--contract-revision", "1"]
    code, out, _ = cli(*argv)
    assert code == 4 and out == ""


# --- finding 4: damaged catalog inputs map to exit 4 -------------------------------------


def test_demo_with_malformed_state_file_exits_4(layout):
    (layout / "fixtures/m4/demo/states/familiar_success.json").write_text("{not json", encoding="utf-8")
    code, out, err = cli("demo", "--root", str(layout))
    assert code == 4 and out == "" and err.startswith("error:")
    assert str(layout) not in err


def test_demo_with_path_escaping_catalog_entry_exits_4(layout):
    cat = layout / "fixtures/m4/demo/scenarios.json"
    doc = json.loads(cat.read_text(encoding="utf-8"))
    doc["scenarios"][0]["state_file"] = "../outside.json"
    cat.write_text(json.dumps(doc), encoding="utf-8")
    code, out, _ = cli("demo", "--root", str(layout))
    assert code == 4 and out == ""
