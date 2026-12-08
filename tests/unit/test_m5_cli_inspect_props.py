"""M5 task 9.4: Property 8, inspect output is order independent.

Feature: m5-cli-demo, Property 8: Inspect output is order independent.
Validates: Requirements 6.6
"""

from __future__ import annotations

from types import SimpleNamespace

from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.cli.cmd_inspect import reduce_inspect
from opsmem.repository.records import (
    ClosureEntry,
    ContractRecord,
    HistoryStats,
    PredicateRecord,
    StatsGroup,
)

PV = "t-pv-v1"
_ids = st.text(alphabet="abcdef0123456789-", min_size=1, max_size=6)
_unit = st.one_of(st.none(), st.sampled_from(["C", "W", "rpm"]))
_num = st.one_of(st.none(), st.floats(min_value=-1e6, max_value=1e6, allow_nan=False))

_closure_entry = st.builds(
    ClosureEntry,
    property_id=_ids,
    path_nodes=st.lists(_ids, min_size=1, max_size=4).map(tuple),
    path_rels=st.lists(st.sampled_from(["HAS", "FEEDS"]), max_size=3).map(tuple),
    type=st.sampled_from(["float", "bool", "str"]),
    unit=_unit,
)
_group = st.builds(
    StatsGroup,
    type=st.sampled_from(["float", "bool"]),
    unit=_unit,
    n_exec=st.integers(0, 50),
    n_obs=st.integers(0, 500),
    vmin=_num,
    vmax=_num,
    seen=st.lists(st.one_of(st.integers(-5, 5), st.booleans(), _ids), max_size=6).map(tuple),
    evidence=st.lists(_ids, max_size=6).map(tuple),
)


@st.composite
def _predicates(draw):
    pids = draw(st.lists(_ids, min_size=1, max_size=4, unique=True))
    return tuple(
        PredicateRecord(
            predicate_id=pid,
            kind=draw(st.sampled_from(["bool_equals", "linear_ge"])),
            spec_json="{}",
            ordinal=draw(st.integers(0, 5)),
            reads=tuple(draw(st.lists(_ids, max_size=3))),
        )
        for pid in pids
    )


@st.composite
def _contract(draw, cv_id):
    return ContractRecord(
        contract_version_id=cv_id,
        procedure_version_id=PV,
        revision=draw(st.integers(1, 5)),
        supersedes=draw(st.one_of(st.none(), _ids)),
        content_hash=draw(st.text(alphabet="0123456789abcdef", min_size=8, max_size=8)),
        provenance_json="{}",
        predicates=draw(_predicates()),
    )


@st.composite
def _world(draw):
    closure = draw(st.lists(_closure_entry, max_size=6))
    group_ids = draw(st.lists(_ids, max_size=4, unique=True))
    groups = {pid: draw(st.lists(_group, min_size=1, max_size=3)) for pid in group_ids}
    conflict_ids = draw(st.lists(_ids, max_size=3, unique=True))
    excluded = {pid: draw(st.integers(0, 9)) for pid in conflict_ids}
    n_contracts = draw(st.integers(0, 3))
    contracts = [draw(_contract(f"cv-{i}")) for i in range(n_contracts)]
    unread_by = {c.contract_version_id: draw(st.lists(_ids, max_size=4)) for c in contracts}
    unread_none = draw(st.lists(_ids, max_size=4))
    verified = {c.contract_version_id: draw(st.booleans()) for c in contracts}
    return closure, groups, excluded, contracts, unread_by, unread_none, verified


def _stats(groups, excluded):
    return SimpleNamespace(groups=groups, excluded_conflicts=excluded)


@settings(max_examples=200, deadline=None)
@given(data=st.data(), world=_world())
def test_inspect_output_is_order_independent(data, world):
    closure, groups, excluded, contracts, unread_by, unread_none, verified = world
    base = reduce_inspect(PV, closure, _stats(groups, excluded), contracts, unread_by, unread_none, verified)

    def perm(xs):
        return data.draw(st.permutations(list(xs)))

    p_groups = {pid: [
        # permute each group list and the inner tuples that are treated as sets
        StatsGroup(g.type, g.unit, g.n_exec, g.n_obs, g.vmin, g.vmax,
                   tuple(perm(g.seen)), tuple(perm(g.evidence)))
        for g in perm(groups[pid])
    ] for pid in perm(groups)}
    p_excluded = {pid: excluded[pid] for pid in perm(excluded)}
    p_contracts = [
        ContractRecord(c.contract_version_id, c.procedure_version_id, c.revision, c.supersedes,
                       c.content_hash, c.provenance_json,
                       tuple(
                           PredicateRecord(p.predicate_id, p.kind, p.spec_json, p.ordinal, tuple(perm(p.reads)))
                           for p in perm(c.predicates)
                       ))
        for c in perm(contracts)
    ]
    p_unread_by = {k: perm(unread_by[k]) for k in perm(unread_by)}
    p_verified = {k: verified[k] for k in perm(verified)}
    other = reduce_inspect(
        PV, perm(closure), _stats(p_groups, p_excluded), p_contracts,
        p_unread_by, perm(unread_none), p_verified,
    )
    assert other == base
