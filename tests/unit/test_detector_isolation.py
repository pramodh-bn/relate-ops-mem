"""Static detector isolation guard (Requirements 6.14, 11.11, design "Detector-import guard").

Every module under ``src/opsmem/detector`` (once that package exists) must not
import ``opsmem.simulator`` or ``opsmem.fixtures`` and must not reference a
path under ``fixtures/m1/private``. While ``src/opsmem/detector`` is absent
(throughout M1) the real check passes vacuously; the negative self-tests prove
the scanner can fail.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"
DETECTOR_DIR = SRC_ROOT / "opsmem" / "detector"

FORBIDDEN_MODULES = ("opsmem.simulator", "opsmem.fixtures")
PRIVATE_PATH_MARKERS = ("fixtures/m1/private", "fixtures\\m1\\private", "m1/private", "m1\\private")


def _module_parts(src_root: Path, path: Path) -> list[str]:
    parts = list(path.relative_to(src_root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return parts


def _is_forbidden(dotted: str) -> bool:
    return any(dotted == m or dotted.startswith(m + ".") for m in FORBIDDEN_MODULES)


def scan_detector_package(detector_dir: Path, src_root: Path) -> list[str]:
    """Return one violation string per forbidden import or private-path reference."""
    if not detector_dir.is_dir():
        return []
    violations: list[str] = []
    for path in sorted(detector_dir.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        parts = _module_parts(src_root, path)
        package = parts if path.name == "__init__.py" else parts[:-1]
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
                targets = [mod] + [f"{mod}.{a.name}" for a in node.names]
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(m in node.value for m in PRIVATE_PATH_MARKERS):
                    violations.append(f"{path}:{node.lineno}: private path reference {node.value!r}")
            for t in targets:
                if _is_forbidden(t):
                    violations.append(f"{path}:{node.lineno}: forbidden import {t}")
                    break
    return violations


def test_detector_package_has_no_forbidden_imports_or_private_paths():
    # Vacuously true while src/opsmem/detector does not exist.
    assert scan_detector_package(DETECTOR_DIR, SRC_ROOT) == []


def _make_detector(tmp_path: Path, source: str) -> tuple[Path, Path]:
    src = tmp_path / "src"
    det = src / "opsmem" / "detector"
    det.mkdir(parents=True, exist_ok=True)
    (det / "__init__.py").write_text("", encoding="utf-8")
    (det / "mod.py").write_text(source, encoding="utf-8")
    return det, src


def test_self_test_absent_package_passes(tmp_path):
    assert scan_detector_package(tmp_path / "nope", tmp_path) == []


def test_self_test_clean_detector_passes(tmp_path):
    det, src = _make_detector(tmp_path, "import json\nfrom opsmem.domain import Outcome\n")
    assert scan_detector_package(det, src) == []


def test_self_test_flags_simulator_import(tmp_path):
    det, src = _make_detector(tmp_path, "from opsmem.simulator.oracle import Oracle\n")
    assert scan_detector_package(det, src)


def test_self_test_flags_fixtures_import_forms(tmp_path):
    for source in (
        "import opsmem.fixtures.generator\n",
        "from opsmem import fixtures\n",
        "from .. import simulator\n",
        "from ..fixtures import io\n",
    ):
        det, src = _make_detector(tmp_path, source)
        assert scan_detector_package(det, src), source


def test_self_test_flags_private_path_reference(tmp_path):
    det, src = _make_detector(tmp_path, 'P = "fixtures/m1/private/t4101/labels.json"\n')
    assert scan_detector_package(det, src)
