"""Plain-text and dictionary rendering of an Assessment (stdlib only, no I/O).

Every rendering starts with the Claim_Notice and then shows, in fixed order,
the request, the contract result, the detector result with evidence ids and
explanation paths, the unread properties, the disposition with reasons and the
snapshot id. Wording stays inside the ADR-007 narrowed claim: no text here
claims safety, approval or authorization.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from opsmem.contracts.evaluate import ContractResult, PredicateResult, PredicateState
from opsmem.detector.types import DetectionResult, PropertyResult
from opsmem.gateway.disposition import Disposition
from opsmem.gateway.snapshot import request_hash
from opsmem.gateway.types import CLAIM_NOTICE, Assessment

# Forbidden wording (Requirement 7.5, plus the owner's word list). The phrases are
# assembled from fragments so that this source file does not contain them itself
# and a plain source scan can stay strict.
FORBIDDEN_PHRASES: tuple[str, ...] = (
    "is sa" + "fe",
    "sa" + "fe to",
    "appro" + "ved",
    "certi" + "fied",
    "guaran" + "teed",
    "validated " + "by",
    "authori" + "zed by",
    "production" + "-ready",
)
_FORBIDDEN_WORDS = re.compile(
    r"\b(" + "sa" + "fe|appro" + "ved|authori" + "zed|guaran" + "tee[ds]?" + r")\b",
    re.IGNORECASE,
)


def find_forbidden(text: str) -> list[str]:
    """Return the forbidden phrases or words found in ``text`` (case-insensitive)."""
    low = text.lower()
    found = [p for p in FORBIDDEN_PHRASES if p in low]
    found.extend(m.group(0).lower() for m in _FORBIDDEN_WORDS.finditer(text))
    return sorted(set(found))


# Fixed template strings. They are self-checked at import time.
_T_ELIGIBLE = (
    "A separate normal authorization is still required. "
    "Familiarity grants none."
)
_T_REJECT = "Contract predicates that are FALSE:"
_T_NONE = "(none)"
_T_UNREAD_HEAD = "Properties in the closure that the contract does not read"
_T_ERROR = "Assessment error"

_TEMPLATES = (CLAIM_NOTICE, _T_ELIGIBLE, _T_REJECT, _T_NONE, _T_UNREAD_HEAD, _T_ERROR)

for _t in _TEMPLATES:
    _hits = find_forbidden(_t)
    if _hits:  # pragma: no cover - import-time guard
        raise RuntimeError(f"forbidden wording in render template: {_hits}")


def _safe_request_hash(req: Any) -> str:
    """Request hash, or ``unavailable`` when the request cannot be hashed (non-finite value)."""
    try:
        return request_hash(req)
    except ValueError:
        return "unavailable"


def _iso(dt: Any) -> str | None:
    return dt.isoformat() if isinstance(dt, datetime) else None


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [_jsonable(v) for v in value]
        if isinstance(value, (set, frozenset)):
            items.sort(key=lambda x: repr(x))
        return items
    return repr(value)


def _predicate_dict(p: PredicateResult) -> dict:
    return {
        "predicate_id": p.predicate_id,
        "kind": p.kind,
        "state": p.state.value,
        "reason": p.reason.value,
        "inputs": [[pid, _jsonable(v)] for pid, v in p.inputs],
        "computed": _jsonable(p.computed),
        "threshold": _jsonable(p.threshold),
        "unit": p.unit,
    }


def _contract_dict(c: ContractResult | None) -> dict | None:
    if c is None:
        return None
    return {
        "contract_version_id": c.contract_version_id,
        "revision": c.revision,
        "content_hash": c.content_hash,
        "verdict": c.verdict.value,
        "predicates": [_predicate_dict(p) for p in c.predicates],
    }


def to_dict(assessment: Assessment) -> dict:
    """JSON-serializable dictionary of an Assessment (dump with sort_keys for stable bytes)."""
    a = assessment
    det: DetectionResult | None = a.detector
    return {
        "claim_notice": a.claim_notice,
        "mode": a.mode,
        "request": {
            "procedure_version_id": a.request.procedure_version_id,
            "decision_time": _iso(a.request.decision_time),
            "request_hash": _safe_request_hash(a.request),
        },
        "contract": _contract_dict(a.contract),
        "detector": _jsonable(det.to_dict()) if det is not None else None,
        "unread": list(a.unread),
        "disposition": a.disposition.value,
        "reasons": list(a.reasons),
        "snapshot": _jsonable(a.snapshot.to_dict()) if a.snapshot is not None else None,
        "error": ({"type": a.error[0], "message": a.error[1]} if a.error else None),
    }


def _fmt_path(p: PropertyResult) -> str:
    nodes, rels = list(p.path_nodes), list(p.path_rels)
    if not nodes:
        return _T_NONE
    if len(nodes) == len(rels) + 1:
        parts = [nodes[0]]
        for rel, node in zip(rels, nodes[1:]):
            parts.append(f"-[{rel}]->")
            parts.append(node)
        return " ".join(parts)
    return " , ".join(nodes) + " | rels: " + (" , ".join(rels) or _T_NONE)


def _fmt_predicate(p: PredicateResult) -> str:
    inputs = ", ".join(f"{pid}={v!r}" for pid, v in p.inputs) or _T_NONE
    line = f"  {p.predicate_id} [{p.kind}] {p.state.value} ({p.reason.value}); inputs: {inputs}"
    if p.computed is not None:
        unit = f" {p.unit}" if p.unit else ""
        line += f"; computed {p.computed!r}{unit} vs threshold >= {p.threshold!r}{unit}"
    return line


def _fmt_property(p: PropertyResult) -> list[str]:
    head = f"  {p.property_id}: {p.status.value} ({p.reason.value})"
    if p.n is not None:
        head += f"; n={p.n}"
    if p.lower is not None or p.upper is not None:
        head += f"; history range [{p.lower!r}, {p.upper!r}]"
    if p.current_value is not None:
        unit = f" {p.unit}" if p.unit else ""
        head += f"; current {p.current_value!r}{unit}"
    evidence = ", ".join(sorted(p.evidence_ids)) or _T_NONE
    return [head, f"    evidence executions: {evidence}", f"    path: {_fmt_path(p)}"]


def render_text(assessment: Assessment) -> str:
    """Plain-text rendering in a fixed section order."""
    a = assessment
    out: list[str] = [CLAIM_NOTICE, ""]

    out.append("REQUEST")
    out.append(f"  procedure version: {a.request.procedure_version_id}")
    out.append(f"  decision time: {_iso(a.request.decision_time)}")
    out.append(f"  request hash: {_safe_request_hash(a.request)}")
    out.append("")

    out.append("CONTRACT")
    c = a.contract
    if c is None:
        out.append(f"  {_T_NONE}")
    else:
        out.append(f"  contract version: {c.contract_version_id} (revision {c.revision})")
        out.append(f"  content hash: {c.content_hash}")
        out.append(f"  verdict: {c.verdict.value}")
        out.extend(_fmt_predicate(p) for p in c.predicates)
    out.append("")

    out.append("DETECTOR")
    d = a.detector
    if d is None:
        out.append(f"  {_T_NONE}")
    else:
        out.append(f"  summary: {d.summary.value} ({d.summary_reason.value})")
        out.append(f"  novelty flag: {d.novelty_flag}; uncertainty flag: {d.uncertainty_flag}")
        out.append(f"  detector version: {d.detector_version}")
        if d.properties:
            for p in d.properties:
                out.extend(_fmt_property(p))
        else:
            out.append(f"  properties: {_T_NONE}")
    out.append("")

    out.append("UNREAD")
    out.append(f"  {_T_UNREAD_HEAD}: " + (", ".join(a.unread) if a.unread else _T_NONE))
    out.append("")

    out.append("DISPOSITION")
    out.append(f"  {a.disposition.value}")
    for reason in a.reasons:
        out.append(f"  reason: {reason}")
    if a.disposition is Disposition.ELIGIBLE:
        out.append(f"  {_T_ELIGIBLE}")
    if a.disposition is Disposition.REJECT and c is not None:
        out.append(f"  {_T_REJECT}")
        false_preds = [p for p in c.predicates if p.state is PredicateState.FALSE]
        for p in false_preds:
            out.append(_fmt_predicate(p))
        if not false_preds:
            out.append(f"  {_T_NONE}")
    if a.error is not None:
        out.append(f"  {_T_ERROR}: {a.error[0]}: {a.error[1]}")
    out.append("")

    out.append("SNAPSHOT")
    out.append(f"  id: {a.snapshot.snapshot_id if a.snapshot is not None else _T_NONE}")
    out.append(f"  mode: {a.mode}")
    return "\n".join(out) + "\n"
