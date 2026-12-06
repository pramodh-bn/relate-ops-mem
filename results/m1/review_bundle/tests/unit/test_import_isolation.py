"""Static import isolation test for the Simulator and domain packages.

Requirements 3.1, 3.2, 3.3, 8.10: the Simulator (and the domain package it
uses) may import only the standard library and ``opsmem`` itself, and must not
import, directly or transitively, detector, contracts, repository, gateway,
evaluation, fixtures or ``relate``.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

FORBIDDEN_OPSMEM = frozenset(
    {"detector", "contracts", "repository", "gateway", "evaluation", "fixtures"}
)
FORBIDDEN_TOP_LEVEL = frozenset({"relate"})
ROOT_PACKAGE = "opsmem"
SCANNED_SUBPACKAGES = ("simulator", "domain")

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"


def _module_name(src_root: Path, path: Path) -> str:
    parts = list(path.relative_to(src_root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _module_file(src_root: Path, dotted: str) -> Path | None:
    base = src_root.joinpath(*dotted.split("."))
    if base.with_suffix(".py").is_file():
        return base.with_suffix(".py")
    if (base / "__init__.py").is_file():
        return base / "__init__.py"
    return None


def _imported_names(src_root: Path, path: Path) -> list[tuple[int, str]]:
    """Return (line, absolute dotted name) for every import in ``path``."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    module = _module_name(src_root, path)
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append((node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                pkg_parts = package.split(".") if package else []
                keep = len(pkg_parts) - (node.level - 1)
                if keep < 0:
                    found.append((node.lineno, "<beyond-top-level>"))
                    continue
                base_parts = pkg_parts[:keep]
                if node.module:
                    base_parts += node.module.split(".")
                base = ".".join(base_parts)
            else:
                base = node.module or ""
            found.append((node.lineno, base))
            for alias in node.names:  # `from pkg import submodule`
                if alias.name != "*":
                    found.append((node.lineno, f"{base}.{alias.name}"))
    return found


def _violation(name: str) -> str | None:
    parts = name.split(".")
    top = parts[0]
    if top in FORBIDDEN_TOP_LEVEL:
        return f"forbidden package '{top}'"
    if top == ROOT_PACKAGE:
        if len(parts) > 1 and parts[1] in FORBIDDEN_OPSMEM:
            return f"forbidden module 'opsmem.{parts[1]}'"
        return None
    if top in sys.stdlib_module_names:
        return None
    return f"non-stdlib third-party import '{top}'"


def find_violations(src_root: Path, scan_dirs: list[Path]) -> list[str]:
    """AST-walk ``scan_dirs`` and every opsmem module they transitively import."""
    pending = [p for d in scan_dirs for p in sorted(d.rglob("*.py"))]
    seen: set[Path] = set()
    violations: list[str] = []
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        for lineno, name in _imported_names(src_root, path):
            where = f"{path}:{lineno}"
            reason = _violation(name)
            if reason:
                violations.append(f"{where}: {reason} (import of '{name}')")
                continue
            if name.split(".")[0] != ROOT_PACKAGE:
                continue
            # Importing a.b.c also executes a/__init__.py and a/b/__init__.py.
            parts = name.split(".")
            for i in range(1, len(parts) + 1):
                target = _module_file(src_root, ".".join(parts[:i]))
                if target is not None and target not in seen:
                    pending.append(target)
    return violations


def test_simulator_and_domain_import_isolation() -> None:
    scan_dirs = [SRC_ROOT / ROOT_PACKAGE / sub for sub in SCANNED_SUBPACKAGES]
    for d in scan_dirs:
        assert d.is_dir(), f"missing package directory {d}"
    scanned = {p.name for d in scan_dirs for p in d.rglob("*.py")}
    assert scanned, "scanned file set is empty"
    for required in ("oracle.py", "topology.py", "binding.py", "clock.py"):
        assert required in scanned, f"{required} not scanned: {sorted(scanned)}"
    violations = find_violations(SRC_ROOT, scan_dirs)
    assert not violations, "isolation violations:\n" + "\n".join(violations)


def test_checker_flags_forbidden_imports(tmp_path: Path) -> None:
    """Negative self-test: the checker must detect each kind of violation."""
    pkg = tmp_path / ROOT_PACKAGE
    sim = pkg / "simulator"
    sim.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (sim / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "detector").mkdir()
    (pkg / "detector" / "__init__.py").write_text("", encoding="utf-8")

    cases = {
        "abs_detector": "import opsmem.detector\n",
        "from_detector": "from opsmem.contracts import x\n",
        "from_pkg_submodule": "from opsmem import fixtures\n",
        "relative": "from .. import gateway\n",
        "relate": "import relate\n",
        "third_party": "import numpy\n",
    }
    for name, source in cases.items():
        (sim / "bad.py").write_text(source, encoding="utf-8")
        assert find_violations(tmp_path, [sim]), f"case {name} not flagged"

    # Transitive: clean-looking module imports a module that imports relate.
    (pkg / "helper.py").write_text("import relate\n", encoding="utf-8")
    (sim / "bad.py").write_text("from opsmem import helper\n", encoding="utf-8")
    assert find_violations(tmp_path, [sim]), "transitive violation not flagged"

    # Clean module passes.
    (sim / "bad.py").write_text(
        "import json\nfrom __future__ import annotations\nfrom . import bad2\n",
        encoding="utf-8",
    )
    (sim / "bad2.py").write_text("import dataclasses\n", encoding="utf-8")
    (pkg / "helper.py").write_text("import os\n", encoding="utf-8")
    # `from __future__` after other statements is a syntax error at compile time
    # only, not at ast.parse time, so this still parses.
    assert find_violations(tmp_path, [sim]) == []
