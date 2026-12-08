"""M5 CLI argument handling and --help behavior."""

from __future__ import annotations

import io

import pytest

from opsmem.cli.main import COMMANDS, build_parser, main
from opsmem.gateway.render import find_forbidden


def run_main(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(argv, out, err)
    return code, out.getvalue(), err.getvalue()


def test_five_subcommands_registered() -> None:
    assert sorted(COMMANDS) == ["check", "demo", "evaluate", "inspect", "seed"]


@pytest.mark.parametrize("argv", [["--help"], ["-h"]] + [[name, "--help"] for name in sorted(COMMANDS)])
def test_help_exits_0_advisory_and_clean(argv: list[str]) -> None:
    code, out, err = run_main(argv)
    assert code == 0
    assert err == ""
    assert out.strip()
    assert "advisory" in out.lower()
    assert find_forbidden(out) == []
    assert "\r" not in out


@pytest.mark.parametrize(
    "argv, option",
    [
        (["seed"], "--out"),
        (["inspect", "--store", "x"], "--procedure-version"),
        (["check", "--store", "x", "--state", "y", "--procedure-version", "p"], "--contract-revision"),
    ],
)
def test_missing_required_argument_is_one_error_line(argv: list[str], option: str) -> None:
    code, out, err = run_main(argv)
    assert code == 2
    assert out == ""
    assert err.startswith("error: ") and err.count("\n") == 1
    assert option in err


def test_non_integer_index_is_usage_error() -> None:
    code, out, err = run_main(
        ["check", "--store", "x", "--state", "y", "--procedure-version", "p",
         "--contract-revision", "1", "--index", "abc"]
    )
    assert (code, out) == (2, "")
    assert err.startswith("error: ")


def test_check_index_defaults_to_zero() -> None:
    args = build_parser().parse_args(
        ["check", "--store", "x", "--state", "y", "--procedure-version", "p", "--contract-revision", "2"]
    )
    assert args.index == 0 and args.contract_revision == 2 and args.json is False


def test_json_flag_available_on_every_subcommand() -> None:
    parser = build_parser()
    base = {
        "seed": ["--out", "o"],
        "inspect": ["--store", "s", "--procedure-version", "p"],
        "check": ["--store", "s", "--state", "f", "--procedure-version", "p", "--contract-revision", "1"],
        "evaluate": [],
        "demo": [],
    }
    for name, extra in base.items():
        assert parser.parse_args([name, *extra, "--json"]).json is True


def test_help_text_written_as_bytes_when_stream_has_buffer() -> None:
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding="utf-8", newline="")
    assert main(["demo", "--help"], out, io.StringIO()) == 0
    out.flush()
    data = raw.getvalue()
    assert data and b"\r" not in data
    data.decode("utf-8")
