"""Cypher text constants for the repository.

Every query below ran correctly against relate-db 1.5.0 in the Task 1.2 probe
(spikes/m2/probe_cypher.py, raw output in results/m2/probe/). Values are never
interpolated; every query binds parameters.

Notes from the probe that callers must respect:
- ``collect(DISTINCT ...)`` and ``seen`` come back in unspecified order: sort in Python.
- ``collect`` drops nulls, so a null ``unit`` yields an empty list and ``units[0]`` is null.
- ``min``/``max`` over strings are lexicographic: use them only for numeric-kind groups.
- ``count(DISTINCT v)`` treats ``true`` and ``1`` as different and ``1`` and ``1.0`` as equal.
"""

from __future__ import annotations

# Params: pv. Rows: pid, type, unit, ids, rels. Deterministic shortest path per property.
CLOSURE = """
MATCH p = (pv:ProcedureVersion {id: $pv})-[:ACTUATES]->(:Component)-[:DEPENDS_ON*0..50]->(c:Component)-[:HAS_PROPERTY]->(prop:Property)
WITH prop, p ORDER BY length(p), [n IN nodes(p) | n.id]
WITH prop, collect(p)[0] AS best
RETURN prop.id AS pid, prop.type AS type, prop.unit AS unit,
       [n IN nodes(best) | n.id] AS ids, [r IN relationships(best) | type(r)] AS rels
ORDER BY pid
"""

# Params: pv, pids. Rows: pid, type, unit, n_exec, n_obs, vmin, vmax, seen, evidence.
# Conflicting (execution, property) pairs and null values are excluded inside the query.
# Only pre-action observations count: MASTER_SPEC requires "successful pre-action
# observations", so an observation must satisfy observed_at_ms < started_at_ms (strict).
# Strict, because PREREG places every history observation 5 s before its action and an
# observation at the action instant is not "before" it. (Both fields are integer epoch milliseconds, so subsecond order is kept.)
HISTORY_STATS = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_EXECUTION]->(e:Execution {outcome: 'SUCCESS'})
      -[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property)
WHERE p.id IN $pids AND o.value IS NOT NULL AND o.observed_at_ms < e.started_at_ms
WITH e, p, count(DISTINCT o.value) AS nv, collect(DISTINCT o.value) AS vals,
     collect(DISTINCT o.type) AS types, collect(DISTINCT o.unit) AS units
WHERE nv = 1 AND size(types) = 1 AND size(units) <= 1
WITH p.id AS pid, types[0] AS type, units[0] AS unit, e, vals[0] AS v
RETURN pid, type, unit, count(DISTINCT e) AS n_exec, count(v) AS n_obs,
       min(v) AS vmin, max(v) AS vmax, collect(DISTINCT v) AS seen, collect(DISTINCT e.id) AS evidence
ORDER BY pid, type, unit
"""

# Params: pv, pids. Rows: pid, n_conflict (excluded execution-property pairs).
# Mirrors HISTORY_STATS exclusions: same pre-action filter, and a pair is counted when it has
# more than one distinct value, more than one type, or more than one non-null unit.
CONFLICT_COUNT = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_EXECUTION]->(e:Execution {outcome: 'SUCCESS'})
      -[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property)
WHERE p.id IN $pids AND o.value IS NOT NULL AND o.observed_at_ms < e.started_at_ms
WITH e, p, count(DISTINCT o.value) AS nv, collect(DISTINCT o.type) AS types,
     collect(DISTINCT o.unit) AS units
WHERE nv > 1 OR size(types) > 1 OR size(units) > 1
RETURN p.id AS pid, count(e) AS n_conflict
ORDER BY pid
"""

# Params: pv. Rows: pid.
CONTRACT_READS = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_CONTRACT]->(:ContractVersion)-[:REQUIRES]->(:Predicate)-[:READS]->(prop:Property)
RETURN DISTINCT prop.id AS pid ORDER BY pid
"""

# M4 contract persistence. Each query ran correctly against relate-db 1.5.0 in the Task 2.1
# probe (spikes/m4/probe_contract_cypher.py, results/m4/probe/PROBE_SUMMARY.md).

# Params: pv. Rows: id, revision, supersedes, hash, prov. Ordered by revision (integer alias).
CONTRACT_VERSIONS = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_CONTRACT]->(c:ContractVersion)
RETURN c.id AS id, c.revision AS revision, c.supersedes AS supersedes,
       c.content_hash AS hash, c.provenance_json AS prov ORDER BY revision
"""

# Params: cv. Rows: id, kind, spec, ordinal. Ordered by ordinal.
CONTRACT_PREDICATES = """
MATCH (:ContractVersion {id: $cv})-[:REQUIRES]->(p:Predicate)
RETURN p.id AS id, p.kind AS kind, p.spec_json AS spec, p.ordinal AS ordinal ORDER BY ordinal
"""

# Params: cv. Rows: pid, prop.
CONTRACT_PREDICATE_READS = """
MATCH (:ContractVersion {id: $cv})-[:REQUIRES]->(p:Predicate)-[:READS]->(prop:Property)
RETURN p.id AS pid, prop.id AS prop ORDER BY pid, prop
"""

# Params: cv. Rows: pid (property ids read by one contract revision).
CONTRACT_READS_ONE = """
MATCH (:ContractVersion {id: $cv})-[:REQUIRES]->(:Predicate)-[:READS]->(prop:Property)
RETURN DISTINCT prop.id AS pid ORDER BY pid
"""
