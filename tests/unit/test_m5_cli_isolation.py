"""M5 static isolation guard for the CLI package (Requirements 1.2, 1.3, 1.4, 11.5).

``src/opsmem/cli`` and ``src/opsmem/__main__.py`` import nothing from
``opsmem.evaluation``, ``opsmem.simulator``, ``opsmem.fixtures`` or
``opsmem.domain`` and reference no private path or label/id-map name.

The marker tuple is copied from ``tests/unit/test_m4_isolation.py`` (which stays
unmodified); a test checks that the copy has not drifted from it. Negative
self-tests prove every rule can fail.
"""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"
PKG_ROOT = SRC_ROOT / "opsmem"

CLI_FORBIDDEN = (
    "opsmem.evaluation",
    "opsmem.simulator",
    "opsmem.fixtures",
    "opsmem.domain",
)

# Copied from tests/unit/test_m4_isolation.py.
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


def _hit(dotted: str, forbidden: tuple[str, ...]) -> bool:
    return any(dotted == m or dotted.startswith(m + ".") for m in forbidden)


DYNAMIC_IMPORTERS = ("import_module", "__import__")


def _call_name(func: ast.expr) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def scan_files(paths: list[Path], src_root: Path, forbidden: tuple[str, ...]) -> list[str]:
    """Return violations: forbidden imports and private-marker constants/names."""
    violations: list[str] = []
    for path in sorted(paths):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        parts = list(path.relative_to(src_root).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
            package = parts
        else:
            package = parts[:-1]
        for node in ast.walk(tree):
            targets: list[str] = []
            if isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    base = package[: len(package) - (node.level - 1)]
                    mod = ".".join(base + ([node.module] if node.module else []))
                else:
                    mod = node.module or ""
                targets = [f"{mod}.{a.name}" for a in node.names]
                if mod:
                    targets.append(mod)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(m in node.value for m in PRIVATE_MARKERS):
                    violations.append(f"{path}:{node.lineno}: private reference {node.value!r}")
                # Codex review F5: a string that names a forbidden module is flagged
                # (it is what importlib.import_module / __import__ would receive).
                if _hit(node.value.strip(), forbidden):
                    violations.append(f"{path}:{node.lineno}: forbidden module name {node.value!r}")
            elif isinstance(node, ast.Name) and any(m in node.id for m in PRIVATE_MARKERS):
                violations.append(f"{path}:{node.lineno}: private name {node.id}")
            elif isinstance(node, ast.arg) and any(m in node.arg for m in PRIVATE_MARKERS):
                violations.append(f"{path}:{node.lineno}: private argument {node.arg}")
            elif isinstance(node, ast.Attribute) and any(m in node.attr for m in PRIVATE_MARKERS):
                violations.append(f"{path}:{node.lineno}: private attribute {node.attr}")
            if isinstance(node, ast.Call) and _call_name(node.func) in DYNAMIC_IMPORTERS:
                # shortcut: a dynamic import whose argument is a literal is judged by the
                # constant rule above; a computed argument cannot be checked, so it is flagged.
                if not (node.args and isinstance(node.args[0], ast.Constant)):
                    violations.append(f"{path}:{node.lineno}: dynamic import with a computed name")
            for t in targets:
                if _hit(t, forbidden):
                    violations.append(f"{path}:{node.lineno}: forbidden import {t}")
                    break
    return violations


def cli_files(src_root: Path) -> list[Path]:
    files = sorted((src_root / "opsmem" / "cli").rglob("*.py"))
    main = src_root / "opsmem" / "__main__.py"
    if main.is_file():
        files.append(main)
    return files


def test_real_cli_package_and_entry_point_exist_and_are_clean():
    assert (PKG_ROOT / "cli").is_dir()
    assert (PKG_ROOT / "__main__.py").is_file()
    files = cli_files(SRC_ROOT)
    assert len(files) >= 2
    assert scan_files(files, SRC_ROOT, CLI_FORBIDDEN) == []


def test_marker_tuple_matches_m4_isolation_test():
    spec = importlib.util.spec_from_file_location(
        "_m4_isolation_copy", REPO_ROOT / "tests" / "unit" / "test_m4_isolation.py"
    )
    assert spec is not None and spec.loader is not None
    m4 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m4)
    assert PRIVATE_MARKERS == m4.PRIVATE_MARKERS
    assert set(m4.HIGH_LEVEL_FORBIDDEN) <= set(CLI_FORBIDDEN)


