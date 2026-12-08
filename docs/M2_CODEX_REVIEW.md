# M2 independent Codex review

- Reviewer: Codex
- Date: 2026-12-07
- Commit reviewed: `4330dec33ee147991c252f88dcb71211375a0d69` (`git rev-parse HEAD`). The checkout is `feature/m3-evaluation`, not `main`; `origin/main` is `93df193ea9a02ca4078baf14775940a770cecaff`. `git diff origin/main..HEAD` is empty for all in-scope code, tests and authority documents, so those reviewed bytes match `origin/main`. The local `main` ref is older and was not used.
- Verdict: **no blocking findings** for M3 scoring on the frozen M1 fixtures. Repository edge cases and one report discrepancy are recorded below. This verdict is a source/evidence review, not a new execution of the suite.

Scope: the named M2 source, test files, frozen documents, and `results/m2/` evidence. No file under `fixtures/m1/private/` and no `labels.json` was opened; no generator or pytest run was performed. The optional pytest command could not start: `.venv312/Scripts/python.exe --version` exited 103 because the venv points to a missing Python 3.12 executable. This review created only this file.

## Findings

1. **Major, private-path alias bypass.** `src/opsmem/repository/loader.py:28-40` checks only the spelling of the supplied path and then opens it. A symlink or other filesystem alias whose visible name omits `private` can resolve to a private fixture, bypassing the stated refusal for paths *under* `fixtures/m1/private/` (`.kiro/specs/m2-repository-detector/requirements.md:70-75`). `tests/unit/test_loader.py:176-188` covers literal path components, not resolved aliases. The controlled M3 paths are not aliases in the reviewed code, so no M3 score bias is demonstrated. **Suggested fix:** resolve and check the target path before opening, with a test for an alias to a private path.
2. **Major, execution writes are not one atomic batch.** `src/opsmem/repository/store.py:283-298` creates Executions and Observations in separate Relate statements. A failure in `create_observations` can leave an Execution without its observations, contrary to the one-batched-write requirement (`.kiro/specs/m2-repository-detector/requirements.md:116-125`). The same helper is used by `load_history` and `record_execution` (`store.py:215-231`). Pre-write validation prevents ordinary malformed inputs, but does not protect against a second-statement Relate failure. No such failure is reported in the M2 evidence, and the M3 fixture loads are expected to fail loudly if a statement raises. **Suggested fix:** use a supported transaction or a single atomic statement, and test failure after Execution creation.
3. **Minor, subsecond pre-action observations can be dropped.** `_epoch_seconds` truncates timestamps to integer seconds (`src/opsmem/repository/store.py:49-58`), while both statistics queries compare those integers with strict `<` (`src/opsmem/repository/queries.py:32-56`). An observation at 00:00:00.100 and action at 00:00:00.900 is truly pre-action but compares equal after truncation. Frozen M1 history uses whole-second timestamps with a five-second lead (`docs/PREREG.md:103-107`), so this does not affect those M3 inputs. Deviation D6 describes the strict predicate but omits this precision limit (`docs/M2_REPORT.md:154,169`). **Suggested fix:** preserve timestamp precision in stored comparison values and add a subsecond boundary test, or document a seconds-only input constraint.
4. **Minor, report load-time range is stale in one place.** `docs/M2_REPORT.md:77` includes the post-review 0.28 s load, and `results/m2/pytest_output.txt:3` confirms it, but `docs/M2_REPORT.md:168` still says the measured load time was 0.12–0.15 s. The 120 s requirement is comfortably met either way. **Suggested fix:** update the limitation to include the 0.28 s post-review measurement.

No other code/PREREG mismatch or behavior shown to bias A, B, C_full, C_matched, C-prime or H0 on the frozen M1 inputs was identified. M3 arm assembly and scoring are outside this M2 code review and have not been inspected. The recorded single holdout-label exposure remains a limitation in `docs/M2_REPORT.md:139-141`; this review did not read those labels.

## Checklist

