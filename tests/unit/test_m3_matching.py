"""Tests for opsmem.evaluation.matching (M3 task 3.6).

Hand-built histories with hand-computed expectations, plus a generated
check of Property 3 (matched derived histories).

**Validates: Requirements 5.1, 5.2, 5.3, 5.6, 5.7, 5.8**
"""

from __future__ import annotations

import copy
import inspect

from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.evaluation import matching
from opsmem.evaluation.matching import coverage_record, derive_history, plan_direction
from opsmem.fixtures.h0 import match_h0_history


def obs(prop, value=1.0, conflict=False):
    return {"property_id": prop, "value": value, "conflict": conflict}


def ex(eid, minute, outcome, version, *obss):
    return {
        "execution_id": eid,
        "action_time": f"2026-01-01T00:{minute:02d}:00Z",
        "outcome": outcome,
        "procedure_version_id": version,
        "observations": list(obss),
    }


def hist(proc, *execs):
    return {"procedure_id": proc, "executions": list(execs)}


# Target (procedure_1, version v1):
#   t1 SUCCESS a, b          eligible a, b
#   t2 SUCCESS a(conflict), b   not eligible for a; eligible for b but cut by n
#   t3 FAILURE a             excluded (failure)
#   t4 SUCCESS a, z          eligible a; z is outside the closure
#   t5 SUCCESS a             eligible a, cut by n
TARGET = hist(
    "procedure_1",
    ex("t1", 1, "SUCCESS", "v1", obs("a"), obs("b")),
    ex("t2", 2, "SUCCESS", "v1", obs("a", conflict=True), obs("b")),
    ex("t3", 3, "FAILURE", "v1", obs("a")),
    ex("t4", 4, "SUCCESS", "v1", obs("a"), obs("z")),
    ex("t5", 5, "SUCCESS", "v1", obs("a")),
)
# Foreign (procedure_2, version v2):
#   f1 a, b ; f2 a ; f3 z only ; f4 c only (c not observed by the target)
FOREIGN = hist(
    "procedure_2",
    ex("f1", 1, "SUCCESS", "v2", obs("a"), obs("b")),
    ex("f2", 2, "SUCCESS", "v2", obs("a")),
    ex("f3", 3, "SUCCESS", "v2", obs("z")),
    ex("f4", 4, "SUCCESS", "v2", obs("c")),
)
CLOSURE = ["a", "b", "c", "d"]


def ids(doc):
    return [e["execution_id"] for e in doc["executions"]]


def props(execution):
    return [o["property_id"] for o in execution["observations"]]


def test_match_counts_by_hand():
    plan = plan_direction(TARGET, FOREIGN, CLOSURE, "v1")
    m = plan.matched
    # shared: a and b (z outside closure, c only foreign). a: own eligible
    # t1,t4,t5 (3), foreign f1,f2 (2) -> n=2. b: own t1,t2 (2), foreign f1 -> n=1.
    assert m.shared_properties == ("a", "b")
    assert m.n_per_property == {"a": 2, "b": 1}
    assert m.own_matched == {"a": ("t1", "t4"), "b": ("t1",)}
    assert m.foreign_matched == {"a": ("f1", "f2"), "b": ("f1",)}


def test_derived_history_keeps_only_matched_observations():
    plan = plan_direction(TARGET, FOREIGN, CLOSURE, "v1")
    # own: t2 (conflict), t3 (failure), t5 (cut by n) dropped; t4 loses z.
    assert ids(plan.own_doc) == ["t1", "t4"]
    by_id = {e["execution_id"]: e for e in plan.own_doc["executions"]}
    assert props(by_id["t1"]) == ["a", "b"]
    assert props(by_id["t4"]) == ["a"]
    # foreign: f3 (z only) and f4 (c only) dropped.
    assert ids(plan.foreign_doc) == ["f1", "f2"]
    fby = {e["execution_id"]: e for e in plan.foreign_doc["executions"]}
    assert props(fby["f1"]) == ["a", "b"]
    assert props(fby["f2"]) == ["a"]


def test_equal_own_and_foreign_counts_per_property():
    plan = plan_direction(TARGET, FOREIGN, CLOSURE, "v1")
    for prop, n in plan.matched.n_per_property.items():
        own_n = sum(1 for e in plan.own_doc["executions"] if prop in props(e))
        for_n = sum(1 for e in plan.foreign_doc["executions"] if prop in props(e))
        assert own_n == for_n == n


