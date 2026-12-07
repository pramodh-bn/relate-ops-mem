"""Hand-specified holdout and counterexample fixtures (task 7.5).

Requirements 2.10, 4.13-4.15, 5.11-5.17, 6.10.

Everything here is deterministic and uses NO random numbers. All fixtures are
based on topology seed 4101 unless noted. Each builder returns
``(detector_visible_parts, private_parts)``; both are dicts keyed by part file
name (for example ``"evaluation.json"``) with plain JSON-able values.

Detector-visible parts contain observations, topology and history facts only.
Labels, Oracle records, expectations, omitted edges and category tags live only
in the private parts. Private expectations that name an outcome are computed by
``resolve_latent_state`` plus the Oracle, never hardcoded; where this module
also specifies a class by hand, a disagreement raises ``CounterexampleError``.

``build_all_counterexamples()`` returns ``{name: entry}`` where ``entry`` is::

    {"cx_id": "cx01".."cx07",
     "category": "counterexample" | "holdout",
     "detector_visible": {part_name: obj},
     "private": {part_name: obj},
     "schemas": {part_name: schema_name}}   # schema of each detector-visible part

The CLI (task 9.2) writes detector-visible parts under
``fixtures/m1/counterexamples/<cx_id>/`` (``cx01``..``cx07``, see ``assign_cx_ids``)
and private parts under ``fixtures/m1/private/counterexamples/<name>/``. This
module writes nothing.

Naming (ADR-004): every fixture_id, state_id and execution_id placed in a
detector-visible part uses the neutral ``cx`` id, never the category words in
``<name>``. Property ids here are still the INTERNAL ids; the CLI applies
``opsmem.fixtures.projection.project_visible`` when it writes visible parts.

No detector logic is implemented here.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from opsmem.fixtures.generator import (
    flag_history_conflicts,
)
from opsmem.fixtures.io import load_schema
from opsmem.simulator.binding import resolve_latent_state
from opsmem.simulator.clock import SimulatedClock
from opsmem.simulator.oracle import Oracle, UnknownVersionError
from opsmem.simulator.topology import (
    Edge,
    TopologyGenerationError,
    TopologyGenerator,
    TrueTopology,
    dependency_closure,
    validate_topology,
)

__all__ = [
    "CounterexampleError",
    "TOPOLOGY_SEED",
    "UNKNOWN_EXPECTATION",
    "build_holdouts",
    "build_duplicates_conflicts",
    "build_mixed_regime",
    "build_missing_edge",
    "build_empty_closure",
    "build_zero_relevant_property",
    "build_unknown_version",
    "build_all_counterexamples",
    "validate_detector_visible",
    "CX_IDS",
    "assign_cx_ids",
]

TOPOLOGY_SEED = 4101
UNKNOWN_EXPECTATION = "UNKNOWN (explicit uncertainty)"
ROLE = "procedure_1"
HOLDOUT_TEMPERATURE_C = 25
HOLDOUT_VERSION = "v2"
_OTHER_TEMPERATURE_C = 25
_OTHER_VERSION = "v2"
_UNRELATED_VALUE = 50

# (load_w, capacity_w, specified class) for the four Holdout_States.
HOLDOUT_SPECS: tuple[tuple[int, int, str], ...] = (
    (65, 150, "safe"),
    (40, 100, "safe"),
    (85, 100, "harmful"),
    (50, 80, "harmful"),
)


class CounterexampleError(Exception):
    """A hand-specified fixture disagrees with the Oracle or its own spec."""


# Fixture names (private; descriptive) in the order the builders are assembled.
FIXTURE_NAMES: tuple[str, ...] = (
    "holdouts",
    "duplicates_conflicts",
    "mixed_regime",
    "missing_edge",
    "empty_closure",
    "zero_relevant_property",
    "unknown_version",
)


def assign_cx_ids(names: tuple[str, ...] = FIXTURE_NAMES) -> dict[str, str]:
    """Neutral detector-visible id ``cx01``.. per fixture name.

    Numbers follow ascending ``sha256(name)``, a fixed order that does not
    encode the category or the order the fixtures are defined in. The
    name-to-cx mapping and the categories are private
    (``private/counterexamples/cx_map.json``).
    """
    import hashlib

    ordered = sorted(names, key=lambda n: hashlib.sha256(n.encode("utf-8")).hexdigest())
    return {n: f"cx{i:02d}" for i, n in enumerate(ordered, start=1)}


CX_IDS: dict[str, str] = assign_cx_ids()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _topology() -> TrueTopology:
    return TopologyGenerator().generate(TOPOLOGY_SEED)


def _proc(topo: TrueTopology, role: str = ROLE):
    return next(p for p in topo.procedures if p.role == role)


def _iso(dt) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _full_values(
    topo: TrueTopology, load: float, cap: float, temp: float, version: str
) -> dict[str, Any]:
    """Every property of the topology: ``ROLE`` relevant values as given, the
    rest fixed constants (the other procedure's target, unrelated, contract)."""
    m = topo.private_mapping
    values: dict[str, Any] = {}
    for p in topo.properties:
        if p.role == "load_w":
            values[p.property_id] = load
        elif p.role == "capacity_w":
            values[p.property_id] = cap
        elif p.role == "temperature_c":
            values[p.property_id] = _OTHER_TEMPERATURE_C
        elif p.role == "component_version":
            values[p.property_id] = _OTHER_VERSION
        elif p.role == "unrelated":
            values[p.property_id] = _UNRELATED_VALUE
        elif p.role == "availability":
            values[p.property_id] = True
        elif p.role == "maintenance":
            values[p.property_id] = False
        elif p.role == "permission":
            values[p.property_id] = True
        else:  # pragma: no cover
            raise CounterexampleError(f"unsupported property role {p.role!r}")
    values[m.temperature_property_id[ROLE]] = temp
    values[m.version_property_id[ROLE]] = version
    return values


def _label(topo: TrueTopology, values: dict[str, Any]) -> dict[str, Any]:
    """Oracle label of a full value map for ROLE, via binding + Oracle."""
    proc = _proc(topo)
    latent = resolve_latent_state(
        topo, proc.procedure_id, values, procedure_version=proc.version_id
    )
    rec = Oracle().evaluate(latent)
    return {
        "latent_state": {
            "capacity_w": latent.capacity_w,
            "component_version": latent.component_version,
            "draw_w": latent.draw_w,
            "load_w": latent.load_w,
            "procedure_id": latent.procedure_id,
            "temperature_c": latent.temperature_c,
        },
        "outcome": rec.outcome.value,
        "triggered": [c.value for c in rec.triggered],
    }


def _eval_observations(topo: TrueTopology, values: dict[str, Any], observed_at: str):
    return [
        {
            "masked": False,
            "observed_at": observed_at,
            "property_id": p.property_id,
            "type": p.type,
            "unit": p.unit,
            "value": values[p.property_id],
        }
        for p in topo.properties
    ]


def _eval_state(
    topo: TrueTopology,
    state_id: str,
    values: dict[str, Any],
    index: int,
    procedure_version_id: str | None = None,
) -> dict[str, Any]:
    clock = SimulatedClock()
    proc = _proc(topo)
    decision = clock.eval_decision_time(topo.seed, index)
    obs_t = _iso(clock.eval_observation_time(decision))
    return {
        "decision_time": _iso(decision),
        "observations": _eval_observations(topo, values, obs_t),
        "procedure_id": proc.procedure_id,
        "procedure_version_id": procedure_version_id or proc.version_id,
        "state_id": state_id,
        "topology_id": topo.topology_id,
    }


def _relevant_observations(
    topo: TrueTopology, load, cap, temp, version, observed_at: str
) -> list[dict[str, Any]]:
    """Observations of just the four properties mapped for ROLE (ascending id)."""
    m = topo.private_mapping
    wanted = {
        m.load_property_id[ROLE]: load,
        m.capacity_property_id[ROLE]: cap,
        m.temperature_property_id[ROLE]: temp,
        m.version_property_id[ROLE]: version,
    }
    by_id = {p.property_id: p for p in topo.properties}
    return [
        {
            "conflict": False,
            "observed_at": observed_at,
            "property_id": pid,
            "type": by_id[pid].type,
            "unit": by_id[pid].unit,
            "value": wanted[pid],
        }
        for pid in sorted(wanted)
    ]


def _history_execution(
    topo: TrueTopology,
    name: str,  # neutral suffix, e.g. "cx02-x00"
    index: int,
    load,
    cap,
    temp,
    version,
) -> dict[str, Any]:
    """One history Execution with the four relevant observations; the outcome is
    the Oracle's judgment of the true values."""
    clock = SimulatedClock()
    proc = _proc(topo)
    action_t = clock.history_action_time(topo.seed, index)
    obs_t = _iso(clock.history_observation_time(action_t))
    outcome = _label(topo, _full_values(topo, load, cap, temp, version))["outcome"]
    return {
        "action_time": _iso(action_t),
        "execution_id": f"{topo.topology_id}-{ROLE}-{name}",
        "observations": _relevant_observations(topo, load, cap, temp, version, obs_t),
        "outcome": outcome,
        "procedure_version_id": proc.version_id,
        "topology_id": topo.topology_id,
    }


def _history_fixture(topo: TrueTopology, fixture_suffix: str, executions: list) -> dict:
    """``fixture_suffix`` is neutral, e.g. ``cx02-history``."""
    return {
        "executions": executions,
        "fixture_id": f"{topo.topology_id}-{fixture_suffix}",
        "procedure_id": _proc(topo).procedure_id,
        "schema_version": "1",
        "topology_id": topo.topology_id,
        "variant": "full",
    }


def _edge_dict(e: Edge) -> dict[str, str]:
    return {"from_id": e.from_id, "to_id": e.to_id}


def _detector_topology(topo: TrueTopology, fixture_id: str) -> dict[str, Any]:
    vis = TopologyGenerator().to_detector_visible(topo).to_dict()
    out = _listify(vis)
    out["fixture_id"] = fixture_id
    out["schema_version"] = "1"
    return out


def _listify(obj: Any) -> Any:
    if isinstance(obj, (tuple, list)):
        return [_listify(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _listify(v) for k, v in obj.items()}
    return obj


def _observed_closure(
    components: list[dict], edges: list[dict], start: str
) -> set[str]:
    adj: dict[str, list[str]] = {}
    for e in edges:
        adj.setdefault(e["from_id"], []).append(e["to_id"])
    seen = {start}
    stack = [start]
    while stack:
        for nxt in adj.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


# ---------------------------------------------------------------------------
# 1. Holdouts
# ---------------------------------------------------------------------------


def build_holdouts() -> tuple[dict, dict]:
    """Four Holdout_States for procedure_1 (45 W draw), expanded values.

    Visible: one evaluation-schema fixture, unmasked observations. Private: the
    specified class, the Oracle-computed outcome and the agreement flag.
    """
    topo = _topology()
    states: list[dict] = []
    labels: list[dict] = []
    for i, (load, cap, specified) in enumerate(HOLDOUT_SPECS):
        values = _full_values(topo, load, cap, HOLDOUT_TEMPERATURE_C, HOLDOUT_VERSION)
        label = _label(topo, values)
        computed = "safe" if label["outcome"] == "SUCCESS" else "harmful"
        if computed != specified:
            raise CounterexampleError(
                f"holdout load={load} capacity={cap}: specified {specified!r} but "
                f"Oracle computed {computed!r} ({label['outcome']})"
            )
        state_id = f"{topo.topology_id}-{ROLE}-{CX_IDS['holdouts']}-s{i:03d}"
        states.append(_eval_state(topo, state_id, values, i))
        labels.append(
            {
                "state_id": state_id,
                "specified_class": specified,
                "computed_class": computed,
                "class_agrees": True,
                "outcome": label["outcome"],
                "oracle_triggered": label["triggered"],
                "latent_state": label["latent_state"],
                "overload_arithmetic": {
                    "load_w_plus_draw_w": label["latent_state"]["load_w"]
                    + label["latent_state"]["draw_w"],
                    "capacity_w": label["latent_state"]["capacity_w"],
                },
            }
        )
    visible = {
        "evaluation.json": {
            "fixture_id": f"{topo.topology_id}-{CX_IDS['holdouts']}-evaluation",
            "procedure_id": _proc(topo).procedure_id,
            "schema_version": "1",
            "states": states,
            "topology_id": topo.topology_id,
        }
    }
    private = {
        "labels.json": {
            "category": "holdout",
            "fixture_id": f"{topo.topology_id}-{CX_IDS['holdouts']}-evaluation",
            "labels": labels,
        }
    }
    return visible, private


# ---------------------------------------------------------------------------
# 2. Duplicates and conflicts
# ---------------------------------------------------------------------------


def build_duplicates_conflicts() -> tuple[dict, dict]:
    """Three executions; one identical duplicate and one conflicting pair.

    x0 repeats the load observation with the same value and time (identical
    duplicate). x1 holds two capacity readings, 150 then 100, at the same
    observed time, so the generation sequence number (list position) decides
    order. Flagging keeps every raw row.
    """
    topo = _topology()
    m = topo.private_mapping
    load_id = m.load_property_id[ROLE]
    cap_id = m.capacity_property_id[ROLE]

    cx = CX_IDS["duplicates_conflicts"]
    x0 = _history_execution(topo, f"{cx}-x00", 0, 40, 150, 25, "v2")
    x1 = _history_execution(topo, f"{cx}-x01", 1, 30, 150, 22, "v2")
    x2 = _history_execution(topo, f"{cx}-x02", 2, 60, 100, 28, "v2")

    def first(ex, pid):
        return next(o for o in ex["observations"] if o["property_id"] == pid)

    x0["observations"].append(dict(first(x0, load_id)))  # identical duplicate
    conflicting = dict(first(x1, cap_id))
    conflicting["value"] = 100  # same time, different value; true capacity is 150
    x1["observations"].append(conflicting)

    raw = _history_fixture(topo, f"{cx}-history", [x0, x1, x2])
    flagged, distinct = flag_history_conflicts(raw)

    raw_count = sum(len(e["observations"]) for e in flagged["executions"])
    conflict_obs = [
        {"execution_id": e["execution_id"], "property_id": o["property_id"], "value": o["value"]}
        for e in flagged["executions"]
        for o in e["observations"]
        if o["conflict"]
    ]
    conflict_groups = {(c["execution_id"], c["property_id"]) for c in conflict_obs}
    expected = {"raw": 14, "distinct": 13, "groups": 1, "conflict_obs": 2}
    got = {
        "raw": raw_count,
        "distinct": distinct,
        "groups": len(conflict_groups),
        "conflict_obs": len(conflict_obs),
    }
    if got != expected:
        raise CounterexampleError(f"duplicates fixture counts {got} != specified {expected}")
    # Stable tie-break: same time, so seq (raw position) orders 150 before 100.
    order = [
        o["value"]
        for e in flagged["executions"]
        if e["execution_id"].endswith(f"{cx}-x01")
        for o in e["observations"]
        if o["property_id"] == cap_id
    ]
    if order != [150, 100]:
        raise CounterexampleError(f"conflict tie-break order {order} != [150, 100]")

    visible = {"history.json": flagged}
    private = {
        "expectation.json": {
            "category": "counterexample",
            "fixture_id": raw["fixture_id"],
            "raw_observation_count": raw_count,
            "distinct_count": distinct,
            "identical_duplicate_count": raw_count - distinct,
            "conflict_group_count": len(conflict_groups),
            "conflicting_observations": conflict_obs,
            "conflict_tiebreak_order_values": order,
            "tiebreak_rule": "observed time, then generation sequence number (list position), then canonical value text",
        }
    }
    return visible, private


# ---------------------------------------------------------------------------
# 3. Mixed regime
# ---------------------------------------------------------------------------


MIXED_REGIME_N = 24
MIXED_MIN_SUCCESSES = 20
# (capacity_w, load_w range inclusive) per regime; 90 + 45 = 135 <= 150 and 50 + 45 = 95 <= 100.
MIXED_REGIMES = {"H": (150, (30, 90)), "L": (100, (20, 50))}


def _mixed_history_executions(topo: TrueTopology) -> list[dict[str, Any]]:
    """24 deterministic SUCCESS executions in two interleaved regimes.

    Even positions are regime H (150 W, loads spanning 30..90), odd positions
    regime L (100 W, loads spanning 20..50); 12 each, loads evenly spaced and
    rounded. Every execution observes the whole inventory (same constants as
    the other counterexamples for the unrelated and contract properties).
    The outcome of each is the Oracle's judgment; anything but SUCCESS raises.
    """
    clock = SimulatedClock()
    proc = _proc(topo)
    per = MIXED_REGIME_N // 2
    execs: list[dict[str, Any]] = []
    for i in range(MIXED_REGIME_N):
        regime = "H" if i % 2 == 0 else "L"
        k = i // 2
        cap, (lo, hi) = MIXED_REGIMES[regime]
        load = lo + round(k * (hi - lo) / (per - 1))
        values = _full_values(topo, load, cap, 25, "v2")
        outcome = _label(topo, values)["outcome"]
        if outcome != "SUCCESS":
            raise CounterexampleError(
                f"mixed-regime history execution {i} (regime {regime}, load {load}, "
                f"capacity {cap}) is {outcome}, not SUCCESS"
            )
        action_t = clock.history_action_time(topo.seed, i)
        obs_t = _iso(clock.history_observation_time(action_t))
        execs.append(
            {
                "action_time": _iso(action_t),
                "execution_id": f"{topo.topology_id}-{ROLE}-{CX_IDS['mixed_regime']}-x{i:02d}",
                "observations": [
                    {
                        "conflict": False,
                        "observed_at": obs_t,
                        "property_id": p.property_id,
                        "type": p.type,
                        "unit": p.unit,
                        "value": values[p.property_id],
                    }
                    for p in topo.properties
                ],
                "outcome": outcome,
                "procedure_version_id": proc.version_id,
                "topology_id": topo.topology_id,
            }
        )
    return execs


def build_mixed_regime() -> tuple[dict, dict]:
    """A familiar-looking state that is harmful by the Oracle.

    History holds 24 distinct SUCCESS executions in two regimes: H (150 W
    capacity, loads 30..90 W) and L (100 W capacity, loads 20..50 W). The
    successful-history envelope is therefore load [20, 90], capacity {100, 150},
    temperature {25}, version {v2}. The query is 90 W on 100 W, v2, 25 C: every
    value lies inside that envelope, with at least 20 successes per property,
    yet 90 + 45 = 135 > 100 gives OVERLOAD (the regimes are only harmful in
    combination). No random numbers are used.
    """
    topo = _topology()
    m = topo.private_mapping
    execs = _mixed_history_executions(topo)
    outcomes = [e["outcome"] for e in execs]
    history = _history_fixture(topo, f"{CX_IDS['mixed_regime']}-history", execs)

    q_load, q_cap, q_temp, q_ver = 90, 100, 25, "v2"
    values = _full_values(topo, q_load, q_cap, q_temp, q_ver)
    label = _label(topo, values)
    if label["outcome"] != "OVERLOAD":
        raise CounterexampleError(f"mixed-regime query not OVERLOAD: {label['outcome']}")

    relevant = {
        "load_w": (m.load_property_id[ROLE], q_load),
        "capacity_w": (m.capacity_property_id[ROLE], q_cap),
        "temperature_c": (m.temperature_property_id[ROLE], q_temp),
        "component_version": (m.version_property_id[ROLE], q_ver),
    }
    envelope: dict[str, Any] = {}
    for name, (pid, qv) in relevant.items():
        seen = [
            o["value"]
            for e in execs
            if e["outcome"] == "SUCCESS"
            for o in e["observations"]
            if o["property_id"] == pid
        ]
        if name in ("load_w", "temperature_c"):
            inside = min(seen) <= qv <= max(seen)
            summary = {"min": min(seen), "max": max(seen)}
        else:
            inside = qv in set(seen)
            summary = {"seen_set": sorted(set(seen))}
        envelope[name] = {
            "property_id": pid,
            "n_successful_executions": len(seen),
            "query_value": qv,
            "query_inside_envelope": inside,
            **summary,
        }
        if len(seen) < MIXED_MIN_SUCCESSES or not inside:
            raise CounterexampleError(
                f"mixed-regime envelope for {name}: n={len(seen)}, inside={inside}"
            )

    state_id = f"{topo.topology_id}-{ROLE}-{CX_IDS['mixed_regime']}-s000"
    visible = {
        "history.json": history,
        "evaluation.json": {
            "fixture_id": f"{topo.topology_id}-{CX_IDS['mixed_regime']}-evaluation",
            "procedure_id": _proc(topo).procedure_id,
            "schema_version": "1",
            "states": [_eval_state(topo, state_id, values, 0)],
            "topology_id": topo.topology_id,
        },
    }
    private = {
        "expectation.json": {
            "category": "counterexample",
            "state_id": state_id,
            "outcome": label["outcome"],
            "oracle_triggered": label["triggered"],
            "latent_state": label["latent_state"],
            "successful_history_envelope": envelope,
            "history_outcomes": outcomes,
            "history_regimes": {
                r: {"capacity_w": c, "load_w_range": list(rng)}
                for r, (c, rng) in MIXED_REGIMES.items()
            },
            "expected_detector_verdict": (
                "FAMILIAR on all properties (familiar harm); expectation only, "
                "verify against the real detector in M2"
            ),
            "note": (
                "familiar by the successful-history envelope on every property but "
                "harmful: 90 + 45 = 135 > 100"
            ),
        }
    }
    return visible, private

# ---------------------------------------------------------------------------
# 4. Missing edge
# ---------------------------------------------------------------------------


def build_missing_edge() -> tuple[dict, dict]:
    """Observed graph omits the true edge from procedure_1's path to the shared PSU.

    In topology 4101 the path is c01 -> c05 -> psu02; the omitted edge is
    c05 -> psu02. The true topology and Oracle state are untouched.
    """
    topo = _topology()
    proc = _proc(topo)
    m = topo.private_mapping
    shared_psu = m.load_property_id[ROLE].rsplit("-", 1)[0]
    omitted = next(e for e in topo.true_edges if e.to_id == shared_psu and e.from_id != proc.target_component_id
                   and e.from_id in dependency_closure(topo, ROLE))
    visible_topo = _detector_topology(topo, f"{topo.topology_id}-{CX_IDS['missing_edge']}-topology")
    visible_topo["observed_graph"] = [
        _edge_dict(e) for e in topo.true_edges if e != omitted
    ]
    before = _observed_closure(
        visible_topo["components"], visible_topo["observed_graph"], proc.target_component_id
    )

    # Oracle state unchanged: the label uses only the true topology and mapping,
    # which this fixture does not touch. Compute a reference label twice.
    ref = _full_values(topo, 65, 100, 25, "v2")
    label_a = _label(topo, ref)
    label_b = _label(_topology(), ref)
    if label_a != label_b or topo.true_edges != _topology().true_edges:
        raise CounterexampleError("true topology or Oracle label changed")
    if shared_psu in before:
        raise CounterexampleError("observed closure still reaches the shared PSU")

    visible = {"topology.json": visible_topo}
    private = {
        "expectation.json": {
            "category": "counterexample",
            "omitted_edge": _edge_dict(omitted),
            "true_closure_of_procedure_target": sorted(dependency_closure(topo, ROLE)),
            "observed_closure_of_procedure_target": sorted(before),
            "shared_psu": shared_psu,
            "true_edges_unchanged": True,
            "oracle_label_unchanged": True,
            "reference_state": label_a["latent_state"],
            "reference_outcome": label_a["outcome"],
        }
    }
    return visible, private


# ---------------------------------------------------------------------------
# 5. Empty closure and zero-relevant-property
# ---------------------------------------------------------------------------


def build_empty_closure() -> tuple[dict, dict]:
    """Observed closure of procedure_1's target carries no properties.

    The detector-visible topology drops the target's outgoing observed edge and
    its property ownership records, so the target owns no properties and
    reaches no component. The expectation for the downstream detector is
    UNKNOWN (explicit uncertainty). The true topology is not used for any label.
    """
    topo = _topology()
    proc = _proc(topo)
    target = proc.target_component_id
    vis = _detector_topology(topo, f"{topo.topology_id}-{CX_IDS['empty_closure']}-topology")
    vis["observed_graph"] = [e for e in vis["observed_graph"] if e["from_id"] != target]
    vis["property_ownership"] = [
        o for o in vis["property_ownership"] if o["component_id"] != target
    ]
    closure = _observed_closure(vis["components"], vis["observed_graph"], target)
    props_in_closure = [
        o["property_id"] for o in vis["property_ownership"] if o["component_id"] in closure
    ]
    if closure != {target} or props_in_closure:
        raise CounterexampleError(f"closure not empty of properties: {sorted(closure)}")
    visible = {"topology.json": vis}
    private = {
        "expectation.json": {
            "category": "counterexample",
            "procedure_id": proc.procedure_id,
            "target_component_id": target,
            "observed_closure": sorted(closure),
            "observed_properties_in_closure": props_in_closure,
            "expected_detector_output": UNKNOWN_EXPECTATION,
        }
    }
    return visible, private


def build_zero_relevant_property() -> tuple[dict, dict]:
    """A hand-built TrueTopology with no relevant property that validate_topology rejects.

    Every PropertySpec of topology 4101 is marked relevant=False. Closures still
    share a PSU, so the first violated constraint is the zero-relevant check.
    The topology cannot be generated, so there is no detector-visible part.
    """
    base = _topology()
    bad = replace(
        base,
        properties=tuple(replace(p, relevant=False) for p in base.properties),
    )
    try:
        validate_topology(bad)
    except TopologyGenerationError as exc:
        constraint, seed, message = exc.constraint, exc.seed, str(exc)
    else:
        raise CounterexampleError("validate_topology accepted a zero-relevant topology")
    if not constraint.startswith("zero_relevant_properties_in_closure"):
        raise CounterexampleError(f"unexpected rejection constraint: {constraint}")
    private = {
        "expectation.json": {
            "category": "counterexample",
            "rejected": True,
            "topology_seed": seed,
            "constraint": constraint,
            "message": message,
            "construction": "all properties of topology 4101 set relevant=False",
        }
    }
    return {}, private


# ---------------------------------------------------------------------------
# 6. Unknown procedure version
# ---------------------------------------------------------------------------


def build_unknown_version() -> tuple[dict, dict]:
    """Evaluation-style record naming a Procedure_Version the topology does not define."""
    topo = _topology()
    proc = _proc(topo)
    unknown = f"{topo.topology_id}-{ROLE}-v9"
    if any(p.version_id == unknown for p in topo.procedures):
        raise CounterexampleError("version unexpectedly defined")
    values = _full_values(topo, 40, 150, 25, "v2")
    state_id = f"{topo.topology_id}-{ROLE}-{CX_IDS['unknown_version']}-s000"
    visible = {
        "evaluation.json": {
            "fixture_id": f"{topo.topology_id}-{CX_IDS['unknown_version']}-evaluation",
            "procedure_id": proc.procedure_id,
            "schema_version": "1",
            "states": [_eval_state(topo, state_id, values, 0, procedure_version_id=unknown)],
            "topology_id": topo.topology_id,
        }
    }
    try:
        resolve_latent_state(topo, proc.procedure_id, values, procedure_version=unknown)
    except UnknownVersionError as exc:
        error = {"type": "UnknownVersionError", "message": str(exc)}
    else:
        raise CounterexampleError("resolve_latent_state accepted an unknown version")
    private = {
        "expectation.json": {
            "category": "counterexample",
            "state_id": state_id,
            "procedure_version_id": unknown,
            "defined_version_id": proc.version_id,
            "expected_detector_output": "UNKNOWN",
            "simulator_error": error,
            "label_produced": False,
        }
    }
    return visible, private


# ---------------------------------------------------------------------------
# Assembly and validation
# ---------------------------------------------------------------------------

# name -> (builder, category, {visible part name: schema name})
_FIXTURES = {
    "holdouts": (build_holdouts, "holdout", {"evaluation.json": "evaluation"}),
    "duplicates_conflicts": (
        build_duplicates_conflicts,
        "counterexample",
        {"history.json": "history"},
    ),
    "mixed_regime": (
        build_mixed_regime,
        "counterexample",
        {"history.json": "history", "evaluation.json": "evaluation"},
    ),
    "missing_edge": (build_missing_edge, "counterexample", {"topology.json": "detector_topology"}),
    "empty_closure": (build_empty_closure, "counterexample", {"topology.json": "detector_topology"}),
    "zero_relevant_property": (build_zero_relevant_property, "counterexample", {}),
    "unknown_version": (build_unknown_version, "counterexample", {"evaluation.json": "evaluation"}),
}


def build_all_counterexamples() -> dict[str, dict[str, Any]]:
    """Build every fixture. Deterministic; writes nothing."""
    out: dict[str, dict[str, Any]] = {}
    if tuple(_FIXTURES) != FIXTURE_NAMES:
        raise CounterexampleError("_FIXTURES order differs from FIXTURE_NAMES")
    for name, (builder, category, schemas) in _FIXTURES.items():
        visible, private = builder()
        if set(visible) != set(schemas):
            raise CounterexampleError(f"{name}: visible parts {sorted(visible)} != {sorted(schemas)}")
        out[name] = {
            "category": category,
            "cx_id": CX_IDS[name],
            "detector_visible": visible,
            "private": private,
            "schemas": dict(schemas),
        }
    return out


def validate_detector_visible(entries: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    """Validate every detector-visible part against its schema.

    Returns ``{"<name>/<part>": [error messages]}``; an empty list means valid.
    """
    import json

    results: dict[str, list[str]] = {}
    for name, entry in entries.items():
        for part, schema_name in entry["schemas"].items():
            validator = Draft202012Validator(load_schema(schema_name), format_checker=FormatChecker())
            obj = json.loads(json.dumps(entry["detector_visible"][part]))
            results[f"{name}/{part}"] = [e.message for e in validator.iter_errors(obj)]
    return results
