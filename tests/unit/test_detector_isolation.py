"""Static detector isolation guard (Requirements 6.14, 11.11, design "Detector-import guard").

Every module under ``src/opsmem/detector`` (once that package exists) must not
import ``opsmem.simulator`` or ``opsmem.fixtures`` and must not reference a
path under ``fixtures/m1/private``. While ``src/opsmem/detector`` is absent
(throughout M1) the real check passes vacuously; the negative self-tests prove
the scanner can fail.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "src"
DETECTOR_DIR = SRC_ROOT / "opsmem" / "detector"
REPOSITORY_DIR = SRC_ROOT / "opsmem" / "repository"

FORBIDDEN_MODULES = ("opsmem.simulator", "opsmem.fixtures")
# Detector allowlist (assumption A13): stdlib plus these opsmem packages only.
# This also rejects opsmem.evaluation, opsmem.contracts and opsmem.gateway.
DETECTOR_ALLOWED_PREFIXES = ("opsmem.domain", "opsmem.repository", "opsmem.detector")
PRIVATE_PATH_MARKERS = (
    "fixtures/m1/private",
    "fixtures\\m1\\private",
    "m1/private",
    "m1\\private",
    "labels.json",
    "id_map",
    "expectation.json",
    "cx_map",
)
# Detector code receives observations through the request and never reads files.
FIXTURE_PATH_MARKERS = ("fixtures/", "fixtures\\")
FILE_READ_ATTRS = frozenset({"open", "read_text", "read_bytes"})


def _module_parts(src_root: Path, path: Path) -> list[str]:
    parts = list(path.relative_to(src_root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return parts


def _is_forbidden(dotted: str) -> bool:
    return any(dotted == m or dotted.startswith(m + ".") for m in FORBIDDEN_MODULES)


def _is_allowed(dotted: str) -> bool:
    if dotted.split(".")[0] in sys.stdlib_module_names:
        return True
    return any(dotted == p or dotted.startswith(p + ".") for p in DETECTOR_ALLOWED_PREFIXES)


def _scan(pkg_dir: Path, src_root: Path, *, detector: bool) -> list[str]:
    """Scan one package. ``detector`` selects the allowlist and no-file-read rules."""
    if not pkg_dir.is_dir():
        return []
    markers = PRIVATE_PATH_MARKERS + (FIXTURE_PATH_MARKERS if detector else ())
    violations: list[str] = []
    for path in sorted(pkg_dir.rglob("*.py")):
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
                targets = [f"{mod}.{a.name}" for a in node.names]
                if mod not in ("opsmem", ""):
                    targets.append(mod)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(m in node.value for m in markers):
                    violations.append(f"{path}:{node.lineno}: private path reference {node.value!r}")
            elif detector and isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
                if name in FILE_READ_ATTRS:
                    violations.append(f"{path}:{node.lineno}: file access {name}()")
            for t in targets:
                bad = (not _is_allowed(t)) if detector else _is_forbidden(t)
                if bad:
                    violations.append(f"{path}:{node.lineno}: forbidden import {t}")
                    break
    return violations


def scan_detector_package(detector_dir: Path, src_root: Path) -> list[str]:
    """Allowlisted imports only, no private or fixture paths, no file reads."""
    return _scan(detector_dir, src_root, detector=True)


def scan_repository_package(repository_dir: Path, src_root: Path) -> list[str]:
    """No simulator or fixtures imports and no private-path references.

    The repository loader legitimately opens files, so reads are not flagged here.
    """
    return _scan(repository_dir, src_root, detector=False)


def test_detector_package_has_no_forbidden_imports_or_private_paths():
    assert DETECTOR_DIR.is_dir(), "src/opsmem/detector must exist (M2)"
    assert scan_detector_package(DETECTOR_DIR, SRC_ROOT) == []


def test_repository_package_has_no_forbidden_imports_or_private_paths():
    assert REPOSITORY_DIR.is_dir(), "src/opsmem/repository must exist (M2)"
    assert scan_repository_package(REPOSITORY_DIR, SRC_ROOT) == []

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

def test_self_test_flags_evaluation_contracts_gateway_imports(tmp_path):
    for source in (
        "import opsmem.evaluation\n",
        "from opsmem.evaluation import metrics\n",
        "from opsmem.contracts import Contract\n",
        "from opsmem import gateway\n",
        "from .. import evaluation\n",
    ):
        det, src = _make_detector(tmp_path, source)
        assert scan_detector_package(det, src), source


def test_self_test_flags_third_party_import_in_detector(tmp_path):
    det, src = _make_detector(tmp_path, "import relate\n")
    assert scan_detector_package(det, src)


def test_self_test_allows_domain_repository_and_own_imports(tmp_path):
    det, src = _make_detector(
        tmp_path,
        "from opsmem import domain\nfrom opsmem.repository.store import OpsMemRepository\n"
        "from opsmem.detector.config import X\nfrom . import mod2\nimport math\n",
    )
    assert scan_detector_package(det, src) == []


def test_self_test_flags_extra_private_markers(tmp_path):
    for marker in ("labels.json", "id_map", "expectation.json", "cx_map"):
        det, src = _make_detector(tmp_path, f'P = "{marker}"\n')
        assert scan_detector_package(det, src), marker


def test_self_test_flags_detector_file_reads_and_fixture_paths(tmp_path):
    for source in (
        'f = open("x.json")\n',
        "from pathlib import Path\nPath('x').read_text()\n",
        "import io\nio.open('x')\n",
        'P = "fixtures/m1/history/h.json"\n',
    ):
        det, src = _make_detector(tmp_path, source)
        assert scan_detector_package(det, src), source


def _make_repository(tmp_path: Path, source: str) -> tuple[Path, Path]:
    src = tmp_path / "src"
    repo = src / "opsmem" / "repository"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "__init__.py").write_text("", encoding="utf-8")
    (repo / "mod.py").write_text(source, encoding="utf-8")
    return repo, src


def test_self_test_repository_absent_and_clean_pass(tmp_path):
    assert scan_repository_package(tmp_path / "nope", tmp_path) == []
    repo, src = _make_repository(
        tmp_path, "import relate\nfrom opsmem.domain import Outcome\nwith open('x') as f: pass\n"
    )
    assert scan_repository_package(repo, src) == []


def test_self_test_repository_flags_forbidden_imports(tmp_path):
    for source in (
        "from opsmem.simulator import oracle\n",
        "import opsmem.fixtures.generator\n",
        "from opsmem import fixtures\n",
        "from .. import simulator\n",
    ):
        repo, src = _make_repository(tmp_path, source)
        assert scan_repository_package(repo, src), source


def test_self_test_repository_flags_private_path(tmp_path):
    for literal in ("fixtures/m1/private/t1/labels.json", "id_map", "cx_map"):
        repo, src = _make_repository(tmp_path, f'P = "{literal}"\n')
        assert scan_repository_package(repo, src), literal
