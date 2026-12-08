"""Codex review F1 on a real seeded Relate store: a supplied assessment is not trusted.

``simulate_execution`` re-runs ``assess``; a hand-built ELIGIBLE assessment, or a
real one with a replaced field, must not reach SIMULATED_RAN.
"""
from __future__ import annotations

import dataclasses
import io
import json
from pathlib import Path

import pytest

from opsmem.cli.main import main
from opsmem.detector.detector import FamiliarityDetector
from opsmem.gateway.assess import Gateway
from opsmem.gateway.demo import request_from_state
from opsmem.gateway.disposition import Disposition
from opsmem.gateway.types import Assessment, ExecStatus, SimulatedAuthorization
from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
PV = "t4101-procedure_1-v1"
AUTH = SimulatedAuthorization(granted_by="test", test_mode=True)
STATE = ROOT / "fixtures" / "m4" / "demo" / "states" / "familiar_success.json"


@pytest.fixture()
def store(tmp_path) -> Path:
    path = tmp_path / "store"
    code = main(
        ["seed", "--out", str(path), "--root", str(ROOT)],
        stdout=io.StringIO(),
        stderr=io.StringIO(),
    )
    assert code == 0
    return path


def _real(repo):
    state = json.loads(STATE.read_text(encoding="utf-8"))["states"][0]
    r2 = next(r for r in repo.contract_versions(PV) if r.revision == 2)
    gw = Gateway(repo, FamiliarityDetector(repo))
    a = gw.assess(request_from_state(state), contract_version_id=r2.contract_version_id)
    assert a.disposition is Disposition.ELIGIBLE and a.error is None
    return gw, a


def test_fabricated_eligible_assessment_does_not_run(store):
    with OpsMemRepository(store) as repo:
        gw, real = _real(repo)
        fabricated = Assessment(
            request=real.request,
            contract=None,
            detector=None,
            unread=(),
            disposition=Disposition.ELIGIBLE,
            reasons=("fabricated",),
            snapshot=real.snapshot,
        )
        before = repo.counts()
        res = gw.simulate_execution(fabricated, AUTH)
        assert res.status is ExecStatus.FAILED_CLOSED
        assert res.changed_fields == ("assessment_mismatch",)
        assert repo.counts() == before


def test_altered_real_assessment_does_not_run(store):
    with OpsMemRepository(store) as repo:
        gw, real = _real(repo)
        altered = dataclasses.replace(real, detector=None)
        before = repo.counts()
        res = gw.simulate_execution(altered, AUTH)
        assert res.status is ExecStatus.FAILED_CLOSED
        assert res.changed_fields == ("assessment_mismatch",)
        assert repo.counts() == before


def test_unaltered_real_assessment_still_runs_and_writes_nothing(store):
    with OpsMemRepository(store) as repo:
        gw, real = _real(repo)
        before = repo.counts()
        res = gw.simulate_execution(real, AUTH)
        assert res.status is ExecStatus.SIMULATED_RAN and res.changed_fields == ()
        assert repo.counts() == before
