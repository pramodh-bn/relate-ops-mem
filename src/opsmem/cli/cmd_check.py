"""`check` subcommand: assess one state file against a store, read-only and advisory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from opsmem.cli.common import (
    EXIT_INTEGRITY,
    EXIT_OK,
    JSON_HELP,
    InputError,
    IntegrityFailure,
    UsageError,
    check_templates,
    check_user_path,
    dump_json,
    envelope,
)
from opsmem.detector.detector import FamiliarityDetector
from opsmem.gateway.assess import Gateway
from opsmem.gateway.demo import request_from_state
from opsmem.gateway.render import render_text, to_dict
from opsmem.repository.errors import RepositoryError
from opsmem.repository.store import OpsMemRepository

NAME = "check"
HELP = "Advisory familiarity only: assess one state file against a procedure version and contract revision (advisory)."
check_templates(HELP)


def add_arguments(sub: argparse.ArgumentParser) -> None:
    sub.add_argument("--store", required=True, help="local store directory (opened read-only)")
    sub.add_argument("--state", required=True, help="state file with a states list")
    sub.add_argument("--procedure-version", required=True, help="procedure version id")
    sub.add_argument("--contract-revision", required=True, type=int, help="contract revision number")
    sub.add_argument("--index", type=int, default=0, help="position of the state in the file (default 0)")
    sub.add_argument("--json", action="store_true", help=JSON_HELP)


def _read_state(path: str, index: int) -> dict:
    """Return the state at ``index`` of the file's ``states`` list (InputError on any problem)."""
    try:
        doc = json.loads(check_user_path(path).read_bytes().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise InputError("state file missing or not valid JSON") from exc
    states = doc.get("states") if isinstance(doc, dict) else None
    if not isinstance(states, list):
        raise InputError("state file has no states list")
    if index < 0 or index >= len(states):
        raise InputError(f"state index out of range (file holds {len(states)} states)")
    state = states[index]
    if not isinstance(state, dict) or not isinstance(state.get("procedure_version_id"), str):
        raise InputError("state entry malformed")
    return state


def _open_store(path: str) -> OpsMemRepository:
    store = check_user_path(path)
    if not store.is_dir():
        raise InputError("store directory not found")
    try:
        return OpsMemRepository(store, read_only=True)
    except Exception as exc:
        raise InputError(f"cannot open store read-only: {type(exc).__name__}") from exc


def run(args: argparse.Namespace) -> tuple[str, int]:
    state = _read_state(args.state, args.index)
    pv = args.procedure_version
    if state["procedure_version_id"] != pv:
        raise UsageError("state procedure_version_id differs from --procedure-version")
    try:
        request = request_from_state(state)
    except (KeyError, TypeError, ValueError) as exc:
        raise InputError("state entry malformed") from exc

    try:
        with _open_store(args.store) as repo:
            before = repo.counts()
            if not repo.has_procedure_version(pv):
                raise InputError("procedure version unknown in this store")
            rec = next((r for r in repo.contract_versions(pv) if r.revision == args.contract_revision), None)
            if rec is None:
                raise InputError(f"no contract with revision {args.contract_revision} for this procedure version")
            assessment = Gateway(repo, FamiliarityDetector(repo)).assess(
                request, contract_version_id=rec.contract_version_id
            )
            if repo.counts() != before:  # pragma: no cover - read-only handle
                raise IntegrityFailure("store counts changed during check")
    except RepositoryError as exc:
        raise InputError(f"store query failed: {type(exc).__name__}") from exc

    if args.json:
        out = dump_json(envelope("check", {"assessment": to_dict(assessment)}))
    else:
        out = render_text(assessment)
        if not out.endswith("\n"):
            out += "\n"
    return out, (EXIT_INTEGRITY if assessment.error is not None else EXIT_OK)