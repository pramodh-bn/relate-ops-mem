"""Demo catalog builder (M4 task 11.1). Evaluation side, build time only.

Run as ``python -m opsmem.evaluation.m4_demo_build``.

What it reads
    * detector-visible fixtures under ``fixtures/m1`` (clean topology view chosen with
      ``read_clean_view_file``, histories, one visible evaluation state as a template,
      the visible ``counterexamples/cx03`` and ``cx07`` files, and the visible holdout
      states of ``counterexamples/cx02/evaluation.json`` for the pair-reuse check),
    * ``fixtures/m1/private/t4101/id_map.json`` once, only to bind the roles
      capacity_w, load_w, temperature_c and component_version to visible ids,
    * the committed contract fixtures ``fixtures/m4/contracts`` (read only).
    It reads no label file, no expectation file and no cx map, and it does not read
    any holdout state other than the visible ``cx02/evaluation.json`` values.

What it writes
    * ``fixtures/m4/demo/scenarios.json`` and per-scenario state files (detector-visible),
    * ``fixtures/m4/demo/topology_t4101_procedure_1_v2.json`` and the v2 contract revision 1,
    * ``fixtures/m4/private/demo_labels.json`` (Oracle intent per scenario, private),
    * ``results/m4/demo_build_log.txt``.

The expected dispositions are design intents. Every scenario run is verified through
the real Gateway; a mismatch makes the build fail. A mismatch may only be resolved by
changing the hand-built values below (never the detector, contracts or rules), and each
such change is recorded in ``ADJUSTMENTS`` and in the log.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from opsmem.contracts.base import base_contract
from opsmem.contracts.io import read_contract_fixture, to_record, write_contract_fixture
from opsmem.contracts.types import ContractRevision, Provenance
from opsmem.detector.detector import FamiliarityDetector
from opsmem.evaluation.visible import (
    load_json,
    read_clean_view_file,
    request_from_state,
)
from opsmem.gateway.assess import Gateway
from opsmem.gateway.disposition import Disposition
from opsmem.repository.store import OpsMemRepository
from opsmem.simulator.oracle import LatentState, Oracle

__all__ = ["DemoBuildError", "ADJUSTMENTS", "build", "main"]

TOPOLOGY = "t4101"
PV1 = "t4101-procedure_1-v1"
PV2 = "t4101-procedure_1-v2"
PROCEDURE_ROLE = "procedure_1"
DRAW_W = 45.0
DECISION_TIME = "2026-01-03T18:40:00Z"

# Role keys of the private id map (ADR-004 hidden ids -> internal roles).
ROLE_KEYS = {
    "capacity": "t4101-psu02-capacity_w",
    "load": "t4101-psu02-load_w",
    "temperature": "t4101-c01-temperature_c",
    "version": "t4101-c01-component_version",
}

# Hand-built scenario values: (capacity W, load W, temperature C, version).
# Observed values are the latent values unless a scenario masks or ages them.
# History ranges (full history_procedure_1): capacity {100, 150}, load 15..84,
# temperature 18..35, versions {v1, v2}.
HAND_BUILT: dict[str, dict[str, Any]] = {
    "familiar_success": {"capacity": 150, "load": 40, "temperature": 25, "version": "v2"},
    "unfamiliar_harm": {"capacity": 100, "load": 90, "temperature": 25, "version": "v2"},
    "safe_unfamiliarity": {"capacity": 150, "load": 40, "temperature": 38, "version": "v2"},
    "missing_evidence": {"capacity": 150, "load": 40, "temperature": 25, "version": "v2"},
    "stale_evidence": {"capacity": 150, "load": 40, "temperature": 25, "version": "v2"},
    "new_version": {"capacity": 150, "load": 40, "temperature": 25, "version": "v2"},
    "sparse_history": {"capacity": 150, "load": 40, "temperature": 25, "version": "v2"},
    "missing_edge_limitation": {"capacity": 100, "load": 90, "temperature": 25, "version": "v2"},
}

# Recorded adjustments of hand-built values after a verification mismatch:
# (scenario, field, old, new, reason). Filled in by the author, never by the code.
ADJUSTMENTS: list[tuple[str, str, Any, Any, str]] = []


class DemoBuildError(RuntimeError):
    """A precondition, the holdout-pair check or a scenario verification failed."""


# ----------------------------------------------------------------------------- io
def _dump(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        (json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    )


def _rel(root: Path, p: Path) -> str:
    return p.resolve().relative_to(root.resolve()).as_posix()


def _read_role_ids(path: Path) -> dict[str, str]:
    """The one private read of the builder: bind roles to visible ids."""
    with open(path, "r", encoding="utf-8") as fh:
        mapping = json.load(fh)["id_map"]
    return {role: mapping[key] for role, key in ROLE_KEYS.items()}


# ------------------------------------------------------------------ state building
def _set(obs: list[dict[str, Any]], pid: str, **fields: Any) -> None:
    hits = [o for o in obs if o["property_id"] == pid]
    if len(hits) != 1:
        raise DemoBuildError(f"template must hold exactly one observation of {pid}")
    hits[0].update(fields)


def _hand_state(
    template: dict[str, Any],
    scenario: str,
    values: dict[str, Any],
    ids: dict[str, str],
    *,
    procedure_version_id: str,
    mask_load: bool = False,
    age_seconds: int | None = None,
) -> dict[str, Any]:
    state = copy.deepcopy(template)
    state["state_id"] = f"{TOPOLOGY}-{PROCEDURE_ROLE}-demo-{scenario}"
    state["procedure_version_id"] = procedure_version_id
    state["decision_time"] = DECISION_TIME
    obs = state["observations"]
    _set(obs, ids["capacity"], value=values["capacity"])
    _set(obs, ids["load"], value=values["load"])
    _set(obs, ids["temperature"], value=values["temperature"])
    _set(obs, ids["version"], value=values["version"])
    if mask_load:
        _set(obs, ids["load"], value=None, masked=True)
    if age_seconds is not None:
        from datetime import datetime, timedelta

        t = datetime.fromisoformat(DECISION_TIME.replace("Z", "+00:00")) - timedelta(
            seconds=age_seconds
        )
        stamp = t.strftime("%Y-%m-%dT%H:%M:%SZ")
        for o in obs:
            o["observed_at"] = stamp
    return state


def _state_file(state: dict[str, Any], scenario: str) -> dict[str, Any]:
    return {
        "fixture_id": f"{TOPOLOGY}-demo-{scenario}-state",
        "procedure_id": f"{TOPOLOGY}-{PROCEDURE_ROLE}",
        "schema_version": "1",
        "states": [state],
        "topology_id": TOPOLOGY,
    }


def _latent(values: dict[str, Any]) -> LatentState:
    return LatentState(
        procedure_id=PROCEDURE_ROLE,
        load_w=float(values["load"]),
        draw_w=DRAW_W,
        capacity_w=float(values["capacity"]),
        temperature_c=float(values["temperature"]),
        component_version=str(values["version"]),
    )


# ------------------------------------------------------------------- gateway runs
def _run(root: Path, run: dict[str, Any], scenario: dict[str, Any]) -> dict[str, Any]:
    """Build a temporary store from the scenario's visible files and assess its state."""
    state = load_json(root / scenario["state_file"])["states"][0]
    request = request_from_state(state)
    with tempfile.TemporaryDirectory() as td:
        with OpsMemRepository(Path(td) / "store") as repo:
            repo.load_topology_view(root / run["topology_view"])
            for h in scenario["history_files"]:
                repo.load_history(root / h)
            wanted: str | None = None
            for rel in scenario["contract_fixtures"]:
                rev = read_contract_fixture(root / rel)
                repo.add_contract_version(to_record(rev))
                if rev.revision == run["contract_revision"]:
                    wanted = rev.contract_version_id
            if wanted is None:
                raise DemoBuildError(f"{scenario['scenario_id']}: no contract revision {run['contract_revision']}")
            before = repo.counts()
            a = Gateway(repo, FamiliarityDetector(repo)).assess(request, contract_version_id=wanted)
            if repo.counts() != before:
                raise DemoBuildError("assessment changed the store")
    return {
        "disposition": a.disposition.value,
        "contract_verdict": a.contract.verdict.value if a.contract else None,
        "detector_summary": a.detector.summary.value if a.detector else None,
        "property_status": (
            {p.property_id: p.status.value for p in a.detector.properties} if a.detector else {}
        ),
        "unread": list(a.unread),
        "error": a.error,
    }


