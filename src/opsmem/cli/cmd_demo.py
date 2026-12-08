"""`demo` subcommand: run the advisory demo scenarios from committed files.

Reads only the demo catalog and the verified demo bundle; writes nothing.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from opsmem.cli.bundle import PATH_MAP, verify_bundle
from opsmem.cli.common import (
    EXIT_INTEGRITY,
    EXIT_OK,
    JSON_HELP,
    ROOT_HELP,
    InputError,
    UsageError,
    catalog_paths,
    check_templates,
    dump_json,
    envelope,
    find_root,
    require_files,
)
from opsmem.gateway.demo import DemoError, load_catalog, run_all, run_scenario
from opsmem.gateway.types import CLAIM_NOTICE

NAME = "demo"
HELP = "Advisory familiarity only: run the advisory demo scenarios from committed files."
HEADER = "Advisory demo scenarios (synthetic data, TEST mode)."
check_templates(HELP, HEADER)

CATALOG_DIR_REL = "fixtures/m4/demo"


def add_arguments(sub: argparse.ArgumentParser) -> None:
    sub.add_argument("--root", help=ROOT_HELP)
    sub.add_argument("--scenario", help="run only this scenario id")
    sub.add_argument("--revision", type=int, help="keep only runs of this contract revision")
    sub.add_argument("--json", action="store_true", help=JSON_HELP)


def _strip_notice(text: str) -> str:
    """Remove the leading claim notice (printed once at the top of the output)."""
    if text.startswith(CLAIM_NOTICE):
        text = text[len(CLAIM_NOTICE) :]
    return text.lstrip("\n")


def _yes_no(flag: bool) -> str:
    return "yes" if flag else "no"


def _table(rows: list[tuple[str, ...]]) -> list[str]:
    header = ("scenario", "revision", "expected", "actual", "match")
    allrows = [header, *rows]
    widths = [max(len(r[i]) for r in allrows) for i in range(len(header))]
    lines = []
    for r in allrows:
        lines.append("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip())
    return lines


def _render_text(results: list[dict[str, Any]], matching: int, total: int) -> str:
    out: list[str] = [CLAIM_NOTICE, "", HEADER]
    rows: list[tuple[str, ...]] = []
    for sc in results:
        out += ["", f"SCENARIO {sc['scenario_id']}", f"  {sc['statement']}"]
        for run in sc["runs"]:
            exp = run["expected_disposition_name"]
            act = run["actual_disposition_name"]
            ok = _yes_no(run["matches_expected"])
            out += [
                "",
                f"revision {run['contract_revision']}: expected {exp}, actual {act}, match {ok}",
                "",
                _strip_notice(run["text"]).rstrip("\n"),
            ]
            rows.append((sc["scenario_id"], str(run["contract_revision"]), exp, act, ok))
    out += ["", "SUMMARY", *_table(rows), "", f"matching runs: {matching}/{total}"]
    return "\n".join(out) + "\n"


def run(args: argparse.Namespace) -> tuple[str, int]:
    root = find_root(getattr(args, "root", None))
    try:
        results = _collect(args, root)
    except (DemoError, OSError, ValueError) as exc:
        # catalog or runner input problems are input errors (exit 4), not internal errors
        detail = str(exc) if isinstance(exc, DemoError) else type(exc).__name__  # no OS paths in output
        raise InputError(f"demo input problem: {detail}") from exc

    runs = [r for sc in results for r in sc["runs"]]
    matching = sum(1 for r in runs if r["matches_expected"])
    code = EXIT_OK if matching == len(runs) else EXIT_INTEGRITY
    if getattr(args, "json", False):
        body = {
            "scenarios": results,
            "summary": {"scenarios": len(results), "runs": len(runs), "matching_runs": matching},
        }
        return dump_json(envelope("demo", body)), code
    return _render_text(results, matching, len(runs)), code


def _collect(args: argparse.Namespace, root: Path) -> list[dict[str, Any]]:
    catalog_dir = root / CATALOG_DIR_REL
    catalog = load_catalog(catalog_dir)
    verify_bundle(root)
    require_files(root, catalog_paths(root, PATH_MAP))

    scenario = getattr(args, "scenario", None)
    revision = getattr(args, "revision", None)
    if scenario is None and revision is None:
        return run_all(catalog_dir, path_map=PATH_MAP)
    else:
        ids = [s["scenario_id"] for s in catalog["scenarios"]]
        if scenario is not None:
            if scenario not in ids:
                raise UsageError(f"unknown scenario: {scenario}")
            ids = [scenario]
        results = []
        for sid in ids:
            sc = next(s for s in catalog["scenarios"] if s["scenario_id"] == sid)
            if revision is not None and not any(r["contract_revision"] == revision for r in sc["runs"]):
                continue
            results.append(run_scenario(catalog_dir, sid, revision, path_map=PATH_MAP))
        if not results:
            raise UsageError(f"no run for contract revision {revision}")

    return results
