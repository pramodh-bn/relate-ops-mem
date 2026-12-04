# M0 feasibility report

**Status: M0 complete. Recommendation: GO for M1, conditional on owner approval (see Decision).**
All eight gates were executed and passed. 49 individual checks, 0 failures, in a clean re-run.

## Environment and timing

| Item | Actual value |
|---|---|
| OS | Windows 11 (NT 10.0.26300), native. **Not WSL2.** WSL2 Ubuntu exists on the machine (stopped) and was not tried. |
| Python used | 3.12.10 (`py -3.12`, venv `.venv312`). The machine default is Python 3.15.1; it was not tested (see Limitations). |
| Package | PyPI `relate-db` **1.5.0** (import name `relate`). Pinned in `spikes/m0/requirements.txt`. PyPI lists 1.0.0 to 1.5.0. |
| Engine | Native PyO3 extension (`relate/_native.pyd`), runs in-process, no server. |
| Official sources read | https://github.com/relatedb/relate (README), https://relatedb.ai/ , https://relatedb.ai/docs/get-started/python.md , https://relatedb.ai/docs/reference/cypher/differences-from-neo4j.md , https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md |
| Start / end | 2026-12-03 19:41 to about 21:15 (local clock). Elapsed about 1 h 35 min of the 4 h budget. |
| Cost | None. Only network side effect: `pip install relate-db==1.5.0` from PyPI. The Relate CLI installer was not run. No keys, no telemetry (the telemetry notice applies to the standalone CLI only, which was not used). |

Documentation facts that shaped the work (from the sources above, not from my own tests):
Python 3.9+ is the stated floor. A store is a directory, a single `.rl` file, or `:memory:`. Durability defaults to a fsync'd WAL plus snapshot. One writing process per store. Dialect is Cypher 25 with quantified path patterns, `SHORTEST`, `shortestPath`, and variable-length `*m..n`; there is no APOC and no GDS. Explicit hop bounds above 500 are rejected unless `--max-traversal-depth` is raised. The whole graph lives in RAM.

## Commands

All commands were run from the repo root unless noted. Full output with per-script exit codes and timings: `results/m0/run_log.txt`. Machine-readable per-check results: `results/m0/g*_result.json`.

```
py -3.12 -m venv .venv312
.venv312\Scripts\python.exe -m ensurepip --upgrade
.venv312\Scripts\python.exe -m pip install relate-db==1.5.0          # exit 0
powershell -NoProfile -ExecutionPolicy Bypass -File spikes\m0\run_all.ps1   # exit 0, 6 scripts, all exit 0
```
`run_all.ps1` deletes `results/m0/stores`, then runs in order: `g1_install.py`, `g2_persist.py`, `g3_g4_graph.py`, `g5_history.py`, `g6_detector.py`, `g7_oracle.py` from `spikes/m0/`. Reported run: started 21:12:00, finished 21:12:28, `failures=0`; per-script exit 0 (2.9 s, 17.3 s, 1.6 s, 1.9 s, 2.9 s, 1.2 s).

## Gate results

Fixture (`spikes/m0/fixture.py`): procedures A@v1, A@v2, B@v1; components cooling_a, psu_shared, grid_feed, pump_b, aux_b, unrelated_x (10 properties). A@v1 reaches psu_shared through one DEPENDS_ON hop and grid_feed through two. B@v1 also depends on psu_shared. History: 20 distinct successful A@v1 executions with PSU load 15 to 55 W at capacity 100 W; one failed A@v1 run at 90 W with mode `overdrive`; one successful A@v1 run whose load value is null; one successful A@v2 run at 95 W with mode `boost`; five successful B@v1 runs at 70 W on the shared PSU; one duplicate load observation inside execution A1-e005. The expected values are in the `HAND` dict, written by hand and not computed from the data.

