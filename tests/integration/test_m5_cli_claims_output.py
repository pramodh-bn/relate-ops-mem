"""M5 task 10.2 (integration): claim discipline of every command's output.

Feature: m5-cli-demo.
Validates: Requirements 2.10, 8.2, 8.5, 11.2
Runs on the committed bundle (default catalog) and on a seeded Demo_Store in tmp_path.
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

import pytest

from opsmem.cli.main import main
from opsmem.gateway.render import find_forbidden
from opsmem.gateway.types import CLAIM_NOTICE

ROOT = Path(__file__).resolve().parents[2]
PV = "t4101-procedure_1-v1"
STATES = ROOT / "fixtures" / "m5" / "demo_bundle" / "t4101"
ELIGIBLE_STATE = ROOT / "fixtures" / "m4" / "demo" / "states" / "familiar_success.json"
SEPARATE_AUTH = "A separate normal authorization is still required. Familiarity grants none."

OWNER_WORDS = re.compile(
    r"\b(" + "sa" + "fe|appro" + "ved|authori" + "zed|guaran" + "tee[ds]?" + r")\b", re.I
)


def cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(list(argv), stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def store(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("m5claims") / "store"
    code, _, err = cli("seed", "--out", str(path), "--root", str(ROOT))
    assert code == 0, err
    return path


def _commands(store: Path) -> dict[str, list[str]]:
    root = ["--root", str(ROOT)]
    return {
        "demo": ["demo", *root],
        "evaluate": ["evaluate", *root],
        "seed": ["seed", *root, "--out", str(store.parent / "seed_claims_out")],
        "inspect": ["inspect", "--store", str(store), "--procedure-version", PV],
        "check": [
            "check", "--store", str(store), "--state", str(ELIGIBLE_STATE),
            "--procedure-version", PV, "--contract-revision", "2",
        ],
    }


def _assert_clean(text: str) -> None:
    assert find_forbidden(text) == []
    assert OWNER_WORDS.findall(text) == []


@pytest.mark.parametrize("name", ["demo", "evaluate", "seed", "inspect", "check"])
def test_text_output_clean_and_starts_with_notice(store, name, tmp_path):
    argv = _commands(store)[name]
    if name == "seed":
        argv = ["seed", "--root", str(ROOT), "--out", str(tmp_path / "s")]
    code, out, err = cli(*argv)
    assert code == 0, err
    assert out.startswith(CLAIM_NOTICE)
    _assert_clean(out)


@pytest.mark.parametrize("name", ["demo", "evaluate", "seed", "inspect", "check"])
def test_json_output_clean_and_carries_notice(store, name, tmp_path):
    argv = _commands(store)[name]
    if name == "seed":
        argv = ["seed", "--root", str(ROOT), "--out", str(tmp_path / "s")]
    code, out, err = cli(*argv, "--json")
    assert code == 0, err
    doc = json.loads(out)
    assert doc["claim_notice"] == CLAIM_NOTICE and doc["command"] == name
    _assert_clean(out)


def test_check_eligible_text_has_separate_authorization_sentence(store):
    code, out, err = cli(*_commands(store)["check"])
    assert code == 0, err
    assert "ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION" in out
    assert SEPARATE_AUTH in " ".join(out.split())


def test_check_eligible_json_names_disposition(store):
    code, out, _ = cli(*_commands(store)["check"], "--json")
    assert code == 0
    assert "ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION" in out
    _assert_clean(out)


def test_demo_eligible_runs_carry_separate_authorization_sentence():
    code, out, err = cli("demo", "--root", str(ROOT), "--scenario", "familiar_success")
    assert code == 0, err
    assert out.startswith(CLAIM_NOTICE)
    assert "ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION" in out
    assert SEPARATE_AUTH in " ".join(out.split())


def test_demo_text_every_eligible_run_has_sentence():
    code, out, _ = cli("demo", "--root", str(ROOT))
    assert code == 0
    eligible = out.count("actual ELIGIBLE")
    assert eligible >= 1
    assert " ".join(out.split()).count(SEPARATE_AUTH) >= eligible
