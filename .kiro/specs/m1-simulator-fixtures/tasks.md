# Implementation Plan: M1 Simulator and Fixtures

## Overview

Implementation language is Python 3.12.10 (native Windows, `.venv312`), as fixed by the design. Tasks follow the design's module layout: `src/opsmem/domain`, `src/opsmem/simulator`, `src/opsmem/fixtures`, `tests/`, `fixtures/m1/`, `results/m1/`.

The plan fits the four-hour M1 timebox. Rough budget: housekeeping and environment 25 min, simulator core 55 min, fixtures infrastructure 30 min, generation 65 min, manifest, CLI and isolation tests 30 min, evidence capture 10 min, documents and report 25 min. Record the real start time in task 1.1 and the elapsed time in task 12.3.

Scope limits (Requirement 11): no production detector, contract evaluator, gateway or Relate repository code, no dashboard, LLM, Arduino or cloud code, no final evaluation of any Arm, no inspection of held-out labels except for generator validation, hash computation and the unit tests in Requirement 8, and no freezing of `docs/PREREG.md`. Do not modify `spikes/m0` or `results/m0` content. Do not weaken, skip or delete a failing test; record any test change in `docs/M1_REPORT.md` with date and reason (Requirement 8.18).

Test sub-tasks are required (not marked `*`) because the Owner requires the Test_Suite. Only the extra property tests in task 9.5 are optional.

## Tasks

- [x] 1. Pre-M1 repository housekeeping
  - [x] 1.1 Review git status and protect M0 evidence
    - Record the start time. Run `git status` and save the raw output and exit code to `results/m1/git_status_before.txt`
    - Unstage any secret, `.venv312/` or generated store directory. Record each action
    - Confirm `.gitignore` excludes `.venv312/`, `results/m0/stores/` and the M1 generated store directory (add the M1 entry if missing)
    - Confirm `results/m0/run_log.txt` and every `results/m0/g*_result.json` is unmodified
    - If any changed file has an unidentifiable origin, stop and ask the Owner before committing
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.7_

  - [x] 1.2 Commit accepted M0 files as a separate commit
    - Stage by name only: `spikes/m0`, `results/m0` (excluding stores), `docs/FEASIBILITY_REPORT.md`, `.gitignore`
    - Create one commit containing only these files. Record the commit id and `git log` output in `results/m1/`
    - _Requirements: 1.5, 11.7_

  - [x] 1.3 Update ARCHITECTURE and DECISION_RECORD
    - In `docs/ARCHITECTURE.md` and `docs/DECISION_RECORD.md`, record: native Windows primary, Python 3.12.10, `relate-db==1.5.0`, the G7 interpretation (65 W load plus 45 W demand against 150 W capacity), Linux reproducibility deferred
    - In `docs/DECISION_RECORD.md`, record Owner Decisions 1 to 14, corrections P0-1 to P0-4 and amendments A1 to A11 from `requirements.md`
    - Do not edit `docs/PREREG.md` in this task. Commit these doc changes separately from the M0 commit
    - _Requirements: 1.6, 1.8_

- [x] 2. Environment and package scaffolding
  - [x] 2.1 Pin and install development dependencies
    - Create `requirements-dev.txt` with exact pins for `pytest`, `hypothesis` and `jsonschema`. Choose the latest versions that support Python 3.12.10 and check them with `pip index versions` or `pip install --dry-run`
    - Install into `.venv312` with `.venv312\Scripts\python.exe -m pip install -r requirements-dev.txt`. Record commands, exit codes and `pip freeze` output in `results/m1/env.txt`
    - Confirm `python --version` reports 3.12.10
    - _Requirements: 7.14, 8.1, 8.25, 11.10_

  - [x] 2.2 Create package scaffolding and domain primitives
    - Create `src/opsmem/__init__.py`, `src/opsmem/domain/`, `src/opsmem/simulator/`, `src/opsmem/fixtures/` (with `schemas/`), `tests/unit/`, `tests/properties/`, `tests/integration/`, `fixtures/m1/`, `fixtures/m1/private/`, `results/m1/`
    - Add `pyproject.toml` or `pytest.ini` so `python -m pytest tests/ -v` finds `src` on the path
    - In `domain`, add frozen dataclasses: `Observation`, `Execution`, `Outcome` enum (SUCCESS, OVERLOAD, THERMAL_FAILURE, VERSION_INCOMPATIBLE) and identifier aliases. No detector logic
    - Git decision (Owner, resolved). Commit: source code, schemas, reproducible manifests, specifications, small demonstration fixtures and test evidence. Ignore: full generated evaluation datasets (`fixtures/m1/`), private generated outcome labels (`fixtures/m1/private/`), database stores and virtual environments. The complete dataset must be regenerable from the committed generator and the seeds recorded in the manifest
    - Update `.gitignore` to ignore `fixtures/m1/` (including `private/`), `results/m0/stores/`, `.venv312/` and any generated store directory. Do not ignore `fixtures/m1_demo/` or `results/m1/`
    - Create `.gitattributes` with `*.py text eol=lf`, `*.json text eol=lf` and `*.md text eol=lf` so source and fixture hashes are stable across checkouts
    - _Requirements: 3.1, 7.9, 8.1, 11.1_

