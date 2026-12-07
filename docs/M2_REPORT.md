# M2 Report: Repository and Detector

Date: 2026-12-07. Branch: `feature/m2-detector`. Spec: `.kiro/specs/m2-repository-detector/`.
All numbers come from files under `results/m2/`, `results/m2_start_time.txt`, `git log` and the spec. Nothing was committed or pushed by this task.

## 1. Status and advisory recommendation

- Status: all mandatory M2 tasks (1 to 11.2) are complete. This report is task 11.3. M3 work has not been started.
- Full suite: 931 passed, 0 failed, 0 skipped, exit 0 (`results/m2/test_counts.txt`).
- Frozen files unchanged: `git diff --stat 6e8a5b9 HEAD` over the frozen paths is empty and the working tree is clean for them (`results/m2/frozen_check.txt`, section 8).
- Advisory recommendation: **GO** for M3, with the limitations in section 11. This is advisory only. **The M3 gate decision belongs to the owner.** The owner pre-authorized proceeding through the milestones but keeps the M3 gate, so work stops here until the owner decides.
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
| 5 | Unit suite (804 passed) | 0 | 51.46 s | `pytest_unit.txt`, `pytest_unit_exit_code.txt` |
| 6 | Integration suite (87 passed) | 0 | 269.47 s | `pytest_integration.txt`, `pytest_integration_exit_code.txt` |
| 7 | Evaluation suite (33 passed) | 0 | 5.06 s | `pytest_evaluation.txt`, `pytest_evaluation_exit_code.txt` |
| 8 | Property suite (7 passed) | 0 | 8.38 s | `pytest_properties.txt`, `pytest_properties_exit_code.txt` |
| 9 | Full suite (931 passed) | 0 | 342.16 s (`pytest_elapsed.txt`: 343 s) | `pytest_output.txt`, `pytest_exit_code.txt` |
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
- Spikes (exploratory): `spikes/m2/{probe_cypher, smoke_detector, smoke_history_stats}.py`, `results/m2/smoke_closure.py`.
- Tests added: `tests/helpers.py`; `tests/unit/{test_detector_rules, test_loader}.py`; `tests/integration/{contract_helpers, test_closure_unread, test_detector_e2e, test_repository_load, test_repository_persistence, test_repository_stats}.py`; `tests/evaluation/{test_counterexamples_detector (renamed from test_counterexamples), test_cprime_closure, test_stats_cx06}.py`.
- Test modified: `tests/unit/test_detector_isolation.py` (guard extension, task 8.2).
- Evidence: `results/m2_start_time.txt`, and under `results/m2/`: `probe/*`, `pytest_checkpoint5.txt`, `pytest_checkpoint9.txt`, `pytest_output.txt`, `pytest_{unit,integration,evaluation,properties}.txt` with matching `_exit_code.txt`, `pytest_exit_code.txt`, `pytest_elapsed.txt`, `pytest_attempts.txt`, `test_counts.txt`, `versions.txt`, `frozen_check.txt`, `holdout_statuses_cx02.json`.
- Docs: this file and one line in `docs/JOURNAL.md`.
- Several of these (the rename, `frozen_check.txt`, the `results/m2` pytest files) are uncommitted in the working tree at the time of writing. `tasks.md` and `tasks.meta.json` carry uncommitted status changes.

Commits on the branch (`git log --oneline`): `13bc497` spec; `034cb37` skeleton, probe, loader, store; `a737fcb` closure, unread, history_stats, checkpoint 5; `225dd49` detector, guard, persistence and e2e tests; `b092655` counterexamples, C-prime, holdout statuses.

## 5. Test counts by suite

From `results/m2/test_counts.txt`. No suite line reports failures or skips.

| Suite | Passed | Failed | Skipped | Exit | Time |
|---|---|---|---|---|---|
| unit | 804 | 0 | 0 | 0 | 51.46 s |
| integration | 87 | 0 | 0 | 0 | 269.47 s |
| evaluation | 33 | 0 | 0 | 0 | 5.06 s |
| properties | 7 | 0 | 0 | 0 | 8.38 s |
| all | 931 | 0 | 0 | 0 | 342.16 s |

804 + 87 + 33 + 7 = 931. The 7 property tests are the M1 files in `tests/properties/` (evaluation, oracle, schema). The optional M2 property tests were not written (section 11). Unit counts include the M1 unit tests.

