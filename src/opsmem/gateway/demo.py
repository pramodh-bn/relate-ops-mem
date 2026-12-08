"""Demo runner: runs catalog scenarios from detector-visible files only (TEST mode).

The catalog is ``fixtures/m4/demo/scenarios.json``. Every file a scenario names
(state, topology view, histories, contract fixtures) is a path relative to the
repository root. Each run builds its own temporary store, loads those files,
assesses one request, closes the store and returns a JSON-serializable
dictionary. The runner refuses any path that has a component named ``private``
and never writes to the catalog. Output is advisory familiarity, not
authorization.
"""

from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Mapping

from opsmem.contracts.io import read_contract_fixture, to_record
from opsmem.detector.detector import FamiliarityDetector
from opsmem.detector.types import CurrentObservation, DetectionRequest
from opsmem.gateway import render
from opsmem.gateway.assess import Gateway
from opsmem.gateway.disposition import Disposition
from opsmem.repository.store import OpsMemRepository

__all__ = ["DemoError", "run_scenario", "run_all", "load_catalog", "request_from_state"]

CATALOG_NAME = "scenarios.json"


class DemoError(ValueError):
    """A catalog file is missing or malformed, or a path is not allowed."""


def _guard(path: Path) -> Path:
    if any(part.lower() == "private" for part in path.parts):
        raise DemoError(f"refusing to read a private path: {path.name}")
    return path


def _load_json(path: Path) -> Any:
    _guard(path)
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _root_of(catalog_dir: Path) -> Path:
    """Repository root: the catalog lives in ``<root>/fixtures/m4/demo``."""
    return catalog_dir.resolve().parents[2]


def _not_relative(value: str) -> bool:
    """True for an absolute, rooted or drive-relative path or one with a ``..`` component.

    Both Windows and POSIX readings are checked so the result does not depend on the platform.
    """
    win = PureWindowsPath(value)
    posix = PurePosixPath(value.replace("\\", "/"))
    return bool(
        win.drive
        or win.root
        or win.is_absolute()
        or posix.is_absolute()
        or ".." in win.parts
        or ".." in posix.parts
    )


def _resolve(root: Path, rel: str, path_map: Mapping[str, str] | None = None) -> Path:
    rel_path = Path(rel)
    if _not_relative(rel):
        raise DemoError(f"catalog path must be relative and inside the root: {rel}")
    _guard(root / rel_path)
    if path_map:
        for prefix in path_map:
            if not Path(prefix).parts:
                raise DemoError("path map prefix must not be empty or the current directory")
        for prefix, target in path_map.items():
            prefix_parts = Path(prefix).parts
            if rel_path.parts[: len(prefix_parts)] == prefix_parts:
                target_path = Path(target)
                if _not_relative(target):
                    raise DemoError(f"path map target must be relative and inside the root: {target}")
                rel_path = target_path.joinpath(*rel_path.parts[len(prefix_parts) :])
                break
    return _guard(root / rel_path)


def _ts(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value.replace("Z", "+00:00"))


def request_from_state(state: dict[str, Any]) -> DetectionRequest:
    return DetectionRequest(
        procedure_version_id=state["procedure_version_id"],
        decision_time=_ts(state["decision_time"]),
        observations=tuple(
            CurrentObservation(
                property_id=o["property_id"],
                value=o["value"],
                type=o["type"],
                unit=o["unit"],
                observed_at=_ts(o["observed_at"]),
                masked=bool(o["masked"]),
            )
            for o in state["observations"]
        ),
    )


_request = request_from_state


def load_catalog(catalog_dir: str | Path) -> dict[str, Any]:
    catalog_dir = Path(catalog_dir)
    catalog = _load_json(catalog_dir / CATALOG_NAME)
    if catalog.get("mode") != "TEST" or not isinstance(catalog.get("scenarios"), list):
        raise DemoError("catalog must have mode TEST and a scenario list")
    return catalog


def _run_one(
    root: Path,
    scenario: dict[str, Any],
    run: dict[str, Any],
    path_map: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    state = _load_json(_resolve(root, scenario["state_file"], path_map))["states"][0]
    request = request_from_state(state)
    view = _resolve(root, run["topology_view"], path_map)
    histories = [_resolve(root, h, path_map) for h in scenario["history_files"]]
    fixtures = [_resolve(root, c, path_map) for c in scenario["contract_fixtures"]]
    with tempfile.TemporaryDirectory() as td:
        with OpsMemRepository(Path(td) / "store") as repo:
            repo.load_topology_view(view)
            for h in histories:
                repo.load_history(h)
            wanted: str | None = None
            for fx in fixtures:
                rev = read_contract_fixture(fx)
                repo.add_contract_version(to_record(rev))
                if rev.revision == run["contract_revision"]:
                    wanted = rev.contract_version_id
            if wanted is None:
                raise DemoError(
                    f"{scenario['scenario_id']}: no contract revision {run['contract_revision']}"
                )
            before = repo.counts()
            assessment = Gateway(repo, FamiliarityDetector(repo)).assess(
                request, contract_version_id=wanted
            )
            if repo.counts() != before:
                raise DemoError("assessment changed the store")
    expected = run["expected_disposition"]
    return {
        "contract_revision": run["contract_revision"],
        "topology_view": run["topology_view"],
        "expected_disposition": expected,
        "expected_disposition_name": run["expected_disposition_name"],
        "actual_disposition": assessment.disposition.value,
        "actual_disposition_name": Disposition(assessment.disposition.value).name,
        "matches_expected": assessment.error is None and assessment.disposition.value == expected,
        "assessment": render.to_dict(assessment),
        "text": render.render_text(assessment),
    }


def run_scenario(
    catalog_dir: str | Path,
    scenario_id: str,
    contract_revision: int | None = None,
    *,
    path_map: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Run one scenario; ``contract_revision`` keeps only the runs of that revision."""
    catalog_dir = Path(catalog_dir)
    root = _root_of(catalog_dir)
    catalog = load_catalog(catalog_dir)
    matches = [s for s in catalog["scenarios"] if s["scenario_id"] == scenario_id]
    if len(matches) != 1:
        raise DemoError(f"unknown scenario {scenario_id!r}")
    scenario = matches[0]
    runs = [
        r
        for r in scenario["runs"]
        if contract_revision is None or r["contract_revision"] == contract_revision
    ]
    if not runs:
        raise DemoError(f"{scenario_id}: no run for contract revision {contract_revision}")
    results = [_run_one(root, scenario, r, path_map) for r in runs]
    return {
        "scenario_id": scenario_id,
        "statement": scenario["statement"],
        "mode": catalog["mode"],
        "all_match_expected": all(r["matches_expected"] for r in results),
        "runs": results,
    }


def run_all(
    catalog_dir: str | Path, *, path_map: Mapping[str, str] | None = None
) -> list[dict[str, Any]]:
    """Run every scenario in catalog order. ``path_map`` maps a catalog path prefix to a directory."""
    catalog = load_catalog(catalog_dir)
    return [run_scenario(catalog_dir, s["scenario_id"], path_map=path_map) for s in catalog["scenarios"]]