- [x] 3. Checkpoint - Environment ready
  - Ensure `pytest --collect-only` runs, the M0 commit exists and the dependencies are pinned. Ask the user if questions arise.

- [x] 4. Simulator core: clock, Oracle, topology, binding
  - [x] 4.1 Implement SimulatedClock
    - Create `src/opsmem/simulator/clock.py` with origin 2026-01-01T00:00:00Z, history action time `ORIGIN + 120*index` s, observation time action minus 5 s, evaluation decision times strictly after all history times, evaluation observations 5 s before decision
    - _Requirements: 4.18, 4.19, 5.19, 6.4, 9.1_

  - [x] 4.2 Implement the self-contained Oracle
    - Create `src/opsmem/simulator/oracle.py` as one file importing only the standard library and `src/opsmem/domain`
    - Implement `LatentState`, `OracleRecord`, `FailureCondition`, `PRECEDENCE`, `ACTION_DRAW_W` (45 W procedure 1, 25 W procedure 2), `UnknownProcedureError`, `UnknownVersionError`, and `Oracle.evaluate`
    - Laws: OVERLOAD when load plus draw is strictly greater than capacity; THERMAL_FAILURE when temperature is above 40 C; VERSION_INCOMPATIBLE for v3 on procedure 1 or v1 on procedure 2. Record all triggered conditions in precedence order. Reject a draw that differs from the procedure definition
    - Document the laws as synthetic, not equipment specifications, and document the precedence in source
    - _Requirements: 3.1, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10, 3.11, 3.12, 3.13_

  - [x] 4.3 Write Oracle unit tests
    - Create `tests/unit/test_oracle.py`: each law with a passing and a failing example; exact-capacity boundary (equal returns SUCCESS); 40 C returns SUCCESS and 41 C returns THERMAL_FAILURE; G7 pair (65 W load, 45 W draw, 100 W capacity gives OVERLOAD, 150 W gives SUCCESS); precedence for every two- and three-condition combination; Oracle_Record lists every triggered condition; unknown procedure or version rejected; draw mismatch rejected; unrelated property values do not change the outcome
    - _Requirements: 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.12, 3.20, 8.2, 8.3, 8.4, 8.22_

  - [x] 4.4 Write Hypothesis property tests for the Oracle
    - Create `tests/properties/test_oracle_properties.py` with `@settings(max_examples=100)` and the tag comment format `# Feature: m1-simulator-fixtures, Property {n}: {title}`
    - **Property 13: Oracle precedence and record completeness**
    - **Property 14: Action draw is fixed by procedure definition**
    - **Validates: Requirements 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.12**

  - [x] 4.5 Implement the Topology_Generator
    - Create `src/opsmem/simulator/topology.py` with `PrivateMapping`, `TrueTopology`, `DetectorVisibleTopology`, `TopologyGenerator.generate`, `generate_all` (seeds 4101 to 4112) and `to_detector_visible`
    - Use one `random.Random(seed)` per call with a documented draw order. Namespace identifiers by topology id. Shared PSU property has one identifier for both procedures. Include at least one unrelated component. Four relevant plus eight unrelated properties per procedure target, plus availability, maintenance and permission inputs
    - Raise `TopologyGenerationError(seed, constraint)` on any violated constraint, including zero relevant properties in a closure
    - `to_detector_visible` is the single projection that removes relevance flags, closures and the Private_Mapping
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 2.15, 2.16, 6.12_

  - [x] 4.6 Implement Private_Mapping binding
    - Create `src/opsmem/simulator/binding.py` with `resolve_latent_state(topology, procedure_id, property_values)` that reads only the four mapped property ids and takes the draw from `ACTION_DRAW_W`
    - Raise `UnknownProcedureError` and `UnknownVersionError` before any state is produced. Do not add physical simulation
    - _Requirements: 3.16, 3.17, 3.18, 3.19, 3.20, 5.16_

  - [x] 4.7 Write topology tests
    - Create `tests/unit/test_topology.py` parametrized over the 12 seeds: determinism (byte-identical canonical JSON), different seeds differ, structural constraints, cross-topology identifier uniqueness, error naming seed and constraint, zero-relevant-property rejection, detector-visible projection contains no relevance flag, closure or mapping
    - **Property 1: Topology generation is deterministic**
    - **Property 2: Topology structural invariants hold**
    - **Property 3: Identifiers are globally unique**
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.9, 2.10, 8.5**

  - [x] 4.8 Write binding tests
    - Create `tests/unit/test_binding.py`: changing a true PSU dependency can change the outcome; changing only the Observed_Graph or Corrupted_Observed_Graph cannot; both procedures read the same Shared_PSU_Property id; changing an Unrelated_Property cannot change the outcome; unknown procedure and unknown version raise errors and produce no state
    - **Property 25: Unknown procedure and version identifiers are rejected before labeling**
    - **Validates: Requirements 3.16, 3.17, 3.18, 3.19, 3.20, 5.16, 8.19, 8.22**

  - [x] 4.9 Write static import isolation test for the Simulator
    - Create `tests/unit/test_import_isolation.py`: AST walk over `src/opsmem/simulator` and `src/opsmem/domain` (including transitive imports) that fails on `detector`, `contracts`, `repository`, `gateway`, `evaluation`, `fixtures` or `relate`
    - Add a negative self-test using a temporary module that imports a forbidden name
    - _Requirements: 3.1, 3.2, 3.3, 8.10_