# ---------------------------------------------------------------- self-tests


def _make(tmp_path: Path, source: str, name: str = "mod.py") -> tuple[list[Path], Path]:
    src = tmp_path / "src"
    d = src / "opsmem" / "cli"
    d.mkdir(parents=True, exist_ok=True)
    (d / "__init__.py").write_text("", encoding="utf-8")
    (d / name).write_text(source, encoding="utf-8")
    return cli_files(src), src


def test_self_test_clean_sources_pass(tmp_path):
    files, src = _make(
        tmp_path,
        "import json\nfrom opsmem.gateway.demo import x\nfrom opsmem.repository.store import R\nfrom . import common\n",
    )
    assert scan_files(files, src, CLI_FORBIDDEN) == []


def test_self_test_forbidden_imports_are_flagged(tmp_path):
    for source in (
        "import opsmem.evaluation\n",
        "from opsmem.evaluation import metrics\n",
        "from opsmem import evaluation\n",
        "import opsmem.simulator.oracle\n",
        "from opsmem.simulator import Oracle\n",
        "from opsmem import simulator\n",
        "import opsmem.fixtures.generator\n",
        "from opsmem.fixtures import io\n",
        "from opsmem import fixtures\n",
        "import opsmem.domain\n",
        "from opsmem.domain import Procedure\n",
        "from opsmem import domain\n",
        "from .. import evaluation\n",
        "from ..simulator import oracle\n",
        "from ..domain.types import T\n",
    ):
        files, src = _make(tmp_path, source)
        assert scan_files(files, src, CLI_FORBIDDEN), source


def test_self_test_private_markers_are_flagged(tmp_path):
    for lit in (
        "fixtures/m1/private/t4101/labels.json",
        "fixtures/m4/private/demo_labels.json",
        "fixtures\\\\m4\\\\private",
        "labels.json",
        "id_map",
        "expectation.json",
        "cx_map",
        "true_topology",
    ):
        files, src = _make(tmp_path, f'P = "{lit}"\n')
        assert scan_files(files, src, CLI_FORBIDDEN), lit
    for source in ("id_map = 1\n", "x.true_topology\n", "def f(cx_map): pass\n", '"""Reads labels.json."""\n'):
        files, src = _make(tmp_path, source)
        assert scan_files(files, src, CLI_FORBIDDEN), source


def test_self_test_nested_module_and_entry_point_are_scanned(tmp_path):
    files, src = _make(tmp_path, "")
    sub = src / "opsmem" / "cli" / "sub"
    sub.mkdir()
    (sub / "deep.py").write_text("import opsmem.simulator\n", encoding="utf-8")
    assert scan_files(cli_files(src), src, CLI_FORBIDDEN)

    files, src = _make(tmp_path / "b", "")
    (src / "opsmem" / "__main__.py").write_text("from opsmem.evaluation import x\n", encoding="utf-8")
    assert scan_files(cli_files(src), src, CLI_FORBIDDEN)


def test_self_test_dynamic_imports_of_forbidden_modules_are_flagged(tmp_path):
    for source in (
        'import importlib\nimportlib.import_module("opsmem.evaluation.labels")\n',
        'from importlib import import_module\nimport_module("opsmem.simulator")\n',
        '__import__("opsmem.fixtures.generator")\n',
        'import importlib as il\nil.import_module("opsmem.domain")\n',
        'NAME = "opsmem.evaluation"\n',
        'import importlib\nimportlib.import_module(name)\n',
        'import importlib\nimportlib.import_module("opsmem." + part)\n',
    ):
        files, src = _make(tmp_path, source)
        assert scan_files(files, src, CLI_FORBIDDEN), source


def test_self_test_dynamic_import_of_allowed_module_is_clean(tmp_path):
    files, src = _make(
        tmp_path, 'import importlib\nimportlib.import_module("opsmem.gateway.demo")\n'
    )
    assert scan_files(files, src, CLI_FORBIDDEN) == []
