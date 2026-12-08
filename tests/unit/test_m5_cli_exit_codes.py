"""M5 CLI Property 2 (exit code mapping) and example tests for exit codes 0, 2, 3, 4, 5.

Property tests patch only the gateway-facing seam (the demo runner result and the
assessment object) so that the exit-code mapping is exercised through ``main``.
"""

from __future__ import annotations

import io
import json
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.cli import cmd_check, cmd_demo, cmd_seed
from opsmem.cli.main import main
from opsmem.gateway.types import CLAIM_NOTICE

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = settings(max_examples=100, deadline=None)

DISPOSITIONS = [
    "REJECT",
    "REVIEW",
    "ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION",
    "ADVISORY_REVIEW",
]


def run_main(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(argv, out, err)
    return code, out.getvalue(), err.getvalue()


# ---------------------------------------------------------------------------
# Property 2: Exit code mapping
# ---------------------------------------------------------------------------


def _fake_demo_results(flags: list[list[bool]], names: list[str]) -> list[dict]:
    results = []
    for i, run_flags in enumerate(flags):
        runs = []
        for j, ok in enumerate(run_flags):
            exp = names[(i + j) % 4]
            act = exp if ok else names[(i + j + 1) % 4]
            runs.append(
                {
                    "contract_revision": j + 1,
                    "expected_disposition_name": exp,
                    "actual_disposition_name": act,
                    "matches_expected": ok,
                    "text": CLAIM_NOTICE + "\n\nfake rendering\n",
                }
            )
        results.append({"scenario_id": f"s{i}", "statement": f"statement {i}", "runs": runs})
    return results


@SETTINGS
@given(
    flags=st.lists(st.lists(st.booleans(), min_size=1, max_size=3), min_size=1, max_size=5),
    as_json=st.booleans(),
)
def test_property_2_demo_exit_code_follows_matches(flags: list[list[bool]], as_json: bool) -> None:
    """Feature: m5-cli-demo, Property 2: Exit code mapping (demo result list).

    **Validates: Requirements 2.2, 2.5, 3.7**
    """
    results = _fake_demo_results(flags, DISPOSITIONS)
    argv = ["demo", "--root", str(ROOT)] + (["--json"] if as_json else [])
    with mock.patch.object(cmd_demo, "run_all", return_value=results):
        code, out, err = run_main(argv)
    expected = 0 if all(all(r) for r in flags) else 3
    assert code == expected
    assert err == ""
    assert out  # the result is printed even on exit 3
    if as_json:
        doc = json.loads(out)
        total = sum(len(r) for r in flags)
        assert doc["summary"]["runs"] == total
        assert doc["summary"]["matching_runs"] == sum(sum(r) for r in flags)


class _FakeRepo:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def counts(self):
        return {"n": 1}

    def has_procedure_version(self, pv):
        return True

    def contract_versions(self, pv):
        return [SimpleNamespace(revision=1, contract_version_id="cv1")]


@SETTINGS
@given(disposition=st.sampled_from(DISPOSITIONS), has_error=st.booleans(), as_json=st.booleans())
def test_property_2_check_exit_code_follows_error_not_disposition(
    disposition: str, has_error: bool, as_json: bool
) -> None:
    """Feature: m5-cli-demo, Property 2: Exit code mapping (assessment, any disposition).

    **Validates: Requirements 2.2, 2.5, 2.7**
    """
    assessment = SimpleNamespace(disposition=disposition, error="boom" if has_error else None)
    gateway = mock.Mock()
    gateway.return_value.assess.return_value = assessment
    argv = [
        "check", "--store", "S", "--state", "F", "--procedure-version", "pv", "--contract-revision", "1",
    ] + (["--json"] if as_json else [])
    with (
        mock.patch.object(cmd_check, "_read_state", return_value={"procedure_version_id": "pv"}),
        mock.patch.object(cmd_check, "request_from_state", return_value=object()),
        mock.patch.object(cmd_check, "_open_store", return_value=_FakeRepo()),
        mock.patch.object(cmd_check, "Gateway", gateway),
        mock.patch.object(cmd_check, "FamiliarityDetector", mock.Mock()),
        mock.patch.object(cmd_check, "render_text", return_value=f"{disposition}\n"),
        mock.patch.object(cmd_check, "to_dict", return_value={"disposition": disposition}),
    ):
        code, out, err = run_main(argv)
    assert code == (3 if has_error else 0)
    assert out and err == ""


# ---------------------------------------------------------------------------
# Example tests: exit codes 0, 2, 3, 4, 5 through main(argv, stdout, stderr)
# ---------------------------------------------------------------------------


def test_exit_0_demo_single_scenario() -> None:
    code, out, err = run_main(["demo", "--root", str(ROOT), "--scenario", "familiar_success"])
    assert code == 0, err
    assert out.startswith(CLAIM_NOTICE)
    assert err == ""


def test_exit_0_help() -> None:
    code, out, err = run_main(["--help"])
    assert (code, err) == (0, "")
    assert "advisory" in out.lower()


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["bogus"],
        ["demo", "--no-such-option"],
        ["check"],
        ["demo", "--root", str(ROOT), "--scenario", "no_such_scenario"],
        ["demo", "--revision", "notint"],
    ],
)
def test_exit_2_usage(argv: list[str]) -> None:
    code, out, err = run_main(argv)
    assert code == 2
    assert out == ""
    assert err.startswith("error: ") and err.count("\n") == 1