| Slot | Answer | Evidence |
|---|---|---|
| A1 | yes | `src/opsmem/detector/config.py:9-20`; `src/opsmem/repository/queries.py:33-41` collapses each execution/property and counts distinct Executions; `tests/integration/test_repository_stats.py:88-97`. |
| A2 | yes | `src/opsmem/detector/rules.py:79-81,131-140` uses inclusive bounds and same-kind categorical equality; `tests/unit/test_detector_rules.py:145-161,232-236`. |
| A3 | yes | `src/opsmem/detector/rules.py:48-76,112-123`; 60 s default in `src/opsmem/detector/config.py:9-20`; boundary/invalid tests in `tests/unit/test_detector_rules.py:164-209,258-290`. |
| A4 | yes | `src/opsmem/detector/rules.py:124-140`; n=19/20/21 tests in `tests/unit/test_detector_rules.py:89-129`. |
| A5 | yes | `src/opsmem/detector/detector.py:29-50`; reasons in `src/opsmem/detector/types.py:20-32`; `tests/evaluation/test_counterexamples_detector.py:58-84`. |
| A6 | yes | `src/opsmem/detector/rules.py:25-30,143-151`; `src/opsmem/detector/detector.py:60-89` retains all property results; pairwise tests in `tests/unit/test_detector_rules.py:328-351`. |
| A7 | yes | `src/opsmem/detector/rules.py:147-151`; mixed-flag tests in `tests/unit/test_detector_rules.py:355-376`. |
| A8 | yes | `src/opsmem/detector/config.py:17-34`; `src/opsmem/detector/types.py:101-113`; `tests/integration/test_detector_e2e.py:181-190`. |
| A9 | yes | `src/opsmem/detector/detector.py:43-54` passes the exact ID; `src/opsmem/repository/queries.py:33-35` matches that ProcedureVersion; same-procedure version test in `tests/integration/test_detector_e2e.py:420-460`. |
| A10 | yes | `src/opsmem/detector/detector.py:48-73` loops over every closure entry; `src/opsmem/detector/rules.py:67-76,84-140` validates type/unit but does not rank by them; `docs/PREREG.md:202-216`. |
| A11 | yes | `src/opsmem/detector/config.py:17-20` has only two parameters; `src/opsmem/detector/rules.py:84-151` applies univariate comparisons; no model is imported in `src/opsmem/detector/detector.py:9-21`. |
| B1 | yes | `src/opsmem/repository/queries.py:16-63` defines scoped parameterized closure, history and contract-read queries; `src/opsmem/repository/store.py:315-384` executes them inside Relate. |
| B2 | yes | `src/opsmem/repository/queries.py:17-23` orders paths by length then node IDs before selecting the first; `tests/integration/test_closure_unread.py:112-119` covers the diamond tie. |
| B3 | yes, with finding 3 | `src/opsmem/repository/queries.py:32-43` filters SUCCESS, exact `$pv`, non-null and stored `observed_at_s < started_at_s`; `tests/integration/test_repository_stats.py:307-338`. Stored seconds lose subsecond precision (`store.py:49-58`). |
| B4 | yes | `src/opsmem/repository/queries.py:35-56` gives the two queries the same base filter and complementary conflict conditions; multi-unit tests in `tests/integration/test_repository_stats.py:341-361`. D4/D7 are described in `docs/M2_REPORT.md:152,155`. |
| B5 | finding | `src/opsmem/repository/loader.py:28-50,171-235` refuses literal `private` components and preserves raw observations and mismatched type/unit labels as D1 states (`docs/M2_REPORT.md:149`); resolved aliases can bypass the path check (finding 1). |
| B6 | yes | `src/opsmem/repository/store.py:74-86` maps a locked Relate store to `StoreLockedError`; separate-process test in `tests/integration/test_repository_persistence.py:268-289`. |
| C1 | yes | Imports in `src/opsmem/detector/detector.py:9-21`, `rules.py:10-23`, `config.py:3-5`, `types.py:3-10` are limited to stdlib and allowed detector/repository modules. |
| C2 | yes | `src/opsmem/detector/detector.py:43-89` uses request and repository only; `tests/unit/test_detector_isolation.py:57-98` checks file reads and private/fixture path markers. |
| C3 | yes | `tests/unit/test_detector_isolation.py:57-116` scans the real packages; negative self-tests at `tests/unit/test_detector_isolation.py:136-168,182-230`. |
| D1 | yes | `tests/integration/test_closure_unread.py:105-119` uses a hand-built graph; `tests/evaluation/test_cprime_closure.py:28-70,101-125` computes an independent adjacency answer; `tests/evaluation/test_stats_cx06.py:69-99` states hand-computed counts. |
| D2 | yes | `tests/unit/test_detector_rules.py:89-119,145-161,164-209` contains the requested count, bounds, freshness and future cases. |
| D3 | yes | No unconditional skip/xfail found in the in-scope tests; the conditional `pytest.skip` has an explicit Relate-lock reason (`tests/integration/test_repository_persistence.py:308-315`), and the recorded run says zero skipped (`docs/M2_REPORT.md:9`, `results/m2/test_counts.txt:1-6`). D2/D9 record the test rename/removal (`docs/M2_REPORT.md:150,157`). |
| D4 | yes | `tests/evaluation/test_cprime_closure.py:28-70` is a separate BFS/adjacency implementation; `:73-76,101-125` iterates 12 topologies × 2 views and checks both versions per pair. The recorded M2 summary reports 24/24 pairs (`docs/M2_REPORT.md:112`). |
| E1 | finding | `results/m2/test_counts.txt:1-6`, `results/m2/pytest_exit_code.txt:1`, `results/m2/pytest_elapsed.txt:1`, and `results/m2/pytest_output.txt:989` agree with 946 passed, exit 0, 613.36 s pytest/616 s wall. The load-time sentence at `docs/M2_REPORT.md:168` omits the 0.28 s post-review result shown at `results/m2/pytest_output.txt:3` (finding 4). These are recorded results, not a rerun. |
| E2 | finding | D1–D10 appear in `docs/M2_REPORT.md:143-158`; D1, D4, D6 and D7 match `src/opsmem/repository/loader.py:180-185` and `queries.py:32-56`; D8 matches `store.py:117-124,265-269`. No frozen source/doc diff was found from `6e8a5b9` to `origin/main`, but D6 omits the subsecond precision caveat (finding 3). |

## Read-only checks and limits

- `git rev-parse HEAD`, `git rev-parse origin/main`, `git diff --name-status origin/main..HEAD -- <in-scope paths>`: exit 0; the diff was empty.
- `git diff --name-status 6e8a5b9..origin/main -- <frozen paths>`: exit 0; no changed paths.
- Source and evidence were read with `Get-Content` and `rg`; no fixture payload or label file was opened.
- `.venv312/Scripts/python.exe --version`: exit 103 (missing underlying Python 3.12). Optional pytest was not run. Recorded full-suite evidence reports 946 passed, exit 0, in 613.36 s; it is not an independently reproduced result.
- Review elapsed time was not instrumented.
