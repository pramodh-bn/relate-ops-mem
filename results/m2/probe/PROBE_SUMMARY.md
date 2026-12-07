# M2 Task 1.2 Cypher probe summary

Command: `.venv312\Scripts\python.exe spikes\m2\probe_cypher.py results\m2\probe` (exit code 0, about 3.1 s wall, 0.133 s in queries). relate-db 1.5.0, Python 3.12.10. Raw: `probe_stdout.txt`, `probe_results.json` (every query, parameters, rows, errors, timings).

27 statements ran, 0 raised. Row contents were checked by hand against the seeded data (not just "no exception").

| Construct | Result |
|---|---|
| Closure, `*0..50`, `ORDER BY length(p), ids`, `collect(p)[0]` | Correct: 4 properties, shortest paths. Diamond tie `ca>cb>cd` chosen over `ca>cc>cd`. Unknown version: empty. |
| Tie-break ordering alone | Rows ordered `[ca,cb,cd]` then `[ca,cc,cd]` as intended |
| `WITH ... WHERE` after aggregation | Works |
| `size()` | Works |
| List indexing `list[0]` | Works; on an empty list returns null |
| `NOT x IN $list` | Works |
| `count(DISTINCT)` | Works; `true` and `1` distinct, `1` and `1.0` equal |
| `min`/`max` | Numeric correct; strings lexicographic ("auto","eco"); mixed int/float numeric |
| `collect(DISTINCT)` | Works; order unspecified (sort in Python); drops nulls |
| `UNWIND $rows` create with null field | Works; null field reads back as null |
| Null grouping on `unit` | Works: null forms its own group |
| History stats (full design query) pv1 | Correct: W group n_exec 2 (dup counted once, conflict e3, null e4, failed e5, other version e6 all excluded), kW group separate, categorical n_exec 4 with null unit. pv2: only its own run. |
| Conflict count | Correct: `ca.load` 1 |
| Contract reads | Correct; empty for a version without contract |
| `connect(":memory:")` | Works; instances are isolated (second one sees 0 nodes) |

No construct failed. No fallback needed, so no design deviation.

Observations for later tasks (not failures):
- `n_obs` is counted after per-execution collapse, so an identical duplicate gives `n_obs` = `n_exec` (not raw count). Do not use it as a raw observation count.
- Because `collect` drops nulls, an execution that has one observation with unit null and one with unit "W" for the same property and the same value would be treated as one group with unit "W". The loader should keep a property's unit consistent; not exercised by M1 data as far as probed.
- Seen sets and evidence lists are unordered; the repository must sort.
