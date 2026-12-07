"""Read and validate detector-visible fixture files in memory (no store writes).

Only the standard library and repository records are used. Any path with a
``private`` component is refused before the file is opened.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

from opsmem.repository.errors import FixtureLoadError, PrivatePathError
from opsmem.repository.records import (
    ComponentRecord,
    EdgeRecord,
    ExecutionRecord,
    ObservationRecord,
    ProcedureTargetRecord,
    PropertyOwnershipRecord,
    TopologyData,
)

KNOWN_TYPES = ("bool", "float", "category")


def check_not_private(path: str | os.PathLike) -> None:
    """Raise PrivatePathError if any component is ``private`` (case-insensitive).

    Checks the path as given and the fully resolved target (symlinks, junctions
    and ``..`` followed), so an alias whose own name omits ``private`` is refused.
    """
    given = os.fspath(path)
    candidates = [given]
    try:
        candidates.append(str(Path(given).resolve(strict=False)))
    except (OSError, RuntimeError, ValueError) as exc:
        raise PrivatePathError(f"cannot resolve path {given!r}: {exc}") from exc
    for cand in candidates:
        parts = os.path.normpath(cand).replace("\\", "/").split("/")
        if any(part.casefold() == "private" for part in parts):
            raise PrivatePathError(f"refusing private path: {given}")


def _read_json(path: str | os.PathLike) -> Any:
    check_not_private(path)
    name = os.fspath(path)
    try:
        with open(name, "r", encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        raise FixtureLoadError(f"{name}: cannot read file: {exc}") from exc

    def _no_constant(token: str) -> Any:
        raise ValueError(f"non-finite JSON constant {token}")

    try:
        return json.loads(text, parse_constant=_no_constant)
    except ValueError as exc:
        raise FixtureLoadError(f"{name}: invalid JSON: {exc}") from exc


def _require(obj: Any, key: str, kind: type | tuple, where: str, name: str) -> Any:
    if not isinstance(obj, dict):
        raise FixtureLoadError(f"{name}: {where} is not an object")
    if key not in obj:
        raise FixtureLoadError(f"{name}: {where} lacks required key '{key}'")
    val = obj[key]
    if not isinstance(val, kind):
        raise FixtureLoadError(f"{name}: {where}.{key} has wrong kind {type(val).__name__}")
    return val


def _opt_unit(obj: dict, where: str, name: str) -> str | None:
    if "unit" not in obj:
        raise FixtureLoadError(f"{name}: {where} lacks required key 'unit'")
    unit = obj["unit"]
    if unit is not None and not isinstance(unit, str):
        raise FixtureLoadError(f"{name}: {where}.unit must be string or null")
    return unit


def _check_value_kind(value: Any, type_label: str, where: str, name: str) -> None:
    if type_label == "bool":
        ok = isinstance(value, bool)
    elif type_label == "float":
        ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    else:  # category
        ok = isinstance(value, str)
    if not ok:
        raise FixtureLoadError(
            f"{name}: {where} value {value!r} does not match declared type '{type_label}'"
        )


def check_observation(type_label: str, value: Any, where: str, name: str) -> None:
    """Validate one observation's type label and value kind (shared with the store).

    Same rules as ``read_history``: the type must be known, and a non-null value must
    match the observation's own type label (finite number, bool, or string).
    """
    if type_label not in KNOWN_TYPES:
        raise FixtureLoadError(f"{name}: {where} unknown type '{type_label}'")
    if value is not None:
        _check_value_kind(value, type_label, where, name)


def read_topology_view(path: str | os.PathLike) -> TopologyData:
    """Validate one topology view file and return plain records."""
    name = os.fspath(path)
    doc = _read_json(path)
    comps_raw = _require(doc, "components", list, "document", name)
    edges_raw = _require(doc, "observed_graph", list, "document", name)
    targets_raw = _require(doc, "procedure_targets", list, "document", name)
    props_raw = _require(doc, "property_ownership", list, "document", name)
    topology_id = doc.get("fixture_id", doc.get("topology_id"))
    if not isinstance(topology_id, str):
        raise FixtureLoadError(f"{name}: document lacks string 'fixture_id' or 'topology_id'")

    components: list[ComponentRecord] = []
    seen_comp: set[str] = set()
    for i, c in enumerate(comps_raw):
        where = f"components[{i}]"
        cid = _require(c, "component_id", str, where, name)
        kind = _require(c, "kind", str, where, name)
        if cid in seen_comp:
            raise FixtureLoadError(f"{name}: {where} duplicate component_id '{cid}'")
        seen_comp.add(cid)
        components.append(ComponentRecord(cid, kind))

    edges: list[EdgeRecord] = []
    for i, e in enumerate(edges_raw):
        where = f"observed_graph[{i}]"
        a = _require(e, "from_id", str, where, name)
        b = _require(e, "to_id", str, where, name)
        for end in (a, b):
            if end not in seen_comp:
                raise FixtureLoadError(f"{name}: {where} references unknown component '{end}'")
        edges.append(EdgeRecord(a, b))

    targets: list[ProcedureTargetRecord] = []
    seen_ver: set[str] = set()
    for i, t in enumerate(targets_raw):
        where = f"procedure_targets[{i}]"
        pid = _require(t, "procedure_id", str, where, name)
        tgt = _require(t, "target_component_id", str, where, name)
        ver = _require(t, "version", str, where, name)
        if tgt not in seen_comp:
            raise FixtureLoadError(f"{name}: {where} references unknown component '{tgt}'")
        if ver in seen_ver:
            raise FixtureLoadError(f"{name}: {where} duplicate version '{ver}'")
        seen_ver.add(ver)
        targets.append(ProcedureTargetRecord(pid, tgt, ver))

    props: list[PropertyOwnershipRecord] = []
    seen_prop: set[str] = set()
    for i, p in enumerate(props_raw):
        where = f"property_ownership[{i}]"
        cid = _require(p, "component_id", str, where, name)
        prop = _require(p, "property_id", str, where, name)
        typ = _require(p, "type", str, where, name)
        unit = _opt_unit(p, where, name)
        if cid not in seen_comp:
            raise FixtureLoadError(f"{name}: {where} references unknown component '{cid}'")
        if typ not in KNOWN_TYPES:
            raise FixtureLoadError(f"{name}: {where} unknown type '{typ}'")
        if prop in seen_prop:
            raise FixtureLoadError(f"{name}: {where} duplicate property_id '{prop}'")
        seen_prop.add(prop)
        props.append(PropertyOwnershipRecord(cid, prop, typ, unit))

    return TopologyData(
        topology_id=topology_id,
        components=tuple(components),
        edges=tuple(edges),
        procedure_targets=tuple(targets),
        property_ownership=tuple(props),
    )


def read_history(
    path: str | os.PathLike, topology: TopologyData | None = None
) -> tuple[ExecutionRecord, ...]:
    """Validate one history file and return its executions in file order.

    Observation order inside each execution is preserved (it fixes the
    ``<execution_id>-o<k>`` ids). When ``topology`` is given, property ids and
    procedure versions must exist in it.

    Every raw observation is preserved as given. An observation whose type or
    unit label differs from the property's declared type or unit is NOT
    rejected: it loads unchanged so that history_stats groups it separately
    and the detector excludes it from count and bounds at query time (A5).
    Units are stored exactly as given; grouping compares the stored unit
    strings, with null (None) as its own value distinct from any string.

    Load errors remain for: missing keys, duplicate execution ids, unknown
    property ids or procedure versions (with a topology), unknown type labels,
    and a non-null value that disagrees with the observation's OWN type label.
    """
    name = os.fspath(path)
    doc = _read_json(path)
    execs_raw = _require(doc, "executions", list, "document", name)

    declared: set[str] = set()
    versions: set[str] | None = None
    if topology is not None:
        declared = {p.property_id for p in topology.property_ownership}
        versions = {t.version for t in topology.procedure_targets}

    out: list[ExecutionRecord] = []
    seen_exec: set[str] = set()
    for i, ex in enumerate(execs_raw):
        where = f"executions[{i}]"
        eid = _require(ex, "execution_id", str, where, name)
        ver = _require(ex, "procedure_version_id", str, where, name)
        outcome = _require(ex, "outcome", str, where, name)
        action = _require(ex, "action_time", str, where, name)
        obs_raw = _require(ex, "observations", list, where, name)
        if eid in seen_exec:
            raise FixtureLoadError(f"{name}: {where} duplicate execution_id '{eid}'")
        seen_exec.add(eid)
        if versions is not None and ver not in versions:
            raise FixtureLoadError(f"{name}: {where} unknown procedure version '{ver}'")

        obs: list[ObservationRecord] = []
        for k, o in enumerate(obs_raw):
            ow = f"{where}.observations[{k}]"
            prop = _require(o, "property_id", str, ow, name)
            typ = _require(o, "type", str, ow, name)
            unit = _opt_unit(o, ow, name)
            at = _require(o, "observed_at", str, ow, name)
            conflict = _require(o, "conflict", bool, ow, name)
            if "value" not in o:
                raise FixtureLoadError(f"{name}: {ow} lacks required key 'value'")
            value = o["value"]
            if typ not in KNOWN_TYPES:
                raise FixtureLoadError(f"{name}: {ow} unknown type '{typ}'")
            if topology is not None and prop not in declared:
                raise FixtureLoadError(f"{name}: {ow} unknown property id '{prop}'")
            if value is not None:
                _check_value_kind(value, typ, ow, name)
            obs.append(ObservationRecord(prop, value, typ, unit, at, conflict))
        out.append(ExecutionRecord(eid, ver, outcome, action, tuple(obs)))
    return tuple(out)


__all__ = ["check_not_private", "check_observation", "read_history", "read_topology_view", "KNOWN_TYPES"]
