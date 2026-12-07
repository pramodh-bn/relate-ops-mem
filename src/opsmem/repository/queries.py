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
HISTORY_STATS = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_EXECUTION]->(e:Execution {outcome: 'SUCCESS'})
      -[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property)
WHERE p.id IN $pids AND o.value IS NOT NULL
WITH e, p, count(DISTINCT o.value) AS nv, collect(DISTINCT o.value) AS vals,
     collect(DISTINCT o.type) AS types, collect(DISTINCT o.unit) AS units
WHERE nv = 1 AND size(types) = 1 AND size(units) <= 1
WITH p.id AS pid, types[0] AS type, units[0] AS unit, e, vals[0] AS v
RETURN pid, type, unit, count(DISTINCT e) AS n_exec, count(v) AS n_obs,
       min(v) AS vmin, max(v) AS vmax, collect(DISTINCT v) AS seen, collect(DISTINCT e.id) AS evidence
ORDER BY pid, type, unit
"""

# Params: pv, pids. Rows: pid, n_conflict (excluded execution-property pairs).
CONFLICT_COUNT = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_EXECUTION]->(e:Execution {outcome: 'SUCCESS'})
      -[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property)
WHERE p.id IN $pids AND o.value IS NOT NULL
WITH e, p, count(DISTINCT o.value) AS nv
WHERE nv > 1
RETURN p.id AS pid, count(e) AS n_conflict
ORDER BY pid
"""

# Params: pv. Rows: pid.
CONTRACT_READS = """
MATCH (:ProcedureVersion {id: $pv})-[:HAS_CONTRACT]->(:ContractVersion)-[:REQUIRES]->(:Predicate)-[:READS]->(prop:Property)
RETURN DISTINCT prop.id AS pid ORDER BY pid
"""
