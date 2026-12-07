"""Authoring_Script: build-time authoring of the M4 contract revisions.

Evaluation side only. Run as ``python -m opsmem.evaluation.m4_authoring``.

Private files: this module opens exactly one, ``<fixtures>/m1/private/t4101/id_map.json``,
once per run, only to bind the internal property roles ``capacity_w`` and
``load_w`` to their detector-visible ids (assumption A9). It opens no label
file, no expectation file, no cx map and no corruption file, and it reads no
holdout state.

The headroom predicate comes only from the documented law (PREREG section 3.1):
overload iff load + draw > capacity, so the safe condition is
capacity - load >= draw, with draw 45 W for procedure_1 (PREREG section 3).

The binding is cross-checked against detector-visible data only: both ids carry
unit W in both topology views, and the capacity id takes only the values 100
and 150 in ``history_procedure_1.json``. On any failed check the script stops
before writing anything.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from opsmem.contracts.base import BASE_PREDICATES, base_contract
from opsmem.contracts.io import read_contract_fixture, write_contract_fixture
from opsmem.contracts.types import (
    BoolPredicate,
    ContractRevision,
    LinearPredicate,
    Provenance,
    contract_version_id_for,
)

__all__ = ["AuthoringError", "run", "main"]

TOPOLOGY = "t4101"
PROCEDURE_VERSION = "t4101-procedure_1-v1"
DRAW_W = 45  # PREREG section 3: action draw of procedure_1
CAPACITY_VALUES = frozenset({100, 150})
VIEW_NAMES = ("topology_view_1.json", "topology_view_2.json")
AUTHOR_ROLE = "implementer acting as the human operator (ADR-007)"
ID_SOURCE_R2 = "private id_map (operator knowledge)"
BASIS_R1 = "PREREG section 11.1 base contract (availability true, maintenance false, permission true)"
BASIS_R2 = "PREREG section 3.1 overload law and procedure draw (PREREG section 3)"


class AuthoringError(RuntimeError):
    """A cross-check or precondition failed; nothing was written."""


def _load_visible(path: Path) -> Any:
    if any(part.lower() == "private" for part in path.parts[-4:]):
        raise AuthoringError(f"refusing to read a private path as visible: {path.name}")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _read_id_map_once(path: Path) -> dict[str, str]:
    """The one private read of the script."""
    with open(path, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    mapping = doc["id_map"]
    if not isinstance(mapping, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in mapping.items()
    ):
        raise AuthoringError("id_map.json: 'id_map' must map strings to strings")
    return dict(mapping)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(root: Path, authored_on: str | None = None) -> dict[str, Any]:
    """Resolve, cross-check and write. ``root`` is the directory holding ``fixtures/``
    and ``results/``. Returns a summary dict."""
    root = Path(root)
    m1 = root / "fixtures" / "m1"
    visible = m1 / TOPOLOGY
    out_contracts = root / "fixtures" / "m4" / "contracts"
    out_prov = root / "fixtures" / "m4" / "provenance" / "id_resolution.json"
    transcript_path = root / "results" / "m4" / "authoring_transcript.txt"
    r1_path = out_contracts / f"{PROCEDURE_VERSION}.contract_r1.json"
    r2_path = out_contracts / f"{PROCEDURE_VERSION}.contract_r2.json"
    for p in (r1_path, r2_path):
        if p.exists():
            raise AuthoringError(f"{p.name} already exists; revisions are immutable")

    log: list[str] = []
    opened_private: list[str] = []

    # 1. visible data first: topology views, target component, W-unit candidates.
    views = {name: _load_visible(visible / name) for name in VIEW_NAMES}
    targets = {
        name: [
            t["target_component_id"]
            for t in v["procedure_targets"]
            if t["version"] == PROCEDURE_VERSION
        ]
        for name, v in views.items()
    }
    for name, t in targets.items():
        if len(t) != 1:
            raise AuthoringError(f"{name}: expected one target for {PROCEDURE_VERSION}, got {t}")
    if len({t[0] for t in targets.values()}) != 1:
        raise AuthoringError("the two topology views disagree on the procedure target")
    target = targets[VIEW_NAMES[0]][0]
    units: dict[str, dict[str, Any]] = {
        name: {p["property_id"]: p["unit"] for p in v["property_ownership"]}
        for name, v in views.items()
    }
    w_ids = {
        name: sorted(pid for pid, u in m.items() if u == "W") for name, m in units.items()
    }
    log.append(f"procedure_version: {PROCEDURE_VERSION}; target component (visible): {target}")
    for name in VIEW_NAMES:
        log.append(f"visible unit-W properties in {name}: {w_ids[name]}")

    # 2. the single private read: bind roles to visible ids.
    id_map_path = m1 / "private" / TOPOLOGY / "id_map.json"
    opened_private.append(str(id_map_path.relative_to(root)).replace("\\", "/"))
    id_map = _read_id_map_once(id_map_path)
    cap_keys = sorted(k for k in id_map if k.endswith("capacity_w"))
    load_keys = sorted(k for k in id_map if k.endswith("load_w"))
    w_set = set(w_ids[VIEW_NAMES[0]])
    cap_cands = sorted({id_map[k] for k in cap_keys} & w_set)
    load_cands = sorted({id_map[k] for k in load_keys} & w_set)
    if len(cap_cands) != 1 or len(load_cands) != 1 or cap_cands[0] == load_cands[0]:
        raise AuthoringError(
            f"binding not unique: capacity candidates {cap_cands}, load candidates {load_cands}"
        )
    capacity_id, load_id = cap_cands[0], load_cands[0]
    log.append(
        f"resolved from id_map (role keys -> visible ids): "
        f"capacity {[k for k in cap_keys if id_map[k] == capacity_id]} -> {capacity_id}; "
        f"load {[k for k in load_keys if id_map[k] == load_id]} -> {load_id}"
    )
    del id_map

    # 3. cross-checks on visible data only.
    checks: dict[str, Any] = {}
    for name in VIEW_NAMES:
        for role, pid in (("capacity", capacity_id), ("load", load_id)):
            unit = units[name].get(pid)
            checks[f"unit_W:{role}:{name}"] = unit == "W"
            if unit != "W":
                raise AuthoringError(f"{role} id {pid} has unit {unit!r} in {name}, expected 'W'")
    history = _load_visible(visible / "history_procedure_1.json")
    cap_values: set[Any] = set()
    load_values: set[Any] = set()
    n_cap = 0
    for ex in history["executions"]:
        for o in ex["observations"]:
            if o["property_id"] == capacity_id:
                n_cap += 1
                cap_values.add(o["value"])
                if o["unit"] != "W":
                    raise AuthoringError(f"history unit for {capacity_id} is {o['unit']!r}")
            elif o["property_id"] == load_id:
                load_values.add(o["value"])
                if o["unit"] != "W":
                    raise AuthoringError(f"history unit for {load_id} is {o['unit']!r}")
    if n_cap == 0:
        raise AuthoringError(f"no history observations for capacity id {capacity_id}")
    if not cap_values <= CAPACITY_VALUES:
        raise AuthoringError(
            f"capacity values in history {sorted(cap_values)} are not within {sorted(CAPACITY_VALUES)}"
        )
    if cap_values == set():
        raise AuthoringError("empty capacity value set")
    if load_values <= CAPACITY_VALUES:
        raise AuthoringError("load id takes only capacity-like values; binding looks swapped")
    checks["capacity_values_in_history"] = sorted(cap_values)
    checks["capacity_observations_in_history"] = n_cap
    checks["load_distinct_values_in_history"] = len(load_values)
    checks["load_value_range_in_history"] = [min(load_values), max(load_values)]
    checks["all_checks_passed"] = True
    log.append(f"capacity values in history_procedure_1.json: {sorted(cap_values)} over {n_cap} observations")
    log.append(
        f"load distinct values: {len(load_values)}, range {min(load_values)}..{max(load_values)}"
    )

    # 4. build revisions (nothing written until here).
    day = authored_on or date.today().isoformat()
    prov1 = Provenance(
        author_role=AUTHOR_ROLE,
        authored_on=day,
        basis=BASIS_R1,
        id_source="readable contract-input ids of the target component (visible topology view)",
        holdout_labels_viewed=False,
    )
    prov2 = Provenance(
        author_role=AUTHOR_ROLE,
        authored_on=day,
        basis=BASIS_R2,
        id_source=ID_SOURCE_R2,
        holdout_labels_viewed=False,
    )
    r1 = base_contract(PROCEDURE_VERSION, target, prov1)
    cv2 = contract_version_id_for(PROCEDURE_VERSION, 2)
    preds2: list[Any] = [
        BoolPredicate(
            predicate_id=f"{cv2}-pr{n:02d}",
            property_id=f"{target}-{name}",
            required=required,
        )
        for n, (name, required) in enumerate(BASE_PREDICATES, start=1)
    ]
    preds2.append(
        LinearPredicate(
            predicate_id=f"{cv2}-pr04",
            terms=((capacity_id, 1), (load_id, -1)),
            threshold=DRAW_W,
            unit="W",
        )
    )
    r2 = ContractRevision.build(
        procedure_version_id=PROCEDURE_VERSION,
        revision=2,
        predicates=preds2,
        provenance=prov2,
        supersedes=r1.contract_version_id,
    )

    # 5. write.
    out_contracts.mkdir(parents=True, exist_ok=True)
    out_prov.parent.mkdir(parents=True, exist_ok=True)
    transcript_path.parent.mkdir(parents=True, exist_ok=True)
    write_contract_fixture(r1, r1_path)
    write_contract_fixture(r2, r2_path)
    back1, back2 = read_contract_fixture(r1_path), read_contract_fixture(r2_path)
    if back1 != r1 or back2 != r2:
        raise AuthoringError("fixture round trip differs from the built revision")

    prov_doc = {
        "schema_version": "1",
        "procedure_version_id": PROCEDURE_VERSION,
        "id_source": ID_SOURCE_R2,
        "source_file": "fixtures/m1/private/t4101/id_map.json",
        "source_file_read_count": 1,
        "authored_on": day,
        "author_role": AUTHOR_ROLE,
        "law": "OVERLOAD iff load + draw > capacity (PREREG section 3.1); safe iff capacity - load >= draw",
        "draw_w": DRAW_W,
        "draw_source": "PREREG section 3 (procedure_1 action draw)",
        "resolved": {"capacity_property_id": capacity_id, "load_property_id": load_id},
        "target_component_id": target,
        "cross_check": checks,
        "holdout_labels_viewed": False,
        "private_files_opened": opened_private,
        "files_not_opened": ["labels.json", "expectation.json", "cx_map.json", "corruption.json"],
        "contract_hashes": {
            r1.contract_version_id: r1.content_hash,
            r2.contract_version_id: r2.content_hash,
        },
    }
    out_prov.write_bytes(
        (json.dumps(prov_doc, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    )

    r1_sha, r2_sha, prov_sha = _sha256(r1_path), _sha256(r2_path), _sha256(out_prov)
    lines = [
        "M4 Authoring_Script transcript",
        f"date: {day}",
        *log,
        f"private files opened (once each): {opened_private}",
        "not opened: labels.json, any expectation.json, cx_map.json, corruption.json; no holdout state read",
        f"cross-check: {json.dumps(checks, sort_keys=True)}",
        f"predicate pr04: {capacity_id} * +1 + {load_id} * -1 >= {DRAW_W} (unit W)",
        f"{r1_path.name}: content_hash={r1.content_hash} file_sha256={r1_sha}",
        f"{r2_path.name}: content_hash={r2.content_hash} file_sha256={r2_sha}",
        f"{out_prov.name}: file_sha256={prov_sha}",
        "result: OK",
    ]
    transcript_path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return {
        "capacity_id": capacity_id,
        "load_id": load_id,
        "r1_content_hash": r1.content_hash,
        "r2_content_hash": r2.content_hash,
        "r1_file_sha256": r1_sha,
        "r2_file_sha256": r2_sha,
        "provenance_file_sha256": prov_sha,
        "cross_check": checks,
        "private_files_opened": opened_private,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Author M4 contract revisions r1 and r2.")
    ap.add_argument("--root", default=".", help="repository root (default: current directory)")
    args = ap.parse_args(argv)
    try:
        summary = run(Path(args.root))
    except AuthoringError as exc:
        print(f"AUTHORING FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
