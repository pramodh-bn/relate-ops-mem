"""M5 `evaluate` against the real committed results (Requirements 4.1, 4.2, 4.5, 4.7, 4.9, 4.10, 8.2)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from opsmem.cli import cmd_evaluate as ev
from opsmem.cli.common import CATALOG_REL
from opsmem.cli.main import main
from opsmem.gateway.render import find_forbidden

ROOT = Path(__file__).resolve().parents[2]


def run_main(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(argv, out, err)
    return code, out.getvalue(), err.getvalue()


def hash_results() -> dict[str, str]:
    base = ROOT / "results"
    return {
        p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(base.rglob("*"))
        if p.is_file()
    }


def test_text_output_shows_committed_numbers() -> None:
    before = hash_results()
    code, out, err = run_main(["evaluate", "--root", str(ROOT)])
    assert (code, err) == (0, "")
    assert "Official M3 gate outcome: NARROW." in out
    assert "  incremental harm recall: 809/931\n" in out
    assert "  drift warnings on no-harm states: 128/204\n" in out
    assert "  C-prime mismatches: 0/2400\n" in out
    assert "M4 replay (4 states)" in out
    r1, r2 = out.split("revision 1:")[1].split("revision 2:")
    assert "  rejected harmful: 0/2\n" in r1 and "  remaining misses: 2/2\n" in r1
    assert "  rejected harmful: 2/2\n" in r2 and "  remaining misses: 0/2\n" in r2
    assert "Descriptive conditions (not official):" in out
    assert find_forbidden(out) == []
    assert hash_results() == before


def test_json_output_shows_committed_numbers() -> None:
    code, out, err = run_main(["evaluate", "--root", str(ROOT), "--json"])
    assert (code, err) == (0, "")
    doc = json.loads(out)
    assert doc["command"] == "evaluate"
    assert doc["m3"]["official_outcome"] == "NARROW"
    rows = {r["label"]: (r["numerator"], r["denominator"]) for r in doc["m3"]["rows"]}
    assert rows["incremental harm recall"] == (809, 931)
    assert rows["drift warnings on no-harm states"] == (128, 204)
    assert rows["C-prime mismatches"] == (0, 2400)
    r1 = {r["label"]: (r["numerator"], r["denominator"]) for r in doc["m4"]["revisions"]["r1"]}
    r2 = {r["label"]: (r["numerator"], r["denominator"]) for r in doc["m4"]["revisions"]["r2"]}
    assert r1["rejected harmful"] == (0, 2) and r1["remaining misses"] == (2, 2)
    assert r2["rejected harmful"] == (2, 2) and r2["remaining misses"] == (0, 2)
    assert find_forbidden(out) == []


def test_results_directory_unchanged_and_evaluation_not_loaded() -> None:
    before = hash_results()
    prog = (
        "import sys, io\n"
        "from opsmem.cli.main import main\n"
        "buf = io.StringIO()\n"
        "code = main(['evaluate'], buf, io.StringIO())\n"
        "print(code)\n"
        "print('\\n'.join(sorted(m for m in sys.modules if m.startswith('opsmem.evaluation'))))\n"
    )
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    proc = subprocess.run(
        [sys.executable, "-c", prog], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60
    )
    assert proc.returncode == 0, proc.stderr
    lines = [ln for ln in proc.stdout.splitlines() if ln]
    assert lines[0] == "0"
    assert lines[1:] == [], f"opsmem.evaluation modules loaded: {lines[1:]}"
    assert hash_results() == before


def _copy_root(dst: Path) -> None:
    for rel in (ev.M3_REL, ev.M4_REL, CATALOG_REL):
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dst / rel)


def test_malformed_copy_exits_4(tmp_path: Path) -> None:
    _copy_root(tmp_path)
    p = tmp_path / ev.M3_REL
    doc = json.loads(p.read_text(encoding="utf-8"))
    del doc["conditions"]["main"]["inputs"]["recall_den"]
    p.write_text(json.dumps(doc), encoding="utf-8")
    for extra in ([], ["--json"]):
        code, out, err = run_main(["evaluate", "--root", str(tmp_path), *extra])
        assert code == 4 and out == "" and err.startswith("error:")


def test_unmodified_copy_matches_real_output(tmp_path: Path) -> None:
    _copy_root(tmp_path)
    assert run_main(["evaluate", "--root", str(tmp_path)]) == run_main(["evaluate", "--root", str(ROOT)])


def test_invalid_experiment_exits_3(tmp_path: Path) -> None:
    _copy_root(tmp_path)
    p = tmp_path / ev.M4_REL
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["valid"] = False
    p.write_text(json.dumps(doc), encoding="utf-8")
    code, out, _ = run_main(["evaluate", "--root", str(tmp_path)])
    assert code == 3 and "replay valid: no" in out
