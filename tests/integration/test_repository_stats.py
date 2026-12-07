"""Integration tests for history_stats on a real Relate store.

Every expectation is computed by hand from the executions written in the test
(or from the fixture JSON by plain Python), never from the store's own answer.
Only detector-visible fixtures are read here.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import pytest

from opsmem.repository.records import ExecutionRecord, HistoryStats, ObservationRecord
from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
T4101 = ROOT / "fixtures" / "m1" / "t4101"

# One component C owns four properties. Two versions of one procedure target C.
TOPOLOGY = {
    "fixture_id": "hand-stats",
    "components": [{"component_id": "C", "kind": "k"}],
    "observed_graph": [],
    "procedure_targets": [
        {"procedure_id": "proc", "target_component_id": "C", "version": "v1"},
        {"procedure_id": "proc", "target_component_id": "C", "version": "v2"},
    ],
    "property_ownership": [
        {"component_id": "C", "property_id": "pf", "type": "float", "unit": "W"},
        {"component_id": "C", "property_id": "pc", "type": "category", "unit": None},
        {"component_id": "C", "property_id": "pb", "type": "bool", "unit": None},
        {"component_id": "C", "property_id": "pk", "type": "float", "unit": "kW"},
    ],
}
TS = "2026-01-01T00:00:00Z"  # action time of every hand-built execution
OBS_TS = "2025-12-31T23:59:55Z"  # 5 s before the action, as in the M1 fixtures


def obs(prop, value, type_="float", unit="W", conflict=False) -> ObservationRecord:
    return ObservationRecord(prop, value, type_, unit, OBS_TS, conflict)


def fobs(value, prop="pf") -> ObservationRecord:
    return obs(prop, value, "float", "W")


def ex(eid, *observations, version="v1", outcome="SUCCESS") -> ExecutionRecord:
    return ExecutionRecord(eid, version, outcome, TS, tuple(observations))


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "topo.json"
    path.write_text(json.dumps(TOPOLOGY), encoding="utf-8")
    r = OpsMemRepository(tmp_path / "store")
    r.load_topology_view(path)
    yield r
    r.close()


def put(repo, *records) -> None:
    for rec in records:
        repo.record_execution(rec)


def only_group(stats: HistoryStats, pid: str):
    assert len(stats.groups[pid]) == 1, stats.groups[pid]
    return stats.groups[pid][0]


def test_numeric_min_max_inclusive_and_evidence_sorted(repo):
    # Written out of id order on purpose. Values: e3=10, e1=-2.5, e2=5.
    put(repo, ex("e3", fobs(10)), ex("e1", fobs(-2.5)), ex("e2", fobs(5)))
    stats = repo.history_stats("v1", ["pf"])
    g = only_group(stats, "pf")
    assert (g.type, g.unit) == ("float", "W")
    assert g.n_exec == 3 and g.n_obs == 3
    assert g.vmin == -2.5 and g.vmax == 10.0  # both extremes are real observations
    assert isinstance(g.vmin, float) and isinstance(g.vmax, float)
    assert g.seen == (-2.5, 5, 10)
    assert g.evidence == ("e1", "e2", "e3")
    assert stats.excluded_conflicts == {}


def test_identical_duplicates_counted_once(repo):
    # e1 holds pf=5 twice (not a conflict); e2 holds pf=5 once.
    put(repo, ex("e1", fobs(5), fobs(5)), ex("e2", fobs(5)))
    stats = repo.history_stats("v1", ["pf"])
    g = only_group(stats, "pf")
    assert g.n_exec == 2
    assert g.n_obs == 2  # one per (execution, property) pair, not 3
    assert g.seen == (5,)
    assert g.evidence == ("e1", "e2")
    assert stats.excluded_conflicts == {}


def test_conflicting_pair_excluded_and_counted(repo):
    # e1/pf has 5 and 7 (conflict). e1/pc is clean and must still count.
    put(
        repo,
        ex(
            "e1",
            obs("pf", 5, conflict=True),
            obs("pf", 7, conflict=True),
            obs("pc", "a", "category", None),
        ),
        ex("e2", fobs(6)),
    )
    stats = repo.history_stats("v1", ["pf", "pc"])
    g = only_group(stats, "pf")
    assert g.n_exec == 1 and g.n_obs == 1
    assert (g.vmin, g.vmax, g.seen, g.evidence) == (6.0, 6.0, (6,), ("e2",))
    assert 5 not in g.seen and 7 not in g.seen
    assert only_group(stats, "pc").evidence == ("e1",)
    assert stats.excluded_conflicts == {"pf": 1}


def test_conflict_with_only_conflicting_values_leaves_no_group(repo):
    put(repo, ex("e1", fobs(1), fobs(2)))
    stats = repo.history_stats("v1", ["pf"])
    assert stats.groups == {}
    assert stats.excluded_conflicts == {"pf": 1}


def test_conflict_counts_distinct_execution_property_pairs(repo):
    # Three values in one pair is still one conflicting pair. A second execution adds one.
    put(repo, ex("e1", fobs(1), fobs(2), fobs(3)), ex("e2", fobs(4), fobs(5)), ex("e3", fobs(9)))
    stats = repo.history_stats("v1", ["pf"])
    assert stats.excluded_conflicts == {"pf": 2}
    assert only_group(stats, "pf").evidence == ("e3",)


def test_nulls_ignored(repo):
    # e1 only null; e2 value 4; e3 value 4 plus null (null is not a second value).
    put(
        repo,
        ex("e1", fobs(None)),
        ex("e2", fobs(4)),
        ex("e3", fobs(4), fobs(None)),
    )
    stats = repo.history_stats("v1", ["pf"])
    g = only_group(stats, "pf")
    assert g.n_exec == 2 and g.n_obs == 2
    assert g.evidence == ("e2", "e3")
    assert g.seen == (4,)
    assert stats.excluded_conflicts == {}


def test_all_null_history_gives_no_group(repo):
    put(repo, ex("e1", fobs(None)))
    assert repo.history_stats("v1", ["pf"]) == HistoryStats()


def test_non_success_outcomes_excluded(repo):
    put(
        repo,
        ex("ok", fobs(5)),
        ex("bad1", fobs(100), outcome="OVERLOAD"),
        ex("bad2", fobs(200), outcome="FAILED"),
        ex("bad3", fobs(300), outcome="success"),  # exact match only
        ex("bad4", fobs(1), fobs(2), outcome="OVERLOAD"),  # conflict outside SUCCESS: not counted
    )
    stats = repo.history_stats("v1", ["pf"])
    g = only_group(stats, "pf")
    assert (g.n_exec, g.vmin, g.vmax, g.evidence) == (1, 5.0, 5.0, ("ok",))
    assert stats.excluded_conflicts == {}


def test_other_procedure_versions_excluded(repo):
    put(repo, ex("a1", fobs(1)), ex("b1", fobs(99), version="v2"), ex("b2", fobs(98), version="v2"))
    s1 = repo.history_stats("v1", ["pf"])
    s2 = repo.history_stats("v2", ["pf"])
    g1, g2 = only_group(s1, "pf"), only_group(s2, "pf")
    assert (g1.n_exec, g1.vmin, g1.vmax, g1.evidence) == (1, 1.0, 1.0, ("a1",))
    assert (g2.n_exec, g2.vmin, g2.vmax, g2.evidence) == (2, 98.0, 99.0, ("b1", "b2"))


def test_unit_and_type_groups_kept_separate(repo):
    # Property pf has history in three (type, unit) regimes.
    put(
        repo,
        ex("e1", fobs(10)),
        ex("e2", fobs(20)),
        ex("e3", obs("pf", 5000, "float", "mW")),
        ex("e4", obs("pf", "hot", "category", None)),
        ex("e5", fobs(30)),
    )
    stats = repo.history_stats("v1", ["pf"])
    groups = stats.groups["pf"]
    # Sort order is (type, unit is not None, unit): category/None, float/W, float/mW.
    assert [(g.type, g.unit) for g in groups] == [
        ("category", None),
        ("float", "W"),
        ("float", "mW"),
    ]
    cat, w, mw = groups
    assert (cat.n_exec, cat.vmin, cat.vmax, cat.seen, cat.evidence) == (1, None, None, ("hot",), ("e4",))
    assert (w.n_exec, w.vmin, w.vmax, w.seen, w.evidence) == (3, 10.0, 30.0, (10, 20, 30), ("e1", "e2", "e5"))
    assert (mw.n_exec, mw.vmin, mw.vmax, mw.seen, mw.evidence) == (1, 5000.0, 5000.0, (5000,), ("e3",))
    assert stats.excluded_conflicts == {}


def test_categorical_and_bool_seen_sets(repo):
    put(
        repo,
        ex("e1", obs("pc", "b", "category", None), obs("pb", True, "bool", None)),
        ex("e2", obs("pc", "a", "category", None), obs("pb", True, "bool", None)),
        ex("e3", obs("pc", "b", "category", None), obs("pb", False, "bool", None)),
    )
    stats = repo.history_stats("v1", ["pb", "pc"])
    c = only_group(stats, "pc")
    assert (c.type, c.unit, c.n_exec, c.n_obs) == ("category", None, 3, 3)
    assert c.seen == ("a", "b")
    assert c.vmin is None and c.vmax is None
    b = only_group(stats, "pb")
    assert (b.type, b.unit, b.n_exec, b.n_obs) == ("bool", None, 3, 3)
    assert b.seen == (False, True)
    assert all(isinstance(v, bool) for v in b.seen)
    assert b.vmin is None and b.vmax is None
    assert b.evidence == ("e1", "e2", "e3")


def test_unknown_version_unknown_property_and_empty_inputs(repo):
    put(repo, ex("e1", fobs(5)))
    assert repo.history_stats("no-such-version", ["pf"]) == HistoryStats()
    assert repo.history_stats("v2", ["pf"]) == HistoryStats()  # known version, no history
    assert repo.history_stats("v1", ["no-such-prop"]) == HistoryStats()
    assert repo.history_stats("v1", []) == HistoryStats()
    # A mix returns only the known property.
    stats = repo.history_stats("v1", ["no-such-prop", "pf", "pk"])
    assert set(stats.groups) == {"pf"}
    assert stats.excluded_conflicts == {}


def test_record_execution_changes_next_result(repo):
    put(repo, ex("e1", fobs(5)))
    before = only_group(repo.history_stats("v1", ["pf"]), "pf")
    assert (before.n_exec, before.vmax) == (1, 5.0)
    put(repo, ex("e2", fobs(9)))
    after = only_group(repo.history_stats("v1", ["pf"]), "pf")
    assert (after.n_exec, after.vmin, after.vmax, after.evidence) == (2, 5.0, 9.0, ("e1", "e2"))
    # A non-SUCCESS record leaves the result unchanged.
    put(repo, ex("e3", fobs(1000), outcome="OVERLOAD"))
    last = only_group(repo.history_stats("v1", ["pf"]), "pf")
    assert (last.n_exec, last.vmax, last.evidence) == (2, 9.0, ("e1", "e2"))


# --- agreement of the stored conflict flag with the Relate-derived conflict ---------------


def _flagged_pairs(doc: dict) -> set[tuple[str, str]]:
    return {
        (e["execution_id"], o["property_id"])
        for e in doc["executions"]
        for o in e["observations"]
        if o["conflict"]
    }


def _relate_conflict_pairs(repo: OpsMemRepository) -> set[tuple[str, str]]:
    """Pairs with two or more distinct non-null values, any outcome, derived in Relate."""
    res = repo._require_open().execute(
        "MATCH (e:Execution)-[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property) "
        "WHERE o.value IS NOT NULL "
        "WITH e, p, count(DISTINCT o.value) AS nv WHERE nv > 1 "
        "RETURN e.id AS eid, p.id AS pid"
    )
    return {(r["eid"], r["pid"]) for r in res}


# The four t4101 files carry no conflict flags (agreement is then "no conflicts"); cx06 carries one.
HISTORY_FILES = sorted(T4101.glob("history_procedure_*.json")) + [
    ROOT / "fixtures" / "m1" / "counterexamples" / "cx06" / "history.json"
]


@pytest.mark.parametrize("hist", HISTORY_FILES, ids=lambda p: p.name)
def test_fixture_conflict_flag_matches_relate_derivation(tmp_path, hist):
    with OpsMemRepository(tmp_path / "s") as repo:
        repo.load_topology_view(T4101 / "topology_view_1.json")
        repo.load_history(hist)
        doc = json.loads(hist.read_text(encoding="utf-8"))
        assert _relate_conflict_pairs(repo) == _flagged_pairs(doc)
        # The reported count equals the flagged SUCCESS pairs of that version.
        versions = {e["procedure_version_id"] for e in doc["executions"]}
        all_pids = sorted({o["property_id"] for e in doc["executions"] for o in e["observations"]})
        for version in versions:
            expected = _per_version_flagged(doc, version)
            assert repo.history_stats(version, all_pids).excluded_conflicts == expected


def _per_version_flagged(doc: dict, version: str) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for e in doc["executions"]:
        if e["procedure_version_id"] == version and e["outcome"] == "SUCCESS":
            for pid in {o["property_id"] for o in e["observations"] if o["conflict"]}:
                out[pid] += 1
    return dict(out)


# --- pre-action filter (MASTER_SPEC: "successful pre-action observations") -----------------


def test_post_action_and_same_instant_observations_excluded(repo):
    def at(value, ts):
        return ObservationRecord("pf", value, "float", "W", ts, False)

    put(
        repo,
        ex("pre", at(1, "2025-12-31T23:59:55Z")),  # 5 s before the action: counts
        ex("eq", at(2, TS)),  # at the action instant: not before it, excluded (strict)
        ex("post", at(3, "2026-01-01T00:00:05Z")),  # 5 s after the action: excluded
        # One execution with a pre-action 4 and a post-action 9: only the 4 is seen, no conflict.
        ex("mix", at(4, "2025-12-31T23:59:55Z"), at(9, "2026-01-01T00:00:05Z")),
    )
    stats = repo.history_stats("v1", ["pf"])
    g = only_group(stats, "pf")
    assert (g.n_exec, g.n_obs, g.vmin, g.vmax, g.seen) == (2, 2, 1.0, 4.0, (1, 4))
    assert g.evidence == ("mix", "pre")
    assert stats.excluded_conflicts == {}


def test_post_action_values_do_not_create_conflicts(repo):
    # Two distinct values, but only one is pre-action: not a conflict pair.
    put(
        repo,
        ex(
            "e1",
            ObservationRecord("pf", 5, "float", "W", "2025-12-31T23:59:55Z", False),
            ObservationRecord("pf", 7, "float", "W", "2026-01-01T00:00:30Z", False),
        ),
    )
    stats = repo.history_stats("v1", ["pf"])
    assert only_group(stats, "pf").seen == (5,)
    assert stats.excluded_conflicts == {}


# --- exclusion accounting matches HISTORY_STATS (type and unit conflicts) ------------------


def test_two_non_null_units_for_same_value_are_excluded_and_counted(repo):
    put(
        repo,
        ex("e1", obs("pf", 5, "float", "W"), obs("pf", 5, "float", "kW")),
        ex("e2", fobs(6)),
    )
    stats = repo.history_stats("v1", ["pf"])
    g = only_group(stats, "pf")
    assert g.evidence == ("e2",)  # e1/pf dropped from the groups
    assert stats.excluded_conflicts == {"pf": 1}  # and counted, so the accounting matches


def test_null_unit_plus_one_unit_collapses_into_that_unit_not_a_conflict(repo):
    put(repo, ex("e1", obs("pf", 5, "float", None), obs("pf", 5, "float", "W")))
    stats = repo.history_stats("v1", ["pf"])
    g = only_group(stats, "pf")
    assert (g.type, g.unit, g.n_exec, g.seen) == ("float", "W", 1, (5,))
    assert stats.excluded_conflicts == {}


def test_subsecond_pre_action_observation_counts_and_equal_does_not(repo):
    """Observed .100 vs action .900 in the same second counts; equal instants do not."""
    action = "2026-01-01T00:00:00.900Z"

    def sub(eid, value, ts):
        return ExecutionRecord(
            eid, "v1", "SUCCESS", action,
            (ObservationRecord("pf", value, "float", "W", ts, False),),
        )

    put(
        repo,
        sub("early", 1, "2026-01-01T00:00:00.100Z"),  # 800 ms before: counts
        sub("equal", 2, action),  # same instant: excluded (strict)
        sub("late", 3, "2026-01-01T00:00:00.950Z"),  # 50 ms after: excluded
    )
    g = only_group(repo.history_stats("v1", ["pf"]), "pf")
    assert (g.n_exec, g.n_obs, g.seen, g.evidence) == (1, 1, (1,), ("early",))


def test_subsecond_conflict_filter_uses_same_precision(repo):
    action = "2026-01-01T00:00:00.900Z"
    put(
        repo,
        ExecutionRecord(
            "c1", "v1", "SUCCESS", action,
            (
                ObservationRecord("pf", 1, "float", "W", "2026-01-01T00:00:00.100Z", False),
                ObservationRecord("pf", 2, "float", "W", "2026-01-01T00:00:00.200Z", False),
            ),
        ),
    )
    assert repo.history_stats("v1", ["pf"]).excluded_conflicts == {"pf": 1}