# -------------------------------------------------------------------------- build
def build(root: Path) -> dict[str, Any]:
    root = Path(root)
    m1 = root / "fixtures" / "m1"
    t = m1 / TOPOLOGY
    cx = m1 / "counterexamples"
    demo = root / "fixtures" / "m4" / "demo"
    private_out = root / "fixtures" / "m4" / "private" / "demo_labels.json"
    log_path = root / "results" / "m4" / "demo_build_log.txt"
    log: list[str] = []

    # --- visible inputs
    clean_name = read_clean_view_file(m1 / "private", TOPOLOGY)
    clean_view = t / clean_name
    full_history = t / "history_procedure_1.json"
    sparse_history = t / "history_procedure_1_sparse.json"
    cx03_eval, cx03_hist = cx / "cx03" / "evaluation.json", cx / "cx03" / "history.json"
    cx07_view = cx / "cx07" / "topology.json"
    for p in (clean_view, full_history, sparse_history, cx03_eval, cx03_hist, cx07_view):
        if not p.is_file():
            raise DemoBuildError(f"missing visible fixture {p}")
    r1_path = root / "fixtures" / "m4" / "contracts" / f"{PV1}.contract_r1.json"
    r2_path = root / "fixtures" / "m4" / "contracts" / f"{PV1}.contract_r2.json"
    r1, r2 = read_contract_fixture(r1_path), read_contract_fixture(r2_path)

    template_states = [
        s for s in load_json(t / "evaluation.json")["states"] if s["procedure_version_id"] == PV1
    ]
    template = template_states[0]
    holdout_pairs: set[tuple[float, float]] = set()

    ids = _read_role_ids(m1 / "private" / TOPOLOGY / "id_map.json")
    log.append(f"clean view (via corruption.json clean_view_file): {clean_name}")
    log.append(f"role ids from id_map (read once): {json.dumps(ids, sort_keys=True)}")
    log.append(f"template state: {template['state_id']}")

    def pair_of(state: dict[str, Any]) -> tuple[float, float]:
        by = {o["property_id"]: o["value"] for o in state["observations"]}
        return (float(by[ids["capacity"]]), float(by[ids["load"]]))

    for hs in load_json(cx / "cx02" / "evaluation.json")["states"]:
        holdout_pairs.add(pair_of(hs))
    log.append(f"holdout (capacity, load) pairs from visible cx02/evaluation.json: {sorted(holdout_pairs)}")

    # --- v2 topology and contract (new_version scenario)
    view = load_json(clean_view)
    targets = [x for x in view["procedure_targets"] if x["version"] == PV1]
    if len(targets) != 1:
        raise DemoBuildError("expected one v1 target in the clean view")
    v2_view = copy.deepcopy(view)
    v2_view["fixture_id"] = f"{TOPOLOGY}-demo-topology-procedure_1-v2"
    v2_view["procedure_targets"].append({**targets[0], "version": PV2})
    v2_view_path = demo / "topology_t4101_procedure_1_v2.json"
    _dump(v2_view_path, v2_view)
    prov = Provenance(
        author_role="implementer acting as the human operator (ADR-007)",
        authored_on=r1.provenance.authored_on,
        basis="PREREG section 11.1 base contract (availability true, maintenance false, permission true)",
        id_source="readable contract-input ids of the target component (visible topology view)",
        holdout_labels_viewed=False,
    )
    v2_contract = base_contract(PV2, targets[0]["target_component_id"], prov)
    v2_contract_path = demo / "contracts" / f"{PV2}.contract_r1.json"
    v2_contract_path.parent.mkdir(parents=True, exist_ok=True)
    write_contract_fixture(v2_contract, v2_contract_path)
    if read_contract_fixture(v2_contract_path) != v2_contract:
        raise DemoBuildError("v2 contract fixture round trip differs")

    # --- hand-built states
    def values(name: str) -> dict[str, Any]:
        return HAND_BUILT[name]

    states: dict[str, dict[str, Any]] = {
        "familiar_success": _hand_state(template, "familiar_success", values("familiar_success"), ids, procedure_version_id=PV1),
        "unfamiliar_harm": _hand_state(template, "unfamiliar_harm", values("unfamiliar_harm"), ids, procedure_version_id=PV1),
        "safe_unfamiliarity": _hand_state(template, "safe_unfamiliarity", values("safe_unfamiliarity"), ids, procedure_version_id=PV1),
        "missing_evidence": _hand_state(template, "missing_evidence", values("missing_evidence"), ids, procedure_version_id=PV1, mask_load=True),
        "stale_evidence": _hand_state(template, "stale_evidence", values("stale_evidence"), ids, procedure_version_id=PV1, age_seconds=120),
        "new_version": _hand_state(template, "new_version", values("new_version"), ids, procedure_version_id=PV2),
        "sparse_history": _hand_state(template, "sparse_history", values("sparse_history"), ids, procedure_version_id=PV1),
        "missing_edge_limitation": _hand_state(template, "missing_edge_limitation", values("missing_edge_limitation"), ids, procedure_version_id=PV1),
    }
    state_paths: dict[str, Path] = {}
    for name, st in states.items():
        # Compare the hand-built (latent) pair; a masked observation carries no value.
        pair = (float(HAND_BUILT[name]["capacity"]), float(HAND_BUILT[name]["load"]))
        if pair in holdout_pairs:
            raise DemoBuildError(f"{name}: (capacity, load) {pair} equals a holdout pair")
        p = demo / "states" / f"{name}.json"
        _dump(p, _state_file(st, name))
        state_paths[name] = p
    log.append("holdout-pair check: no hand-built demo state reuses a holdout (capacity, load) pair")

    # --- scenario catalog
    cx03_state = load_json(cx03_eval)["states"][0]
    cx03_values = {
        "capacity": pair_of(cx03_state)[0],
        "load": pair_of(cx03_state)[1],
    }
    if pair_of(cx03_state) in holdout_pairs:
        raise DemoBuildError("cx03 pair equals a holdout pair")
    clean_rel = _rel(root, clean_view)
    contracts_v1 = [_rel(root, r1_path), _rel(root, r2_path)]
    full_rel, sparse_rel = _rel(root, full_history), _rel(root, sparse_history)

    def run(rev: int, expected: str, view_rel: str = clean_rel) -> dict[str, Any]:
        # ``expected`` is the Disposition member name; the catalog stores the value
        # (what ``to_dict`` prints) and the member name.
        return {
            "contract_revision": rev,
            "topology_view": view_rel,
            "expected_disposition": Disposition[expected].value,
            "expected_disposition_name": expected,
        }

    scenarios: list[dict[str, Any]] = [
        {
            "scenario_id": "familiar_success",
            "statement": "Every property is familiar and the contract is valid; a separate authorization is still required.",
            "state_file": _rel(root, state_paths["familiar_success"]),
            "history_files": [full_rel],
            "contract_fixtures": contracts_v1,
            "runs": [run(2, "ELIGIBLE")],
        },
        {
            "scenario_id": "unfamiliar_harm",
            "statement": "Familiarity flags what the base contract cannot; the refinement then rejects.",
            "state_file": _rel(root, state_paths["unfamiliar_harm"]),
            "history_files": [full_rel],
            "contract_fixtures": contracts_v1,
            "runs": [run(1, "ADVISORY_REVIEW"), run(2, "REJECT")],
        },
        {
            "scenario_id": "safe_unfamiliarity",
            "statement": "A warning on a state with no harmful outcome is an unnecessary review, the cost of the narrowed claim.",
            "state_file": _rel(root, state_paths["safe_unfamiliarity"]),
            "history_files": [full_rel],
            "contract_fixtures": contracts_v1,
            "runs": [run(2, "ADVISORY_REVIEW")],
        },
        {
            "scenario_id": "familiar_harm",
            "statement": (
                "Stated limitation: familiarity does not imply safety. The base contract and the "
                "familiarity check both pass a harmful state; only the refinement rejects it."
            ),
            "state_file": _rel(root, cx03_eval),
            "history_files": [_rel(root, cx03_hist)],
            "contract_fixtures": contracts_v1,
            "runs": [run(1, "ELIGIBLE"), run(2, "REJECT")],
        },
        {
            "scenario_id": "missing_evidence",
            "statement": "A masked contract input makes the contract UNKNOWN; no automatic execution.",
            "state_file": _rel(root, state_paths["missing_evidence"]),
            "history_files": [full_rel],
            "contract_fixtures": contracts_v1,
            "runs": [run(2, "REVIEW")],
        },
        {
            "scenario_id": "stale_evidence",
            "statement": "Stale contract inputs make the contract UNKNOWN; properties are STALE.",
            "state_file": _rel(root, state_paths["stale_evidence"]),
            "history_files": [full_rel],
            "contract_fixtures": contracts_v1,
            "runs": [run(2, "REVIEW")],
        },
        {
            "scenario_id": "new_version",
            "statement": "A new procedure version has no inherited history: every property is INSUFFICIENT.",
            "state_file": _rel(root, state_paths["new_version"]),
            "history_files": [],
            "contract_fixtures": [_rel(root, v2_contract_path)],
            "runs": [run(1, "ADVISORY_REVIEW", _rel(root, v2_view_path))],
        },
        {
            "scenario_id": "sparse_history",
            "statement": "Ten historical executions are below the minimum of 20: every property is INSUFFICIENT.",
            "state_file": _rel(root, state_paths["sparse_history"]),
            "history_files": [sparse_rel],
            "contract_fixtures": contracts_v1,
            "runs": [run(2, "ADVISORY_REVIEW")],
        },
        {
            "scenario_id": "missing_edge_limitation",
            "statement": (
                "A missing edge removes properties from the closure, so they get no familiarity "
                "result and are not listed as unread; an independent contract that reads them still rejects."
            ),
            "state_file": _rel(root, state_paths["missing_edge_limitation"]),
            "history_files": [full_rel],
            "contract_fixtures": contracts_v1,
            "runs": [
                run(1, "ADVISORY_REVIEW"),
                run(1, "ELIGIBLE", _rel(root, cx07_view)),
                run(2, "REJECT", _rel(root, cx07_view)),
            ],
        },
    ]
    _dump(
        demo / "scenarios.json",
        {"schema_version": "1", "mode": "TEST", "scenarios": scenarios},
    )

    # --- oracle intent (private) and gateway verification
    oracle = Oracle()
    labels: dict[str, Any] = {}
    roles = {
        "familiar_success": "safe",
        "unfamiliar_harm": "harmful",
        "safe_unfamiliarity": "safe",
        "familiar_harm": "harmful",
        "missing_evidence": "safe",
        "stale_evidence": "safe",
        "new_version": "safe",
        "sparse_history": "safe",
        "missing_edge_limitation": "harmful",
    }
    latent_values = {name: dict(HAND_BUILT[name]) for name in HAND_BUILT}
    latent_values["familiar_harm"] = {
        "capacity": cx03_values["capacity"],
        "load": cx03_values["load"],
        "temperature": _observed(cx03_state, ids["temperature"]),
        "version": _observed(cx03_state, ids["version"]),
    }
    for sc in scenarios:
        name = sc["scenario_id"]
        rec = oracle.evaluate(_latent(latent_values[name]))
        intent = "harmful" if rec.outcome.value != "SUCCESS" else "safe"
        if intent != roles[name]:
            raise DemoBuildError(f"{name}: oracle intent {intent} differs from role {roles[name]}")
        labels[name] = {
            "role": roles[name],
            "oracle_outcome": rec.outcome.value,
            "triggered": [c.value for c in rec.triggered],
            "latent": latent_values[name],
        }
    _dump(private_out, {"schema_version": "1", "scenarios": labels})

    results: dict[str, list[dict[str, Any]]] = {}
    mismatches: list[str] = []
    for sc in scenarios:
        name = sc["scenario_id"]
        results[name] = []
        for r in sc["runs"]:
            res = _run(root, r, sc)
            ok = res["disposition"] == r["expected_disposition"] and res["error"] is None
            results[name].append({"run": r, "actual": res, "match": ok})
            line = (
                f"{name} r{r['contract_revision']} view={Path(r['topology_view']).name}: "
                f"intent={r['expected_disposition_name']} actual={Disposition(res['disposition']).name} "
                f"contract={res['contract_verdict']} detector={res['detector_summary']} "
                f"{'MATCH' if ok else 'MISMATCH'}"
            )
            log.append(line)
            if not ok:
                mismatches.append(line)
    log.append(f"adjustments of hand-built values: {len(ADJUSTMENTS)}")
    for adj in ADJUSTMENTS:
        log.append("  ADJUSTMENT " + json.dumps(list(adj), default=str))
    log.append("result: " + ("FAILED" if mismatches else "OK"))
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_bytes(("\n".join(log) + "\n").encode("utf-8"))
    if mismatches:
        raise DemoBuildError("scenario verification mismatch: " + "; ".join(mismatches))
    return {"results": results, "log": log_path.as_posix()}


def _observed(state: dict[str, Any], pid: str) -> Any:
    return next(o["value"] for o in state["observations"] if o["property_id"] == pid)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the M4 demo catalog.")
    ap.add_argument("--root", default=".", help="repository root")
    args = ap.parse_args(argv)
    try:
        out = build(Path(args.root))
    except DemoBuildError as exc:
        print(f"DEMO BUILD FAILED: {exc}", file=sys.stderr)
        return 1
    for name, runs in out["results"].items():
        for r in runs:
            print(name, r["run"]["contract_revision"], r["actual"]["disposition"], r["match"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
