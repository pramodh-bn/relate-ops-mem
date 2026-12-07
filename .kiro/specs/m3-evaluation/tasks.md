# Implementation Plan: M3 Evaluation

## Overview

Python 3.12.10 in `.venv312`, `relate-db==1.5.0`, native Windows, branch `feature/m3-evaluation`. The plan builds the pure pieces first (detector scope method, contract verdict, C-prime, matching, records, metrics, gate), then the prediction driver and CLI, then the label-isolation tests, then the score phase and its pipeline test. After a full-suite checkpoint, the code is committed, the full prediction run is made, and the predictions are committed (explicit task 10.3) before the score phase runs once (task 11.1). The report follows, and work stops at the Owner's M3 result gate.

Estimated effort: about 5.0 focused hours (per-task estimates in the headings). Test sub-tasks are not marked optional because Requirement 16 makes them mandatory.

Rules that apply to every task (AGENTS.md, ADR-006):

- No change to `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`, any threshold, seed, distribution or detector rule. The only detector edit is the added method `check_in_scope` (task 2.1).
- No label is read before task 11.1. No holdout or counterexample fixture is used by any Arm or metric.
- A defect found before labels may be fixed and the prediction run repeated; the fix is recorded in the report. A defect found after labels were read is recorded as an exploratory deviation and both results are reported (no silent re-run).
- No contracts gateway or refinement (M4), no UI, no real infrastructure, no paid services.
- Report commands, exit codes, files, actual results, limitations and elapsed time. Raw outputs go to `results/m3/`. Run commands from the repository root, for example `.venv312\Scripts\python.exe -m pytest tests\unit -q`.
- Do not commit with `git add -A`; add specific paths.

## Tasks

- [ ] 1. Preflight and scaffolding (about 0.2 h)
  - [~] 1.1 Verify the starting state and create the package skeleton
    - Record the start time to `results/m3/start_time.txt`; record `git rev-parse HEAD`, branch and `git status --short` to `results/m3/preflight.txt`; confirm the tree is clean except spec files
    - Run `git diff --name-only 6e8a5b9 HEAD --` over the frozen paths (PREREG, PROTOCOL, simulator, domain, fixtures package, `fixtures/m1`) and save it to `results/m3/frozen_check.txt` (expect 0 lines)
    - Create `src/opsmem/evaluation/{__init__,__main__,common,cli}.py` skeletons (constants `ARMS`, `CONDITIONS`, exit codes), `results/m3/`, and add `results/m3/stores/` to `.gitignore`
    - Confirm Python and relate-db versions into `results/m3/versions.txt`
    - _Requirements: 1.1, 1.6, 14.4_

- [ ] 2. Detector scope method (about 0.3 h)
  - [~] 2.1 Add `FamiliarityDetector.check_in_scope`
    - Factor the shared tail of `check` (decide, summarize, build `DetectionResult`) into a private helper used by both methods without changing `check` behavior
    - Implement the algorithm of the design: unknown version, empty scope, `UnknownIdError` for unknown ids, `ValueError` for ids outside the closure when `closure_paths` is true, entries from `property_meta` (no paths) or from the closure (with paths)
    - Do not touch `rules.py`, `config.py`, `types.py`; add no file access and no path literal
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9_
  - [ ] 2.2 Write tests for `check_in_scope`
    - `tests/integration/test_m3_scoped_detector.py` on a `t4101` store (view and full history in `tmp_path`): empty scope, unknown id, id outside closure with `closure_paths=True`, unknown version, no paths when `closure_paths=False`
    - **Property 1: Scoped check applies the identical rule** (Hypothesis, 100+ examples over subsets of the closure and states)
    - **Validates: Requirements 2.1, 2.2, 2.4, 2.9**
    - Run `tests/unit/test_detector_isolation.py` and the M2 detector tests unmodified; save output to `results/m3/pytest_detector_regression.txt`
    - _Requirements: 1.3, 2.1, 2.2, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 16.7_

