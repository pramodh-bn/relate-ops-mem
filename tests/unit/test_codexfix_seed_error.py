"""Codex review F4: a failing ``seed`` names the exception type, never its text or the path."""
from __future__ import annotations

import io
from pathlib import Path
from unittest import mock

from opsmem.cli import cmd_seed
from opsmem.cli.main import main

ROOT = Path(__file__).resolve().parents[2]


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    code = main(argv, out, err)
    return code, out.getvalue(), err.getvalue()


def test_seed_under_a_file_does_not_echo_the_path(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker_file"
    blocker.write_text("x", encoding="utf-8")
    target = blocker / "store"
    code, out, err = _run(["seed", "--root", str(ROOT), "--out", str(target)])
    assert code == 4
    assert out == ""
    assert err.startswith("error: seed failed")
    assert "blocker_file" not in err
    assert str(tmp_path) not in err


def test_seed_error_has_type_name_but_not_exception_text(tmp_path: Path) -> None:
    secret = str(tmp_path / "secret_dir")
    with mock.patch.object(cmd_seed, "_load", side_effect=OSError(f"cannot create {secret}")):
        code, out, err = _run(["seed", "--root", str(ROOT), "--out", str(tmp_path / "s")])
    assert code == 4
    assert "OSError" in err
    assert "secret_dir" not in err
    assert "cannot create" not in err
