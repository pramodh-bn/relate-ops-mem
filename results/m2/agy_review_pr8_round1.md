Antigravity (agy -p, --mode plan, file reads only) review of PR #8, round 1. Conversation 5532a54d-dbe9-475f-8bbf-484b85e8a801. Duration 316.6364372 s.

--- agy response ---
### Checklist Summary (PR #8: `feature/m2-detector` → `dev`)

1. **`src/opsmem/detector` frozen rules & isolation:** Pass. `n_min=20`, `freshness_seconds=60`, inclusive numeric bounds, exact categorical/bool seen sets (`True != 1`), `UNKNOWN > INSUFFICIENT > UNFAMILIAR > FAMILIAR`, independent `novelty_flag`/`uncertainty_flag`, no tuning, no selection/weighting by unit/type/ownership, and imports limited to stdlib + `opsmem.repository.records`/`store` (no simulator, fixtures, file I/O, or private paths).
2. **`src/opsmem/repository` Relate queries:** Mostly pass, with one Major spec gap (missing pre-action filter in `HISTORY_STATS`/`CONFLICT_COUNT`) and two Minor items. Closure, deterministic shortest paths, distinct execution counts, min/max, seen sets, and conflict exclusion run inside Relate via parameterized Cypher with no full-graph dump.
3. **Tests independent & unweakened:** No existing tests were weakened (`test_detector_isolation.py` was strictly extended). Unit, loader, repository load/stats/persistence, closure/unread, and C-prime (24/24) tests use independently derived expectations; Major gaps exist in `test_detector_e2e.py` and `test_counterexamples_detector.py`.
4. **Private reads confined to `tests/evaluation/`:** Pass. Only `tests/evaluation/test_counterexamples_detector.py` and `tests/evaluation/test_stats_cx06.py` read `fixtures/m1/private/`; `loader.py` refuses any `private` path component before opening.
5. **`docs/M2_REPORT.md` vs `results/m2/`:** Counts (931 passed, 804/87/33/7), timings, probe results (27/27), load times (0.12–0.15 s), frozen check, and holdout table match `results/m2/`; Major mismatches exist in Deviation D4 (`line 162`), Requirement 14.6 coverage (`line 97`), and the pre-action limitation (`line 174`).
6. **Secrets / datasets:** Pass. No secrets, API keys, Relate store binaries, or full `fixtures/m1/` datasets committed.

---

### Findings

