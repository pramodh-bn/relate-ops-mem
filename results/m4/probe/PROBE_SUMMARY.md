# M4 Task 2.1 Cypher probe summary

Command: `$env:PYTHONPATH="src"; .venv312\Scripts\python.exe spikes\m4\probe_contract_cypher.py results\m4\probe` (exit code 0, about 0.3 s wall). relate-db 1.5.0, Python 3.12.10, native Windows. Raw: `probe_stdout.txt`, `probe_results.json` (every query, parameters, rows, expected rows, errors, timings).

55 statements ran, 0 raised, 0 mismatches against hand-written expected rows. The battery of 17 read checks ran on three stores: a persistent tmp store, the same store after close and reopen, and `:memory:`. Seed data: 2 procedure versions, 4 properties, contracts r3, r1, r2 inserted in that (reverse) order, predicates inserted in reverse ordinal order, one predicate reading two properties.

| Construct | Result |
|---|---|
| `CONTRACT_VERSIONS` (`ORDER BY revision` on an integer alias) | Returns r1, r2, r3 although inserted r3, r1, r2. Unknown version and a version without contract: empty. |
| `supersedes` null on creation via `UNWIND $rows` with a Python `None` | Stored and read back as `None`; `IS NULL` is true for r1 only. |
| Integer `revision`, `ordinal` | Read back as Python `int` (`2 == 2`), not string. |
| String properties `content_hash`, `provenance_json`, `spec_json` | Round trip exactly, including quotes, brackets, negative numbers and commas in the JSON text. |
| `CONTRACT_PREDICATES` (`ORDER BY ordinal`) | Correct order 1, 2 although inserted 2, 1. Unknown contract: empty. |
| `CONTRACT_PREDICATE_READS` | Correct pairs, sorted by `pid, prop`. The two-property predicate gives two rows. |
| `CONTRACT_READS_ONE` (`RETURN DISTINCT ... ORDER BY`) | Correct. r3 (no predicates) and an unknown id give empty. |
| Existing M2 `CONTRACT_READS` (by procedure version) on new-schema nodes | Returns the union over all revisions of pv1 (`ca.avail`, `ca.cap`, `cb.load`); empty for pv2. It still works, but it does not separate revisions. |
| Existence checks `WHERE n.id IN $ids` on `ContractVersion` and `Predicate` | Correct. |
| Relationship counts by `type(r) IN [...]` | HAS_CONTRACT 3, REQUIRES 3, READS 4, as written. |
| Transaction (`autocommit=False`, `rollback()`, `commit()`) around a contract write | Rollback leaves pv2 with no contract; commit persists it; the committed contract is visible after reopen. |
| Reopen of the persistent store | All queries return the same rows. |

Notes for task 2.2:
- Reads in the existing `unread(pv)` span every revision. The new `contract_version_id` keyword must use `CONTRACT_READS_ONE`, as designed.
- `OPTIONAL MATCH` was not used and not probed. Predicates and READS stay in two queries, as designed.
- Not probed: `ORDER BY` on a column that is not in the RETURN list, list-valued or map-valued properties (the design avoids both).

Deviation: none. No construct failed, so no D-M4-5 fallback is needed.

Probe-script note (not a Relate result): the first run reported 3 mismatches in the reopened phase. The cause was my expectations, which ignored the pv2 contract committed earlier in the same run and therefore present after reopen. I changed the expectations (`pv2_committed` flag), and the second run gave 0 mismatches. The first-run output was overwritten by the second run.