def test_exit_2_state_procedure_version_mismatch(tmp_path: Path) -> None:
    state = tmp_path / "s.json"
    state.write_text(json.dumps({"states": [{"procedure_version_id": "a"}]}), encoding="utf-8")
    code, out, err = run_main(
        ["check", "--store", str(tmp_path), "--state", str(state),
         "--procedure-version", "b", "--contract-revision", "1"]
    )
    assert code == 2 and out == "" and err.startswith("error: ")


def test_exit_3_demo_mismatch_still_prints_result() -> None:
    results = _fake_demo_results([[True, False]], DISPOSITIONS)
    with mock.patch.object(cmd_demo, "run_all", return_value=results):
        code, out, err = run_main(["demo", "--root", str(ROOT)])
    assert code == 3
    assert "matching runs: 1/2" in out
    assert err == ""


def test_exit_4_missing_state_file(tmp_path: Path) -> None:
    code, out, err = run_main(
        ["check", "--store", str(tmp_path), "--state", str(tmp_path / "nope.json"),
         "--procedure-version", "pv", "--contract-revision", "1"]
    )
    assert code == 4 and out == ""
    assert err.startswith("error: ") and err.count("\n") == 1


def test_exit_4_missing_store(tmp_path: Path) -> None:
    state = tmp_path / "s.json"
    state.write_text(json.dumps({"states": [{"procedure_version_id": "pv"}]}), encoding="utf-8")
    code, out, err = run_main(
        ["inspect", "--store", str(tmp_path / "no_store"), "--procedure-version", "pv"]
    )
    assert code == 4 and out == "" and err.startswith("error: ")


def test_exit_4_root_without_catalog(tmp_path: Path) -> None:
    code, out, err = run_main(["demo", "--root", str(tmp_path)])
    assert code == 4 and out == "" and err.startswith("error: ")


def test_exit_4_json_mode_keeps_stdout_empty(tmp_path: Path) -> None:
    code, out, err = run_main(["evaluate", "--root", str(tmp_path), "--json"])
    assert code == 4 and out == "" and err.startswith("error: ")


def test_exit_4_seed_existing_path_untouched(tmp_path: Path) -> None:
    marker = tmp_path / "keep.txt"
    marker.write_text("x", encoding="utf-8")
    code, out, err = run_main(["seed", "--root", str(ROOT), "--out", str(tmp_path)])
    assert code == 4 and out == ""
    assert [p.name for p in tmp_path.iterdir()] == ["keep.txt"]


def test_exit_5_unexpected_exception() -> None:
    with mock.patch.object(cmd_seed, "run", side_effect=RuntimeError("kaboom")):
        code, out, err = run_main(["seed", "--out", "unused"])
    assert code == 5
    assert out == ""
    assert err == "error: RuntimeError\n"
    assert "kaboom" not in err + out


@pytest.mark.parametrize(
    "message",
    [r"C:\Users\someone\secret\file.txt", "/home/someone/secret/file.txt"],
)
def test_exit_5_message_with_path_is_not_printed(message: str) -> None:
    with mock.patch.object(cmd_seed, "run", side_effect=RuntimeError(message)):
        code, out, err = run_main(["seed", "--out", "unused"])
    assert code == 5
    assert out == ""
    assert "RuntimeError" in err
    assert "secret" not in err and "someone" not in err
    assert "C:" not in err and "/home" not in err
    assert err == "error: RuntimeError\n"
