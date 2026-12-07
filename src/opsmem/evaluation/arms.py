"""Arm runners for the M3 evaluation (phase 1, no label access).

Every Arm runs on the identical evaluation states of a Topology and Condition.
The detector rule is the same in every Arm; only the scope and the history
store differ.

| Arm       | Store   | Call                                         |
|-----------|---------|----------------------------------------------|
| A         | none    | contract verdict only                        |
| B         | main    | check_in_scope(all inventory ids, no paths)  |
| C_full    | main    | check                                        |
| C_matched | own_P   | check_in_scope(matched, closure_paths=True)  |
| C-prime   | main    | run_cprime (independent adjacency closure)   |
| H0        | foreign | check_in_scope(matched, closure_paths=True)  |

Advisory familiarity only; not authorization. This module reads only
detector-visible data and names no private file.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any, Iterator, Sequence

from opsmem.detector.config import DetectorConfig
from opsmem.detector.detector import FamiliarityDetector
from opsmem.evaluation.common import ARMS, CONDITIONS, canonical_line
from opsmem.evaluation.contract import contract_verdict
from opsmem.evaluation.cprime import compare_results, run_cprime
from opsmem.evaluation.matching import plan_direction
from opsmem.evaluation.records import PredictionRow
from opsmem.evaluation.visible import (
    PROCEDURE_ROLES,
    TopologyInputs,
    load_json,
    request_from_state,
)
from opsmem.repository.store import OpsMemRepository

__all__ = [
    "ArmRunError",
    "ReadThroughRepository",
    "build_store",
    "run_condition",
]


class ArmRunError(RuntimeError):
    """A detector or repository error, with the Topology, Condition, Arm and state id."""


class ReadThroughRepository:
    """Memoizing read-only wrapper with the repository read API used by the detector.

    Same inputs give the same outputs on read-only stores, so no result changes.
    """

    def __init__(self, repo: OpsMemRepository) -> None:
        self._repo = repo
        self._has: dict[str, bool] = {}
        self._meta: dict[tuple[str, ...], dict] = {}
        self._closure: dict[str, list] = {}
        self._stats: dict[tuple[str, tuple[str, ...]], Any] = {}

    def has_procedure_version(self, proc_version: str) -> bool:
        if proc_version not in self._has:
            self._has[proc_version] = self._repo.has_procedure_version(proc_version)
        return self._has[proc_version]

    def property_meta(self, property_ids: Sequence[str]) -> dict:
        key = tuple(property_ids)
        if key not in self._meta:
            self._meta[key] = self._repo.property_meta(property_ids)
        return self._meta[key]

    def closure(self, proc_version: str) -> list:
        if proc_version not in self._closure:
            self._closure[proc_version] = self._repo.closure(proc_version)
        return self._closure[proc_version]

    def history_stats(self, proc_version: str, property_ids: Sequence[str]):
        key = (proc_version, tuple(property_ids))
        if key not in self._stats:
            self._stats[key] = self._repo.history_stats(proc_version, property_ids)
        return self._stats[key]

    def close(self) -> None:
        self._repo.close()


def _remove_store_path(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def build_store(
    work_dir: str | os.PathLike,
    name: str,
    view_path: str | os.PathLike,
    history_paths: Sequence[str | os.PathLike],
) -> OpsMemRepository:
    """Create a fresh store ``<work_dir>/<name>``, load one view and the history files."""
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    store_path = work / name
    _remove_store_path(store_path)
    repo = OpsMemRepository(store_path)
    try:
        repo.load_topology_view(view_path)
        for hp in history_paths:
            repo.load_history(hp)
    except BaseException:
        repo.close()
        raise
    return repo


def _write_doc(work_dir: Path, name: str, doc: dict) -> Path:
    path = work_dir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical_line(doc))
    return path


def _detector(repo: Any, config: DetectorConfig, memoize: bool):
    wrapped = ReadThroughRepository(repo) if memoize else repo
    return FamiliarityDetector(wrapped, config)


def _row(
    state: dict,
    condition: str,
    arm: str,
    verdict: str,
    predicates: dict[str, str],
    result: Any | None = None,
    **extra: Any,
) -> PredictionRow:
    base = dict(
        state_id=state["state_id"],
        topology_id=state["topology_id"],
        procedure_id=state["procedure_id"],
        procedure_version_id=state["procedure_version_id"],
        condition=condition,
        arm=arm,
        contract_verdict=verdict,
        contract_predicates=predicates,
    )
    if result is None:
        return PredictionRow(**base, **extra)
    d = result.to_dict()
    return PredictionRow(
        **base,
        summary=d["summary"],
        summary_reason=d["summary_reason"],
        novelty_flag=d["novelty_flag"],
        uncertainty_flag=d["uncertainty_flag"],
        scope_size=len(d["properties"]),
        properties=tuple(d["properties"]),
        **extra,
    )


def run_condition(
    inputs: TopologyInputs,
    condition: str,
    config: DetectorConfig,
    work_dir: str | os.PathLike,
    *,
    memoize: bool = False,
    max_states_per_procedure: int | None = None,
) -> Iterator[PredictionRow | dict]:
    """Yield ``PredictionRow`` objects for all Arms and coverage dicts for one Condition and Topology.

    Coverage records (plain dicts) are yielded first, then rows in the order of the
    states of ``evaluation.json``, with the Arms in ``ARMS`` order per state.
    ``max_states_per_procedure`` limits states for smoke runs only.
    """
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition: {condition}")
    tid = inputs.topology_id
    view_key = "corrupt" if condition == "corrupt" else "clean"
    hist_kind = "sparse" if condition == "sparse" else "full"
    view_path = inputs.views[view_key]
    hist_paths = {role: inputs.history[(role, hist_kind)] for role in PROCEDURE_ROLES}
    view_doc = load_json(view_path)
    hist_docs = {role: load_json(p) for role, p in hist_paths.items()}
    evaluation = load_json(inputs.evaluation)

    work = Path(work_dir) / tid / condition
    target_of = {t["version"]: t["target_component_id"] for t in view_doc["procedure_targets"]}
    version_of_role = {}
    for role, doc in hist_docs.items():
        for t in view_doc["procedure_targets"]:
            if t["procedure_id"] == doc["procedure_id"]:
                version_of_role[role] = t["version"]
    inventory_ids = sorted({p["property_id"] for p in view_doc["property_ownership"]})

    stores: list[OpsMemRepository] = []
    try:
        main = build_store(work, "main", view_path, [hist_paths[r] for r in PROCEDURE_ROLES])
        stores.append(main)
        main_det = _detector(main, config, memoize)

        # Matching per direction; derived stores for C_matched (own) and H0 (foreign).
        plans: dict[str, Any] = {}
        own_det: dict[str, FamiliarityDetector] = {}
        foreign_det: dict[str, FamiliarityDetector] = {}
        for role, other in zip(PROCEDURE_ROLES, reversed(PROCEDURE_ROLES)):
            version = version_of_role[role]
            closure_ids = [e.property_id for e in main.closure(version)]
            plan = plan_direction(
                hist_docs[role],
                hist_docs[other],
                closure_ids,
                version,
                topology_id=tid,
                condition=condition,
            )
            plans[version] = plan
            yield dict(plan.coverage_record)
            own_path = _write_doc(work / "derived", f"{role}_own.json", plan.own_doc)
            foreign_path = _write_doc(work / "derived", f"{role}_foreign.json", plan.foreign_doc)
            s_own = build_store(work, f"own_{role}", view_path, [own_path])
            stores.append(s_own)
            s_for = build_store(work, f"foreign_{role}", view_path, [foreign_path])
            stores.append(s_for)
            own_det[version] = _detector(s_own, config, memoize)
            foreign_det[version] = _detector(s_for, config, memoize)

        taken: dict[str, int] = {}
        for state in evaluation["states"]:
            version = state["procedure_version_id"]
            if max_states_per_procedure is not None:
                if taken.get(version, 0) >= max_states_per_procedure:
                    continue
                taken[version] = taken.get(version, 0) + 1
            request = request_from_state(state)
            verdict, predicates = contract_verdict(request.observations, target_of[version])
            vname = verdict.value
            matched = list(plans[version].matched.matched_properties)

            def guarded(arm: str, fn):
                try:
                    return fn()
                except Exception as exc:  # noqa: BLE001 - re-raised with context
                    raise ArmRunError(
                        f"{tid} {condition} {arm} {state['state_id']}: {type(exc).__name__}: {exc}"
                    ) from exc

            full = guarded("C_full", lambda: main_det.check(request))
            cprime = guarded("C-prime", lambda: run_cprime(_unwrap(main_det), view_doc, request, config))
            diff = compare_results(full.to_dict(), cprime.to_dict())

            for arm in ARMS:
                if arm == "A":
                    yield _row(state, condition, arm, vname, predicates)
                elif arm == "B":
                    res = guarded(
                        arm, lambda: main_det.check_in_scope(request, inventory_ids, closure_paths=False)
                    )
                    yield _row(state, condition, arm, vname, predicates, res)
                elif arm == "C_full":
                    yield _row(state, condition, arm, vname, predicates, full)
                elif arm == "C_matched":
                    res = guarded(
                        arm, lambda: own_det[version].check_in_scope(request, matched, closure_paths=True)
                    )
                    yield _row(state, condition, arm, vname, predicates, res)
                elif arm == "C-prime":
                    yield _row(
                        state,
                        condition,
                        arm,
                        vname,
                        predicates,
                        cprime,
                        cprime_equal=not diff,
                        cprime_diff=tuple(diff),
                    )
                elif arm == "H0":
                    res = guarded(
                        arm,
                        lambda: foreign_det[version].check_in_scope(request, matched, closure_paths=True),
                    )
                    yield _row(state, condition, arm, vname, predicates, res)
    finally:
        for s in reversed(stores):
            s.close()


def _unwrap(det: FamiliarityDetector) -> Any:
    """Repository object held by a detector (the wrapper when memoizing)."""
    return det._repo  # noqa: SLF001 - evaluation-side access to the same read API
