"""Command line entry for ``python -m opsmem.evaluation predict|score``.

Skeleton only. Exit codes: 0 success, 2 usage, 3 integrity failure,
4 detector or fixture error.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from opsmem.evaluation.common import EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="opsmem.evaluation")
    parser.add_subparsers(dest="command", required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return EXIT_OK