- [x] 5. Checkpoint - Simulator core
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Fixture infrastructure: canonical JSON and schemas
  - [x] 6.1 Implement canonical JSON and hashing
    - Create `src/opsmem/fixtures/canonical_json.py`: sorted keys, separators `(",", ":")`, UTF-8, `\n` newline, `allow_nan=False`, stable record sort by natural key, `sha256_file`
    - Implement the conflicting-duplicate tie-break: observed time, then generation sequence number, then canonical JSON text of the value
    - _Requirements: 4.13, 7.5_

  - [x] 6.2 Write JSON Schemas
    - Create in `src/opsmem/fixtures/schemas/`: detector-visible topology, true topology with Private_Mapping, history, evaluation, label, manifest, corruption specification
    - Include schema version and fixture id, contract input observations, and the masked flag with explicit null. Detector-visible schemas must not define any Label_File key other than shared identifiers
    - _Requirements: 6.2, 6.11, 6.12, 7.1, 7.2, 7.13_

  - [x] 6.3 Implement validated fixture writer
    - Create `src/opsmem/fixtures/io.py`: `write_fixture(path, obj, schema_name)` validates with the pinned `jsonschema` validator, writes canonical bytes, and raises `SchemaValidationError` (file path and schema error path) without leaving a partial file
    - _Requirements: 7.2, 7.3, 7.14_

  - [x] 6.4 Write canonical JSON and schema tests
    - Create `tests/unit/test_canonical_json.py` and `tests/properties/test_schema_properties.py`: NaN and infinity rejected; tie-break stability; schema accepts a valid sample and rejects one with a label key in an evaluation record; Hypothesis round-trip for fixture objects
    - **Property 20: Fixture serialization round-trips**
    - **Property 21: Non-finite values are rejected, not serialized**
    - **Validates: Requirements 7.3, 7.4, 7.5, 8.23**

