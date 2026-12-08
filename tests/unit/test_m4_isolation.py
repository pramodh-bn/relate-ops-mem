"""M4 static isolation guards (Requirements 1.1 to 1.5, 14.4).

- ``contracts`` and ``gateway`` import nothing from ``opsmem.evaluation``,
  ``opsmem.simulator`` or ``opsmem.fixtures``.
- ``repository`` and ``detector`` import nothing from ``opsmem.contracts`` or
  ``opsmem.gateway``.
- None of the four packages references a private path or label/id-map name.

``tests/unit/test_detector_isolation.py`` stays unmodified and keeps guarding
the detector allowlist; this file adds the M4 rules. Negative self-tests prove
each rule can fail.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"
PKG_ROOT = SRC_ROOT / "opsmem"

HIGH_LEVEL_FORBIDDEN = ("opsmem.evaluation", "opsmem.simulator", "opsmem.fixtures")
LOW_LEVEL_FORBIDDEN = ("opsmem.contracts", "opsmem.gateway")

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

# package name -> forbidden module prefixes
RULES: dict[str, tuple[str, ...]] = {
    "contracts": HIGH_LEVEL_FORBIDDEN,
    "gateway": HIGH_LEVEL_FORBIDDEN,
    "repository": LOW_LEVEL_FORBIDDEN,
    "detector": LOW_LEVEL_FORBIDDEN,
}


def _hit(dotted: str, forbidden: tuple[str, ...]) -> bool:
    return any(dotted == m or dotted.startswith(m + ".") for m in forbidden)


def scan(pkg_dir: Path, src_root: Path, forbidden: tuple[str, ...]) -> list[str]:
    """Return violations: forbidden imports and private-marker string constants/names."""
    if not pkg_dir.is_dir():
        return []
    violations: list[str] = []
    for path in sorted(pkg_dir.rglob("*.py")):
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
            elif isinstance(node, ast.Name) and any(m in node.id for m in PRIVATE_MARKERS):
                violations.append(f"{path}:{node.lineno}: private name {node.id}")
            elif isinstance(node, ast.arg) and any(m in node.arg for m in PRIVATE_MARKERS):
                violations.append(f"{path}:{node.lineno}: private argument {node.arg}")
            elif isinstance(node, ast.Attribute) and any(m in node.attr for m in PRIVATE_MARKERS):
                violations.append(f"{path}:{node.lineno}: private attribute {node.attr}")
            for t in targets:
                if _hit(t, forbidden):
                    violations.append(f"{path}:{node.lineno}: forbidden import {t}")
                    break
    return violations


def test_real_packages_exist_and_are_clean():
    for name, forbidden in RULES.items():
        pkg = PKG_ROOT / name
        assert pkg.is_dir(), f"src/opsmem/{name} must exist"
        assert scan(pkg, SRC_ROOT, forbidden) == [], name


# ---------------------------------------------------------------- self-tests


def _make(tmp_path: Path, pkg: str, source: str) -> tuple[Path, Path]:
    src = tmp_path / "src"
    d = src / "opsmem" / pkg
    d.mkdir(parents=True, exist_ok=True)
    (d / "__init__.py").write_text("", encoding="utf-8")
    (d / "mod.py").write_text(source, encoding="utf-8")
    return d, src


def test_self_test_absent_and_clean_pass(tmp_path):
    assert scan(tmp_path / "nope", tmp_path, HIGH_LEVEL_FORBIDDEN) == []
    d, src = _make(tmp_path, "gateway", "import json\nfrom opsmem.domain import X\nfrom opsmem.contracts import Y\nfrom . import snapshot\n")
    assert scan(d, src, RULES["gateway"]) == []
    d, src = _make(tmp_path, "repository", "from opsmem.domain import X\nimport relate\n")
    assert scan(d, src, RULES["repository"]) == []


def test_self_test_contracts_and_gateway_flag_high_level_imports(tmp_path):
    for pkg in ("contracts", "gateway"):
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
            "from .. import evaluation\n",
            "from ..simulator import oracle\n",
            "from ..fixtures.gen import make\n",
        ):
            d, src = _make(tmp_path, pkg, source)
            assert scan(d, src, RULES[pkg]), (pkg, source)


def test_self_test_repository_and_detector_flag_contracts_gateway(tmp_path):
    for pkg in ("repository", "detector"):
        for source in (
            "import opsmem.contracts\n",
            "from opsmem.contracts.types import ContractRevision\n",
            "from opsmem import contracts\n",
            "import opsmem.gateway.assess\n",
            "from opsmem import gateway\n",
            "from .. import gateway\n",
            "from ..contracts import io\n",
        ):
            d, src = _make(tmp_path, pkg, source)
            assert scan(d, src, RULES[pkg]), (pkg, source)


def test_self_test_all_four_packages_flag_private_markers(tmp_path):
    literals = (
        "fixtures/m1/private/t4101/labels.json",
        "fixtures/m4/private/demo_labels.json",
        "fixtures\\\\m4\\\\private",
        "labels.json",
        "id_map",
        "expectation.json",
        "cx_map",
        "true_topology",
    )
    for pkg, forbidden in RULES.items():
        for lit in literals:
            d, src = _make(tmp_path, pkg, f'P = "{lit}"\n')
            assert scan(d, src, forbidden), (pkg, lit)
        for source in ("id_map = 1\n", "x.true_topology\n", "def f(cx_map): pass\n"):
            d, src = _make(tmp_path, pkg, source)
            assert scan(d, src, forbidden), (pkg, source)


def test_self_test_marker_in_docstring_is_flagged(tmp_path):
    d, src = _make(tmp_path, "gateway", '"""Reads labels.json."""\n')
    assert scan(d, src, RULES["gateway"])


def test_self_test_nested_module_is_scanned(tmp_path):
    d, src = _make(tmp_path, "contracts", "")
    sub = d / "sub"
    sub.mkdir()
    (sub / "deep.py").write_text("import opsmem.simulator\n", encoding="utf-8")
    assert scan(d, src, RULES["contracts"])