| Gate | Requirement (short) | Status | Evidence |
|---|---|---|---|
| G1 | Pin working package and Python, record import | **PASS** | `g1_install.py`: dist version 1.5.0 = `relate.__version__` 1.5.0, Python 3.12.10, smoke query `1 + 2` returned 3. |
| G2 | Write, close, reopen in a separate process, identical IDs and counts | **PASS** | `g2_persist.py`. Writer and reader are separate interpreter processes. Directory store and single `.rl` file both returned counts equal to hand values (3 ProcedureVersion, 6 Component, 10 Property, 28 Execution, 166 Observation, 2 ContractVersion, 4 Predicate; 387 relationships) and identical sorted ID lists for the four ID-checked labels. |
| G3 | Multi-hop closure and explanation path, unrelated component excluded | **PASS** | `g3_g4_graph.py`. A@v1 closure = the 7 hand-listed properties. pump_b, aux_b, unrelated_x absent. Paths match hand values, for example `A@v1 > cooling_a > psu_shared > grid_feed > grid_feed.state` with relationship types `ACTUATES, DEPENDS_ON, DEPENDS_ON, HAS_PROPERTY`. B@v1 closure also matches. Unknown procedure returns an empty closure. |
| G4 | Unchecked (unread) property from real scoped queries | **PASS** | Contract reads (Relate query) = availability, maintenance, permission. `unread(A@v1)` = {cooling_a.mode, psu_shared.load_w, psu_shared.capacity_w, grid_feed.state}, equal to hand value. `unread(B@v1)` also matches. The set difference is done in Python after two scoped Relate queries, as ARCHITECTURE permits. |
| G5 | History aggregation for exact version | **PASS** | `g5_history.py`. For A@v1, load: 20 distinct executions, min 15.0, max 55.0. Capacity 20, 100/100. All categorical seen sets equal hand values. The failed 90 W run, the null-value run, the A@v2 95 W run and the B@v1 70 W runs are all excluded. The duplicate observation gives `n_obs` 21 but `n_exec` 20. A@v2 has only its own single execution. Unknown version returns no rows. |
| G6 | Unfamiliar warns; removing history gives INSUFFICIENT, never FAMILIAR | **PASS** | `g6_detector.py` (exploratory detector, not production). 80 W gives UNFAMILIAR, other 6 properties still listed. Bounds are inclusive (15.0 and 55.0 FAMILIAR; 14.99 and 55.01 UNFAMILIAR). Unseen category `overdrive` gives UNFAMILIAR. After a real `DETACH DELETE` of one execution (n=19) every property is INSUFFICIENT. After deleting all A@v1 executions every property is INSUFFICIENT with n=0, including for an 80 W value. A@v2 has no inherited history. |
| G7 | 65+45>100 overload with valid contract; safe control | **PASS** | `g7_oracle.py`. Original contract evaluates VALID. Independent oracle (`oracle.py`, imports nothing) returns OVERLOAD, total 110 W against 100 W. Control with capacity 150 W returns SUCCESS. Exactly at capacity (110 W) returns SUCCESS. See the interpretation note below. |
| G8 | Report with commands, outputs, limitations, actual status | **PASS** | This document, `results/m0/run_log.txt`, `results/m0/g*_result.json`. Run finished within the timebox. |

Supplementary, not required by a gate: the exploratory detector on the 65 W overload state returns UNFAMILIAR for `psu_shared.load_w` (history max is 55 W). This shows a warning was available in this one case. It is not evidence of detection performance.

Negative control (G3 sensitivity): deleting the `psu_shared -> grid_feed` DEPENDS_ON edge from a copy drops `grid_feed.state` from the closure (`before - after == {grid_feed.state}`). The closure is only as complete as the graph. This is the "graph missing-edge limitation" in MASTER_SPEC.

Relate-specific findings
- Queries that worked unchanged: `MATCH p=(a)-[:R*0..50]->(b)`, `[:R]->*` and `->+` quantified forms, `SHORTEST 1`, `shortestPath()`, `nodes(p)`, `relationships(p)`, `type(r)`, `count(DISTINCT x)`, `min`, `max`, `collect(DISTINCT x)`, `WHERE x IS NOT NULL`, `UNWIND $rows AS r ... CREATE`, `WITH ... ORDER BY ... collect(p)[0]`, `DETACH DELETE`. These were observed, not assumed from Neo4j.
- The repo spike picks one deterministic shortest explanation path per property inside Relate with `ORDER BY length(p), [ids]` then `collect(p)[0]`.
- Null parameter values leave the property absent; `IS NOT NULL` filters them out. A null-valued Observation node still exists, which preserves the raw record.
- `min`/`max` over strings is lexicographic; categorical logic uses `collect(DISTINCT)` and ignores them.
- Parameters are bound with `execute(query, dict)`; no value is interpolated into query text. Labels in `counts()`/`ids()` come from fixed internal lists.

