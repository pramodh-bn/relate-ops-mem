"""M6 packaging checks: pyproject.toml, LICENSE, entry point (no network, no install)."""

from __future__ import annotations

import importlib
import io
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = ROOT / "pyproject.toml"


def _load() -> dict:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))


def _pins(lines: list[str]) -> set[str]:
    return {x.strip() for x in lines if x.strip() and not x.strip().startswith("#")}


def test_project_table() -> None:
    data = _load()
    bs = data["build-system"]
    assert bs["build-backend"] == "setuptools.build_meta"
    assert "setuptools>=77" in bs["requires"]
    proj = data["project"]
    assert proj["name"] == "opsmem"
    assert proj["version"] == "0.1.0"
    assert proj["description"]
    assert proj["requires-python"] == ">=3.12,<3.13"
    assert proj["license"] == "MIT"
    assert proj["license-files"] == ["LICENSE"]
    assert proj["dependencies"] == ["relate-db==1.5.0"]
    assert proj["optional-dependencies"]["dev"] == [
        "pytest==9.2.0",
        "hypothesis==6.155.7",
        "jsonschema==4.26.0",
    ]
    assert proj["scripts"] == {"opsmem": "opsmem.cli.main:main"}
    st = data["tool"]["setuptools"]
    assert st["packages"]["find"] == {"where": ["src"], "include": ["opsmem*"]}
    assert st["package-data"] == {"opsmem.fixtures": ["schemas/*.json"]}


def test_pins_equal_requirements_dev() -> None:
    proj = _load()["project"]
    declared = _pins(proj["dependencies"]) | _pins(proj["optional-dependencies"]["dev"])
    req = _pins((ROOT / "requirements-dev.txt").read_text(encoding="utf-8").splitlines())
    assert declared == req


def test_pytest_table_unchanged() -> None:
    head = subprocess.run(
        ["git", "show", "HEAD:pyproject.toml"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout
    head_table = tomllib.loads(head)["tool"]["pytest"]["ini_options"]
    now_table = _load()["tool"]["pytest"]["ini_options"]
    assert now_table == head_table
    assert now_table == {"pythonpath": ["src"], "testpaths": ["tests"]}


def test_entry_point_resolves() -> None:
    target = _load()["project"]["scripts"]["opsmem"]
    module_name, _, attr = target.partition(":")
    func = getattr(importlib.import_module(module_name), attr)
    assert callable(func)
    buf = io.StringIO()
    assert func(["--help"], stdout=buf) == 0
    text = " ".join(buf.getvalue().split()).lower()
    assert "advisory" in text
    assert "grants no authorization" in text


def test_usage_error_exit_code() -> None:
    from opsmem.cli.main import main

    err = io.StringIO()
    out = io.StringIO()
    assert main(["demo", "--nope"], stdout=out, stderr=err) == 2
    error_lines = [ln for ln in err.getvalue().splitlines() if ln.startswith("error:")]
    assert len(error_lines) == 1


def test_fixtures_not_package_data() -> None:
    data = _load()["tool"]["setuptools"]
    assert list(data["package-data"]) == ["opsmem.fixtures"]
    for patterns in data["package-data"].values():
        for pat in patterns:
            assert not re.search(r"(^|/)fixtures(/|$)", pat)
            assert pat.startswith("schemas/")
    assert "include-package-data" not in data or data["include-package-data"] is False


def test_license_file_and_field() -> None:
    lines = (ROOT / "LICENSE").read_text(encoding="utf-8").splitlines()
    assert lines[0].strip() == "MIT License"
    assert "Copyright (c) 2026 Pramodh Nanjayya" in [ln.strip() for ln in lines]
    raw = PYPROJECT.read_text(encoding="utf-8")
    assert re.search(r'^license = "MIT"$', raw, re.M)
    assert re.search(r'^license-files = \["LICENSE"\]$', raw, re.M)
