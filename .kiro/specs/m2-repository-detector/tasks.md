# Implementation Plan: M2 Repository and Detector

## Overview

Python 3.12.10 in `.venv312`, `relate-db==1.5.0`. The plan builds the repository bottom-up (probe, loader and writes, closure, statistics), then the detector (pure rules, class, guard), then the evaluation-side checks, then the report. Time estimates total about 4.9 focused hours, inside the 5-hour M2 budget; optional property tests are extra and may be cut first. Every task obeys AGENTS.md: no frozen file changes (`docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, M1 generator, `fixtures/m1/`), no real infrastructure, report commands, exit codes and elapsed time, preserve nulls and raw output. Any deviation is recorded as exploratory in `docs/M2_REPORT.md`. The M3 gate belongs to the owner: stop after Task 12.

Raw outputs go to `results/m2/`. Run commands from the repository root, for example `.venv312\Scripts\python.exe -m pytest tests\unit -q`.

## Tasks

- [x] 1. Skeleton and Relate dialect probe (about 0.4 h)
  - [x] 1.1 Create package skeletons and shared types
    - Create `src/opsmem/repository/` (`__init__.py`, `errors.py`, `records.py`, `queries.py` as empty-constant stubs) and `src/opsmem/detector/__init__.py`; create `results/m2/` and `tests/evaluation/__init__.py` if the layout needs it
    - Define the error hierarchy and frozen record dataclasses named in the design
    - Add `requirements-dev.txt` check only; do not change pins
    - _Requirements: 1.3, 1.5, 2.3, 7.2_
  - [x] 1.2 Write and run the Cypher probe (exploratory, `spikes/m2/probe_cypher.py`)
    - Execute against a fresh temporary Relate store every construct in the design list: variable-length closure with `ORDER BY ... collect(p)[0]`, `WITH ... WHERE` after aggregation, `size()`, list indexing, `NOT x IN $list`, `count(DISTINCT)`, `min`/`max`, `collect(DISTINCT)`, `UNWIND $rows`, null-grouping on `unit`, and `connect(":memory:")`
    - Save raw stdout, exit code and elapsed time to `results/m2/probe/`; write the chosen primary or fallback query form into `src/opsmem/repository/queries.py` and note any failed construct for the report
    - _Requirements: 7.3_

- [x] 2. Loader and repository write path (about 0.8 h)
  - [x] 2.1 Implement `loader.py` and its unit tests
    - Read and validate a Topology_View and a history file in memory; check required keys, known ids, value kind against declared type, finite numbers; refuse any path with a `private` component
    - Unit tests in `tests/unit/test_loader.py`: bad JSON, missing key, unknown property id, kind mismatch, private path, valid `t4101` view and sparse history
    - _Requirements: 2.3, 2.4, 2.6_
  - [x] 2.2 Implement `store.py` open, close, load and record paths
    - `OpsMemRepository(path, read_only=False)`, context manager, idempotent `close`, `StoreClosedError` after close, mapping of the Relate writer lock error to `StoreLockedError`
    - `load_topology_view`, `load_history` (batched `UNWIND` writes, one statement group per file or per Execution), `record_execution`, `has_procedure_version`, `property_meta`, `counts`
    - Reject duplicate ids and unknown ids before any write; store `observed_at_s` epoch integers and the raw `conflict` flag
    - _Requirements: 1.1, 1.4, 1.5, 2.1, 2.2, 2.5, 6.1, 6.2, 6.3, 7.1, 7.2_
  - [x] 2.3 Write integration tests for load, close and lock
    - `tests/integration/test_repository_load.py` with `tmp_path` stores: node and relationship counts equal hand-computed values for a tiny fixture written in the test; re-load rejected without changes; failed load leaves the store unchanged; second writer raises `StoreLockedError`; closed-store errors; `record_execution` duplicate and unknown-id rejection
    - Load `t4101` view 1 plus full history for procedure_1 and record elapsed time (report only, no tight assert)
    - _Requirements: 1.1, 1.3, 1.4, 1.5, 2.1, 2.2, 2.5, 6.2, 6.3, 14.1, 14.5_

- [ ] 3. Closure and unread (about 0.5 h)
  - [~] 3.1 Implement `closure` and `unread`
    - Closure query inside Relate with deterministic path (shortest, then lexicographically smallest node ids), sorted by property id, empty for unknown version or empty reach; `unread` as two scoped queries plus Python set difference
    - Add a test-only helper to insert contract nodes (`ContractVersion`, `Predicate`, `READS`), kept under `tests/`
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 4.1, 4.2, 4.3, 7.1_
  - [~] 3.2 Write integration tests for closure and unread
    - Hand-written small topology (diamond with two equal-length paths, a chain, an unrelated component, an extra edge removed) with expected property sets and paths written in the test; empty closure; unknown version; unread with and without contract nodes
    - Both `t4101` views loaded: closure is non-empty for both procedures and contains the shared PSU properties in at least the true-edge view
    - _Requirements: 3.1, 3.3, 3.4, 3.5, 3.6, 4.2, 4.3, 14.1_
  - [ ]* 3.3 Write property test for closure equality
    - **Property 1: Relate closure equals an independent traversal**
    - Random DAGs on `:memory:` stores (or temp dirs if the probe rejected `:memory:`), at least 100 examples
    - **Validates: Requirements 3.1, 3.3, 3.6, 4.1, 4.2, 4.3**

- [ ] 4. History statistics (about 0.6 h)
  - [~] 4.1 Implement `history_stats`
    - Relate query with SUCCESS filter, exact version, null exclusion, conflict-pair exclusion, per `(type, unit)` grouping, distinct execution count, min, max, seen set, evidence ids; separate conflict-count query; numeric min/max only for numeric-kind values
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 7.1_
  - [~] 4.2 Write integration tests for history statistics
    - `tests/integration/test_repository_stats.py` with hand-computed expectations: 20 distinct executions with min and max; identical duplicate counted once; conflicting pair excluded and counted; null excluded; failed run excluded; other version of the same procedure excluded; unit mismatch group separate; unknown version and unknown property return nothing; `record_execution` of a SUCCESS execution changes the next result
    - Agreement test: for every `t4101` history file, the stored `conflict` flag marks exactly the pairs that the Relate query excludes
    - _Requirements: 5.1, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 6.4, 14.3, 14.4_
  - [ ]* 4.3 Write property test for statistics against a pure-Python model
    - **Property 2: Statistics equal a pure-Python model**
    - Random histories with mixed outcomes, versions, nulls, duplicates and conflicts; at least 100 examples
    - **Validates: Requirements 5.1, 5.3, 5.4, 5.5, 5.6**

- [~] 5. Checkpoint - repository complete
  - Run `pytest tests/unit tests/integration`, save the log to `results/m2/`, ensure all tests pass, ask the user if questions arise.

- [ ] 6. Persistence across processes (about 0.3 h)
  - [~] 6.1 Write the cross-process persistence test
    - `tests/integration/test_repository_persistence.py`: a `subprocess` writer (venv interpreter) loads a view and history, records one extra execution, closes; a second `subprocess` reader reopens the same path and prints JSON of counts, sorted ids, closure and statistics; the test compares with the in-test expectation and with an in-process reload of the same files
    - Include an owner-held-open check using a subprocess that holds the store while the test process attempts a second writer
    - _Requirements: 1.2, 1.3, 14.2, 14.5_

- [ ] 7. Detector pure rules (about 0.8 h)
  - [~] 7.1 Implement config, types and rules
    - `config.py` (`DetectorConfig`, validation, `DETECTOR_VERSION`), `types.py` (statuses, reason codes, request and result dataclasses with `to_dict`), `rules.py` (`decide_property`, `summarize`, freshness classification) exactly as in the design; value kind from the Python type, never from labels; no file access
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.9, 8.10, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.9, 9.10, 10.2, 10.3, 10.4, 10.5, 11.1, 11.2, 11.3_
  - [~] 7.2 Write unit tests for every rule with boundaries
    - `tests/unit/test_detector_rules.py`: N_Min 19, 20, 21; value at min, max, just outside; freshness 0, 59, 60, 61, future; masked; missing; ambiguous; invalid (non-finite, kind mismatch, type or unit mismatch); categorical seen and unseen; bool versus 1; UNKNOWN beats INSUFFICIENT; precedence for every status pair; flags independent (UNFAMILIAR plus UNKNOWN gives summary UNKNOWN, both flags true); relabel-invariance on a fixed scenario; config validation errors
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.9, 8.10, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.10, 10.2, 10.3, 10.4, 10.5, 11.3, 13.1, 13.2, 13.3, 13.4, 13.5, 13.6_
  - [ ]* 7.3 Write property test for freshness classification
    - **Property 3: Freshness classification**
    - **Validates: Requirements 8.3, 8.4, 8.9, 8.10**
  - [ ]* 7.4 Write property test for the property decision rule
    - **Property 4: Property decision rule**
    - **Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7**
  - [ ]* 7.5 Write property test for summary precedence and flags
    - **Property 5: Summary precedence and independent flags**
    - **Validates: Requirements 10.2, 10.3, 10.4, 10.5**

- [ ] 8. Detector class, isolation guard and end-to-end test (about 0.4 h)
  - [~] 8.1 Implement `FamiliarityDetector`
    - `detector.py`: unknown-version and empty-closure branches, one `closure` and one `history_stats` call, per-property decisions, `DetectionResult` with config, decision time, version, excluded-conflict counts; imports only stdlib, `opsmem.domain`, `opsmem.repository`
    - _Requirements: 8.7, 8.8, 9.8, 10.1, 10.6, 11.2, 11.4, 12.1, 12.4_
  - [~] 8.2 Extend the static guard and its self-tests
    - In `tests/unit/test_detector_isolation.py`: detector allowlist (stdlib, `opsmem.domain`, `opsmem.repository`, `opsmem.detector`), repository scan for `opsmem.simulator` and `opsmem.fixtures` imports and private-path strings, extra private markers (`labels.json`, `id_map`, `expectation.json`, `cx_map`); keep all existing self-tests; add self-tests for a forbidden `opsmem.evaluation` or `opsmem.contracts` import in the detector and a private path in the repository
    - _Requirements: 2.6, 12.1, 12.2, 12.3, 12.5_
  - [~] 8.3 Write detector end-to-end integration test and the request adapter
    - `tests/helpers.py`: adapter from an `evaluation.json` state to a `DetectionRequest`; it reads only detector-visible JSON and ignores nothing needed
    - `tests/integration/test_detector_e2e.py`: `t4101` view plus full history in a temp store; a hand-chosen state yields expected per-property statuses (hand-written in the test); the sparse history yields INSUFFICIENT for every closure property with n below 20 and never FAMILIAR; a masked and a stale variant yield UNKNOWN; two procedure versions never share history
    - _Requirements: 9.8, 10.1, 10.6, 14.6_
  - [ ]* 8.4 Write property tests for relabeling invariance and determinism
    - **Property 6: Label relabeling invariance**
    - **Property 7: Determinism**
    - **Validates: Requirements 9.10, 10.1, 11.2, 11.4**

- [~] 9. Checkpoint - detector complete
  - Run `pytest tests/unit tests/integration`, save the log to `results/m2/`, ensure all tests pass, ask the user if questions arise.

- [ ] 10. Evaluation-side checks (about 0.6 h)
  - [~] 10.1 Write counterexample tests against the real detector
    - `tests/evaluation/test_counterexamples.py` (evaluation-side, may read private files; never imported by `src/`): map `cx01`..`cx07` via `fixtures/m1/private/counterexamples/cx_map.json`; choose the clean t4101 view from the private corruption spec
    - `empty_closure`: UNKNOWN, `EMPTY_CLOSURE`; `unknown_version`: UNKNOWN, `UNKNOWN_PROCEDURE_VERSION`; `mixed_regime`: FAMILIAR on every closure property, private expectation Oracle outcome OVERLOAD (read from the file, no Oracle call); `missing_edge`: omitted-edge property absent and closure equals the private projection; `duplicates_conflicts`: 14 raw, 13 distinct, one conflict group, conflicting pair excluded, identical duplicate counted once
    - On any mismatch, record it as a finding and do not change expectation, rule or fixture (use `pytest.fail` with the diff and note it in the report)
    - _Requirements: 15.1, 15.2, 15.3, 15.4, 15.5, 15.6, 15.7, 15.8_
  - [~] 10.2 Write the C-prime closure equivalence test
    - `tests/evaluation/test_cprime_closure.py`: pure-Python adjacency closure with lexicographically smallest shortest paths, sharing no code with `src/opsmem/repository`; for all 12 topologies and both views and both procedures compare property ids and paths with the Relate closure; failure message names topology, view, procedure and property
    - _Requirements: 16.1, 16.2, 16.3, 16.4_

- [ ] 11. Runs, evidence and report (about 0.5 h)
  - [~] 11.1 Run all suites and save raw evidence
    - Run unit, integration, evaluation, properties and the full suite with `.venv312`, save raw output, exit codes and elapsed times to `results/m2/`; record Python, Relate and pytest versions
    - _Requirements: 17.1, 17.2_
  - [~] 11.2 Verify frozen files unchanged
    - Run `git status --short` and `git diff --stat` against the branch base for `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `fixtures/m1/`, `src/opsmem/simulator`, `src/opsmem/fixtures`; save to `results/m2/frozen_check.txt`
    - _Requirements: 17.6_
  - [~] 11.3 Write `docs/M2_REPORT.md`
    - Commands with exit codes and elapsed time, test counts per suite, probe findings, load time, counterexample outcomes and any findings, deviations marked exploratory (date, reason, impact), limitations (residual metadata leak, no WSL2 or Linux run, no scale claim, no pre-action filter on history), advisory GO or NO-GO for M3, and the statement that the M3 gate decision is the owner's
    - _Requirements: 17.1, 17.2, 17.3, 17.4, 17.5, 17.6_

- [~] 12. Final checkpoint - stop for the owner's M3 gate
  - Ensure all tests pass, ask the user if questions arise. Do not begin M3.

## Notes

- Tasks marked with `*` are optional property tests and can be skipped; every unit, integration and evaluation test is required.
- Each task references specific requirements for traceability.
- Property tests carry the tag `Feature: m2-repository-detector, Property N: <title>` and run at least 100 examples.
- Do not reuse code from `spikes/m0/repo.py` or `spikes/m0/detect.py`; only the query patterns are carried over.
- Detector code never reads private files; private reads exist only under `tests/evaluation/`.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["2.1"] },
    { "id": 3, "tasks": ["2.2"] },
    { "id": 4, "tasks": ["2.3"] },
    { "id": 5, "tasks": ["3.1"] },
    { "id": 6, "tasks": ["3.2", "4.1"] },
    { "id": 7, "tasks": ["3.3", "4.2", "4.3"] },
    { "id": 8, "tasks": ["5"] },
    { "id": 9, "tasks": ["6.1"] },
    { "id": 10, "tasks": ["7.1"] },
    { "id": 11, "tasks": ["7.2", "7.3", "7.4", "7.5"] },
    { "id": 12, "tasks": ["8.1", "8.2"] },
    { "id": 13, "tasks": ["8.3"] },
    { "id": 14, "tasks": ["8.4"] },
    { "id": 15, "tasks": ["9"] },
    { "id": 16, "tasks": ["10.1", "10.2"] },
    { "id": 17, "tasks": ["11.1", "11.2"] },
    { "id": 18, "tasks": ["11.3"] },
    { "id": 19, "tasks": ["12"] }
  ]
}
```
