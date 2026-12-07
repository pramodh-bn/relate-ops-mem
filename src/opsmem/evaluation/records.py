"""Prediction rows and the exact context split used for compact files.

Constant per-property data (type, unit, path, evidence ids, bounds, seen set)
is stored once per file in a context object. ``merge_context`` is the exact
inverse of ``split_context`` for JSON-like rows.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

__all__ = ["PredictionRow", "CONST_FIELDS", "split_context", "merge_context"]

# Per-property fields that normally repeat identically across the rows of a file.
CONST_FIELDS: tuple[str, ...] = (
    "type",
    "unit",
    "path_nodes",
    "path_rels",
    "evidence_ids",
    "lower",
    "upper",
    "seen",
)

_OVERRIDE = "_o"  # per-property overrides: {field: value}
_ABSENT = "_a"  # constant fields present in the context but absent in this row


@dataclass(frozen=True)
class PredictionRow:
    state_id: str
    topology_id: str
    procedure_id: str
    procedure_version_id: str
    condition: str
    arm: str
    contract_verdict: str
    contract_predicates: dict[str, str]
    summary: str | None = None
    summary_reason: str | None = None
    novelty_flag: bool | None = None
    uncertainty_flag: bool | None = None
    scope_size: int | None = None
    properties: tuple[dict, ...] = ()
    cprime_equal: bool | None = None  # only on arm C-prime
    cprime_diff: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        """JSON-like dict. Arm A rows carry null summary and flags; ``cprime`` only on C-prime."""
        d: dict[str, Any] = {
            "state_id": self.state_id,
            "topology_id": self.topology_id,
            "procedure_id": self.procedure_id,
            "procedure_version_id": self.procedure_version_id,
            "condition": self.condition,
            "arm": self.arm,
            "contract": {
                "verdict": self.contract_verdict,
                "predicates": dict(self.contract_predicates),
            },
            "summary": self.summary,
            "summary_reason": self.summary_reason,
            "novelty_flag": self.novelty_flag,
            "uncertainty_flag": self.uncertainty_flag,
            "scope_size": self.scope_size,
            "properties": [copy.deepcopy(dict(p)) for p in self.properties],
        }
        if self.cprime_equal is not None:
            d["cprime"] = {"equal": self.cprime_equal, "diff": list(self.cprime_diff)}
        return d


def _as_dict(row: Any) -> dict:
    return row.to_dict() if isinstance(row, PredictionRow) else row


def split_context(rows: Iterable[Mapping[str, Any] | PredictionRow]) -> tuple[dict, list[dict]]:
    """Split rows into ``(context, compact_rows)``.

    The context maps each property id to the constant fields of its first
    occurrence. A row that differs keeps the differing values in ``_o`` and
    lists context fields it lacks in ``_a``.
    """
    context: dict[str, dict[str, Any]] = {}
    compact: list[dict] = []
    for raw in rows:
        row = copy.deepcopy(_as_dict(raw))
        props = row.get("properties", [])
        new_props: list[dict] = []
        for prop in props:
            pid = prop["property_id"]
            const = {k: prop[k] for k in CONST_FIELDS if k in prop}
            if pid not in context:
                context[pid] = const
            ctx = context[pid]
            entry = {k: v for k, v in prop.items() if k not in CONST_FIELDS}
            override = {k: v for k, v in const.items() if k not in ctx or ctx[k] != v}
            absent = [k for k in CONST_FIELDS if k in ctx and k not in const]
            if override:
                entry[_OVERRIDE] = override
            if absent:
                entry[_ABSENT] = absent
            new_props.append(entry)
        if "properties" in row:
            row["properties"] = new_props
        compact.append(row)
    return {"properties": context}, compact


def merge_context(context: Mapping[str, Any], compact_rows: Iterable[Mapping[str, Any]]) -> list[dict]:
    """Exact inverse of ``split_context``: restore full row dicts."""
    ctx_props = context.get("properties", {})
    out: list[dict] = []
    for raw in compact_rows:
        row = copy.deepcopy(dict(raw))
        if "properties" in row:
            full_props: list[dict] = []
            for entry in row["properties"]:
                entry = dict(entry)
                override = entry.pop(_OVERRIDE, {})
                absent = set(entry.pop(_ABSENT, ()))
                merged = {k: copy.deepcopy(v) for k, v in ctx_props.get(entry["property_id"], {}).items() if k not in absent}
                merged.update(override)
                merged.update(entry)
                full_props.append(merged)
            row["properties"] = full_props
        out.append(row)
    return out