def test_relabel_applies_only_to_foreign():
    plan = plan_direction(TARGET, FOREIGN, CLOSURE, "v1")
    assert {e["procedure_version_id"] for e in plan.own_doc["executions"]} == {"v1"}
    assert {e["procedure_version_id"] for e in plan.foreign_doc["executions"]} == {"v1"}
    # Use a distinct target version to prove the relabel value is the target's.
    plan2 = plan_direction(TARGET, FOREIGN, CLOSURE, "v9")
    assert {e["procedure_version_id"] for e in plan2.own_doc["executions"]} == {"v1"}
    assert {e["procedure_version_id"] for e in plan2.foreign_doc["executions"]} == {"v9"}
    # derive_history with no relabel leaves versions untouched.
    kept = derive_history(FOREIGN, plan.matched.foreign_matched, None)
    assert {e["procedure_version_id"] for e in kept["executions"]} == {"v2"}


def test_inputs_not_mutated():
    t, f = copy.deepcopy(TARGET), copy.deepcopy(FOREIGN)
    plan_direction(t, f, CLOSURE, "v1")
    assert t == TARGET and f == FOREIGN


def test_coverage_record_fields():
    plan = plan_direction(TARGET, FOREIGN, CLOSURE, "v1", topology_id="t4101", condition="clean")
    rec = plan.coverage_record
    assert rec == {
        "topology_id": "t4101",
        "condition": "clean",
        "target_procedure": "procedure_1",
        "foreign_procedure": "procedure_2",
        "coverage": 0.5,  # 2 matched / 4 closure
        "closure_size": 4,
        "shared_count": 2,
        "matched_count": 2,
        "shared_properties": ["a", "b"],
        "matched_properties": ["a", "b"],
        "n_per_property": {"a": 2, "b": 1},
    }


def test_closure_duplicates_counted_once():
    plan = plan_direction(TARGET, FOREIGN, ["a", "b", "a", "c", "d"], "v1")
    assert plan.coverage_record["closure_size"] == 4
    assert plan.coverage_record["coverage"] == 0.5


def test_empty_closure_gives_none_coverage():
    plan = plan_direction(TARGET, FOREIGN, [], "v1")
    rec = plan.coverage_record
    assert rec["coverage"] is None
    assert rec["closure_size"] == 0
    assert rec["shared_properties"] == [] and rec["matched_properties"] == []
    assert plan.own_doc["executions"] == [] and plan.foreign_doc["executions"] == []


def test_empty_shared_set_gives_zero_coverage_and_empty_docs():
    other = hist("procedure_2", ex("f1", 1, "SUCCESS", "v2", obs("q")))
    plan = plan_direction(TARGET, other, CLOSURE, "v1")
    assert plan.coverage_record["coverage"] == 0.0
    assert plan.coverage_record["shared_count"] == 0
    assert plan.own_doc["executions"] == [] and plan.foreign_doc["executions"] == []


def test_shared_property_with_zero_n_is_shared_not_matched():
    # Foreign only has a failed execution for "a": shared, n=0, not matched.
    foreign = hist("procedure_2", ex("f1", 1, "FAILURE", "v2", obs("a")))
    target = hist("procedure_1", ex("t1", 1, "SUCCESS", "v1", obs("a")))
    plan = plan_direction(target, foreign, ["a", "b"], "v1")
    rec = plan.coverage_record
    assert rec["shared_count"] == 1 and rec["matched_count"] == 0
    assert rec["n_per_property"] == {"a": 0}
    assert rec["coverage"] == 0.0
    assert plan.own_doc["executions"] == []


