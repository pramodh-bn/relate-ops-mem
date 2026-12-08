"""`seed` subcommand: build a local store from the demo fixtures into a new directory.

The only writer of the Demo_Store. It never deletes, overwrites or moves a file and
never prints the target path.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from opsmem.cli.bundle import verify_bundle
from opsmem.cli.common import (
    EXIT_OK,
    JSON_HELP,
    ROOT_HELP,
    InputError,
    check_relative,
    check_templates,
    dump_json,
    envelope,
    find_root,
    require_files,
)
from opsmem.contracts.io import read_contract_fixture, to_record
from opsmem.gateway.types import CLAIM_NOTICE
from opsmem.repository.store import OpsMemRepository

NAME = "seed"
HELP = "Advisory familiarity only: build a local store from the demo fixtures into a new directory."
HEADER = "Demo store built from synthetic demo fixtures (TEST mode)."
check_templates(HELP, HEADER)

VIEW = "fixtures/m5/demo_bundle/t4101/topology_view_2.json"
HISTORY = "fixtures/m5/demo_bundle/t4101/history_procedure_1.json"
CONTRACTS = (
    "fixtures/m4/contracts/t4101-procedure_1-v1.contract_r1.json",
    "fixtures/m4/contracts/t4101-procedure_1-v1.contract_r2.json",
)
FILES = (VIEW, HISTORY, *CONTRACTS)


def add_arguments(sub: argparse.ArgumentParser) -> None:
    sub.add_argument("--root", help=ROOT_HELP)
    sub.add_argument("--out", required=True, help="new store directory (must not exist)")
    sub.add_argument("--json", action="store_true", help=JSON_HELP)


def _load(root: Path, out: str) -> tuple[str, dict[str, int], int]:
    """Create the store at ``out`` and load the four files. Returns (pv id, counts, n contracts)."""
    repo = OpsMemRepository(out)
    try:
        repo.load_topology_view(root / VIEW)
        repo.load_history(root / HISTORY)
        pv_ids: set[str] = set()
        for rel in CONTRACTS:
            rev = read_contract_fixture(root / rel)
            repo.add_contract_version(to_record(rev))
            pv_ids.add(rev.procedure_version_id)
        if len(pv_ids) != 1:
            raise InputError("contract fixtures name different procedure versions")
        counts = {str(k): int(v) for k, v in repo.counts().items()}
    finally:
        repo.close()
    return next(iter(pv_ids)), counts, len(CONTRACTS)


def run(args: argparse.Namespace) -> tuple[str, int]:
    root = find_root(args.root)
    for rel in FILES:  # held-back path refusal, same as the demo runner
        check_relative(rel)
    verify_bundle(root)  # exit 3 on mismatch, exit 4 on a missing bundle file
    require_files(root, FILES)  # exit 4, nothing created
    out = args.out
    if os.path.lexists(out):
        raise InputError("output path already exists; nothing was changed")
    try:
        pv_id, counts, n_contracts = _load(root, out)
    except InputError:
        raise
    except Exception as exc:
        raise InputError(
            f"seed failed after the store was created ({type(exc).__name__}: {exc}); "
            "the partly written store was left in place and not deleted"
        ) from exc

    if args.json:
        body = {"procedure_version_id": pv_id, "counts": counts, "contract_versions": n_contracts}
        return dump_json(envelope(NAME, body)), EXIT_OK
    lines = [CLAIM_NOTICE, "", HEADER, "", f"procedure version: {pv_id}", f"contract versions: {n_contracts}", "counts:"]
    lines += [f"  {k}: {counts[k]}" for k in sorted(counts)]
    return "\n".join(lines) + "\n", EXIT_OK