Load time (Requirement 2.7, limit 120 s): `t4101` view 1 plus `history_procedure_1` loaded in 0.12 to 0.15 s across four runs.

## 6. Requirement coverage

"Covered" means the listed test files exist and passed in the full suite. I mapped requirements to tests from `tasks.md`; I did not audit every test body again for this report.

| Req | Result | Evidence |
|---|---|---|
| 1 Single-owner persistent store | Covered | `test_repository_load.py` (close, closed-state, lock), `test_repository_persistence.py` (second process reopens; owner-held-open check) |
| 2 Detector-visible loading | Covered | `test_loader.py` (bad JSON, missing key, unknown id, kind mismatch, private path), `test_repository_load.py` (reload rejected, failed load leaves store unchanged, load time 2.7), guard scan for 2.6 |
| 3 Closure and paths | Covered | `test_closure_unread.py` (diamond tie, chain, empty, unknown version, removed edge), `test_cprime_closure.py` |
| 4 Unread | Covered | `test_closure_unread.py` with test-only contract helper (A8) |
| 5 History statistics | Covered | `test_repository_stats.py` with hand-computed values (duplicate, conflict, null, failed, other version, unit group, unknown ids) |
| 6 Record execution | Covered | `test_repository_load.py`, `test_repository_stats.py` |
| 7 Scoped parameterized queries | Partly verified | Probe ran 27/27 constructs (7.3). Parameter binding (7.1) and no all-nodes method (7.2) rest on the implementation and on code review of `queries.py` and `store.py`; I found no dedicated test for 7.2 |
| 8 UNKNOWN conditions | Covered | `test_detector_rules.py`, `test_detector_e2e.py`, `test_counterexamples_detector.py` (8.7, 8.8) |
| 9 Preregistered rule | Covered | `test_detector_rules.py` (N_Min 19/20/21, bounds, categorical, relabel), `test_detector_e2e.py` (9.8 version separation) |
| 10 Results, summary, flags | Covered | `test_detector_rules.py` (precedence, flags), `test_detector_e2e.py` |
| 11 Recorded configuration | Covered | `test_detector_rules.py` (config validation). 11.4 determinism is covered only by example tests, not the optional Property 7 |
| 12 Detector isolation | Covered | `test_detector_isolation.py` with self-tests |
| 13 Detector unit tests | Covered | `test_detector_rules.py` |
| 14 Integration tests | Covered | 14.1 to 14.5 by integration files; 14.6 by `test_detector_e2e.py` |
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

## 10. Holdout statuses (recorded, not tuned)

File: `results/m2/holdout_statuses_cx02.json` (history `history_procedure_1.json`, view `topology_view_2.json`). Note in the file: "recorded only; holdouts reserved for M4, not tuned".

| State | Oracle outcome | Summary | Reason | Property detail |
|---|---|---|---|---|
| `t4101-procedure_1-cx02-s000` | SUCCESS | FAMILIAR | OK | 15/15 FAMILIAR |
| `t4101-procedure_1-cx02-s001` | SUCCESS | FAMILIAR | OK | 15/15 FAMILIAR |
| `t4101-procedure_1-cx02-s002` | OVERLOAD | UNFAMILIAR | OUTSIDE_BOUNDS | `t4101-p18` UNFAMILIAR, 14 FAMILIAR |
| `t4101-procedure_1-cx02-s003` | OVERLOAD | UNFAMILIAR | OUTSIDE_BOUNDS | `t4101-p15` UNFAMILIAR, 14 FAMILIAR |

Novelty flag is true for both OVERLOAD states and false for both SUCCESS states. Uncertainty flag is false in all four. These are four states on one view of one topology, so they support no rate claim. They were recorded as produced and no detector rule, threshold or fixture changed in response.

**Flag for the owner (exploratory observation):** during M2, an evaluation-side test read holdout labels (the Oracle outcome in the private expectation) to produce this table. That is allowed under Requirement 15 for evaluation-side tests, and the reads stayed under `tests/evaluation/`. No detector change followed. The owner should decide whether this exposure affects the status of these holdouts as unseen for M4.

## 11. Deviations (all exploratory, 2026-12-07)

None of these changes a frozen document. All are exploratory and need owner review.

