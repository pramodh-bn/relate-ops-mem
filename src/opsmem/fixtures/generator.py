"""Fixture generator skeleton (task 7.1). Task 7.2 adds history generation.

Stream setup and the seed guard live in ``opsmem.fixtures.streams``.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from opsmem.fixtures.canonical_json import canonical_text, sort_conflict_group
from opsmem.simulator.binding import resolve_latent_state
from opsmem.simulator.clock import SimulatedClock
from opsmem.simulator.oracle import Oracle
from opsmem.simulator.topology import ROLES, TrueTopology
from opsmem.fixtures.streams import (
    STREAM_OFFSETS,
    TOPOLOGY_SEEDS,
    DuplicateStreamSeedError,
    check_seed_distinctness,
    make_streams,
    stream_seeds,
)

__all__ = [
    "generate_history",
    "generate_evaluation",
    "OracleLabelError",
    "HistoryLabelError",
    "flag_conflicts",
    "flag_history_conflicts",
    "MAX_ATTEMPTS",
    "TARGET_SUCCESSES",
    "SPARSE_SUCCESSES",
    "STREAM_OFFSETS",
    "TOPOLOGY_SEEDS",
    "DuplicateStreamSeedError",
    "check_seed_distinctness",
    "make_streams",
    "stream_seeds",
]


# ---------------------------------------------------------------------------
# History generation (task 7.2; Requirement 4)
# ---------------------------------------------------------------------------
"""
History stream (seed = topology_seed + 4000): one continuous ``random.Random``
per Topology, never reseeded. Procedure_1's attempts are generated first
(attempt 0, 1, ...), then procedure_2's. Procedure order: ``ROLES``.

