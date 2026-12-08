"""M5 task 9.4: recheck recomputes the contract hash on a real Relate store.

Feature: m5-cli-demo.
Validates: Requirements 9.9
The tamper is applied to a seeded copy in tmp_path through a writable repository.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from opsmem.cli.bundle import BUNDLE_DIR
from opsmem.cli.main import main
from opsmem.detector.detector import FamiliarityDetector
from opsmem.gateway.assess import Gateway
from opsmem.gateway.demo import request_from_state
from opsmem.gateway.disposition import Disposition
from opsmem.gateway.types import ExecStatus, SimulatedAuthorization
from opsmem.repository.store import OpsMemRepository

ROOT = Path(__file__).resolve().parents[2]
PV = "t4101-procedure_1-v1"
AUTH = SimulatedAuthorization(granted_by="test", test_mode=True)
STATE = ROOT / "fixtures" / "m4" / "demo" / "states" / "familiar_success.json"


@pytest.fixture()
def store(tmp_path) -> Path:
    path = tmp_path / "store"
    code = main(["seed", "--out", str(path), "--root", str(ROOT)], stdout=io.StringIO(), stderr=io.StringIO())
    assert code == 0
    return path


def _eligible(repo):
    state = json.loads(STATE.read_text(encoding="utf-8"))["states"][0]
    r2 = next(r for r in repo.contract_versions(PV) if r.revision == 2)
    gw = Gateway(repo, FamiliarityDetector(repo))
    a = gw.assess(request_from_state(state), contract_version_id=r2.contract_version_id)
    assert a.disposition is Disposition.ELIGIBLE and a.error is None
    return gw, a, r2


def test_untouched_store_simulates(store):
    with OpsMemRepository(store) as repo:
        gw, a, _ = _eligible(repo)
        res = gw.simulate_execution(a, AUTH)
        assert res.status is ExecStatus.SIMULATED_RAN and res.changed_fields == ()


def test_tampered_stored_hash_fails_closed_with_contract_integrity(store):
    with OpsMemRepository(store) as repo:
        gw, a, r2 = _eligible(repo)
        before = repo.counts()
        # replace the stored hash after assessment: stored hash no longer matches the content
        repo._require_writable().execute(
            "MATCH (c:ContractVersion {id: $cid}) SET c.content_hash = $h",
            {"cid": r2.contract_version_id, "h": "0" * 64},
        )
        res = gw.simulate_execution(a, AUTH)
        assert res.status is ExecStatus.FAILED_CLOSED
        assert "contract_integrity" in res.changed_fields
        assert set(res.changed_fields) == {"contract_hash", "contract_integrity"}
        assert repo.counts() == before


def test_tampered_text_with_snapshot_hash_kept_fails_closed(store):
    """The M4 fail-open path: text changed, stored hash left equal to the snapshot hash."""
    with OpsMemRepository(store) as repo:
        gw, a, r2 = _eligible(repo)
        pred = r2.predicates[0]
        spec = json.loads(pred.spec_json)
        spec["required"] = not spec["required"]
        repo._require_writable().execute(
            "MATCH (p:Predicate {id: $pid}) SET p.spec_json = $spec",
            {"pid": pred.predicate_id, "spec": json.dumps(spec, sort_keys=True, separators=(",", ":"))},
        )
        res = gw.simulate_execution(a, AUTH)
        assert res.status is ExecStatus.FAILED_CLOSED
        assert res.changed_fields == ("contract_integrity",)