| ID | Deviation | Reason | Impact |
|---|---|---|---|
| D1 | The loader preserves history whose type or unit differs from the graph's declared type or unit (assumption A5). Such rows are stored, then excluded from the count and bounds by the statistics grouping per `(type, unit)` | Requirement 2.2 says to preserve every raw record; A5 says mismatched evidence must not count | Raw history stays complete; the detector counts only matching groups. A property whose matching count falls below 20 reports INSUFFICIENT |
| D2 | `tests/evaluation/test_counterexamples.py` renamed to `test_counterexamples_detector.py` (staged rename) | The first full-suite run failed at collection (exit 2) because another test file had the same basename (`pytest_attempts.txt`) | No test logic changed; the full suite then ran with exit 0. Task 10.1 text still names the old file |
| D3 | `DetectionResult` carries a `summary_reason` field (present in the design's dataclass and in the holdout output, for example `OUTSIDE_BOUNDS`, `OK`) | Requirements 8.7 and 8.8 need a reason code on the summary when no property results exist, and the evaluation tests assert on it | Adds one field to the result and to `to_dict`. Requirement 10 does not list it, so the requirement text and the design are not fully aligned |
| D4 | Edge case: one execution with the same value for one property recorded once with unit null and once with unit "W" is not counted as a conflict, because the probe shows the null drops out of `collect` and the pair collapses to a single group | Found in the probe (`PROBE_SUMMARY.md`, observations) and not changed in M2 | That pair is dropped from the statistics without being counted in `excluded_conflicts`. M1 data was not seen to exercise it, so no fixture result changes |
| D5 | The detector guard flags any `open`, `read_text` or `read_bytes` call in detector code, not only paths under `fixtures/m1/private` (`FILE_READ_ATTRS` in `test_detector_isolation.py`) | Requirement 12.4 says the detector shall not read files; a path-only scan would miss a computed path | Stricter than Requirement 12.2. The repository scan is import and private-path only. A legitimate file read added to the detector later would fail the guard |

I inferred some of the reason text above from the spec and the test files, not from a prior written record of the decision; the owner should correct any that differ from the intent.

## 12. Limitations

- Native Windows only. No WSL2 or Linux run, so cross-platform behavior and the Relate lock behavior on Linux are untested.
- Residual metadata leak (PREREG section 14, accepted limitation): detector-visible file structure and sizes can still carry information about the hidden state. M2 enforces the separation with the isolation guard and private-path refusal, but does not remove that leak.
- No stale-variant end-to-end test. Staleness is covered by unit boundary tests (0, 59, 60, 61 s, future) and the e2e suite has the masked variant, but `tasks.md` 8.3 also asked for a stale variant through the full detector.
- The optional property tests (tasks 3.3, 4.3, 7.3, 7.4, 7.5, 8.4: Properties 1 to 7) were skipped. The example tests cover the boundaries, but input variety from random graphs and histories was not added. Determinism (11.4) has only example coverage.
- No scale claim: load time was measured on one topology and one history (0.12 to 0.15 s).
- No pre-action filter on history. All SUCCESS history for the exact version counts, per the frozen rule.
- Requirement 7.2 (no all-nodes method) has no dedicated test.
- Holdout labels were read in an evaluation-side test (section 10).
- Wall-clock time versus the 5-hour estimate: `results/m2_start_time.txt` is 2026-12-06 23:16:28 (-05:00). The spec commit is 23:16:24, the last full-suite output is 00:20:33 and the frozen check is 00:07:44, so about 1 h 11 min had passed when this report was written (about 00:27 on 2026-12-07). That is far below the 5-hour estimate (tasks.md totals about 4.9 h). Focused effort was not measured separately, and the figure counts agent working time without owner review time. Test runtime is about 25 min of the elapsed time (318.7 s + 633.7 s + 342.2 s plus the suite runs).

## 13. Advisory GO / NO-GO for M3

Advisory: **GO**.

Basis: 931 tests pass; the Relate closure matches the independent C-prime closure on all 24 topology-view pairs; every counterexample expectation was met on the real detector, including the demonstrated familiar-harm case; the repository persists across processes and rejects a second writer; frozen files are unchanged.

Open items for the owner before or during M3: the holdout label exposure (section 10), the deviations D1 to D5 (section 11), the missing stale e2e test and skipped property tests, and the Windows-only run.

**The M3 gate decision belongs to the owner.** The owner pre-authorized proceeding through the milestones but keeps the M3 gate, so no M3 work has been or will be started from this report.