def test_both_directions_are_separate():
    fwd = plan_direction(TARGET, FOREIGN, ["a", "b", "c"], "v1")
    rev = plan_direction(FOREIGN, TARGET, ["a", "c"], "v2")
    assert (fwd.target_procedure, fwd.foreign_procedure) == ("procedure_1", "procedure_2")
    assert (rev.target_procedure, rev.foreign_procedure) == ("procedure_2", "procedure_1")
    assert fwd.coverage_record["coverage"] == 2 / 3
    # reverse: shared a only (c is not in the target history); n=2 for a.
    assert rev.matched.shared_properties == ("a",)
    assert rev.coverage_record["coverage"] == 0.5
    assert rev.matched.own_matched == {"a": ("f1", "f2")}
    assert rev.matched.foreign_matched == {"a": ("t1", "t4")}
    # relabel goes to the reverse target's version, own side keeps v2.
    assert {e["procedure_version_id"] for e in rev.own_doc["executions"]} == {"v2"}
    assert {e["procedure_version_id"] for e in rev.foreign_doc["executions"]} == {"v2"}
    assert ids(rev.foreign_doc) == ["t1", "t4"]


def test_visible_only_data_no_added_fields():
    t = copy.deepcopy(TARGET)
    t["visible_note"] = "kept verbatim"
    plan = plan_direction(t, FOREIGN, CLOSURE, "v1")
    assert set(plan.own_doc) == set(t)
    assert plan.own_doc["visible_note"] == "kept verbatim"
    for doc, src in ((plan.own_doc, t), (plan.foreign_doc, FOREIGN)):
        src_ex_keys = {k for e in src["executions"] for k in e}
        src_obs_keys = {k for e in src["executions"] for o in e["observations"] for k in o}
        for e in doc["executions"]:
            assert set(e) <= src_ex_keys
            for o in e["observations"]:
                assert set(o) <= src_obs_keys
    assert set(plan.coverage_record) == {
        "topology_id", "condition", "target_procedure", "foreign_procedure",
        "coverage", "closure_size", "shared_count", "matched_count",
        "shared_properties", "matched_properties", "n_per_property",
    }


def test_matching_module_has_no_label_references():
    src = inspect.getsource(matching)
    for forbidden in ("labels.json", "id_map", "true_topology", "opsmem.evaluation.labels", "opsmem.evaluation.score"):
        assert forbidden not in src


def test_coverage_record_function_directly():
    m = match_h0_history(TARGET, FOREIGN, CLOSURE)
    rec = coverage_record(
        m, CLOSURE, topology_id="x", condition="y",
        target_procedure="procedure_1", foreign_procedure="procedure_2",
    )
    assert rec["coverage"] == 0.5 and rec["closure_size"] == 4


# ---- Property 3: matched derived histories (generated) -------------------

PROPS = ["p1", "p2", "p3", "p4"]


@st.composite
def histories(draw, proc, version, prefix):
    n = draw(st.integers(0, 6))
    execs = []
    for i in range(n):
        outcome = draw(st.sampled_from(["SUCCESS", "SUCCESS", "FAILURE"]))
        chosen = draw(st.lists(st.sampled_from(PROPS), unique=True, max_size=4))
        os_ = [
            obs(p, draw(st.one_of(st.none(), st.floats(0, 10))), draw(st.booleans()))
            for p in chosen
        ]
        execs.append(ex(f"{prefix}{i}", i, outcome, version, *os_))
    return hist(proc, *execs)


@settings(max_examples=100, deadline=None)
@given(
    histories("procedure_1", "v1", "t"),
    histories("procedure_2", "v2", "f"),
    st.sets(st.sampled_from(PROPS + ["p5"])),
)
def test_property3_matched_derived_histories(target, foreign, closure):
    """**Validates: Requirements 5.1, 5.2, 5.3, 5.6**"""
    plan = plan_direction(target, foreign, closure, "v1")
    m = plan.matched
    matched = set(m.matched_properties)
    for prop in matched:
        own_n = len({e["execution_id"] for e in plan.own_doc["executions"]
                     if prop in props(e)})
        for_n = len({e["execution_id"] for e in plan.foreign_doc["executions"]
                     if prop in props(e)})
        assert own_n == for_n == m.n_per_property[prop]
    for doc in (plan.own_doc, plan.foreign_doc):
        for e in doc["executions"]:
            assert set(props(e)) <= matched
    assert all(e["procedure_version_id"] == "v1" for e in plan.foreign_doc["executions"])
    assert matched <= set(closure)
    # Scope used for H0 and C_matched is the same matched set.
    assert set(plan.coverage_record["matched_properties"]) == matched
    if closure:
        assert plan.coverage_record["coverage"] == len(matched) / len(closure)
    else:
        assert plan.coverage_record["coverage"] is None
