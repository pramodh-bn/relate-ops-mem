# M2 Report: Repository and Detector

Date: 2026-12-07. Branch: `feature/m2-detector`. Spec: `.kiro/specs/m2-repository-detector/`.
All numbers come from files under `results/m2/`, `results/m2_start_time.txt`, `git log` and the spec. Nothing was committed or pushed by this task.

## 1. Status and advisory recommendation

- Status: all mandatory M2 tasks (1 to 11.2) are complete. This report is task 11.3. M3 work has not been started.
- Full suite: 946 passed, 0 failed, 0 skipped, exit 0 (`results/m2/test_counts.txt`). This is the post-review run (PR #8 review round 1 fixes, section 14). The pre-review run (931 passed) is kept in `results/m2/superseded_pre_review/`.
- Frozen files unchanged: `git diff --stat 6e8a5b9 HEAD` over the frozen paths is empty and the working tree is clean for them (`results/m2/frozen_check.txt`, section 8).
- Advisory recommendation: **GO** for M3, with the limitations in section 12. This is advisory only. **The M3 gate decision belongs to the owner.** The owner pre-authorized proceeding through the milestones but keeps the M3 gate, so work stops here until the owner decides.
- OpsMem remains advisory procedure-specific familiarity. It is not safety certification and not authorization.

## 2. Environment and versions

Source: `results/m2/versions.txt`.

| Item | Value |
|---|---|
| Python | 3.12.10 (`.venv312`) |
| pytest | 9.2.0 |
| Hypothesis | 6.155.7 |
| relate-db | 1.5.0 |
| OS / shell | Windows native, PowerShell (no WSL2, no Linux run) |

## 3. Commands, exit codes and elapsed time

| # | Command / action | Exit | Elapsed | Raw output |
|---|---|---|---|---|
| 1 | `.venv312\Scripts\python.exe spikes\m2\probe_cypher.py results\m2\probe` | 0 | 3.08 s (0.133 s in queries) | `probe/probe_stdout.txt`, `probe/probe_results.json`, `probe/PROBE_SUMMARY.md` |
| 2 | Checkpoint 5: `pytest tests/unit tests/integration` (787 passed) | 0 | 318.7 s (pytest 317.95 s) | `pytest_checkpoint5.txt` |
| 3 | Checkpoint 9: `pytest tests/unit tests/integration` (892 passed) | 0 | 633.7 s (pytest 632.31 s) | `pytest_checkpoint9.txt` |
| 4 | First full-suite attempt | 2 (collection error, duplicate test basename `test_counterexamples.py`) | not recorded | described in `pytest_attempts.txt` |
| 5 | Unit suite, pre-review (804 passed) | 0 | 51.46 s | `pytest_unit.txt`, `pytest_unit_exit_code.txt` |
| 6 | Integration suite, pre-review (87 passed) | 0 | 269.47 s | `pytest_integration.txt`, `pytest_integration_exit_code.txt` |
| 7 | Evaluation suite, pre-review (33 passed) | 0 | 5.06 s | `pytest_evaluation.txt`, `pytest_evaluation_exit_code.txt` |
| 8 | Property suite (7 passed) | 0 | 8.38 s | `pytest_properties.txt`, `pytest_properties_exit_code.txt` |
| 9 | Full suite, pre-review (931 passed) | 0 | 342.16 s (343 s) | `superseded_pre_review/pytest_output.txt`, `pytest_exit_code.txt` |
| 9b | Full suite, post-review (946 passed), `python -m pytest tests -q -rA` via `Start-Process` with the handle cached | 0 (from `ExitCode`) | 613.36 s (`pytest_elapsed.txt`: 616 s) | `pytest_output.txt`, `pytest_exit_code.txt` |
| 10 | `git diff --name-only 6e8a5b9 HEAD -- <frozen paths>` | 0, 0 lines | not recorded | `frozen_check.txt` |
| 11 | `git diff --stat 6e8a5b9 HEAD -- <frozen paths incl. fixtures/m1>` | 0, empty | not recorded | `frozen_check.txt` |
| 12 | `git status --short -- <frozen paths>` | clean | not recorded | `frozen_check.txt` |
| 13 | `opsmem.fixtures verify` (`PYTHONPATH=src`) on `fixtures\m1` | 0, "verify OK (full manifest)" | not recorded | `frozen_check.txt` |

Notes: the "verify FAILED" line inside `pytest_output.txt` is the expected output of an M1 test that alters a fixture on purpose; that test passed. Rows 1 to 3 and 5 to 9 were run by earlier M2 tasks; this task re-read their saved output and ran `git log`, `git status` and file reads only.

## 4. Files created or changed

Per `git diff --name-status c119a8e HEAD` (M2 spec commit onward) plus the working tree. Counts are files, not lines.

- Spec: `.kiro/specs/m2-repository-detector/{.config.kiro, design.md, requirements.md, tasks.md, tasks.meta.json}`.
- Production, repository: `src/opsmem/repository/{__init__, errors, loader, queries, records, store}.py`.
- Production, detector: `src/opsmem/detector/{__init__, config, detector, rules, types}.py`.
- Spikes (exploratory): `spikes/m2/{probe_cypher, smoke_detector, smoke_history_stats}.py`, `spikes/m2/smoke_closure.py` (moved from `results/m2/` in the review fix).
- Tests added: `tests/helpers.py`; `tests/unit/{test_detector_rules, test_loader}.py`; `tests/integration/{contract_helpers, test_closure_unread, test_detector_e2e, test_repository_load, test_repository_persistence, test_repository_stats}.py`; `tests/evaluation/{test_counterexamples_detector (renamed from test_counterexamples), test_cprime_closure, test_stats_cx06}.py`.
- Test modified: `tests/unit/test_detector_isolation.py` (guard extension, task 8.2).
- Evidence: `results/m2_start_time.txt`, and under `results/m2/`: `probe/*`, `pytest_checkpoint5.txt`, `pytest_checkpoint9.txt`, `pytest_output.txt`, `pytest_{unit,integration,evaluation,properties}.txt` with matching `_exit_code.txt`, `pytest_exit_code.txt`, `pytest_elapsed.txt`, `pytest_attempts.txt`, `test_counts.txt`, `versions.txt`, `frozen_check.txt`; `superseded_pre_review/` holds the pre-review copies of `pytest_output.txt`, `pytest_exit_code.txt`, `pytest_elapsed.txt` and `test_counts.txt`.
- Docs: this file and one line in `docs/JOURNAL.md`.
- Several of these (the rename, `frozen_check.txt`, the `results/m2` pytest files) are uncommitted in the working tree at the time of writing. `tasks.md` and `tasks.meta.json` carry uncommitted status changes.

Commits on the branch (`git log --oneline`): `13bc497` spec; `034cb37` skeleton, probe, loader, store; `a737fcb` closure, unread, history_stats, checkpoint 5; `225dd49` detector, guard, persistence and e2e tests; `b092655` counterexamples, C-prime, holdout statuses.

## 5. Test counts by suite

From `results/m2/test_counts.txt` (post-review run). Per-suite counts are the PASSED lines of `pytest_output.txt` grouped by directory. Per-suite times were not re-measured after the review; the full-suite time was. No suite reports failures or skips.

| Suite | Passed | Pre-review | Failed | Skipped |
|---|---|---|---|---|
| unit | 804 | 804 | 0 | 0 |
| integration | 103 | 87 | 0 | 0 |
| evaluation | 32 | 33 | 0 | 0 |
| properties | 7 | 7 | 0 | 0 |
| all | 946 | 931 | 0 | 0 |

Exit 0, 613.36 s (pytest), 616 s wall clock. 804 + 103 + 32 + 7 = 946. Change from 931: integration +16 (stats +4: pre-action, post-action conflict, two-unit accounting, null-plus-unit; load +10: type and value-kind rejection x7, null accepted, wrapped query error x2; detector e2e +2: the old version test was replaced by one same-procedure test, and UNFAMILIAR and stale cases were added), evaluation -1 (holdout test removed). The 7 property tests are the M1 files in `tests/properties/`. The optional M2 property tests were not written (section 12). Unit counts include the M1 unit tests.

Load time (Requirement 2.7, limit 120 s): `t4101` view 1 plus `history_procedure_1` loaded in 0.12 to 0.15 s across four pre-review runs, and 0.28 s in the post-review run.

## 6. Requirement coverage

"Covered" means the listed test files exist and passed in the full suite. I mapped requirements to tests from `tasks.md`; I did not audit every test body again for this report.

| Req | Result | Evidence |
|---|---|---|
| 1 Single-owner persistent store | Covered | `test_repository_load.py` (close, closed-state, lock), `test_repository_persistence.py` (second process reopens; owner-held-open check) |
| 2 Detector-visible loading | Covered | `test_loader.py` (bad JSON, missing key, unknown id, kind mismatch, private path), `test_repository_load.py` (reload rejected, failed load leaves store unchanged, load time 2.7), guard scan for 2.6 |
| 3 Closure and paths | Covered | `test_closure_unread.py` (diamond tie, chain, empty, unknown version, removed edge), `test_cprime_closure.py` |
| 4 Unread | Covered | `test_closure_unread.py` with test-only contract helper (A8) |
| 5 History statistics | Covered | `test_repository_stats.py` with hand-computed values (duplicate, conflict, null, failed, other version, unit group, unknown ids, pre-action filter, unit-conflict accounting) |
| 6 Record execution | Covered | `test_repository_load.py`, `test_repository_stats.py` |
| 7 Scoped parameterized queries | Partly verified | Probe ran 27/27 constructs (7.3). Parameter binding (7.1) and no all-nodes method (7.2) rest on the implementation and on code review of `queries.py` and `store.py`; I found no dedicated test for 7.2 |
| 8 UNKNOWN conditions | Covered | `test_detector_rules.py`, `test_detector_e2e.py`, `test_counterexamples_detector.py` (8.7, 8.8) |
| 9 Preregistered rule | Covered | `test_detector_rules.py` (N_Min 19/20/21, bounds, categorical, relabel), `test_detector_e2e.py` (9.8 version separation) |
| 10 Results, summary, flags | Covered | `test_detector_rules.py` (precedence, flags), `test_detector_e2e.py` |
| 11 Recorded configuration | Covered | `test_detector_rules.py` (config validation). 11.4 determinism is covered only by example tests, not the optional Property 7 |
| 12 Detector isolation | Covered | `test_detector_isolation.py` with self-tests |
| 13 Detector unit tests | Covered | `test_detector_rules.py` |
| 14 Integration tests | Covered | 14.1 to 14.5 by integration files; 14.6 by `test_detector_e2e.py` on `fixtures/m1/t4101` (closure ids computed independently from the topology JSON; stale, UNFAMILIAR, masked, sparse and same-procedure two-version cases) |
| 15 Counterexamples | Covered, no mismatches | Section 7 |
| 16 C-prime closure | Covered | `test_cprime_closure.py`, 24/24 (section 7) |
| 17 Report and gate | This file | Sections 3, 5, 8, 10, 11, 12 |

## 7. Counterexample and C-prime results

From `tests/evaluation/test_counterexamples_detector.py`, `test_stats_cx06.py` and `test_cprime_closure.py`, all passing. Every expectation was met, so there are no findings under Requirement 15.7. No expectation, detector rule or fixture was changed to force a pass.

- `empty_closure`: UNKNOWN, `EMPTY_CLOSURE`.
- `unknown_version`: UNKNOWN, `UNKNOWN_PROCEDURE_VERSION`.
- `mixed_regime`: **FAMILIAR on all 15 closure properties while the Oracle outcome in the private expectation is OVERLOAD.** The familiar-harm case is demonstrated: the detector says the state looks like history and the state is harmful. This is the limitation the preregistration expected, and it confirms that familiarity does not imply safety.
- `missing_edge`: the property reachable only through the omitted edge is absent, and the closure equals the private observed-closure projection.
- `duplicates_conflicts` (`test_stats_cx06.py`): 14 raw observations, 13 distinct, one conflict group, the conflicting pair excluded and the identical duplicate counted once.
- C-prime: the pure-Python closure matches the Relate closure on property ids and explanation paths for 12 topologies x 2 views x 2 procedures. The result is 24/24 topology-view pairs (both procedures per pair), so the C-prime precondition for M3 is established.

## 8. Frozen-file check (Requirement 17.6)

From `results/m2/frozen_check.txt` (HEAD `b092655`, 2026-12-07 00:07):

- `git diff --name-only 6e8a5b9 HEAD --` over PREREG, PROTOCOL, simulator, domain and the fixtures package: exit 0, 0 lines.
- `git diff --stat 6e8a5b9 HEAD --` over all frozen paths including `fixtures/m1`: empty.
- `git status --short --` on frozen paths: empty.
- `opsmem.fixtures verify` on `fixtures\m1`: exit 0, "verify OK (full manifest)".
- The check file lists lines containing the word "DRAFT" in PREREG. They are historical text (for example "Status is FROZEN" in the checklist section); PREREG status is FROZEN.

`git diff --stat` output is empty, which is the evidence that no frozen file changed.

## 9. Relate dialect findings

From `results/m2/probe/PROBE_SUMMARY.md` (relate-db 1.5.0). 27 statements ran, 0 raised, row contents checked by hand. No fallback query form was needed, so there is no design deviation.

Worked: variable-length closure `*0..50` with `ORDER BY length(p), ids` and `collect(p)[0]` (diamond tie resolved to the smaller id list); `WITH ... WHERE` after aggregation; `size()`; list indexing (null on empty list); `NOT x IN $list`; `count(DISTINCT)` (`true` and `1` distinct, `1` and `1.0` equal); `min`/`max` (numeric correct, strings lexicographic, mixed int/float numeric); `collect(DISTINCT)` (order unspecified, nulls dropped); `UNWIND $rows` create with a null field; null grouping on `unit` (null forms its own group); `connect(":memory:")` (instances isolated).

Behaviors to remember (not failures):
- `n_obs` is counted after per-execution collapse, so it is not a raw observation count.
- `collect` drops nulls, so one execution with a null-unit and a "W"-unit observation of the same value collapses into one "W" group (see deviation D4).
- Seen sets and evidence lists are unordered, so the repository sorts them in Python.

Dialect support was established only by this probe, not assumed.

## 10. Holdout label exposure

Holdout labels are reserved for M4. During M2 (2026-12-07), before the review, an evaluation-side test read the holdout labels once and recorded detector statuses next to them in a tracked results file. That was exploratory and outside the five counterexamples Requirement 15 names. No detector rule, threshold or fixture changed afterward. The test (`test_holdouts_record_statuses_only`) and the artifact (`results/m2/holdout_statuses_cx02.json`) were removed in the review fix (finding 3), and this report no longer contains the status table. The labels and the recorded statuses remain in git history of this branch. **The owner should decide whether this single exposure affects the status of these holdouts as unseen for M4.**

## 11. Deviations (all exploratory)

None of these changes a frozen document. All are exploratory and need owner review. Dates are the day the deviation was made or corrected.

| ID | Date | Deviation | Reason | Impact |
|---|---|---|---|---|
| D1 | 2026-12-07 | The loader preserves history whose type or unit differs from the graph's declared type or unit (assumption A5). Such rows are stored, then excluded from the count and bounds by the statistics grouping per `(type, unit)` | Requirement 2.2 says to preserve every raw record; A5 says mismatched evidence must not count | Raw history stays complete; the detector counts only matching groups. A property whose matching count falls below 20 reports INSUFFICIENT |
| D2 | 2026-12-07 | `tests/evaluation/test_counterexamples.py` renamed to `test_counterexamples_detector.py` (staged rename) | The first full-suite run failed at collection (exit 2) because another test file had the same basename (`pytest_attempts.txt`) | No test logic changed; the full suite then ran with exit 0. Task 10.1 text still names the old file |
| D3 | 2026-12-07 | `DetectionResult` carries a `summary_reason` field (present in the design's dataclass, for example `OUTSIDE_BOUNDS`, `OK`) | Requirements 8.7 and 8.8 need a reason code on the summary when no property results exist, and the evaluation tests assert on it | Adds one field to the result and to `to_dict`. Requirement 10 does not list it, so the requirement text and the design are not fully aligned |
| D4 (corrected 2026-12-07 after review) | 2026-12-07 | Observations of one execution and property with the same value but different units. Behavior: a null unit plus one non-null unit (for example null and "W") collapses into the "W" group, because `collect` drops nulls. Two distinct non-null units (for example "W" and "kW") are excluded from the statistics. The first version of this report said both cases were dropped without being counted; that was wrong for the null case | Found in the probe (`PROBE_SUMMARY.md`) and corrected after review finding 2. The exclusion accounting was changed by D7 | Null plus "W": counted once in "W", no conflict. Two non-null units: dropped from the groups and, since D7, counted in `excluded_conflicts`. M1 data was not seen to exercise either, so no fixture result changes |
| D5 | 2026-12-07 | The detector guard flags any `open`, `read_text` or `read_bytes` call in detector code, not only paths under `fixtures/m1/private` (`FILE_READ_ATTRS` in `test_detector_isolation.py`) | Requirement 12.4 says the detector shall not read files; a path-only scan would miss a computed path | Stricter than Requirement 12.2. The repository scan is import and private-path only. A legitimate file read added to the detector later would fail the guard |
| D6 | 2026-12-07 | `HISTORY_STATS` and `CONFLICT_COUNT` count only observations with `observed_at_s < started_at_s` (review finding 1). The comparison is strict | MASTER_SPEC line 9 requires "successful pre-action observations". PREREG says observations are recorded only from before the action and places every history observation exactly 5 s before it, so strict `<` matches the wording and the data. No document asks for `<=` | An observation at or after the action instant no longer counts and cannot create a conflict. M1 fixture results are unchanged because every M1 history observation is 5 s before its action (`test_repository_stats.py` fixture-agreement tests and the detector e2e suite pass). The first report version wrongly said the omission was "per the frozen rule" |
| D7 | 2026-12-07 | `CONFLICT_COUNT` also counts (execution, property) pairs that `HISTORY_STATS` drops for more than one type or more than one non-null unit, not only more than one distinct value (review finding 6) | The exclusion accounting did not match what the statistics dropped | `excluded_conflicts` can be larger than before for such pairs. Not seen in M1 data. Same-value, different-type pairs cannot occur with loader-validated data (a value fits only one type label), so the type branch is defensive |
| D8 | 2026-12-07 | `OpsMemRepository` routes every Relate call through `_run`, which raises `RepositoryError` naming the query on a Relate error; `record_execution` validates type label and value kind with the loader's rules (`loader.check_observation`) before any write (review finding 7) | `design.md` error handling requires wrapped, named errors; the record path skipped the loader's validation | A bad type or value kind raises `FixtureLoadError` and writes nothing. No change for valid input |
| D9 | 2026-12-07 | Removed the holdout-status test and `results/m2/holdout_statuses_cx02.json` (review finding 3) | Holdout labels are reserved for M4 | Evaluation suite has one fewer test. See section 10 |
| D10 | 2026-12-07 | `smoke_closure.py` moved from `results/m2/` to `spikes/m2/` (review finding 8) | It is an exploratory script, not evidence | None on results. The script still reads `fixtures/m1_demo`, unchanged |
| D11 | 2026-12-07 | `check_not_private` now also resolves the path (`Path.resolve(strict=False)`, following symlinks, junctions and `..`) and refuses if any component of the given or the resolved path is `private`, case-insensitive (Codex finding 1) | A symlink or junction with an innocent name could point into `fixtures/m1/private/` and bypass the literal-component check | Alias and `..` paths into `private/` now raise `PrivatePathError` before any open. A path that cannot be resolved is also refused. No change for the controlled M1 and M3 paths |
| D12 | 2026-12-07 | `load_topology_view`, `load_history` and `record_execution` write inside one Relate transaction (`autocommit = False`, then `commit()`; `rollback()` and `RepositoryError` on any error; autocommit restored in `finally`). Probe output: `results/m2/probe_transactions.txt` (Codex finding 2) | Execution and Observation creation were separate autocommit statements, so a failure in the second could leave Executions without observations, against the one-batched-write requirement | Failed writes leave the store unchanged. Validation and duplicate checks still run before the transaction. Commit adds no measured cost beyond the previous per-statement fsyncs (see section 5 for load time) |
| D13 | 2026-12-07 | Comparison timestamps are stored as integer epoch milliseconds `observed_at_ms` and `started_at_ms` (was `observed_at_s`, `started_at_s`, truncated seconds). `HISTORY_STATS` and `CONFLICT_COUNT` still use strict `<` (Codex finding 3) | Truncation to seconds made an observation at 00:00:00.100 equal to an action at 00:00:00.900, so a truly earlier observation was dropped | Subsecond order is kept; microsecond digits below one millisecond are truncated. D6 text above uses the old field names. M1 fixture results unchanged (whole-second timestamps) |


I inferred some of the reason text for D1 to D5 from the spec and the test files, not from a prior written record of the decision; the owner should correct any that differ from the intent.

## 12. Limitations

- Native Windows only. No WSL2 or Linux run, so cross-platform behavior and the Relate lock behavior on Linux are untested.
- Residual metadata leak (PREREG section 14, accepted limitation): detector-visible file structure and sizes can still carry information about the hidden state. M2 enforces the separation with the isolation guard and private-path refusal, but does not remove that leak.
- Staleness is covered by unit boundary tests (0, 59, 60, 61 s, future) and, after the review fixes, by an e2e case on `fixtures/m1/t4101` (age 61 s gives UNKNOWN/STALE, age 60 s stays FAMILIAR). UNFAMILIAR (numeric above and below the JSON-computed range, unseen category) is also covered end to end.
- The optional property tests (tasks 3.3, 4.3, 7.3, 7.4, 7.5, 8.4: Properties 1 to 7) were skipped. The example tests cover the boundaries, but input variety from random graphs and histories was not added. Determinism (11.4) has only example coverage.
- No scale claim: load time was measured on one topology and one history (0.12 to 0.15 s in four pre-review runs, 0.28 s in the post-review full-suite run, 1.22 s in the post-Codex run after writes moved into a transaction; see section 5).
- Pre-action filter is strict: only observations with `observed_at_ms < started_at_ms` (integer epoch milliseconds, D13) count (D6). An observation exactly at the action instant is excluded. The M1 fixtures place every history observation 5 s before its action, so no M1 result changed. The filter compares stored timestamps only; it does not know about clock skew.
- Requirement 7.2 (no all-nodes method) has no dedicated test.
- Holdout labels were viewed once during M2 (section 10).
- Wall-clock time versus the 5-hour estimate: `results/m2_start_time.txt` is 2026-12-06 23:16:28 (-05:00). The spec commit is 23:16:24, the last full-suite output is 00:20:33 and the frozen check is 00:07:44, so about 1 h 11 min had passed when this report was written (about 00:27 on 2026-12-07). That is far below the 5-hour estimate (tasks.md totals about 4.9 h). Focused effort was not measured separately, and the figure counts agent working time without owner review time. Test runtime is about 25 min of the elapsed time (318.7 s + 633.7 s + 342.2 s plus the suite runs).

## 13. Advisory GO / NO-GO for M3

Advisory: **GO**.

Basis: 952 tests pass after the review and Codex fixes; the Relate closure matches the independent C-prime closure on all 24 topology-view pairs; every counterexample expectation was met on the real detector, including the demonstrated familiar-harm case; the repository persists across processes and rejects a second writer; frozen files are unchanged.

Open items for the owner before or during M3: the holdout label exposure (section 10), the deviations D1 to D13 (section 11), the skipped property tests, and the Windows-only run.

**The M3 gate decision belongs to the owner.** The owner pre-authorized proceeding through the milestones but keeps the M3 gate, so no M3 work has been or will be started from this report.

## 14. Review round 1 (PR #8, Antigravity) and fixes

Review file: `results/m2/agy_review_pr8_round1.md`. Each finding was checked against the code and the docs first. All eight were confirmed and applied on 2026-12-07; none was rejected. Nothing was committed or pushed.

| # | Severity | Result | What changed |
|---|---|---|---|
| 1 | major | Applied | Pre-action filter `o.observed_at_s < e.started_at_s` in `HISTORY_STATS` and `CONFLICT_COUNT`; strict, see D6. Probe-run on a tiny store first (5 s before counts; same instant and 5 s after excluded). New tests in `test_repository_stats.py`. M1 fixture-agreement tests and detector e2e pass unchanged. The stats test helper now stamps observations 5 s before the action (it used the action time, which the strict filter excludes) |
| 2 | major | Applied | D4 corrected (null plus "W" collapses into "W"; two distinct non-null units are excluded and, after finding 6, counted) |
| 3 | major | Applied | `test_holdouts_record_statuses_only` and `results/m2/holdout_statuses_cx02.json` removed with `git rm`; section 10 records the single exposure; holdout table removed |
| 4 | major | Applied | `test_detector_e2e.py` uses `fixtures/m1/t4101`; expected closure ids come from a breadth-first search over the topology JSON; the M1 data has one version per procedure, so the version test now uses a hand-built fixture with v1, v2 and v3 of one procedure; added stale (61 s and the 60 s boundary) and UNFAMILIAR (above, below, boundary, unseen category) e2e cases |
| 5 | minor | Applied | Evaluation tests resolve counterexample directories through `cx_map.json` and the clean view through `private/t4101/corruption.json` (`clean_view_file`) |
| 6 | minor | Applied | See D7. Tests for two non-null units and for null plus one unit |
| 7 | minor | Applied | See D8. Tests for wrapped query errors (direct and through `history_stats`) and for rejected types, value kinds, NaN and infinity, with the store unchanged |
| 8 | minor | Applied | `git mv results/m2/smoke_closure.py spikes/m2/smoke_closure.py`; report reference updated |

Not touched: PREREG, EXPERIMENT_PROTOCOL, `src/opsmem/{simulator,fixtures,domain}` and `fixtures/m1` (git status on those paths is empty).


## 15. Codex review and fixes

Review file: `docs/M2_CODEX_REVIEW.md` (Codex, no blocking findings). Each finding was checked in code first. All four were confirmed and applied on 2026-12-07; none was rejected. Nothing was committed or pushed. Detector rules, PREREG, EXPERIMENT_PROTOCOL and `src/opsmem/{simulator,fixtures,domain}` were not touched.

| # | Severity | Result | What changed |
|---|---|---|---|
| 1 | major | Applied | See D11. `check_not_private` resolves the path and checks every component of the given and resolved path. Tests: directory alias to `private/` (symlink, junction fallback, skip with reason if neither works) and a `..` path resolving into `private/` |
| 2 | major | Applied | See D12. Probe confirmed rollback leaves no Execution (`results/m2/probe_transactions.txt`, script `spikes/m2/probe_transactions.py`). Tests inject a failure after Execution creation (history load) and after `link_has_property` (topology load); the store is unchanged in both |
| 3 | minor | Applied | See D13. `observed_at_ms` and `started_at_ms`; strict `<` kept. Tests: observed .100 vs action .900 counts, equal and later do not, and the conflict filter uses the same precision. M1 fixture-agreement, e2e and counterexample tests pass unchanged |
| 4 | minor | Applied | Limitation on load time now lists 0.12 to 0.15 s, 0.28 s and 1.22 s |

Full suite: `python -m pytest tests -q`, exit 0, 952 passed in 583.71 s (587 s wall), 0 skipped (the alias test created a real alias). Previous outputs are in `results/m2/superseded_pre_codex/`. The load-time line in the new run is 1.22 s versus 0.28 s before; the load now commits in one transaction per file, which may account for it; I did not measure the cause. It is far below the 120 s limit.