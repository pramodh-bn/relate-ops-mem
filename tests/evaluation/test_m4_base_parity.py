"""Property 4: the production Base_Contract agrees with the M3 contract evaluator.

Uses detector-visible files only: the ``evaluation.json`` of each primary
Topology (12 files, 200 states each = 2,400 states) and the topology view
(target component per Procedure_Version). No label, id map, expectation or
true-topology file is opened.

Feature: m4-gateway-refinement, Property 4: The Base_Contract agrees with the
M3 contract evaluator on fresh evidence.
**Validates: Requirements 3.5, 9.6**
"""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from opsmem.contracts.base import base_contract
from opsmem.contracts.evaluate import ContractVerdict, evaluate_contract
from opsmem.contracts.types import Provenance
from opsmem.detector.config import DetectorConfig
from opsmem.evaluation.contract import contract_verdict
from opsmem.evaluation.visible import load_json, request_from_state

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "m1"
TOPOLOGIES = [f"t{n}" for n in range(4101, 4113)]
PROV = Provenance("test", "2026-01-01", "PREREG 11.1", "visible ids", False)


def _load():
    """[(state_id, request, target_component_id)] for all primary states."""
    out = []
    for tid in TOPOLOGIES:
        base = FIXTURES / tid
        targets = []
        for view in ("topology_view_1.json", "topology_view_2.json"):
            doc = load_json(base / view)
            targets.append({t["version"]: t["target_component_id"] for t in doc["procedure_targets"]})
        assert targets[0] == targets[1], f"{tid}: views disagree on target components"
        evaluation = load_json(base / "evaluation.json")
        for st_ in evaluation["states"]:
            req = request_from_state(st_)
            out.append((st_["state_id"], req, targets[0][req.procedure_version_id]))
    return out


STATES = _load()


def _production(req, target):
    rev = base_contract(req.procedure_version_id, target, PROV)
    rev.verify()
    return evaluate_contract(rev, req.observations, req.decision_time).verdict


def test_state_count_is_2400():
    assert len(STATES) == 2400
    assert len({s[0] for s in STATES}) == 2400


def test_contract_inputs_are_fresh_in_every_state():
    """Precondition of the parity claim (A2): every contract input is 0..60 s old."""
    window = timedelta(seconds=DetectorConfig().freshness_seconds)
    ages = Counter()
    for _sid, req, target in STATES:
        ids = {f"{target}-{n}" for n in ("availability", "maintenance", "permission")}
        for o in req.observations:
            if o.property_id in ids:
                age = req.decision_time - o.observed_at
                assert timedelta(0) <= age <= window
                ages[age.total_seconds()] += 1
    assert set(ages) == {5.0}


def test_base_contract_matches_m3_on_all_2400_states():
    mismatches: Counter = Counter()
    examples: dict = {}
    verdicts: Counter = Counter()
    for sid, req, target in STATES:
        prod = _production(req, target).value
        m3 = contract_verdict(req.observations, target)[0].value
        verdicts[(prod, m3)] += 1
        if prod != m3:
            mismatches[(prod, m3)] += 1
            examples.setdefault((prod, m3), sid)
    print("verdict pairs (production, m3):", dict(verdicts))
    assert not mismatches, f"mismatch classes (production, m3): {dict(mismatches)}; first: {examples}"


def test_base_contract_ids_and_hash():
    rev = base_contract("t4101-procedure_1-v1", "t4101-c01", PROV)
    assert rev.contract_version_id == "t4101-procedure_1-v1-contract-r1"
    assert rev.revision == 1 and rev.supersedes is None
    assert [(p.property_id, p.required) for p in rev.predicates] == [
        ("t4101-c01-availability", True),
        ("t4101-c01-maintenance", False),
        ("t4101-c01-permission", True),
    ]
    rev.verify()


@st.composite
def _masked_state(draw):
    sid, req, target = draw(st.sampled_from(STATES))
    ids = [f"{target}-{n}" for n in ("availability", "maintenance", "permission")]
    # per contract input: keep, mask, remove, null the value, flip the value, duplicate
    actions = {pid: draw(st.sampled_from(["keep", "mask", "remove", "null", "flip", "dup"])) for pid in ids}
    return sid, req, target, actions


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(_masked_state())
def test_property4_generated_masking_variant(case):
    from dataclasses import replace

    _sid, req, target, actions = case
    new_obs = []
    for o in req.observations:
        a = actions.get(o.property_id, "keep")
        if a == "remove":
            continue
        if a == "mask":
            o = replace(o, masked=True)
        elif a == "null":
            o = replace(o, value=None)
        elif a == "flip":
            o = replace(o, value=not o.value)
        new_obs.append(o)
        if a == "dup":
            new_obs.append(o)
    req2 = replace(req, observations=tuple(new_obs))
    prod = _production(req2, target)
    m3 = contract_verdict(req2.observations, target)[0]
    assert prod.value == m3.value
    assert isinstance(prod, ContractVerdict)