- [ ] 3. Pure evaluation logic (about 0.7 h)
  - [ ] 3.1 Implement `contract.py`
    - `predicate_state`, `contract_verdict(state_obs, target_component_id)`, per-predicate state strings, required values availability true, maintenance false, permission true
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6_
  - [ ] 3.2 Write tests for the contract verdict
    - `tests/unit/test_m3_contract.py`: hand cases for each state class, masked contract input gives UNKNOWN, known violation beats missing evidence, duplicate observation gives `ambiguous`
    - **Property 2: Contract verdict rule** (Hypothesis over all 6^3 state combinations plus generated observation lists)
    - **Validates: Requirements 3.1, 3.2, 3.3, 3.5**
    - _Requirements: 3.1, 3.2, 3.3, 3.5, 16.1, 16.3_
  - [ ] 3.3 Implement `cprime.py`
    - `cprime_closure` (independent adjacency BFS, shortest then lexicographically smallest path), `cprime_entries` (`ClosureEntry` with `ACTUATES`, `DEPENDS_ON`, `HAS_PROPERTY` relationships), `run_cprime` (public repository APIs plus `opsmem.detector.rules`), `compare_results` (list of differing field paths)
    - Import nothing from `opsmem.repository` except `ClosureEntry` and the repository type used in signatures; call no repository closure function
    - _Requirements: 6.1, 6.2, 6.3, 6.4_
  - [ ] 3.4 Write tests for C-prime
    - `tests/unit/test_m3_cprime.py`: diamond tie-break, chain, unreachable owner, unknown version, empty closure results
    - **Property 4: C-prime closure paths are valid shortest paths** (random small digraphs, brute-force reference)
    - **Property 5: Result comparator detects every difference** (mutate one field of a result dict)
    - **Validates: Requirements 6.1, 6.2, 6.4, 6.5, 6.6**
    - _Requirements: 6.1, 6.2, 6.4, 6.5, 6.6, 16.8_
  - [ ] 3.5 Implement `matching.py`
    - `plan_direction` calling the existing `match_h0_history` unchanged; `derive_history` (matched executions only, matched properties' observations only, optional version relabel); `coverage_record` with closure size, shared, matched and n per property
    - _Requirements: 5.1, 5.2, 5.3, 5.7, 5.8_
  - [ ] 3.6 Write tests for matching
    - `tests/unit/test_m3_matching.py`: hand-built histories (conflict excluded, failure excluded, unequal counts, empty shared set), relabel check, coverage record fields
    - **Property 3: Matched derived histories** (generated histories, closure sets)
    - **Validates: Requirements 5.1, 5.2, 5.3, 5.6**
    - _Requirements: 5.1, 5.2, 5.3, 5.6, 5.7, 5.8, 16.8_

- [ ] 4. Records, visible-file readers, arms and prediction driver (about 0.8 h)
  - [ ] 4.1 Implement `common.py` helpers, `records.py` and `visible.py`
    - Canonical JSON line encoding, SHA-256 helpers (reusing `opsmem.fixtures.canonical_json` where it fits), gzip writer with `mtime=0`, `predictions_hash` function
    - `PredictionRow`, `split_context`, `merge_context`
    - `read_clean_view_file` (the only phase 1 private read, returns only `clean_view_file`), `locate_inputs`, `load_json` that rejects any `private` path component, state-to-request mapping equal to `tests/helpers.py::request_from_state`
    - _Requirements: 7.2, 7.3, 7.4, 7.7, 8.2, 8.3, 8.5, 9.1_
  - [ ] 4.2 Write tests for records, hash and visible readers
    - `tests/unit/test_m3_records.py`: gzip byte determinism, canonical line format, `read_clean_view_file` on valid, missing, unexpected-value and extra-field files, `load_json` refuses `private`
    - **Property 6: Prediction context round trip**
    - **Property 7: Predictions hash**
    - **Validates: Requirements 8.3, 8.5, 9.1, 10.1, 10.2, 15.1**
    - _Requirements: 7.3, 7.4, 7.7, 8.3, 8.5, 9.1, 15.1_
  - [ ] 4.3 Implement `arms.py`
    - `build_store`, `ReadThroughRepository` (memoized `has_procedure_version`, `property_meta`, `closure`, `history_stats`; disabled by default behind a flag), `run_condition` yielding rows and coverage records for Arms A, B, C_full, C_matched, C-prime, H0 in one Condition and Topology
    - Wiring exactly as the arm table of the design: B via `check_in_scope(all inventory ids, closure_paths=False)`, C_full via `check`, C_matched and H0 via `check_in_scope(matched, closure_paths=True)` on the own and foreign derived stores, C-prime via `run_cprime` with an equality record against C_full
    - Close every store after use; load the corrupted view for `corrupt` and the sparse histories for `sparse`
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 5.4, 5.5, 5.6, 6.3, 6.4, 7.1, 7.5, 7.6_
  - [ ] 4.4 Implement `predict.py` and `verify.py`
    - `predict.py`: iterate Topologies and Conditions, write Prediction_Files (`<condition>/<topology>/<arm>__<procedure>.jsonl.gz` and `coverage.json`), write `predictions_manifest.json` with all fields of the design (file hashes, input hashes, clean-view lookup, C-prime counts, environment, git head), skip identical files unless `--force`, stop with topology, condition, arm and state id on a detector error
    - `verify.py`: `verify_predictions` (recompute hashes, unlisted and missing files) and `verify_git_committed` (argument-list `subprocess`, no shell)
    - _Requirements: 6.5, 8.1, 8.2, 8.4, 8.5, 8.6, 9.1, 9.2, 9.3, 9.4, 9.6, 10.1, 10.2, 10.3, 10.4_

- [ ] 5. Metrics and gate (about 0.7 h)
  - [ ] 5.1 Implement `metrics.py`
    - `Case`, additive `Counts`, `count_cases`, `ratio` (None for NA), `derive_metrics` returning Metric_Cells with numerator, denominator and value or NA: incremental harm recall, harmful familiar misses (summary FAMILIAR), harmful uncertainty-only and neither, safe drift warning rate, secondary history-regime warning rate, abstentions over valid and over all cases, novelty and uncertainty counts, overlap counts, union Review_Burden, verdict-by-label counts
    - Cross-tab helper for C_matched versus H0 on identical case ids (both, only C_matched, only H0, neither, tie flag)
    - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7, 11.8, 11.10, 12.3, 12.4, 12.5_
  - [ ] 5.2 Write tests for metrics
    - `tests/unit/test_m3_metrics.py`: hand-built case lists with hand-computed numerators and denominators; zero denominators give NA for every dependent metric; union Review_Burden counts an overlapping case once; per-verdict counts for Arm A style rows; pooling by sums versus averaging
    - **Property 8: Counting partition and flag arithmetic**
    - **Property 9: NA exactly at zero denominators and pooling by sums**
    - **Property 10: C_matched versus H0 cross-tab**
    - **Validates: Requirements 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7, 11.8, 12.3, 12.5**
    - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7, 11.8, 12.3, 12.5, 16.1, 16.8_
  - [ ] 5.3 Implement `gate.py`
    - `GateInputs`, `GateResult`, `decide` with the precedence and integer comparisons of the design; all STOP reasons and all INCONCLUSIVE reasons are collected; outcome labels "advisory" and "exploratory, no significance claim"
    - Helper for the coverage comparability decision (A11) over coverage records
    - _Requirements: 12.6, 13.1, 13.2, 13.3, 13.4, 13.5, 13.6, 13.8_
  - [ ] 5.4 Write tests for the gate
    - `tests/unit/test_m3_gate.py`: INCONCLUSIVE wins over STOP for each trigger (invalid experiment, C-prime mismatch, zero harmful denominator, zero safe-drift denominator, incomparable coverage); recall exactly 50 percent is not STOP; one case below 50 percent is STOP; harm-flag tie is STOP; warning exactly 50 percent is GO; above is NARROW
    - **Property 11: Gate precedence**
    - **Validates: Requirements 13.1, 13.2, 13.3, 13.4, 13.5, 13.6**
    - _Requirements: 13.1, 13.2, 13.3, 13.4, 13.5, 13.6, 16.2, 16.8_

- [ ] 6. Checkpoint - pure logic and prediction code complete (about 0.1 h)
  - Run `tests\unit`, `tests\evaluation` and `tests\integration\test_m3_scoped_detector.py`; save output and exit code to `results/m3/pytest_checkpoint6.txt`
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 7. Predict CLI, label isolation and timing (about 0.4 h)
  - [ ] 7.1 Implement the `predict` subcommand
    - `cli.py` argparse with `--fixtures`, `--out`, `--work-dir`, `--topologies`, `--force`; exit codes 0, 2, 3, 4; unknown Topology id and unknown subcommand give exit 2 and no output change; print elapsed time and file and row counts
    - _Requirements: 8.7, 14.1, 14.2, 14.4, 14.5, 14.6_
  - [ ] 7.2 Write the isolation test
    - `tests/evaluation/test_m3_isolation.py`: copy two Topologies' visible files and `corruption.json` into `tmp_path`, patch `builtins.open`, `io.open`, `Path.open`, `Path.read_text`, `Path.read_bytes` to raise on the names `labels.json`, `id_map.json`, `true_topology.json`, and to record every `corruption.json` open with the calling function; run `predict`; assert completion, assert the set of recorded private opens equals the Clean_View_Lookup calls
    - Static scan: phase 1 modules contain no `labels.json`, `id_map` or `true_topology` string and do not import `labels` or `score`
    - _Requirements: 1.4, 1.5, 7.2, 8.1, 16.5_
  - [ ] 7.3 Measure run time on `t4101` and decide on memoization
    - Run `predict --topologies t4101` for all three Conditions, save raw output, exit code and elapsed time to `results/m3/timing_t4101.txt`; project the 12-Topology time
    - If the projection exceeds 30 minutes, enable `ReadThroughRepository` by default in `arms.py`; compare the Prediction_Files of `t4101` with and without it and save the byte comparison to `results/m3/memo_equality.txt` (identical bytes required)
    - Run `predict --topologies t4101` twice into separate output directories and compare the Predictions_Hash (determinism, Requirement 15.1)
    - Delete these exploratory outputs; the final run is task 10.2
    - _Requirements: 15.1, 14.5_

- [ ] 8. Score phase and pipeline test (about 0.5 h)
  - [ ] 8.1 Implement `labels.py`, `score.py`, `report.py` and the `score` subcommand
    - `score.py`: verify hashes and git state first (exit 3, no label opened on failure), then read labels, `id_map`, `true_topology` of the selected Topologies only; join by state id; build `Case` lists; metrics per Arm, Condition, seed, procedure, Regime and pooled; C versus H0 cross-tabs; H0 coverage (observed and Oracle-relative, both directions); C-prime counts; `experiment_valid` checks (A13); gate on `main` pooled plus descriptive gates for `corrupt` and `sparse`
    - Write `metrics.json`, `cross_tabs.json`, `coverage.json`, `gate.json`, `tables.md`, CSV files and `score_run.json` (predictions commit id, elapsed time) under the `--out` directory; never write under the predictions directory
    - `cli.py`: `--fixtures`, `--predictions`, `--out`, `--topologies`, `--no-git-check`
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 11.1, 11.9, 11.10, 12.1, 12.2, 12.4, 12.6, 13.7, 13.8, 13.9, 14.3, 15.2_
  - [ ] 8.2 Write the pipeline test
    - `tests/evaluation/test_m3_pipeline.py`: build a small subset of `t4101` in `tmp_path` (visible files with the first few states per procedure from `evaluation.json`, matching labels, `id_map`, `true_topology`, `corruption.json`); run `predict` then `score --no-git-check`; assert hand-computed case counts, a NA cell for a zero denominator, row counts per Prediction_File, the gate output file, and byte-identical `predict` outputs on a second run
    - Tamper test: change one byte of one Prediction_File, run `score`, assert exit 3 and, with the patched-open recorder from task 7.2, that no label file was opened
    - Assert `score` writes nothing under the predictions directory
    - _Requirements: 10.1, 10.2, 10.5, 10.6, 11.7, 15.1, 15.2, 16.4, 16.6_

- [ ] 9. Checkpoint - code complete, full suite (about 0.2 h)
  - Run the full suite `python -m pytest tests -q` (about 10 minutes at M2 scale) via a background process; save output, exit code and elapsed time to `results/m3/pytest_output.txt`, `pytest_exit_code.txt`, `pytest_elapsed.txt`; M2 tests must pass unmodified
  - Re-run the frozen-file check against `6e8a5b9` into `results/m3/frozen_check.txt`
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 10. Full prediction run and commit before scoring (about 0.4 h)
  - [ ] 10.1 Commit the evaluation code and tests
    - `git add` the specific paths (`src/opsmem/evaluation`, `src/opsmem/detector/detector.py`, the new tests, `.gitignore`, spec files, `results/m3/*.txt` evidence so far) and commit; confirm `git status --short src tests` is clean so the manifest records `src_clean: true`
    - _Requirements: 1.6, 9.2_
  - [ ] 10.2 Run `predict` on all 12 Topologies
    - `python -m opsmem.evaluation predict --fixtures fixtures\m1 --out results\m3 --work-dir results\m3\stores`; save stdout, exit code and elapsed time to `results/m3/predict_run.txt`
    - Label-free integrity checks, saved to `results/m3/predict_checks.txt`: file and row counts (expected 12 Topologies x 3 Conditions x 5 Arms x 2 procedures files of 100 rows; Arm A rows included), C-prime check counts and mismatches per Condition, H0 coverage comparability per Topology and direction, manifest has no label-derived field
    - A defect found here (before any label is read) may be fixed in code, tests rerun and the prediction run repeated; record each fix and the reason in `results/m3/predict_checks.txt`; no detector rule, threshold or fixture change
    - _Requirements: 6.5, 7.1, 8.2, 8.4, 9.1, 9.2, 9.3, 9.4, 14.5_
  - [ ] 10.3 Commit the predictions before any label is read
    - Explicit step: `git add results/m3/predictions results/m3/predictions_manifest.json results/m3/predict_run.txt results/m3/predict_checks.txt`, `git commit`, then record the commit id, date and `git show --stat` summary in `results/m3/predictions_commit.txt`
    - Verify with `git status --short results/m3/predictions results/m3/predictions_manifest.json` (empty) and `python -m opsmem.evaluation score` is not yet run; no Label_File, `id_map.json` or `true_topology.json` has been opened in this session before this commit
    - Do not push if the Owner wants to review; the commit alone satisfies the pre-label record
    - _Requirements: 9.5, 10.3, 15.6_

- [ ] 11. Score once (about 0.1 h)
  - [ ] 11.1 Run `score` and save raw output
    - `python -m opsmem.evaluation score --fixtures fixtures\m1 --predictions results\m3 --out results\m3\scores`; save stdout, exit code and elapsed time to `results/m3/score_run.txt`
    - Run exactly once for the official result. If an exit code 3 occurs, fix the cause without touching predictions and report it. Any later change is a deviation with both results kept (`scores_v1`, `scores_v2`)
    - Commit `results/m3/scores/` and `results/m3/score_run.txt` with specific paths
    - _Requirements: 10.1, 10.2, 10.3, 10.5, 10.6, 13.7, 13.8, 14.5, 15.2, 15.4_

- [ ] 12. Report (about 0.5 h)
  - [ ] 12.1 Write `docs/M3_REPORT.md`
    - Sections: status and advisory recommendation; environment and versions; commands, exit codes and elapsed times; files created or changed; test counts; gate outcome with all inputs and reasons; results tables copied from `results/m3/scores/tables.md` with raw numerators and denominators, nulls included, per Arm, Condition, seed, procedure, Regime and pooled; C-prime result; H0 coverage in both directions (observed and Oracle-relative); C_matched versus H0 on identical cases; contract verdict breakdown for Arm A; deviations and assumptions A1 to A19 as exploratory; limitations (synthetic only, no significance or generalization claim, residual metadata leak, single M2 holdout-label exposure and that holdout labels were not read in M3, Windows-only, corrupt and sparse gates descriptive); wall-clock time against the 5-hour estimate; advisory recommendation and a statement that the M3 result gate belongs to the Owner
    - Quote numbers only from files under `results/m3/`; do not interpret beyond the frozen gate; no safety, superiority or significance claim
    - _Requirements: 15.4, 15.6, 17.1, 17.2, 17.3, 17.4, 17.5, 17.6_
  - [ ] 12.2 Record the journal line and the evidence index
    - Add one line to `docs/JOURNAL.md`; list the evidence files in the report appendix; confirm the report's table values equal `metrics.json` by a small script whose output is saved to `results/m3/report_check.txt`
    - _Requirements: 17.3_

- [ ] 13. Final checkpoint - stop for the Owner's M3 result gate (about 0.1 h)
  - Confirm `git status --short` shows only intended files, frozen paths unchanged against `6e8a5b9`, and the full-suite result from task 9 still applies (no code change since)
  - Start no M4 work. Report the gate outcome and recommendation and stop for the Owner's decision.
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Property tests and unit tests are mandatory here because Requirement 16 requires them; no sub-task is marked optional.
- The predictions commit (task 10.3) and the single score run (task 11.1) are the label-isolation boundary. Nothing after 10.3 may change `results/m3/predictions/` or the manifest.
- Each task references granular acceptance criteria for traceability. Each property test names its design property.
- Estimated total: 0.2 + 0.3 + 0.7 + 0.8 + 0.7 + 0.1 + 0.4 + 0.5 + 0.2 + 0.4 + 0.1 + 0.5 + 0.1 = about 5.0 hours, of which about 20 minutes is full-suite and prediction-run wall time.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["2.1", "3.1", "3.3", "3.5", "4.1", "5.1", "5.3"] },
    { "id": 2, "tasks": ["2.2", "3.2", "3.4", "3.6", "4.2", "5.2", "5.4"] },
    { "id": 3, "tasks": ["4.3"] },
    { "id": 4, "tasks": ["4.4"] },
    { "id": 5, "tasks": ["6"] },
    { "id": 6, "tasks": ["7.1"] },
    { "id": 7, "tasks": ["7.2", "7.3"] },
    { "id": 8, "tasks": ["8.1"] },
    { "id": 9, "tasks": ["8.2"] },
    { "id": 10, "tasks": ["9"] },
    { "id": 11, "tasks": ["10.1"] },
    { "id": 12, "tasks": ["10.2"] },
    { "id": 13, "tasks": ["10.3"] },
    { "id": 14, "tasks": ["11.1"] },
    { "id": 15, "tasks": ["12.1"] },
    { "id": 16, "tasks": ["12.2"] },
    { "id": 17, "tasks": ["13"] }
  ]
}
```
