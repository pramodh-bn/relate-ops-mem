"""Test-only helper: insert contract nodes that the production loader does not write.

Graph shape matches queries.CONTRACT_READS:
(ProcedureVersion)-[:HAS_CONTRACT]->(ContractVersion)-[:REQUIRES]->(Predicate)-[:READS]->(Property)
"""

from __future__ import annotations

from collections.abc import Sequence


def insert_contract(repo, proc_version: str, contract_id: str, predicates: dict[str, Sequence[str]]) -> None:
    """Add one contract version with predicates mapped to the property ids each reads."""
    db = repo._require_writable()
    db.execute(
        "MATCH (pv:ProcedureVersion {id: $pv}) "
        "CREATE (pv)-[:HAS_CONTRACT]->(:ContractVersion {id: $cid})",
        {"pv": proc_version, "cid": contract_id},
    )
    for pred_id, prop_ids in predicates.items():
        db.execute(
            "MATCH (c:ContractVersion {id: $cid}) CREATE (c)-[:REQUIRES]->(:Predicate {id: $pid})",
            {"cid": contract_id, "pid": pred_id},
        )
        for prop_id in prop_ids:
            db.execute(
                "MATCH (p:Predicate {id: $pid}), (prop:Property {id: $prop}) "
                "CREATE (p)-[:READS]->(prop)",
                {"pid": pred_id, "prop": prop_id},
            )
