"""`inspect` subcommand: read-only view of closure, history statistics, contract
versions and unread properties of one procedure version.

Advisory familiarity only. The store is opened read-only and never written. History is
reduced to counts, ranges and evidence counts; no observation value list is printed.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Mapping, Sequence

from opsmem.cli.common import (
    EXIT_OK,
    JSON_HELP,
    InputError,
    check_templates,
    check_user_path,
    dump_json,
    envelope,
)
from opsmem.contracts.io import from_record
from opsmem.gateway.types import CLAIM_NOTICE
from opsmem.repository.errors import RepositoryError
from opsmem.repository.store import OpsMemRepository

NAME = "inspect"
HELP = "Advisory familiarity only: show closure, history statistics, contract versions and unread properties."
_T_CLOSURE = "CLOSURE (property id, type, unit, explanation path)"
_T_HISTORY = "HISTORY STATISTICS (counts and ranges only)"
_T_CONTRACTS = "CONTRACT VERSIONS"
_T_UNREAD_NONE = "UNREAD PROPERTIES (no contract version stored)"
check_templates(HELP, _T_CLOSURE, _T_HISTORY, _T_CONTRACTS, _T_UNREAD_NONE)


def add_arguments(sub: argparse.ArgumentParser) -> None:
    sub.add_argument("--store", required=True, help="local store directory (opened read-only)")
    sub.add_argument("--procedure-version", required=True, help="procedure version id")
    sub.add_argument("--json", action="store_true", help=JSON_HELP)


# --- pure reducer -----------------------------------------------------------------


def _num_key(v: Any) -> tuple[int, float]:
    return (1, 0.0) if v is None else (0, float(v))


def _path_text(nodes: Sequence[str], rels: Sequence[str]) -> str:
    """``n0 -[r0]-> n1 -[r1]-> n2``; falls back to a plain join on a length mismatch."""
    nodes, rels = list(nodes), list(rels)
    if nodes and len(nodes) == len(rels) + 1:
        parts = [nodes[0]]
        for rel, node in zip(rels, nodes[1:]):
            parts.append(f"-[{rel}]-> {node}")
        return " ".join(parts)
    return " / ".join(nodes + rels)


def reduce_inspect(
    procedure_version_id: str,
    closure: Sequence[Any],
    stats: Any,
    contracts: Sequence[Any],
    unread_by_contract: Mapping[str, Sequence[str]],
    unread_without_contract: Sequence[str],
    hash_verified: Mapping[str, bool],
) -> dict[str, Any]:
    """Reduce repository return values to the inspect body (pure, order independent).

    ``closure``: ClosureEntry-like items; ``stats``: HistoryStats-like (``groups``,
    ``excluded_conflicts``); ``contracts``: ContractRecord-like items;
    ``unread_by_contract``: contract_version_id -> property ids;
    ``unread_without_contract``: ``unread(pv)`` (used only when there is no contract);
    ``hash_verified``: contract_version_id -> bool. Every list is sorted by a total key,
    so any permutation of the inputs gives an equal result. No observation values are
    kept: only counts, min, max and the number of distinct seen values and evidence ids.
    """
    closure_doc = sorted(
        (
            {
                "property_id": e.property_id,
                "type": e.type,
                "unit": e.unit,
                "path": _path_text(e.path_nodes, e.path_rels),
            }
            for e in closure
        ),
        key=lambda d: (d["property_id"], d["type"], d["unit"] or "", d["path"]),
    )

    history: dict[str, list[dict[str, Any]]] = {}
    for pid in sorted(stats.groups):
        rows = [
            {
                "type": g.type,
                "unit": g.unit,
                "n_exec": g.n_exec,
                "n_obs": g.n_obs,
                "min": g.vmin,
                "max": g.vmax,
                "distinct_seen": len(set(g.seen)),
                "evidence_count": len(set(g.evidence)),
            }
            for g in stats.groups[pid]
        ]
        rows.sort(
            key=lambda r: (
                r["type"],
                r["unit"] or "",
                r["n_exec"],
                r["n_obs"],
                _num_key(r["min"]),
                _num_key(r["max"]),
                r["distinct_seen"],
                r["evidence_count"],
            )
        )
        history[pid] = rows
    excluded = {pid: stats.excluded_conflicts[pid] for pid in sorted(stats.excluded_conflicts)}

    contracts_doc = []
    for rec in sorted(contracts, key=lambda r: (r.revision, r.contract_version_id)):
        preds = sorted(
            (
                {
                    "predicate_id": p.predicate_id,
                    "kind": p.kind,
                    "ordinal": p.ordinal,
                    "reads": sorted(p.reads),
                }
                for p in rec.predicates
            ),
            key=lambda d: (d["ordinal"], d["predicate_id"]),
        )
        contracts_doc.append(
            {
                "contract_version_id": rec.contract_version_id,
                "revision": rec.revision,
                "supersedes": rec.supersedes,
                "content_hash": rec.content_hash,
                "hash_verified": bool(hash_verified.get(rec.contract_version_id, False)),
                "predicates": preds,
                "unread": sorted(unread_by_contract.get(rec.contract_version_id, ())),
            }
        )

    return {
        "procedure_version_id": procedure_version_id,
        "closure": closure_doc,
        "history": history,
        "excluded_conflicts": excluded,
        "contracts": contracts_doc,
        "unread_without_contract": [] if contracts else sorted(unread_without_contract),
    }


# --- text rendering ---------------------------------------------------------------


def _fmt(v: Any) -> str:
    return "NA" if v is None else str(v)


def render_inspect_text(body: Mapping[str, Any]) -> str:
    lines = [CLAIM_NOTICE, "", f"procedure version: {body['procedure_version_id']}", "", _T_CLOSURE]
    for e in body["closure"]:
        lines.append(f"  {e['property_id']}  type={e['type']}  unit={_fmt(e['unit'])}")
        lines.append(f"    path: {e['path']}")
    if not body["closure"]:
        lines.append("  (empty)")
    lines += ["", _T_HISTORY]
    if not body["history"]:
        lines.append("  (none)")
    for pid, rows in body["history"].items():
        for r in rows:
            lines.append(
                f"  {pid}  type={r['type']}  unit={_fmt(r['unit'])}  executions={r['n_exec']}"
                f"  observations={r['n_obs']}  min={_fmt(r['min'])}  max={_fmt(r['max'])}"
                f"  distinct_seen={r['distinct_seen']}  evidence={r['evidence_count']}"
            )
    for pid, n in body["excluded_conflicts"].items():
        lines.append(f"  {pid}  excluded conflicts: {n}")
    lines += ["", _T_CONTRACTS]
    if not body["contracts"]:
        lines.append("  (none)")
    for c in body["contracts"]:
        lines.append(f"  {c['contract_version_id']}  revision={c['revision']}  supersedes={_fmt(c['supersedes'])}")
        lines.append(f"    content hash: {c['content_hash']}")
        lines.append(f"    hash_verified: {'true' if c['hash_verified'] else 'false'}")
        for p in c["predicates"]:
            lines.append(f"    predicate {p['predicate_id']} ({p['kind']}) reads: {', '.join(p['reads']) or '(none)'}")
        lines.append(f"    unread: {', '.join(c['unread']) or '(none)'}")
    if not body["contracts"]:
        lines += ["", _T_UNREAD_NONE, f"  {', '.join(body['unread_without_contract']) or '(none)'}"]
    return "\n".join(lines) + "\n"


# --- run ----------------------------------------------------------------------------


def _verified(rec: Any) -> bool:
    try:
        from_record(rec)
        return True
    except Exception:  # noqa: BLE001 - any failure to recompute means not verified
        return False


def run(args: argparse.Namespace) -> tuple[str, int]:
    store = check_user_path(args.store)
    if not store.is_dir():
        raise InputError("store not found")
    pv = args.procedure_version
    try:
        repo = OpsMemRepository(store, read_only=True)
    except RepositoryError as exc:
        raise InputError("cannot open store read-only") from exc
    try:
        with repo:
            if not repo.has_procedure_version(pv):
                raise InputError(f"unknown procedure version: {pv}")
            closure = repo.closure(pv)
            stats = repo.history_stats(pv, [e.property_id for e in closure])
            contracts = repo.contract_versions(pv)
            unread_by = {
                c.contract_version_id: repo.unread(pv, contract_version_id=c.contract_version_id)
                for c in contracts
            }
            unread_none = [] if contracts else repo.unread(pv)
            verified = {c.contract_version_id: _verified(c) for c in contracts}
    except RepositoryError as exc:
        raise InputError(f"store query failed: {type(exc).__name__}") from exc
    body = reduce_inspect(pv, closure, stats, contracts, unread_by, unread_none, verified)
    if args.json:
        return dump_json(envelope(NAME, body)), EXIT_OK
    return render_inspect_text(body), EXIT_OK