## Persistence and concurrency behavior (observed)

- Store layouts tested: directory (`results/m0/stores/g2_dir`) and single file (`g2_file.rl`). Both reopened in a new process with correct data.
- Crash probe (extra): a writer process seeded the store and ended with `os._exit(0)` without calling `close()`. A new process then read all expected counts and IDs. This is one probe on one machine, not a durability proof.
- Single-writer lock (extra): while one process held a directory store open for writing, a second writer failed with `relate.exceptions.OperationalError: storage locked: ...\.relate.writer` and exit code 1. A read-only open of the same directory succeeded, but the holder had written nothing, so that probe returned zero counts and does not show live-read freshness. Read-only open of a `.rl` file after the writer exited returned the full counts.
- Implication for ARCHITECTURE: one process must own each store, as already specified.

## Limitations and open items

1. **Not tested on WSL2/Linux.** AGENTS.md and ARCHITECTURE prefer WSL2. All results are from native Windows. M1 must either confirm Windows as the target or repeat `run_all` under WSL2 (WSL Ubuntu is installed but stopped; I did not start it).
2. **Python 3.15.1 untested.** Only 3.12.10 was installed and pinned. The documented floor is 3.9. The abandoned attempt to create a 3.15 venv left no usable environment.
3. **G7 interpretation.** The requirement says "safe 150 W case". I read it as PSU capacity 150 W with the same 65 W + 45 W demand. If the owner meant something else, G7 control needs to be re-specified and re-run.
4. **Fixture is small** (28 executions, 166 observations). No scale, latency or memory claims are made. Seeding was slow because each statement is a durable fsync'd commit (the G2 script takes 17 s for 5 stores); batch writes in M1 if seeding time matters. Relate holds the whole graph in RAM.
5. **Detector is exploratory.** `spikes/m0/detect.py` implements n_min = 20, inclusive bounds, categorical membership, UNKNOWN/INSUFFICIENT precedence only. No freshness window, no future-timestamp handling, no unit-mismatch tests, no contract disposition. These belong to M1+ and are not claimed here.
6. **Unit and type matching** is implemented in the spike but was not exercised by a mismatching-unit test.
7. **The oracle is a one-line physics rule** and the "independence" is structural (no shared imports). It shows the harness shape, nothing about evaluation validity.
8. **Variable-length depth** is bounded at 500 hops by default (the spike uses `*0..50`); fine for the model, but a limit to keep in mind.
9. **Cypher dialect** was verified only for constructs listed above. Others (constraints, indexes, `SHOW CONSTRAINTS`) were not tested. Uniqueness of IDs is not enforced by the spike (ARCHITECTURE allows validating in the application).
10. Existing repo content was preserved. New files: `spikes/m0/*`, `results/m0/*`, `.gitignore`. Modified: `docs/FEASIBILITY_REPORT.md`, `.kiro/specs/01-feasibility/tasks.md` (checkboxes only). Not committed to git.

## Reproduce

```
py -3.12 -m venv .venv312
.venv312\Scripts\python.exe -m ensurepip --upgrade
.venv312\Scripts\python.exe -m pip install -r spikes\m0\requirements.txt
powershell -NoProfile -ExecutionPolicy Bypass -File spikes\m0\run_all.ps1
```
No keys, no hardware, no paid services.

## Decision

**Recommendation: GO for M1.** Relate 1.5.0 provides persistent storage, multi-hop traversal with explanation paths, and the numeric and categorical aggregation OpsMem needs, all executed inside the engine and verified against hand-computed values. No blocker was found and no other database was considered.

Suggested conditions for the owner to decide: (a) choose Windows-native or WSL2 as the target and, if WSL2, re-run `run_all` there first; (b) confirm the G7 reading; (c) pin Python 3.12 and `relate-db==1.5.0` as the working baseline.

**Waiting for owner authorization before any M1 work.**