- [x] 7. Fixture generation
  - [x] 7.1 Implement stream setup and seed guard
    - Create `src/opsmem/fixtures/generator.py` with five separate `random.Random` instances per Topology (topology = seed; history = +4000; evaluation = +1000; corruption = +2000; masking = +3000)
    - Implement the pairwise seed check over all 60 values raising `DuplicateStreamSeedError(stream_a, stream_b, seed_value)` before any generation. Document each stream's draw order in source. Make no statistical independence claim
    - _Requirements: 2.8, 2.11, 2.12, 2.13, 2.14_

  - [x] 7.2 Implement history generation
    - In `generator.py`, generate history from the history stream with the absolute distributions (capacity 100 or 150 W; load 15 to 90 W, +10 W shift for procedure 2 without clipping; temperature 18 to 35 C; version v1 0.9, v2 0.1), independent unrelated properties, contract inputs at 0.95, 0.05, 0.95
    - Up to 1000 attempts, stop at 30 successes, label via `resolve_latent_state` and the Oracle, retain all failures, record shortfall without resampling, produce the sparse first-10-successes derived history. Clock offsets 120 s and 5 s. Keep identical duplicates as raw rows and flag conflicting pairs. Record attempts, successes, failures and the selection-bias statistic per Topology and procedure
    - Do not use any detector output, envelope or learned bound to choose states
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 4.10, 4.11, 4.12, 4.16, 4.17, 4.18, 4.19, 4.20, 4.21, 6.9_

  - [x] 7.3 Implement evaluation generation and masking
    - Create `src/opsmem/fixtures/masking.py` with `mask_observations` using one continuous masking stream per Topology in the order procedure id, state index, property id. Masked observations get explicit null and `masked=true`
    - In `generator.py`, generate 50 History_States and 50 Drift_States per procedure per Topology (capacity 80/100/150 W; load 20 to 110 W; temperature 18 to 45 C; version v1/v2/v3 at 0.5/0.3/0.2), identical for every Arm (no Arm parameter). Label from the unmasked state. Write detector-visible Evaluation_Fixture and private Label_File separately. Evaluation timestamps later than all history times
    - Raise `OracleLabelError(topology_seed, state_index)` if a label cannot be computed
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.14, 5.15, 5.18, 5.19, 6.1, 6.3, 6.4_

  - [x] 7.4 Implement graph corruption
    - Create `src/opsmem/fixtures/corruption.py` per the design: counts `floor(0.30*E+0.5)` and `floor(0.10*E+0.5)`; `Random.sample(true_edges_sorted, n_remove)` then `Random.sample(non_edge_pairs_sorted, n_add)` from the corruption stream; no self-loops or duplicates of true edges. Emit a private corruption spec with achieved rates and a detector-visible Corrupted_Observed_Graph in the ordinary Observed_Graph schema only
    - _Requirements: 5.7, 5.8, 5.9, 5.10, 6.13_

  - [x] 7.5 Implement holdouts and counterexample fixtures
    - Create `src/opsmem/fixtures/counterexamples.py`: four Holdout_States (150/65 safe, 100/40 safe, 100/85 harmful, 80/50 harmful at 45 W; temperature 25 C, v2, availability true, maintenance false, permission true); duplicates and conflicts; mixed-regime; missing-edge; empty-closure; unknown-Procedure_Version (detector-visible record only, expectation private)
    - Keep all outside the Primary_Evaluation_Set with a manifest category (`primary`, `counterexample`, `holdout`). Store labels and expectations only under `fixtures/m1/private/`. Do not implement detector logic
    - _Requirements: 2.10, 4.13, 4.14, 4.15, 5.11, 5.12, 5.13, 5.17, 6.10_

  - [x] 7.6 Implement H0 history matching
    - Create `src/opsmem/fixtures/h0.py` with `match_h0_history` returning `MatchedHistories` (own and foreign matched per shared property; equal counts of distinct eligible successful Executions; conflicting observations excluded; earliest in clock order; coverage relative to the target's observed closure). Call per Matching_Direction. Do not compute any arm comparison or gate
    - _Requirements: 9.3, 9.4, 9.5, 11.3_

  - [x] 7.7 Write history generation tests
    - Create `tests/unit/test_history.py` (parametrized over seeds where relevant): distribution bounds including 25 to 100 W, category frequency tolerances (documented), contract input probabilities, failures retained, shortfall path via a constructed topology, sparse n=10 derived history, 120 s spacing, 5 s offset, duplicate handling, history generation does not depend on evaluation draw counts
    - **Property 6: Sampled values respect declared distributions**
    - **Property 8: Execution outcome always equals the Oracle's judgment**
    - **Property 12: Simulated clock ordering and offsets are exact**
    - **Validates: Requirements 4.1, 4.2, 4.4, 4.5, 4.6, 4.7, 4.8, 4.11, 4.12, 4.18, 4.19, 8.6, 8.7, 8.8, 8.9**

  - [x] 7.8 Write evaluation and masking tests
    - Create `tests/unit/test_evaluation.py` and `tests/properties/test_evaluation_properties.py`: 50/50 regime split and exactly 2,400 primary states in aggregate logic (generated for one Topology here; full count checked in task 9.4); labels equal the Oracle on unmasked states; mask null plus `masked=true`; original values absent from detector-visible output; one continuous masking stream, same mask for same order; Hypothesis test for masking
    - **Property 15: Evaluation labels always equal the Oracle's judgment on the unmasked state**
    - **Property 17: Masking is deterministic and never leaks the original value**
    - **Validates: Requirements 5.2, 5.4, 5.5, 5.18, 8.14**

  - [x] 7.9 Write corruption tests
    - Create `tests/unit/test_corruption.py`: removed and added counts equal the rounding rule, selection reproducible from seed with `Random.sample`, no self-loops or true-edge duplicates, achieved rates reported, detector-visible output contains only the corrupted graph, Oracle labels unchanged
    - **Property 16: Graph corruption is deterministic and well-formed**
    - **Validates: Requirements 5.7, 5.8, 5.9, 5.10, 8.13**

  - [x] 7.10 Write counterexample and holdout tests
    - Create `tests/unit/test_counterexamples.py` parametrized over the fixed fixtures: holdout labels match the Oracle with expanded values; expectations read from private files; zero-relevant-property rejection; unknown-version fixture is detector-visible while the Simulator still raises `UnknownVersionError`; missing-edge fixture leaves Oracle state unchanged; none appears in the Primary_Evaluation_Set. Opening private label files here is permitted only as unit-test validation
    - _Requirements: 2.10, 4.13, 4.14, 4.15, 5.11, 5.12, 5.13, 5.17, 6.8, 8.9, 8.11_

  - [x] 7.11 Write H0 matching tests
    - Create `tests/unit/test_h0.py` parametrized over both Matching_Directions: both histories returned, equal per-property counts, conflicts excluded, earliest executions retained, directions reported separately, empty closure yields no coverage value rather than zero
    - **Property 24: H0 matching produces equal, conflict-free, directionally-separate matched histories**
    - **Validates: Requirements 9.3, 9.4, 8.21**

  - [x] 7.12 Write stream isolation tests
    - Create `tests/unit/test_streams.py`: changing draw counts in one stream leaves every other stream's output unchanged; the seed-distinctness guard rejects an identical seed assignment naming both streams and the value
    - **Property 4: Random streams are separately seeded and draw-count independent**
    - **Property 5: Stream seeds are pairwise distinct**
    - **Validates: Requirements 2.11, 2.13, 2.14, 4.20, 8.12**

- [x] 8. Checkpoint - Generation components
  - Ensure all tests pass, ask the user if questions arise.

- [x] 9. Manifest, CLI and integration tests
  - [x] 9.1 Implement the Fixture_Manifest
    - Create `src/opsmem/fixtures/manifest.py` with `ReproducibleContent`, `RuntimeMetadata`, `FixtureManifest`: five Stream_Seeds per Topology, attempt/success/failure/state counts, corruption rates, SHA-256 of every fixture file excluding the manifest itself, hashes of every module in `SOURCE_MODULES_HASHED`, schemas, `docs/PREREG.md` and `docs/EXPERIMENT_PROTOCOL.md`, Python, jsonschema and Hypothesis versions, and the input git commit. No freezing commit id
    - Write it to `<out>/private/manifest.json`; keep runtime metadata outside the reproducible portion
    - Provide an export function that writes the `ReproducibleContent` portion (no runtime metadata, no private labels) as canonical JSON so a copy can be committed under `results/m1/`
    - The PREREG hash must be computed from the PREREG file as it exists at generation time. Generation must therefore run after task 11.0
    - _Requirements: 7.6, 7.7, 7.8, 7.11, 6.10_

  - [x] 9.2 Implement generate and verify CLI with safe output handling
    - Create `src/opsmem/fixtures/cli.py` and `__main__.py` with `generate --out <dir>` (default `fixtures/m1/`) and `verify --out <dir>` (re-hashes files, reports each mismatch, exits non-zero on mismatch). No network, key or Relate store
    - `generate` writes the full output into a fresh temporary directory next to the target, runs schema validation of every file and recomputes every hash against the manifest, and only then replaces the generated artifacts in the target (atomic rename where the platform allows; otherwise rename the old directory aside, rename the new one in, then delete the old one). On any failure the temporary directory is removed and the target is left unchanged
    - Refuse to write when the target directory contains a `FROZEN` marker file, exit non-zero with a message naming the marker, unless the explicit `--allow-overwrite-frozen` flag is given. Never delete or modify a path outside the target's generated artifact set. M1 itself never creates a `FROZEN` marker
    - Wire generator, corruption, masking, counterexamples, schema writer and manifest into one pipeline. Run the seed guard first. Surface `TopologyGenerationError` with seed and constraint
    - Support a `--demo` option that generates only one Topology and only the detector-visible files (no `private/` directory) for `fixtures/m1_demo/`
    - _Requirements: 7.3, 7.9, 7.10, 7.12_

  - [x] 9.3 Write detector isolation and leakage tests
    - Create `tests/unit/test_detector_isolation.py` (passes vacuously while `src/opsmem/detector` is absent; include a negative self-test) and `tests/unit/test_leakage.py`
    - Allowed in detector-visible History_Fixtures: historical Execution outcomes, because history is what a detector learns from. Test that every history record has its outcome and that it equals the Oracle's judgment
    - Prohibited in every detector-visible file: held-out evaluation outcomes and labels, Oracle_Records, Private_Mapping entries, relevance flags, relevant-property closures, removed or added corruption edges, corruption references, and original values of masked observations. Test each prohibition against the evaluation fixtures, topology files and counterexample files (outcome keys are checked only in evaluation and topology files, not history)
    - Also test: no Label_File key beyond shared identifiers in detector-visible schemas; evaluation observations later than history; no identifier appears in more than one Topology; no held-out state id in history
    - **Property 18: Detector-visible fixtures never contain private-only fields** (private-only excludes historical outcomes)
    - **Validates: Requirements 6.2, 6.5, 6.6, 6.7, 6.11, 6.12, 6.13, 6.14, 6.15, 8.20**

  - [x] 9.4 Write integration tests
    - Create `tests/integration/test_pipeline.py` with at most two full generations total, always using `--out` under pytest `tmp_path` (never `fixtures/m1/`): two clean-directory runs yield identical `ReproducibleContent` and file hashes with runtime metadata excluded; exactly 2,400 primary states; manifest omits its own hash and hashes every listed source module; `verify` exits non-zero after a file is altered in a temp copy; manifest records five seeds per Topology
    - CLI safety tests (use a small single-Topology generation, not a third full run): output goes to the `--out` directory only; a failure injected after temporary writing (for example a schema violation) leaves a pre-existing target unchanged and removes the temporary directory; a target containing a `FROZEN` marker is refused with non-zero exit and its files are unchanged; the same target is overwritten only with `--allow-overwrite-frozen`; `--demo` output contains one Topology and no `private/` directory; `.gitattributes` exists and sets `eol=lf` for `*.py`, `*.json` and `*.md`
    - **Property 22: Generation is fully reproducible except for runtime metadata**
    - **Validates: Requirements 5.2, 7.6, 7.7, 7.8, 7.9, 7.10, 7.11, 8.15, 8.16, 8.24, 8.26**

  - [ ]* 9.5 Write additional Hypothesis property tests
    - Add `tests/properties/test_history_properties.py` and related modules for remaining low-risk properties, each tagged with its property number
    - **Property 7: History generation loop respects its bounds**
    - **Property 9: Sparse history is a deterministic prefix**
    - **Property 10: History observations precede their action**
    - **Property 11: Manifest counts match actual generation counts**
    - **Property 19: Label_File entries are complete and correctly keyed**
    - **Property 23: Fixture records carry their required fields**
    - **Validates: Requirements 4.5, 4.8, 4.9, 4.17, 6.3, 7.13**

- [x] 10. Checkpoint - Pipeline complete
  - Ensure all tests pass, ask the user if questions arise.

- [x] 11. Evidence capture
  - [x] 11.0 Draft docs/PREREG.md (status DRAFT) before final generation
    - Moved here from the former position of task 12.1 so that the manifest's PREREG hash is current when fixtures are generated and verified. Complete this task before 11.1
    - Update `docs/PREREG.md` with items from Requirement 9: 12 seeds, five Stream_Seed formulas and values, draw order per stream, sample sizes, distributions, clock origin and spacing, `random.Random` on Python 3.12.10, Arms A, B, C_full, C_matched, C-prime, H0, H0 matching and confounding, metric definitions, Contract_Verdict_Rule, gate precedence, C-prime rule, corruption rule, counterexamples and holdouts, 2,400-state primary set, duplicate handling, private/detector-visible separation, Codex as reviewer with review stated as not performed, existing thresholds unchanged
    - Keep status DRAFT and leave the freeze checklist unchecked. Do not mark anything FROZEN. Add a section stating that after the independent review and an Owner-approved freeze (not part of M1), the manifest must be refreshed and every hash re-verified so that no stale preregistration hash remains
    - Do not edit `docs/PREREG.md` or `docs/EXPERIMENT_PROTOCOL.md` after this task and before 11.1 completes. If either changes later, rerun 11.1 and 11.2
    - _Requirements: 2.12, 2.14, 3.8, 3.15, 5.9, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8, 9.9, 9.10, 9.11, 9.12, 9.13, 9.14, 9.15, 9.16, 9.17, 9.18, 9.19, 9.20, 9.21, 9.22, 9.23, 9.27, 9.28, 9.29_

  - [x] 11.1 Run generation and the full test suite with raw output
    - Run `python -m opsmem.fixtures generate --out fixtures/m1` then `verify --out fixtures/m1`, and `python -m pytest tests/ -v`. Save raw output and exit codes to `results/m1/generate_output.txt`, `results/m1/verify_output.txt`, `results/m1/pytest_output.txt`, `results/m1/pytest_exit_code.txt`
    - Do not open the Label_File for any purpose other than validation and hashing. If a test fails, fix the code, not the test, and log the failure and fix
    - If any source, schema or PREREG file changes after this run, rerun this task so the manifest hashes are current
    - _Requirements: 6.8, 8.1, 8.17, 8.18_

  - [x] 11.2 Export committed manifest copy and demo fixture
    - Write the reproducible manifest content (no runtime metadata, no private labels) to `results/m1/manifest_reproducible.json`
    - Run `generate --demo --out fixtures/m1_demo` for one Topology, detector-visible files only, and verify it. Confirm `git status` shows `fixtures/m1/` ignored and `fixtures/m1_demo/` and `results/m1/` trackable. Do not commit unless the Owner asks
    - Regenerate into a second temporary directory and confirm the reproducible manifest content matches, as evidence that the full dataset is regenerable from the generator and seeds. Save the output to `results/m1/regeneration_check.txt`
    - _Requirements: 7.8, 7.9, 7.10, 8.16_

- [ ] 12. Documents, review package and report
  - [x] 12.1 Confirm PREREG draft state and manifest hash currency
    - Confirm `docs/PREREG.md` still reads DRAFT and unfrozen, and that its hash in `results/m1/manifest_reproducible.json` equals the current file hash. Record the result in `results/m1/prereg_hash_check.txt`. If it differs, rerun 11.1 and 11.2
    - _Requirements: 7.7, 9.27_

  - [x] 12.2 Prepare Codex review checklist and source bundle
    - Create `docs/M1_REVIEW_CHECKLIST.md` (failure laws, strict versus inclusive boundaries, precedence, draw values, version rules, stream separation, no detector imports) and `results/m1/review_bundle/` containing `oracle.py`, generator sources, relevant PREREG sections and the checklist
    - State that the review has not been performed. Do not write findings on Codex's behalf
    - _Requirements: 3.13, 3.14, 3.15, 9.29_

  - [x] 12.3 Write docs/M1_REPORT.md
    - Include every command run with exit codes, files created or changed, actual test and generation results, git status evidence, attempt/success/failure counts and selection bias, deviations (with date, reason, impact, approval status, including the items in the requirements Deviations section that affect protocol or PREREG), limitations, test changes, unresolved items (independent review not performed, PREREG not frozen, M1 not complete without Owner approval), elapsed time against the four-hour timebox, and a statement that no network cost, paid service or hardware was used and secrets are redacted
    - State that after independent review and an Owner-approved freeze (outside M1) the manifest must be refreshed and all hashes re-verified
    - End with a GO or NO-GO (or conditional GO) recommendation for M2 with evidence. Do not claim the review occurred or that PREREG is frozen
    - _Requirements: 1.1, 3.15, 4.17, 9.27, 10.1, 10.2, 10.3, 10.4, 10.5, 10.7, 10.8_

  - [ ] 12.4 Final checkpoint - Stop for Owner
    - Ensure all tests pass, ask the user if questions arise. Do not start M2 work, commit the freeze or change PREREG status. Wait for Owner authorization
    - _Requirements: 9.27, 10.6, 11.1, 11.3_

## Notes

- Tasks marked with `*` are optional. All other tasks, including test sub-tasks, are required by the Owner.
- Each task references specific requirements for traceability. Property tests reference the numbered properties in `design.md`.
- Final M1 deliverables: `docs/M1_REPORT.md`, actual test output in `results/m1/`, draft `docs/PREREG.md`, and the Codex review package. Then stop.
- Task 9.5 is optional and may be skipped if time is constrained.
- Task order matters for hashes: PREREG draft (11.0) precedes generation and verification (11.1, 11.2). After the independent review and an Owner-approved freeze (not in M1), refresh the manifest and re-verify all hashes.
- Hypothesis is used for Oracle boundaries, masking and serialization round-trip. Parametrized pytest covers the 12 seeds, fixed counterexamples, H0 matching and deterministic generation.
- No more than two full-pipeline generations run inside the Test_Suite (task 9.4). Task 11.1 runs one additional generation outside the suite for evidence.
- The design's older statements (for example Property numbering in some prose) follow the numbered list in `design.md`; if a mismatch is found, record it as a deviation in the M1_REPORT rather than editing `design.md` silently.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3"] },
    { "id": 3, "tasks": ["2.1"] },
    { "id": 4, "tasks": ["2.2"] },
    { "id": 5, "tasks": ["3"] },
    { "id": 6, "tasks": ["4.1", "4.2"] },
    { "id": 7, "tasks": ["4.3", "4.4", "4.5"] },
    { "id": 8, "tasks": ["4.6", "4.7"] },
    { "id": 9, "tasks": ["4.8", "4.9"] },
    { "id": 10, "tasks": ["5"] },
    { "id": 11, "tasks": ["6.1", "6.2"] },
    { "id": 12, "tasks": ["6.3"] },
    { "id": 13, "tasks": ["6.4"] },
    { "id": 14, "tasks": ["7.1", "7.6"] },
    { "id": 15, "tasks": ["7.2", "7.4"] },
    { "id": 16, "tasks": ["7.3", "7.7", "7.9"] },
    { "id": 17, "tasks": ["7.5", "7.8", "7.11", "7.12"] },
    { "id": 18, "tasks": ["7.10"] },
    { "id": 19, "tasks": ["8"] },
    { "id": 20, "tasks": ["9.1"] },
    { "id": 21, "tasks": ["9.2"] },
    { "id": 22, "tasks": ["9.3", "9.4", "9.5"] },
    { "id": 23, "tasks": ["10"] },
    { "id": 24, "tasks": ["11.0"] },
    { "id": 25, "tasks": ["11.1"] },
    { "id": 26, "tasks": ["11.2"] },
    { "id": 27, "tasks": ["12.1", "12.2"] },
    { "id": 28, "tasks": ["12.3"] },
    { "id": 29, "tasks": ["12.4"] }
  ]
}
```
