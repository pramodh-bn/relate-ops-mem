"""H0 matching adapter for the M3 evaluation (no label access).

Calls the existing ``match_h0_history`` unchanged, builds derived history
documents that keep only matched executions and matched properties'
observations, and produces the per-direction coverage record.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from opsmem.fixtures.h0 import MatchedHistories, match_h0_history

__all__ = ["DirectionPlan", "plan_direction", "derive_history", "coverage_record"]


@dataclass(frozen=True)
class DirectionPlan:
    topology_id: str
    condition: str
    target_procedure: str
    foreign_procedure: str
    matched: MatchedHistories
    own_doc: dict  # derived history document (matched own observations)
    foreign_doc: dict  # derived, relabeled to the target Procedure_Version id
    coverage_record: dict  # coverage, matched/shared/closure counts, n per property


def derive_history(
    history: Mapping[str, Any],
    per_property_ids: Mapping[str, Sequence[str]],
    relabel_version: str | None,
) -> dict:
    """Keep matched executions and, per execution, only matched properties.

    An execution is kept iff it appears in ``per_property_ids`` for at least
    one property; only observations of the properties for which it appears are
    kept. Everything else is copied verbatim; ``procedure_version_id`` of each
    kept execution is replaced when ``relabel_version`` is given.
    """
    props_by_exec: dict[str, set[str]] = {}
    for prop, exec_ids in per_property_ids.items():
        for eid in exec_ids:
            props_by_exec.setdefault(str(eid), set()).add(prop)
    doc = {k: copy.deepcopy(v) for k, v in history.items() if k != "executions"}
    kept: list[dict] = []
    seen: set[str] = set()
    for ex in history.get("executions", []):
        eid = str(ex["execution_id"])
        props = props_by_exec.get(eid)
        if not props or eid in seen:
            continue
        seen.add(eid)
        new_ex = {k: copy.deepcopy(v) for k, v in ex.items() if k != "observations"}
        new_ex["observations"] = [
            copy.deepcopy(o)
            for o in ex.get("observations", [])
            if o.get("property_id") in props
        ]
        if relabel_version is not None:
            new_ex["procedure_version_id"] = relabel_version
        kept.append(new_ex)
    doc["executions"] = kept
    return doc


def coverage_record(
    matched: MatchedHistories,
    closure_ids: Iterable[str],
    *,
    topology_id: str,
    condition: str,
    target_procedure: str,
    foreign_procedure: str,
) -> dict:
    closure = sorted(set(closure_ids))
    return {
        "topology_id": topology_id,
        "condition": condition,
        "target_procedure": target_procedure,
        "foreign_procedure": foreign_procedure,
        "coverage": matched.coverage,
        "closure_size": len(closure),
        "shared_count": len(matched.shared_properties),
        "matched_count": len(matched.matched_properties),
        "shared_properties": list(matched.shared_properties),
        "matched_properties": list(matched.matched_properties),
        "n_per_property": {p: matched.n_per_property[p] for p in sorted(matched.n_per_property)},
    }


def plan_direction(
    target_hist: Mapping[str, Any],
    foreign_hist: Mapping[str, Any],
    closure_ids: Iterable[str],
    target_version: str,
    *,
    topology_id: str = "",
    condition: str = "",
) -> DirectionPlan:
    closure = sorted(set(closure_ids))
    target_proc = str(target_hist.get("procedure_id"))
    foreign_proc = str(foreign_hist.get("procedure_id"))
    matched = match_h0_history(
        target_hist, foreign_hist, closure, direction=(target_proc, foreign_proc)
    )
    own_doc = derive_history(target_hist, matched.own_matched, None)
    foreign_doc = derive_history(foreign_hist, matched.foreign_matched, target_version)
    rec = coverage_record(
        matched,
        closure,
        topology_id=topology_id,
        condition=condition,
        target_procedure=target_proc,
        foreign_procedure=foreign_proc,
    )
    return DirectionPlan(
        topology_id, condition, target_proc, foreign_proc, matched, own_doc, foreign_doc, rec
    )
