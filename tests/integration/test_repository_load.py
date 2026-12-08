"""Integration tests: load, close, lock and record paths on a real Relate store.

Expected counts are computed from the fixture JSON files in this test, never
from the store. Only detector-visible fixtures are read.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from opsmem.repository.errors import (
    DuplicateIdError,
    FixtureLoadError,
    PrivatePathError,
    RepositoryError,
    StoreClosedError,
    StoreLockedError,
    UnknownIdError,
)
from opsmem.repository.records import ExecutionRecord, ObservationRecord
from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
T4101 = ROOT / "fixtures" / "m1" / "t4101"
DEMO = ROOT / "fixtures" / "m1_demo" / "t4101"

ZERO = {
    "ProcedureVersion": 0,
    "Component": 0,
    "Property": 0,
    "Execution": 0,
    "Observation": 0,
    "ContractVersion": 0,
    "Predicate": 0,
    "rel_total": 0,
}


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _topology_expected(doc: dict) -> dict[str, int]:
    """Node and relationship counts implied by a topology view file."""
    n_prop = len(doc["property_ownership"])
    n_edge = len(doc["observed_graph"])
    n_ver = len(doc["procedure_targets"])
    return {
        "ProcedureVersion": n_ver,
        "Component": len(doc["components"]),
        "Property": n_prop,
        # HAS_PROPERTY + DEPENDS_ON + ACTUATES
        "rel_total": n_prop + n_edge + n_ver,
    }


def _history_expected(doc: dict) -> dict[str, int]:
    n_exec = len(doc["executions"])
    n_obs = sum(len(e["observations"]) for e in doc["executions"])
    return {
        "Execution": n_exec,
        "Observation": n_obs,
        # HAS_EXECUTION + HAS_OBSERVATION + OF_PROPERTY
        "rel_total": n_exec + 2 * n_obs,
    }


def _expected(*parts: dict[str, int]) -> dict[str, int]:
    out = dict(ZERO)
    for part in parts:
        for key, val in part.items():
            out[key] += val
    return out


@pytest.fixture
def store_path(tmp_path: Path) -> Path:
    return tmp_path / "store"


@pytest.fixture
def repo(store_path: Path):
    r = OpsMemRepository(store_path)
    try:
        yield r
    finally:
        r.close()


def _small_execution(exec_id: str = "tiny-x1", version: str = "t4101-procedure_1-v1",
                     prop: str = "t4101-p01") -> ExecutionRecord:
    return ExecutionRecord(
        exec_id,
        version,
        "SUCCESS",
        "2026-01-01T00:00:00Z",
        (
            ObservationRecord(prop, 1.5, "float", "kPa", "2026-01-01T00:00:00Z", False),
            ObservationRecord(prop, 1.5, "float", "kPa", "2026-01-01T00:00:01Z", False),
        ),
    )


# --------------------------------------------------------------------------
# tiny hand-written fixture: counts computed by hand
# --------------------------------------------------------------------------
def _write_tiny(tmp_path: Path) -> tuple[Path, Path]:
    topo = {
        "fixture_id": "tiny-topology",
        "components": [
            {"component_id": "ca", "kind": "pump"},
            {"component_id": "cb", "kind": "psu"},
        ],
        "observed_graph": [{"from_id": "ca", "to_id": "cb"}],
        "procedure_targets": [
            {"procedure_id": "pr", "target_component_id": "ca", "version": "pr-v1"}
        ],
        "property_ownership": [
            {"component_id": "ca", "property_id": "pa", "type": "float", "unit": "kPa"},
            {"component_id": "cb", "property_id": "pb", "type": "bool", "unit": None},
        ],
    }
    hist = {
        "executions": [
            {
                "execution_id": "e1",
                "procedure_version_id": "pr-v1",
                "outcome": "SUCCESS",
                "action_time": "2026-01-01T00:00:00Z",
                "observations": [
                    {"property_id": "pa", "value": 1.0, "type": "float", "unit": "kPa",
                     "observed_at": "2025-12-31T23:59:55Z", "conflict": False},
                    {"property_id": "pb", "value": True, "type": "bool", "unit": None,
                     "observed_at": "2025-12-31T23:59:55Z", "conflict": False},
                ],
            },
            {
                "execution_id": "e2",
                "procedure_version_id": "pr-v1",
                "outcome": "FAILURE",
                "action_time": "2026-01-01T00:10:00Z",
                "observations": [
                    {"property_id": "pa", "value": None, "type": "float", "unit": "kPa",
                     "observed_at": "2026-01-01T00:09:55Z", "conflict": False},
                ],
            },
        ]
    }
    tp = tmp_path / "tiny_topology.json"
    hp = tmp_path / "tiny_history.json"
    tp.write_text(json.dumps(topo), encoding="utf-8")
    hp.write_text(json.dumps(hist), encoding="utf-8")
    return tp, hp


def test_tiny_fixture_counts_match_hand_computation(repo, tmp_path):
    tp, hp = _write_tiny(tmp_path)
    assert repo.counts() == ZERO

    topo_summary = repo.load_topology_view(tp)
    # hand count: 2 components, 2 properties, 1 version; 2 HAS_PROPERTY + 1 DEPENDS_ON + 1 ACTUATES
    assert topo_summary.counts == {
        "components": 2, "edges": 1, "procedure_versions": 1, "properties": 2,
    }
    assert repo.counts() == {**ZERO, "Component": 2, "Property": 2, "ProcedureVersion": 1,
                             "rel_total": 4}

    hist_summary = repo.load_history(hp)
    # hand count: 2 executions, 3 observations; 2 HAS_EXECUTION + 3 HAS_OBSERVATION + 3 OF_PROPERTY
    assert hist_summary.counts == {"executions": 2, "observations": 3}
    assert repo.counts() == {**ZERO, "Component": 2, "Property": 2, "ProcedureVersion": 1,
                             "Execution": 2, "Observation": 3, "rel_total": 12}


def test_tiny_reload_rejected_without_changes(repo, tmp_path):
    tp, hp = _write_tiny(tmp_path)
    repo.load_topology_view(tp)
    repo.load_history(hp)
    before = repo.counts()
    with pytest.raises(DuplicateIdError):
        repo.load_topology_view(tp)
    with pytest.raises(DuplicateIdError):
        repo.load_history(hp)
    assert repo.counts() == before


# --------------------------------------------------------------------------
# failed loads leave the store unchanged
# --------------------------------------------------------------------------
def test_history_before_topology_rejected_store_unchanged(repo):
    with pytest.raises(UnknownIdError):
        repo.load_history(T4101 / "history_procedure_1.json")
    assert repo.counts() == ZERO


def test_history_with_unknown_property_rejected_store_unchanged(repo, tmp_path):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    before = repo.counts()
    doc = _json(T4101 / "history_procedure_1_sparse.json")
    # the last observation of the last execution refers to a property the store lacks
    doc["executions"][-1]["observations"][-1]["property_id"] = "t4101-does-not-exist"
    bad = tmp_path / "bad_history.json"
    bad.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(UnknownIdError):
        repo.load_history(bad)
    assert repo.counts() == before


def test_history_with_bad_timestamp_rejected_store_unchanged(repo, tmp_path):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    before = repo.counts()
    doc = _json(T4101 / "history_procedure_1_sparse.json")
    doc["executions"][-1]["observations"][-1]["observed_at"] = "not-a-time"
    bad = tmp_path / "bad_time.json"
    bad.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(FixtureLoadError):
        repo.load_history(bad)
    assert repo.counts() == before


def test_invalid_json_and_missing_key_rejected_store_unchanged(repo, tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    doc = _json(T4101 / "topology_view_1.json")
    del doc["components"]
    missing = tmp_path / "missing_key.json"
    missing.write_text(json.dumps(doc), encoding="utf-8")
    for bad in (broken, missing):
        with pytest.raises(FixtureLoadError):
            repo.load_topology_view(bad)
    assert repo.counts() == ZERO


def test_private_path_refused(repo):
    with pytest.raises(PrivatePathError):
        repo.load_topology_view(ROOT / "fixtures" / "m1" / "private" / "anything.json")
    assert repo.counts() == ZERO


def test_topology_overlapping_existing_ids_rejected_store_unchanged(repo, tmp_path):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    before = repo.counts()
    # view 2 of the same topology reuses the same component, property and version ids
    with pytest.raises(DuplicateIdError):
        repo.load_topology_view(T4101 / "topology_view_2.json")
    assert repo.counts() == before


# --------------------------------------------------------------------------
# lock and close
# --------------------------------------------------------------------------
def test_second_writer_raises_store_locked(store_path):
    with OpsMemRepository(store_path) as owner:
        with pytest.raises(StoreLockedError) as info:
            OpsMemRepository(store_path)
        assert str(store_path) in str(info.value)
        assert info.value.path == str(store_path)
        # the owner is unaffected by the failed attempt
        assert owner.counts() == ZERO
    # after the owner closes, the path can be opened again
    with OpsMemRepository(store_path) as again:
        assert again.counts() == ZERO


def test_close_is_idempotent_and_operations_raise_closed(store_path, tmp_path):
    tp, _ = _write_tiny(tmp_path)
    r = OpsMemRepository(store_path)
    assert not r.closed
    r.close()
    assert r.closed
    r.close()  # second close has no effect
    assert r.closed
    calls = [
        lambda: r.counts(),
        lambda: r.has_procedure_version("pr-v1"),
        lambda: r.property_meta(["pa"]),
        lambda: r.load_topology_view(tp),
        lambda: r.load_history(tp),
        lambda: r.record_execution(_small_execution()),
    ]
    for call in calls:
        with pytest.raises(StoreClosedError):
            call()
    with pytest.raises(StoreClosedError):
        with r:
            pass


def test_context_manager_closes_and_releases_lock(store_path):
    with OpsMemRepository(store_path) as r:
        assert not r.closed
    assert r.closed
    with OpsMemRepository(store_path) as r2:  # lock released
        assert not r2.closed


def test_read_only_repository_refuses_writes(store_path, tmp_path):
    OpsMemRepository(store_path).close()  # create the store
    tp, _ = _write_tiny(tmp_path)
    with OpsMemRepository(store_path, read_only=True) as ro:
        with pytest.raises(RepositoryError):
            ro.load_topology_view(tp)
        with pytest.raises(RepositoryError):
            ro.record_execution(_small_execution())


# --------------------------------------------------------------------------
# record_execution
# --------------------------------------------------------------------------
def test_record_execution_adds_hand_counted_nodes(repo):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    base = _topology_expected(_json(T4101 / "topology_view_1.json"))
    repo.record_execution(_small_execution())
    # 1 execution, 2 observations; HAS_EXECUTION 1 + HAS_OBSERVATION 2 + OF_PROPERTY 2
    assert repo.counts() == _expected(base, {"Execution": 1, "Observation": 2, "rel_total": 5})


def test_record_execution_duplicate_id_rejected_store_unchanged(repo):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    repo.record_execution(_small_execution())
    before = repo.counts()
    with pytest.raises(DuplicateIdError):
        repo.record_execution(_small_execution())
    assert repo.counts() == before


def test_record_execution_unknown_version_rejected_store_unchanged(repo):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    before = repo.counts()
    with pytest.raises(UnknownIdError) as info:
        repo.record_execution(_small_execution("tiny-x2", version="t4101-procedure_1-v99"))
    assert "t4101-procedure_1-v99" in str(info.value)
    assert repo.counts() == before


def test_record_execution_unknown_property_rejected_store_unchanged(repo):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    before = repo.counts()
    with pytest.raises(UnknownIdError) as info:
        repo.record_execution(_small_execution("tiny-x3", prop="t4101-nope"))
    assert "t4101-nope" in str(info.value)
    assert repo.counts() == before


def test_record_execution_bad_timestamp_rejected_store_unchanged(repo):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    before = repo.counts()
    rec = ExecutionRecord(
        "tiny-x4", "t4101-procedure_1-v1", "SUCCESS", "garbage",
        (ObservationRecord("t4101-p01", 1.0, "float", "kPa", "2026-01-01T00:00:00Z", False),),
    )
    with pytest.raises(FixtureLoadError):
        repo.record_execution(rec)
    assert repo.counts() == before


@pytest.mark.parametrize(
    "value,type_,fragment",
    [
        (1.0, "int", "unknown type 'int'"),
        ("hot", "float", "does not match declared type 'float'"),
        (True, "float", "does not match declared type 'float'"),
        (float("nan"), "float", "does not match declared type 'float'"),
        (float("inf"), "float", "does not match declared type 'float'"),
        (1, "bool", "does not match declared type 'bool'"),
        (3.5, "category", "does not match declared type 'category'"),
    ],
)
def test_record_execution_bad_type_or_value_kind_rejected_store_unchanged(
    repo, value, type_, fragment
):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    before = repo.counts()
    rec = ExecutionRecord(
        "tiny-x5", "t4101-procedure_1-v1", "SUCCESS", "2026-01-01T00:00:00Z",
        (
            ObservationRecord("t4101-p01", 1.0, "float", "kPa", "2025-12-31T23:59:55Z", False),
            ObservationRecord("t4101-p01", value, type_, "kPa", "2025-12-31T23:59:55Z", False),
        ),
    )
    with pytest.raises(FixtureLoadError, match=fragment):
        repo.record_execution(rec)
    assert repo.counts() == before  # the valid first observation was not written either


def test_record_execution_null_value_is_accepted(repo):
    repo.load_topology_view(T4101 / "topology_view_1.json")
    rec = ExecutionRecord(
        "tiny-x6", "t4101-procedure_1-v1", "SUCCESS", "2026-01-01T00:00:00Z",
        (ObservationRecord("t4101-p01", None, "float", "kPa", "2025-12-31T23:59:55Z", False),),
    )
    repo.record_execution(rec)
    assert repo.counts()["Observation"] == 1


def test_relate_error_becomes_repository_error_naming_the_query(repo):
    with pytest.raises(RepositoryError, match=r"query BROKEN_QUERY failed"):
        repo._run("BROKEN_QUERY", "THIS IS NOT CYPHER")
    # The store is still usable afterwards.
    assert repo.counts()["Component"] == 0


def test_public_query_failure_names_the_query(repo, monkeypatch):
    from opsmem.repository import queries

    monkeypatch.setattr(queries, "HISTORY_STATS", "MATCH (broken")
    with pytest.raises(RepositoryError, match=r"query HISTORY_STATS failed"):
        repo.history_stats("v1", ["p"])


# --------------------------------------------------------------------------
# real t4101 fixtures
# --------------------------------------------------------------------------
@pytest.mark.parametrize("view", ["topology_view_1.json", "topology_view_2.json"])
def test_t4101_topology_view_counts_match_json(repo, view):
    doc = _json(T4101 / view)
    summary = repo.load_topology_view(T4101 / view)
    exp = _topology_expected(doc)
    assert summary.counts == {
        "components": len(doc["components"]),
        "edges": len(doc["observed_graph"]),
        "procedure_versions": len(doc["procedure_targets"]),
        "properties": len(doc["property_ownership"]),
    }
    assert repo.counts() == _expected(exp)


@pytest.mark.parametrize(
    "history", ["history_procedure_1.json", "history_procedure_1_sparse.json"]
)
def test_t4101_history_counts_match_json(repo, history):
    topo = _json(T4101 / "topology_view_1.json")
    hist = _json(T4101 / history)
    repo.load_topology_view(T4101 / "topology_view_1.json")
    summary = repo.load_history(T4101 / history)
    exp = _history_expected(hist)
    assert summary.counts == {"executions": exp["Execution"], "observations": exp["Observation"]}
    assert repo.counts() == _expected(_topology_expected(topo), exp)
    # property meta round-trips type and unit exactly as in the topology file
    sample = topo["property_ownership"][:5]
    meta = repo.property_meta([p["property_id"] for p in sample])
    assert meta == {p["property_id"]: (p["type"], p["unit"]) for p in sample}


def test_t4101_full_history_procedure_1_load_time_reported(repo, capsys):
    topo = _json(T4101 / "topology_view_1.json")
    hist = _json(T4101 / "history_procedure_1.json")
    t0 = time.perf_counter()
    repo.load_topology_view(T4101 / "topology_view_1.json")
    repo.load_history(T4101 / "history_procedure_1.json")
    elapsed = time.perf_counter() - t0
    # report only; the only bound is the 120 s budget of requirement 2.7
    with capsys.disabled():
        print(f"\n[load-time] t4101 view1 + history_procedure_1 loaded in {elapsed:.2f} s")
    assert repo.counts() == _expected(_topology_expected(topo), _history_expected(hist))
    assert elapsed < 120


def test_t4101_persists_across_close_and_reopen(store_path):
    topo = _json(T4101 / "topology_view_1.json")
    hist = _json(T4101 / "history_procedure_1_sparse.json")
    with OpsMemRepository(store_path) as r:
        r.load_topology_view(T4101 / "topology_view_1.json")
        r.load_history(T4101 / "history_procedure_1_sparse.json")
    with OpsMemRepository(store_path) as r2:
        assert r2.counts() == _expected(_topology_expected(topo), _history_expected(hist))
        assert r2.has_procedure_version("t4101-procedure_1-v1")
        assert not r2.has_procedure_version("t4101-procedure_1-v2")


def test_demo_fixture_loads_with_counts_from_json(repo):
    topo = _json(DEMO / "topology_view_1.json")
    hist = _json(DEMO / "history_procedure_1_sparse.json")
    repo.load_topology_view(DEMO / "topology_view_1.json")
    repo.load_history(DEMO / "history_procedure_1_sparse.json")
    assert repo.counts() == _expected(_topology_expected(topo), _history_expected(hist))


def test_failure_after_execution_create_rolls_back_store_unchanged(repo, tmp_path, monkeypatch):
    topo, hist = _write_tiny(tmp_path)
    repo.load_topology_view(topo)
    before = repo.counts()
    orig = OpsMemRepository._run

    def failing(self, name, cypher, params=None):
        if name == "create_observations":
            raise RepositoryError("injected failure after Execution creation")
        return orig(self, name, cypher, params)

    monkeypatch.setattr(OpsMemRepository, "_run", failing)
    with pytest.raises(RepositoryError, match="injected"):
        repo.load_history(hist)
    monkeypatch.undo()
    assert repo.counts() == before
    assert before["Execution"] == 0
    # Autocommit restored and the store still accepts the same load.
    repo.load_history(hist)
    assert repo.counts()["Execution"] > 0


def test_failure_in_topology_second_statement_rolls_back(repo, tmp_path, monkeypatch):
    topo, _ = _write_tiny(tmp_path)
    before = repo.counts()
    orig = OpsMemRepository._run

    def failing(self, name, cypher, params=None):
        if name == "link_has_property":
            raise RepositoryError("injected topology failure")
        return orig(self, name, cypher, params)

    monkeypatch.setattr(OpsMemRepository, "_run", failing)
    with pytest.raises(RepositoryError, match="injected"):
        repo.load_topology_view(topo)
    monkeypatch.undo()
    assert repo.counts() == before
