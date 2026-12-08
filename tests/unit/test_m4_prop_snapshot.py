"""Property 8: closure fingerprint and snapshot id change with their inputs.

**Validates: Requirements 8.1, 8.4**
"""

from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta, timezone

from hypothesis import given, settings
from hypothesis import strategies as st

from opsmem.detector.types import CurrentObservation, DetectionRequest
from opsmem.gateway.snapshot import (
    build_snapshot,
    closure_fingerprint,
    request_hash,
)
from opsmem.repository.records import ClosureEntry

T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)
ident = st.text(alphabet="abcdefgh0123", min_size=1, max_size=5)

entry = st.builds(
    ClosureEntry,
    property_id=ident,
    path_nodes=st.lists(ident, min_size=1, max_size=3).map(tuple),
    path_rels=st.lists(ident, max_size=2).map(tuple),
    type=st.sampled_from(["float", "bool", "int"]),
    unit=st.one_of(st.none(), st.sampled_from(["W", "s"])),
)
entries = st.lists(entry, min_size=1, max_size=5, unique_by=lambda e: e.property_id)

obs = st.builds(
    CurrentObservation,
    property_id=ident,
    value=st.one_of(st.booleans(), st.integers(-5, 5), st.floats(-5, 5)),
    type=st.sampled_from(["float", "bool"]),
    unit=st.one_of(st.none(), st.just("W")),
    observed_at=st.just(T0),
    masked=st.booleans(),
)
requests = st.builds(
    DetectionRequest,
    procedure_version_id=ident,
    decision_time=st.just(T0),
    observations=st.lists(obs, max_size=4, unique_by=lambda o: o.property_id).map(tuple),
)


def _snap(req, closure, **kw):
    args = dict(
        contract_version_id="c-r1",
        contract_hash="h1",
        closure=closure,
        detector_version="v1",
        detector_config={"n_min": 20, "freshness_seconds": 60},
    )
    args.update(kw)
    return build_snapshot(req, **args)


@settings(max_examples=100, deadline=None)
@given(entries, st.randoms(use_true_random=False))
def test_fingerprint_order_independent_and_deterministic(es, rnd):
    shuffled = list(es)
    rnd.shuffle(shuffled)
    assert closure_fingerprint(es) == closure_fingerprint(shuffled)


@settings(max_examples=100, deadline=None)
@given(entries, st.data())
def test_fingerprint_changes_with_each_field_and_membership(es, data):
    base = closure_fingerprint(es)
    i = data.draw(st.integers(0, len(es) - 1))
    e = es[i]
    variants = [
        dataclasses.replace(e, property_id=e.property_id + "x"),
        dataclasses.replace(e, path_nodes=e.path_nodes + ("zz",)),
        dataclasses.replace(e, path_rels=e.path_rels + ("zz",)),
        dataclasses.replace(e, type=e.type + "x"),
        dataclasses.replace(e, unit=(e.unit or "") + "x"),
    ]
    for v in variants:
        changed = list(es)
        changed[i] = v
        assert closure_fingerprint(changed) != base
    assert closure_fingerprint(es[:i] + es[i + 1 :]) != base
    extra = ClosureEntry("new-prop-zz", ("n",), (), "float", None)
    assert closure_fingerprint(list(es) + [extra]) != base


@settings(max_examples=100, deadline=None)
@given(requests, entries)
def test_snapshot_id_deterministic_and_changes_with_every_field(req, es):
    s = _snap(req, es)
    assert s == _snap(req, es)
    assert len(s.snapshot_id) == 64

    others = [
        _snap(req, es, contract_version_id="c-r2"),
        _snap(req, es, contract_version_id=None),
        _snap(req, es, contract_hash="h2"),
        _snap(req, es, contract_hash=None),
        _snap(req, es, detector_version="v2"),
        _snap(req, es, detector_config={"n_min": 21, "freshness_seconds": 60}),
        _snap(req, es[:-1] + [dataclasses.replace(es[-1], unit="zzz")]),
        _snap(dataclasses.replace(req, procedure_version_id=req.procedure_version_id + "x"), es),
        _snap(
            dataclasses.replace(req, decision_time=req.decision_time + timedelta(seconds=1)),
            es,
        ),
    ]
    ids = {o.snapshot_id for o in others}
    assert s.snapshot_id not in ids
    assert len(ids) == len(others)


@settings(max_examples=100, deadline=None)
@given(requests)
def test_request_hash_order_independent_and_observation_sensitive(req):
    rev = dataclasses.replace(req, observations=tuple(reversed(req.observations)))
    assert request_hash(req) == request_hash(rev)
    extra = CurrentObservation("extra-zz", 1, "int", None, T0, False)
    more = dataclasses.replace(req, observations=req.observations + (extra,))
    assert request_hash(more) != request_hash(req)
    if req.observations:
        o = req.observations[0]
        flipped = dataclasses.replace(o, masked=not o.masked)
        mod = dataclasses.replace(req, observations=(flipped,) + req.observations[1:])
        assert request_hash(mod) != request_hash(req)


def test_snapshot_example_fields():
    req = DetectionRequest("pv1", T0, ())
    s = _snap(req, [ClosureEntry("p1", ("a", "b"), ("R",), "float", "W")])
    d = s.to_dict()
    assert d["procedure_version_id"] == "pv1"
    assert d["decision_time"] == T0.isoformat()
    assert d["contract_version_id"] == "c-r1"
