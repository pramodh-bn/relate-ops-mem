"""Argument parsing, dispatch and exit-code mapping for ``python -m opsmem``.

Exit codes: 0 completed, 2 usage, 3 integrity failure (output was produced or the
bundle check failed), 4 input or prerequisite error, 5 unexpected internal error.
The advisory disposition of an assessment never changes an exit code.
"""

from __future__ import annotations

import argparse
import sys
from typing import Any, Sequence

from opsmem.cli import cmd_check, cmd_demo, cmd_evaluate, cmd_inspect, cmd_seed
from opsmem.cli.common import (
    EXIT_INTERNAL,
    EXIT_OK,
    CliError,
    UsageError,
    check_templates,
    emit,
)

__all__ = ["main", "build_parser", "COMMANDS"]

COMMANDS = {
    m.NAME: m for m in (cmd_seed, cmd_inspect, cmd_check, cmd_evaluate, cmd_demo)
}

PROG_DESCRIPTION = (
    "OpsMem advisory procedure-specific familiarity demo. Output is advisory only "
    "and grants no authorization."
)
check_templates(PROG_DESCRIPTION)


class _HelpExit(Exception):
    """Raised instead of SystemExit(0) after help text was written."""


class _Parser(argparse.ArgumentParser):
    """Parser whose errors raise UsageError and whose help goes to our stdout."""

    _out: Any = None

    def error(self, message: str) -> None:  # type: ignore[override]
        raise UsageError(message)

    def exit(self, status: int = 0, message: str | None = None) -> None:  # type: ignore[override]
        if status == 0:
            raise _HelpExit()
        raise UsageError((message or "invalid arguments").strip())

    def print_help(self, file: Any = None) -> None:
        emit(self.format_help(), self._out if self._out is not None else sys.stdout)


def build_parser(stdout: Any = None) -> _Parser:
    parser = _Parser(prog="opsmem", description=PROG_DESCRIPTION)
    parser._out = stdout
    subs = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    for name, module in COMMANDS.items():
        sub = subs.add_parser(name, help=module.HELP, description=module.HELP)
        sub._out = stdout
        module.add_arguments(sub)
    return parser


def main(argv: Sequence[str] | None = None, stdout: Any = None, stderr: Any = None) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    try:
        args = build_parser(out).parse_args(None if argv is None else list(argv))
        text, code = COMMANDS[args.command].run(args)
        emit(text, out)
        return code
    except _HelpExit:
        return EXIT_OK
    except CliError as exc:
        emit(f"error: {exc.message}\n", err)
        return exc.code
    except Exception as exc:  # noqa: BLE001 - last-resort mapping to exit 5
        emit(f"error: {type(exc).__name__}\n", err)  # type only: a message can carry local paths
        return EXIT_INTERNAL