Per attempt, the draws below are made in this fixed order, iterating the
topology property inventory in ascending ``property_id`` order (the order of
``TrueTopology.properties``). Every property is sampled on every attempt, so
the number of draws per attempt is constant (one per property, none skipped):

  role capacity_w          rng.choice([100, 150])            100 or 150 W, p=.5 each
  role load_w              rng.randint(15, 90)  procedure_1  uniform integer, no clipping
                           rng.randint(25, 100) procedure_2  (+10 W shift, no clipping)
  role temperature_c       rng.randint(18, 35)               every target's temperature
  role component_version   "v1" if rng.random() < 0.9 else "v2"   (every target's version)
  role unrelated           rng.randint(15, 90)               numeric family; every unrelated
                                                             property is float-typed, so no
                                                             categorical family is used
  role availability        rng.random() < 0.95
  role maintenance         rng.random() < 0.05
  role permission          rng.random() < 0.95

The temperature and version properties of the other procedure's target are
sampled from the same families but are not read by the Oracle for this
procedure (the Private_Mapping selects the four relevant ids).

DESIGN CHOICE: each Execution records pre-action Observations of EVERY
property in the topology inventory (all detector-visible properties), so Arm B
sees the full observed inventory. The history fixture contains the Execution
outcome but never latent-state copies, Oracle records or relevance flags.

Clock: action index = 0 + attempt (procedure_1) or 1000 + attempt
(procedure_2); action time ORIGIN + 120 s * index; observations 5 s before.

Outcome label: ``resolve_latent_state(..., procedure_version=<defined version>)``
then ``Oracle.evaluate``. No detector output, envelope or learned bound is used
to accept or reject a sampled state. Every failure is retained. A shortfall
(< 30 successes in 1000 attempts) is recorded and never resampled.
"""

class HistoryLabelError(Exception):
    """A history attempt could not be labeled by binding or the Oracle."""

    def __init__(
        self, topology_seed: int, procedure_role: str, attempt_index: int, cause: str = ""
    ) -> None:
        self.topology_seed = topology_seed
        self.procedure_role = procedure_role
        self.attempt_index = attempt_index
        super().__init__(
            f"cannot compute Oracle label for history of topology seed {topology_seed}, "
            f"procedure role {procedure_role}, attempt index {attempt_index}"
            + (f": {cause}" if cause else "")
        )


MAX_ATTEMPTS = 1000
TARGET_SUCCESSES = 30
SPARSE_SUCCESSES = 10
PROCEDURE_INDEX_OFFSET = {"procedure_1": 0, "procedure_2": 1000}
LOAD_RANGE = {"procedure_1": (15, 90), "procedure_2": (25, 100)}
CAPACITIES_W = (100, 150)
TEMPERATURE_RANGE_C = (18, 35)
P_VERSION_V1 = 0.9
UNRELATED_RANGE = (15, 90)
P_CONTRACT = {"availability": 0.95, "maintenance": 0.05, "permission": 0.95}


def _iso(dt) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _sample_state(topology: TrueTopology, role: str, rng: random.Random) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for p in topology.properties:  # ascending property_id
        if p.role == "capacity_w":
            values[p.property_id] = rng.choice(CAPACITIES_W)
        elif p.role == "load_w":
            values[p.property_id] = rng.randint(*LOAD_RANGE[role])
        elif p.role == "temperature_c":
            values[p.property_id] = rng.randint(*TEMPERATURE_RANGE_C)
        elif p.role == "component_version":
            values[p.property_id] = "v1" if rng.random() < P_VERSION_V1 else "v2"
        elif p.role == "unrelated":
            values[p.property_id] = rng.randint(*UNRELATED_RANGE)
        elif p.role in P_CONTRACT:
            values[p.property_id] = rng.random() < P_CONTRACT[p.role]
        else:  # pragma: no cover - topology generator defines no other role
            raise ValueError(f"unsupported property role {p.role!r}")
    return values


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def generate_history(
    true_topology: TrueTopology, history_rng: random.Random
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Generate the History_Fixture content and statistics for one Topology.

    ``history_rng`` must be the topology's history stream (seed + 4000).
    Returns ``(history, stats)``. ``history`` is
    ``{"full": {role: fixture}, "sparse": {role: fixture}}``; every fixture
    validates against ``history.schema.json``. ``stats`` is keyed by role.
    """
    topo = true_topology
    tid = topo.topology_id
    clock = SimulatedClock()
    oracle = Oracle()
    m = topo.private_mapping
    history: dict[str, Any] = {"full": {}, "sparse": {}}
    stats: dict[str, Any] = {}

    for role in ROLES:
        proc = next(p for p in topo.procedures if p.role == role)
        executions: list[dict[str, Any]] = []
        success_ids: list[int] = []  # positions in `executions`
        outcomes: dict[str, int] = defaultdict(int)
        all_rel: dict[str, list[float]] = {k: [] for k in ("load_w", "capacity_w", "temperature_c", "version_v2")}
        ok_rel: dict[str, list[float]] = {k: [] for k in all_rel}
        attempts = 0
        while attempts < MAX_ATTEMPTS and len(success_ids) < TARGET_SUCCESSES:
            attempt = attempts
            attempts += 1
            values = _sample_state(topo, role, history_rng)
            try:
                state = resolve_latent_state(
                    topo, proc.procedure_id, values, procedure_version=proc.version_id
                )
                outcome = oracle.evaluate(state).outcome.value
            except Exception as exc:  # noqa: BLE001 - re-raised with seed, role, attempt
                raise HistoryLabelError(topo.seed, role, attempt, repr(exc)) from exc
            action_t = clock.history_action_time(
                topo.seed, PROCEDURE_INDEX_OFFSET[role] + attempt
            )
            obs_t = _iso(clock.history_observation_time(action_t))
            observations = [
                {
                    "conflict": False,
                    "observed_at": obs_t,
                    "property_id": p.property_id,
                    "type": p.type,
                    "unit": p.unit,
                    "value": values[p.property_id],
                }
                for p in topo.properties
            ]
            executions.append(
                {
                    "action_time": _iso(action_t),
                    "execution_id": f"{tid}-{role}-x{attempt:04d}",
                    "observations": observations,
                    "outcome": outcome,
                    "procedure_version_id": proc.version_id,
                    "topology_id": tid,
                }
            )
            outcomes[outcome] += 1
            rel = {
                "load_w": values[m.load_property_id[role]],
                "capacity_w": values[m.capacity_property_id[role]],
                "temperature_c": values[m.temperature_property_id[role]],
                "version_v2": 1 if values[m.version_property_id[role]] == "v2" else 0,
            }
            for k, v in rel.items():
                all_rel[k].append(v)
            if outcome == "SUCCESS":
                success_ids.append(len(executions) - 1)
                for k, v in rel.items():
                    ok_rel[k].append(v)

        def fixture(variant: str, execs: list[dict[str, Any]]) -> dict[str, Any]:
            return {
                "executions": execs,
                "fixture_id": f"{tid}-history-{role}-{variant}",
                "procedure_id": proc.procedure_id,
                "schema_version": "1",
                "topology_id": tid,
                "variant": variant,
            }

        history["full"][role] = fixture("full", executions)
        history["sparse"][role] = fixture(
            "sparse", [executions[i] for i in success_ids[:SPARSE_SUCCESSES]]
        )
        successes = len(success_ids)
        bias = {}
        for k in all_rel:
            ma, ms = _mean(all_rel[k]), _mean(ok_rel[k])
            bias[k] = {
                "mean_all_attempts": ma,
                "mean_successes": ms,
                "difference": None if ma is None or ms is None else ms - ma,
            }
        stats[role] = {
            "procedure_id": proc.procedure_id,
            "attempts": attempts,
            "successes": successes,
            "failures": attempts - successes,
            "failures_by_outcome": {
                o: outcomes.get(o, 0)
                for o in ("OVERLOAD", "THERMAL_FAILURE", "VERSION_INCOMPATIBLE")
            },
            "shortfall": successes < TARGET_SUCCESSES,
            "sparse_successes": min(successes, SPARSE_SUCCESSES),
            "selection_bias": bias,
        }
    return history, stats


# ---------------------------------------------------------------------------
# Duplicate / conflict flags (Requirements 4.11-4.13), reused by task 7.5
# ---------------------------------------------------------------------------


def flag_conflicts(records: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Flag conflicting duplicate observations.

    ``records`` are flat observation mappings with ``execution_id``,
    ``property_id``, ``observed_at``, ``value`` and optionally ``seq`` (the
    generation sequence number; defaults to input position). Every raw record
    is kept. Records sharing (execution_id, property_id) with identical values
    are not conflicting. If a group holds two or more distinct values (canonical
    JSON text), every record in the group gets ``conflict=True``.

    Returns ``(flagged_records, distinct_count)``. Output is ordered by
    (execution_id, property_id), and within a group by observed time, then
    ``seq``, then canonical value text. ``distinct_count`` counts distinct
    (execution_id, property_id, value) triples, so identical duplicates count once.
    """
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for i, r in enumerate(records):
        rec = dict(r)
        rec.setdefault("seq", i)
        groups[(rec["execution_id"], rec["property_id"])].append(rec)
    out: list[dict[str, Any]] = []
    distinct = 0
    for key in sorted(groups):
        group = sort_conflict_group(groups[key])
        values = {canonical_text(r["value"]) for r in group}
        distinct += len(values)
        conflict = len(values) > 1
        for r in group:
            r["conflict"] = conflict
            out.append(r)
    return out, distinct


def flag_history_conflicts(fixture: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Apply ``flag_conflicts`` to a history fixture dict (returns a new dict).

    Within each Execution, ``seq`` is the observation's position in the raw
    list. The ``seq`` key is not part of the history schema and is removed
    from the output. Returns ``(new_fixture, distinct_observation_count)``.
    """
    total = 0
    execs = []
    for ex in fixture["executions"]:
        flat = [
            {**o, "execution_id": ex["execution_id"], "seq": i}
            for i, o in enumerate(ex["observations"])
        ]
        flagged, n = flag_conflicts(flat)
        total += n
        obs = [
            {k: v for k, v in r.items() if k not in ("execution_id", "seq")} for r in flagged
        ]
        execs.append({**ex, "observations": obs})
    return {**fixture, "executions": execs}, total


# ---------------------------------------------------------------------------
# Evaluation generation (task 7.3; Requirement 5)
# ---------------------------------------------------------------------------
"""
Evaluation stream (seed = topology_seed + 1000): one continuous
``random.Random`` per Topology, never reseeded. Procedures in ``ROLES`` order
(procedure_1 first), state_index 0..99 within each procedure; 0-49 are
history-regime, 50-99 drift-regime. No arm parameter: states are identical for
every Arm.

Per state, one draw per property in ascending ``property_id`` order:
  history regime: exactly the ``_sample_state`` families of task 7.2
                  (capacity choice([100,150]); load randint(15,90) or (25,100)
                  for procedure_2; temperature randint(18,35); version
                  0.9/0.1 v1/v2; unrelated randint(15,90); contract inputs
                  random() < 0.95 / 0.05 / 0.95).
  drift regime:   capacity choice([80,100,150]); load randint(20,110);
                  temperature randint(18,45); version u=random(): v1 if
                  u<0.5, v2 if u<0.8 else v3; unrelated and contract inputs
                  as in history.

Masking stream (seed + 3000) is consumed once per observation in the order
procedure_id, state_index, property_id (one random() per observation).
Labels use the UNMASKED state. Clock: decision index = 100 * procedure_position
+ state_index (procedure_1 0-99, procedure_2 100-199) via
``SimulatedClock.eval_decision_time``; observations 5 s before.
"""

EVAL_STATES_PER_REGIME = 50
EVAL_STATES_PER_PROCEDURE = 100
DRIFT_CAPACITIES_W = (80, 100, 150)
DRIFT_LOAD_RANGE = (20, 110)
DRIFT_TEMPERATURE_RANGE_C = (18, 45)
DRIFT_VERSION_CUTS = (0.5, 0.8)  # cumulative: v1 0.5, v2 0.3, v3 0.2


class OracleLabelError(Exception):
    """An evaluation state could not be labeled by the Oracle."""

    def __init__(self, topology_seed: int, state_index: int, cause: str = "") -> None:
        self.topology_seed = topology_seed
        self.state_index = state_index
        super().__init__(
            f"cannot compute Oracle label for topology seed {topology_seed}, "
            f"state index {state_index}" + (f": {cause}" if cause else "")
        )


def _sample_drift_state(topology: TrueTopology, rng: random.Random) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for p in topology.properties:  # ascending property_id
        if p.role == "capacity_w":
            values[p.property_id] = rng.choice(DRIFT_CAPACITIES_W)
        elif p.role == "load_w":
            values[p.property_id] = rng.randint(*DRIFT_LOAD_RANGE)
        elif p.role == "temperature_c":
            values[p.property_id] = rng.randint(*DRIFT_TEMPERATURE_RANGE_C)
        elif p.role == "component_version":
            u = rng.random()
            values[p.property_id] = "v1" if u < DRIFT_VERSION_CUTS[0] else (
                "v2" if u < DRIFT_VERSION_CUTS[1] else "v3"
            )
        elif p.role == "unrelated":
            values[p.property_id] = rng.randint(*UNRELATED_RANGE)
        elif p.role in P_CONTRACT:
            values[p.property_id] = rng.random() < P_CONTRACT[p.role]
        else:  # pragma: no cover
            raise ValueError(f"unsupported property role {p.role!r}")
    return values


def generate_evaluation(
    true_topology: TrueTopology,
    evaluation_rng: random.Random,
    masking_rng: random.Random,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Generate ``(evaluation_fixture, label_file)`` for one Topology.

    ``evaluation_rng`` is the seed+1000 stream, ``masking_rng`` the seed+3000
    stream; both are consumed continuously and never reseeded. The evaluation
    fixture is detector-visible (no outcome, regime, oracle record, original
    masked value). The label file is private.
    """
    from opsmem.fixtures.masking import mask_observations

    topo = true_topology
    tid = topo.topology_id
    clock = SimulatedClock()
    oracle = Oracle()
    states: list[dict[str, Any]] = []
    labels: list[dict[str, Any]] = []

    for pos, role in enumerate(ROLES):
        proc = next(p for p in topo.procedures if p.role == role)
        for k in range(EVAL_STATES_PER_PROCEDURE):
            regime = "history" if k < EVAL_STATES_PER_REGIME else "drift"
            values = (
                _sample_state(topo, role, evaluation_rng)
                if regime == "history"
                else _sample_drift_state(topo, evaluation_rng)
            )
            index = EVAL_STATES_PER_PROCEDURE * pos + k
            try:
                latent = resolve_latent_state(
                    topo, proc.procedure_id, values, procedure_version=proc.version_id
                )
                record = oracle.evaluate(latent)
            except Exception as exc:  # noqa: BLE001 - re-raised with seed and index
                raise OracleLabelError(topo.seed, index, repr(exc)) from exc
            decision = clock.eval_decision_time(topo.seed, index)
            obs_t = _iso(clock.eval_observation_time(decision))
            raw = [
                {
                    "observed_at": obs_t,
                    "property_id": p.property_id,
                    "type": p.type,
                    "unit": p.unit,
                    "value": values[p.property_id],
                }
                for p in topo.properties
            ]
            state_id = f"{tid}-{role}-e{k:03d}"
            states.append(
                {
                    "decision_time": _iso(decision),
                    "observations": mask_observations(raw, masking_rng),
                    "procedure_id": proc.procedure_id,
                    "procedure_version_id": proc.version_id,
                    "state_id": state_id,
                    "topology_id": tid,
                }
            )
            labels.append(
                {
                    "latent_state": {
                        "capacity_w": latent.capacity_w,
                        "component_version": latent.component_version,
                        "draw_w": latent.draw_w,
                        "load_w": latent.load_w,
                        "procedure_id": latent.procedure_id,
                        "temperature_c": latent.temperature_c,
                    },
                    "oracle_record": {
                        "outcome": record.outcome.value,
                        "triggered": [c.value for c in record.triggered],
                    },
                    "outcome": record.outcome.value,
                    "procedure_id": proc.procedure_id,
                    "regime": regime,
                    "state_id": state_id,
                    "topology_id": tid,
                }
            )

    evaluation = {
        "fixture_id": f"{tid}-evaluation",
        "schema_version": "1",
        "states": states,
        "topology_id": tid,
    }
    label_file = {
        "fixture_id": f"{tid}-labels",
        "labels": labels,
        "schema_version": "1",
    }
    return evaluation, label_file
