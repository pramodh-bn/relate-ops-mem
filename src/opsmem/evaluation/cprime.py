"""C-prime: closure from an independent adjacency walk, then the same detector rules.

Independence is on the closure only. ``cprime_closure`` reads the topology view
JSON and walks a plain dict adjacency map. No repository closure function is
called. ``run_cprime`` then uses only public repository statistics queries and
``opsmem.detector.rules``, mirroring ``FamiliarityDetector.check`` after its
closure step. Advisory only; not authorization.

Tie-break (assumption A11): shortest by edge count, then the lexicographically
smallest node-id list.
"""

from __future__ import annotations

from collections import deque
from dataclasses import replace
from typing import Any

from opsmem.detector.config import DETECTOR_VERSION, DetectorConfig
from opsmem.detector.rules import decide_property, summarize, summary_reason
from opsmem.detector.types import DetectionRequest, DetectionResult, ReasonCode, Status
from opsmem.repository.records import ClosureEntry
from opsmem.repository.store import OpsMemRepository  # signature type only


def _component_paths(view_doc: dict, version: str) -> dict[str, tuple[str, ...]] | None:
    """Return {component_id: best component path from target}, or None if the version is unknown."""
    target_of = {t["version"]: t["target_component_id"] for t in view_doc["procedure_targets"]}
    if version not in target_of:
        return None
    adj: dict[str, set[str]] = {}
    for e in view_doc["observed_graph"]:
        adj.setdefault(e["from_id"], set()).add(e["to_id"])

    start = target_of[version]
    dist = {start: 0}
    order = [start]
    queue = deque([start])
    while queue:
        u = queue.popleft()
        for v in sorted(adj.get(u, ())):
            if v not in dist:
                dist[v] = dist[u] + 1
                order.append(v)
                queue.append(v)

    # Every shortest path to v has a shortest path to its predecessor as prefix, so
    # the minimum over predecessors' best paths extended by v is the lexicographic minimum.
    best: dict[str, tuple[str, ...]] = {start: (start,)}
    for v in order[1:]:
        best[v] = min(
            best[u] + (v,)
            for u in order
            if dist[u] == dist[v] - 1 and v in adj.get(u, ())
        )
    return best


def cprime_closure(view_doc: dict, version: str) -> dict[str, tuple[str, ...]]:
    """Return {property_id: (version, components..., property_id)}; {} for an unknown version."""
    best = _component_paths(view_doc, version)
    if best is None:
        return {}
    out: dict[str, tuple[str, ...]] = {}
    for p in view_doc["property_ownership"]:
        owner = p["component_id"]
        if owner in best:
            out[p["property_id"]] = (version,) + best[owner] + (p["property_id"],)
    return out


def cprime_entries(view_doc: dict, version: str) -> list[ClosureEntry]:
    """Closure entries sorted by property id, with Relate-shaped path nodes and relationships."""
    paths = cprime_closure(view_doc, version)
    declared = {p["property_id"]: (p["type"], p.get("unit")) for p in view_doc["property_ownership"]}
    entries = []
    for pid in sorted(paths):
        nodes = paths[pid]
        k = len(nodes) - 3  # nodes = version, c0..ck, property
        rels = ("ACTUATES",) + ("DEPENDS_ON",) * k + ("HAS_PROPERTY",)
        typ, unit = declared[pid]
        entries.append(ClosureEntry(pid, nodes, rels, typ, unit))
    return entries


def _empty(request: DetectionRequest, reason: ReasonCode, config: DetectorConfig) -> DetectionResult:
    return DetectionResult(
        procedure_version_id=request.procedure_version_id,
        decision_time=request.decision_time,
        summary=Status.UNKNOWN,
        summary_reason=reason,
        novelty_flag=False,
        uncertainty_flag=True,
        properties=(),
        excluded_conflicts={},
        config=config,
        detector_version=DETECTOR_VERSION,
    )


def run_cprime(
    repo: OpsMemRepository,
    view_doc: dict,
    request: DetectionRequest,
    config: DetectorConfig = DetectorConfig(),
) -> DetectionResult:
    """Detector decision using the C-prime closure; same rules as ``check``."""
    pv = request.procedure_version_id
    if _component_paths(view_doc, pv) is None:
        return _empty(request, ReasonCode.UNKNOWN_PROCEDURE_VERSION, config)
    entries = cprime_entries(view_doc, pv)
    if not entries:
        return _empty(request, ReasonCode.EMPTY_CLOSURE, config)

    ids = [e.property_id for e in entries]
    meta = repo.property_meta(ids)
    stats = repo.history_stats(pv, ids)

    by_prop: dict[str, list] = {}
    for obs in request.observations:
        by_prop.setdefault(obs.property_id, []).append(obs)

    results = []
    for entry in entries:
        declared = meta.get(entry.property_id)
        if declared is not None:
            entry = replace(entry, type=declared[0], unit=declared[1])
        results.append(
            decide_property(
                entry,
                by_prop.get(entry.property_id, []),
                stats.groups.get(entry.property_id, []),
                config,
                request.decision_time,
            )
        )

    summary, novelty, uncertainty = summarize(results)
    return DetectionResult(
        procedure_version_id=pv,
        decision_time=request.decision_time,
        summary=summary,
        summary_reason=summary_reason(results, summary),
        novelty_flag=novelty,
        uncertainty_flag=uncertainty,
        properties=tuple(results),
        excluded_conflicts={p: stats.excluded_conflicts[p] for p in ids if p in stats.excluded_conflicts},
        config=config,
        detector_version=DETECTOR_VERSION,
    )


def compare_results(a: Any, b: Any, _path: str = "") -> list[str]:
    """Return the sorted field paths where two ``to_dict()`` structures differ; [] when equal."""
    diffs: list[str] = []
    here = _path or "$"
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            sub = f"{_path}.{k}" if _path else str(k)
            if k not in a or k not in b:
                diffs.append(sub)
            else:
                diffs.extend(compare_results(a[k], b[k], sub))
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            diffs.append(f"{here}.length")
        for i, (x, y) in enumerate(zip(a, b)):
            diffs.extend(compare_results(x, y, f"{_path}[{i}]"))
    else:
        if type(a) is not type(b) or a != b:
            diffs.append(here)
    return diffs
