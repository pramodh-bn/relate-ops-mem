"""Codex review F5 (optional part): the dynamic-import and module-name rule on gateway and contracts.

Reuses the scanner from tests/unit/test_m5_cli_isolation.py (loaded by path, that file is
not modified) over the production gateway and contracts packages.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"

_spec = importlib.util.spec_from_file_location(
    "_m5_isolation_scanner", REPO_ROOT / "tests" / "unit" / "test_m5_cli_isolation.py"
)
assert _spec is not None and _spec.loader is not None
_scanner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_scanner)


def test_gateway_and_contracts_have_no_forbidden_import_or_dynamic_import():
    files = []
    for pkg in ("gateway", "contracts"):
        files += sorted((SRC_ROOT / "opsmem" / pkg).rglob("*.py"))
    assert len(files) >= 5
    assert _scanner.scan_files(files, SRC_ROOT, _scanner.CLI_FORBIDDEN) == []
