"""Command line entry for ``python -m opsmem.evaluation predict|score``.

Exit codes: 0 success, 2 usage, 3 integrity failure, 4 detector or fixture
error. The ``predict`` subcommand touches no label file. ``score`` verifies
the predictions first and imports the score modules lazily.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from opsmem.evaluation.common import (
    EXIT_DETECTOR_OR_FIXTURE,
    EXIT_INTEGRITY,
    EXIT_OK,
    EXIT_USAGE,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="opsmem.evaluation")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("predict", help="write Prediction_Files and the Prediction_Manifest (no labels)")
    p.add_argument("--fixtures", default="fixtures/m1")
    p.add_argument("--out", default="results/m3")
    p.add_argument("--work-dir", default="results/m3/stores")
    p.add_argument("--topologies", default=None, help="comma separated Topology ids, e.g. t4101,t4102")
    p.add_argument("--force", action="store_true")
    s = sub.add_parser("score", help="verify predictions, then join labels and apply the frozen gate")
    s.add_argument("--fixtures", default="fixtures/m1")
    s.add_argument("--predictions", default="results/m3")
    s.add_argument("--out", default="results/m3/scores")
    s.add_argument("--topologies", default=None, help="comma separated Topology ids, e.g. t4101,t4102")
    s.add_argument("--no-git-check", action="store_true", help="test only: skip the git committed check")
    return parser


def _run_score(args: argparse.Namespace) -> int:
    # Imported here so that predict never loads the score modules.
    from opsmem.evaluation.score import IntegrityError, ScoreUsageError, score

    topologies = None
    if args.topologies is not None:
        topologies = [t.strip() for t in args.topologies.split(",") if t.strip()]
        if not topologies:
            print("error: --topologies is empty", file=sys.stderr)
            return EXIT_USAGE
    try:
        summary = score(
            args.fixtures,
            args.predictions,
            args.out,
            topologies=topologies,
            git_check=not args.no_git_check,
        )
    except ScoreUsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except IntegrityError as exc:
        print(f"integrity failure: {exc}", file=sys.stderr)
        return EXIT_INTEGRITY
    except Exception as exc:  # fixture, label or detector-output error
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_DETECTOR_OR_FIXTURE
    print(f"topologies: {len(summary['topologies'])} ({','.join(summary['topologies'])})")
    print(f"prediction files read: {summary['prediction_files_read']}")
    print(f"labeled states: {summary['labeled_states']}")
    print(f"predictions commit: {summary['predictions_commit']}")
    print(f"experiment valid: {summary['experiment_valid']}")
    for r in summary["invalid_reasons"]:
        print(f"  invalid: {r}")
    for cond, outcome in summary["gate"].items():
        print(f"gate {cond}: {outcome}" + (" (official)" if cond == "main" else " (descriptive)"))
    for r in summary["gate_reasons_main"]:
        print(f"  main reason: {r}")
    print(f"out: {summary['out']}")
    print(f"elapsed_seconds: {summary['elapsed_seconds']:.1f}")
    return EXIT_OK


def _run_predict(args: argparse.Namespace) -> int:
    # Imported here so that parsing and usage errors do not load the detector stack.
    from opsmem.evaluation.arms import ArmRunError
    from opsmem.evaluation.predict import PredictUsageError, predict
    from opsmem.evaluation.visible import VisibleInputError

    topologies = None
    if args.topologies is not None:
        topologies = [t.strip() for t in args.topologies.split(",") if t.strip()]
        if not topologies:
            print("error: --topologies is empty", file=sys.stderr)
            return EXIT_USAGE
    try:
        summary = predict(args.fixtures, args.out, args.work_dir, topologies=topologies, force=args.force)
    except PredictUsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except (ArmRunError, VisibleInputError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_DETECTOR_OR_FIXTURE
    except Exception as exc:  # detector or repository failure
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_DETECTOR_OR_FIXTURE
    print(f"topologies: {len(summary['topologies'])} ({','.join(summary['topologies'])})")
    print(f"files: {summary['files']} (written: {summary['files_written']})")
    print(f"rows: {summary['rows']}")
    print(f"bytes: {summary['bytes']}")
    print(f"predictions_hash: {summary['predictions_hash']}")
    print(f"cprime: {summary['cprime']}")
    print(f"manifest: {summary['manifest']}")
    print(f"elapsed_seconds: {summary['elapsed_seconds']:.1f}")
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        code = exc.code
        return code if isinstance(code, int) else EXIT_USAGE
    if args.command == "predict":
        return _run_predict(args)
    if args.command == "score":
        return _run_score(args)
    return EXIT_USAGE
