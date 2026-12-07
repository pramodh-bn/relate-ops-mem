"""State snapshot captured with every Assessment (stdlib only, no I/O).

The Snapshot holds the request hash, decision time, Procedure_Version id,
Contract_Version id and Content_Hash, Closure_Fingerprint, detector version and
configuration. Its id is the SHA-256 of the canonical JSON of those fields, so
a later recheck can compare recomputed values with the captured ones.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, fields
from datetime import datetime
from typing import Any, Sequence

from opsmem.contracts.types import canonical_json
from opsmem.detector.types import DetectionRequest
from opsmem.repository.records import ClosureEntry


def _sha256(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if isinstance(dt, datetime) else None


def closure_fingerprint(entries: Sequence[ClosureEntry]) -> str:
    """SHA-256 of the canonical JSON of the closure entries, sorted by property id."""
    rows = sorted(
        (
            [e.property_id, list(e.path_nodes), list(e.path_rels), e.type, e.unit]
            for e in entries
        ),
        key=lambda r: canonical_json(r),
    )
    return _sha256(rows)


def request_hash(req: DetectionRequest) -> str:
    """SHA-256 of the canonical JSON of the request (observations sorted)."""
    obs = sorted(
        (
            {
                "property_id": o.property_id,
                "value": o.value,
                "type": o.type,
                "unit": o.unit,
                "observed_at": _iso(o.observed_at),
                "masked": bool(o.masked),
            }
            for o in req.observations
        ),
        key=lambda d: canonical_json(d),
    )
    return _sha256(
        {
            "procedure_version_id": req.procedure_version_id,
            "decision_time": _iso(req.decision_time),
            "observations": obs,
        }
    )


@dataclass(frozen=True)
class Snapshot:
    snapshot_id: str
    request_hash: str
    decision_time: str
    procedure_version_id: str
    contract_version_id: str | None
    contract_hash: str | None
    closure_fingerprint: str
    detector_version: str
    detector_config: dict

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}


def snapshot_id_of(
    *,
    request_hash: str,
    decision_time: str,
    procedure_version_id: str,
    contract_version_id: str | None,
    contract_hash: str | None,
    closure_fingerprint: str,
    detector_version: str,
    detector_config: dict,
) -> str:
    return _sha256(
        {
            "request_hash": request_hash,
            "decision_time": decision_time,
            "procedure_version_id": procedure_version_id,
            "contract_version_id": contract_version_id,
            "contract_hash": contract_hash,
            "closure_fingerprint": closure_fingerprint,
            "detector_version": detector_version,
            "detector_config": detector_config,
        }
    )


def build_snapshot(
    request: DetectionRequest,
    *,
    contract_version_id: str | None,
    contract_hash: str | None,
    closure: Sequence[ClosureEntry],
    detector_version: str,
    detector_config: dict,
) -> Snapshot:
    rh = request_hash(request)
    dt = _iso(request.decision_time) or ""
    cf = closure_fingerprint(closure)
    cfg = dict(detector_config)
    sid = snapshot_id_of(
        request_hash=rh,
        decision_time=dt,
        procedure_version_id=request.procedure_version_id,
        contract_version_id=contract_version_id,
        contract_hash=contract_hash,
        closure_fingerprint=cf,
        detector_version=detector_version,
        detector_config=cfg,
    )
    return Snapshot(
        snapshot_id=sid,
        request_hash=rh,
        decision_time=dt,
        procedure_version_id=request.procedure_version_id,
        contract_version_id=contract_version_id,
        contract_hash=contract_hash,
        closure_fingerprint=cf,
        detector_version=detector_version,
        detector_config=cfg,
    )