1. **[major]** `src/opsmem/repository/queries.py:28-50` ([queries.py](file:///D:/Workspace/relate-ops-mem/src/opsmem/repository/queries.py#L28-L50)) and `docs/M2_REPORT.md:174` ([M2_REPORT.md](file:///D:/Workspace/relate-ops-mem/docs/M2_REPORT.md#L174)) — `HISTORY_STATS` and `CONFLICT_COUNT` do not filter pre-action observations (`o.observed_at_s <= e.started_at_s`) even though `store.py` stores both timestamps and `docs/MASTER_SPEC.md:9` requires *"successful pre-action observations"*; `docs/M2_REPORT.md:174` incorrectly attributes omitting this filter to *"per the frozen rule"*.
   - **Fix:** Add `AND o.observed_at_s <= e.started_at_s` to `HISTORY_STATS` and `CONFLICT_COUNT` (with a post-action exclusion test in `test_repository_stats.py`) and update `docs/M2_REPORT.md:174`.

2. **[major]** `docs/M2_REPORT.md:162` ([M2_REPORT.md](file:///D:/Workspace/relate-ops-mem/docs/M2_REPORT.md#L162)) — Deviation D4 states that an execution with the same value recorded under `unit=null` and `unit="W"` *"is dropped from the statistics without being counted in `excluded_conflicts`"*, which contradicts `results/m2/probe/PROBE_SUMMARY.md:29`, `docs/M2_REPORT.md:133`, and `src/opsmem/repository/queries.py:34` (`size(units) <= 1` collapses it into the `"W"` group because `collect` drops nulls; only two distinct *non-null* units are dropped).
   - **Fix:** Correct D4 in `docs/M2_REPORT.md:162` to match `PROBE_SUMMARY.md:29` (null + `"W"` collapses into `"W"`, while two distinct non-null units are dropped without incrementing `excluded_conflicts`).

3. **[major]** `tests/evaluation/test_counterexamples_detector.py:165-193` ([test_counterexamples_detector.py](file:///D:/Workspace/relate-ops-mem/tests/evaluation/test_counterexamples_detector.py#L165-L193)) — `test_holdouts_record_statuses_only` overwrites the tracked repository file `results/m2/holdout_statuses_cx02.json` on every `pytest` run and reads `fixtures/m1/private/holdouts/labels.json` outside Requirement 15's five counterexamples, prematurely exposing M4 holdout labels alongside detector statuses.
   - **Fix:** Remove the tracked-file write (write only to `tmp_path` if kept, or remove the holdout-label read from M2 tests) and resolve with the owner whether `results/m2/holdout_statuses_cx02.json` should be dropped before merge.

4. **[major]** `tests/integration/test_detector_e2e.py:22,98,148,179,239-245` ([test_detector_e2e.py](file:///D:/Workspace/relate-ops-mem/tests/integration/test_detector_e2e.py#L22-L245)) and `docs/M2_REPORT.md:97` ([M2_REPORT.md](file:///D:/Workspace/relate-ops-mem/docs/M2_REPORT.md#L97)) — `test_detector_e2e.py` loads `fixtures/m1_demo/t4101` instead of `fixtures/m1/t4101` (contrary to Requirement 14.6 and `M2_REPORT.md:97`), derives expected `closure_ids` from `full_repo.closure(PV1)` instead of independently from JSON, tests two different procedures (`procedure_1-v1` vs `procedure_2-v1`) rather than two versions of the same procedure in `test_versions_do_not_share_history`, and omits hand-expected UNFAMILIAR and stale e2e cases (`tasks.md` 8.3).
   - **Fix:** Point `FIX` to `fixtures/m1/t4101`, compute expected `closure_ids` independently from the topology JSON, and add stale, UNFAMILIAR, and same-procedure multi-version e2e assertions.

5. **[minor]** `tests/evaluation/test_counterexamples_detector.py:29,51-56,65-168` ([test_counterexamples_detector.py](file:///D:/Workspace/relate-ops-mem/tests/evaluation/test_counterexamples_detector.py#L29-L168)) and `tests/evaluation/test_stats_cx06.py:17` ([test_stats_cx06.py](file:///D:/Workspace/relate-ops-mem/tests/evaluation/test_stats_cx06.py#L17)) — Both files hardcode literal `"cx01"`..`"cx07"` directory names (and `CLEAN_VIEW = T4101 / "topology_view_2.json"`) instead of resolving them dynamically through `cx_map.json` (Requirement 15.1) and `fixtures/m1/private/t4101/corruption.json` (`tasks.md` 10.1).
   - **Fix:** Resolve all counterexample paths via `NAME_TO_VIS[<name>]` from `cx_map.json` and read `CLEAN_VIEW` from `corruption.json["clean_view_file"]`.

6. **[minor]** `src/opsmem/repository/queries.py:42-50` ([queries.py](file:///D:/Workspace/relate-ops-mem/src/opsmem/repository/queries.py#L42-L50)) — `CONFLICT_COUNT` only checks `nv > 1`, so an execution excluded by `HISTORY_STATS` due to conflicting types (`size(types) > 1`) or conflicting non-null units (`size(units) > 1`) with identical values is not counted in `excluded_conflicts`.
   - **Fix:** Update `CONFLICT_COUNT` to collect `types` and `units` and filter `WHERE nv > 1 OR size(types) > 1 OR size(units) > 1` so exclusion accounting matches `HISTORY_STATS`.

7. **[minor]** `src/opsmem/repository/store.py:124-371` ([store.py](file:///D:/Workspace/relate-ops-mem/src/opsmem/repository/store.py#L124-L371)) — `db.execute(...)` calls do not wrap Relate errors into `RepositoryError` naming the query (`design.md` Error Handling), and `_write_executions` (used by `record_execution`) does not validate `o.type in KNOWN_TYPES` or finite/matching value kinds.
   - **Fix:** Route `db.execute` through a helper that wraps Relate errors in `RepositoryError` with the query name, and validate observation type/value kind in `_write_executions`.

8. **[minor]** `results/m2/smoke_closure.py:1-34` ([smoke_closure.py](file:///D:/Workspace/relate-ops-mem/results/m2/smoke_closure.py#L1-L34)) — A throwaway smoke script is committed under `results/m2/` instead of `spikes/m2/`.
   - **Fix:** Move `results/m2/smoke_closure.py` to `spikes/m2/smoke_closure.py` (or delete it) and update `docs/M2_REPORT.md:53`.

VERDICT: CHANGES-NEEDED
