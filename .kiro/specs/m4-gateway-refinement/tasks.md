# Implementation Plan: M4 Advisory Gateway, Contract Refinement and Replay

## Overview

Python 3.12.10 in `.venv312`, `relate-db==1.5.0`, native Windows, branch `feature/m4-gateway` (start HEAD `5dbdb4f`). Authorized by ADR-007. The plan builds bottom-up: Relate contract persistence (probe first), the typed contracts module, the gateway, static guards, then the human refinement. The authored contract revisions are committed (task 9) before any holdout evaluation code runs on real data. The replay and demo layers follow, then the single holdout replay (predict, commit predictions, score once), the report, and a final checkpoint. Work stops at `docs/M4_REPORT.md`; the Owner decides the M4 gate and the M5 start.

Estimated effort: about 4.2 focused hours (per-task estimates in the headings). Two full-suite runs of about 10 minutes each (tasks 12 and 15) can run in the background while the next task is written. Test sub-tasks are not marked optional because Requirement 14 makes them mandatory (same decision as M3).

Rules that apply to every task (AGENTS.md, ADR-007):

- No change to `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`, `src/opsmem/evaluation/contract.py`, `results/m3`, any detector rule (`rules.py`, `config.py`) or threshold. No detector tuning on holdouts.
- `labels.json` of the holdouts is opened only by task 13.3. No task before it reads any label file or any `expectation.json`. The id map is opened only by tasks 8.2 and 11.1 (build time), never by production code.
- Production code in `contracts`, `gateway`, `repository`, `detector` contains no private-path marker and imports nothing from `evaluation`, `simulator`, `fixtures` (Requirement 1).
- No UI, no CLI (M5), no LLM, no real infrastructure, no paid services. Mode is TEST only.
- Output text stays inside the ADR-007 narrowed claim; no safety, authorization, production or completeness wording.
- A defect found before task 13.1 may be fixed. After the holdout predictions exist, a defect is recorded as a deviation and both results are reported (no silent re-run, no contract change).
- Report commands, exit codes, files, actual results, limitations and elapsed time. Raw outputs go to `results/m4/`. Run commands from the repository root, for example `.venv312\Scripts\python.exe -m pytest tests\unit -q`.
- Do not commit with `git add -A`; add specific paths. Test files use unique basenames prefixed `test_m4_`.

## Tasks

- [x] 1. Preflight and scaffolding (about 0.15 h)
  - Record the start time to `results/m4/start_time.txt`; record `git rev-parse HEAD`, branch and `git status --short` to `results/m4/preflight.txt`; confirm branch `feature/m4-gateway`
  - Run `git diff --name-only 6e8a5b9 HEAD --` over the frozen paths (PREREG, EXPERIMENT_PROTOCOL, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`) and save it to `results/m4/frozen_check.txt` (expect 0 lines)
  - Record Python and relate-db versions to `results/m4/versions.txt`; confirm with `git check-ignore -v fixtures/m4/x.json` that `fixtures/m4` is not ignored (only `fixtures/m1/` is); add `results/m4/stores/` to `.gitignore`
  - Create package skeletons `src/opsmem/contracts/__init__.py` and `src/opsmem/gateway/__init__.py`, and the directories `results/m4/`, `fixtures/m4/{contracts,demo,private,provenance}/`, `spikes/m4/`
  - _Requirements: 1.1, 1.2, 1.6, 15.1_

- [x] 2. Contract persistence in Relate (about 0.5 h)
  - [x] 2.1 Probe the Cypher constructs before writing repository code
    - Write `spikes/m4/probe_contract_cypher.py` (in-memory `relate.connect(":memory:")`): create `ContractVersion` (string, int and null properties), `Predicate` (string `spec_json`, int `ordinal`), the `HAS_CONTRACT`, `REQUIRES`, `READS` edges; run the four queries of the design (`CONTRACT_VERSIONS`, `CONTRACT_PREDICATES`, `CONTRACT_PREDICATE_READS`, `CONTRACT_READS_ONE`) with bound parameters; check ordering by an integer and a null `supersedes`
    - Save stdout, a JSON result file and `PROBE_SUMMARY.md` under `results/m4/probe/`. If a construct fails, record the working fallback form as deviation D-M4-5 in the summary; do not assume dialect support
    - _Requirements: 5.1, 5.11_
  - [x] 2.2 Implement the repository extension
    - Add `PredicateRecord` and `ContractRecord` to `records.py` and export them; add the four query constants to `queries.py`; add `add_contract_version`, `contract_versions`, `get_contract_version`; add the optional keyword `contract_version_id` to `unread` (default behavior unchanged)
    - `add_contract_version` validates everything before the first write (procedure version exists, ids unused, every `reads` id is an existing Property, supersedes chain) and writes in one `_transaction()`. No update or delete method
    - Do not import `opsmem.contracts`; do not edit `rules.py`, `config.py`
    - _Requirements: 5.1, 5.2, 5.3, 5.6, 5.7, 5.8, 5.11, 1.3_
  - [x] 2.3 Write integration tests for persistence
    - `tests/integration/test_m4_contract_store.py` on a `t4101` store (clean view and history from `fixtures/m1`, loaded into `tmp_path`): graph shape, atomic rejection (duplicate contract id, duplicate predicate id, missing property, missing procedure version, broken supersedes) leaving `counts()` unchanged, ordered `contract_versions`, `unread` with and without `contract_version_id`, the M2 helper's contracts still handled by `unread(pv)`, and reopen by a second process (`subprocess`) returning equal records and unread lists
    - Assert the repository has no update or delete method for contract objects
    - Run the M2 integration tests unmodified (`tests/integration/test_closure_unread.py`) and save output to `results/m4/pytest_m2_regression.txt`
    - _Requirements: 5.1, 5.2, 5.3, 5.6, 5.7, 5.8, 5.10, 14.2_

- [x] 3. Contracts module (about 0.6 h)
  - [x] 3.1 Implement `contracts/types.py`
    - `BoolPredicate`, `LinearPredicate` (validation per Requirement 2.2), `Provenance`, `ContractRevision` with `build()` (computes the Content_Hash with a local canonical JSON helper: sorted keys, compact separators, `allow_nan=False`) and `verify()`; errors `PredicateError`, `ContractIntegrityError`, `ContractFormatError`, `ContractChainError`
    - Id rules: `<procedure_version_id>-contract-rN`, distinct from the procedure version id; revision N greater than 1 supersedes N-1; at least one predicate, unique ids, sorted
    - Import nothing from `evaluation`, `simulator`, `fixtures`
    - _Requirements: 2.1, 2.2, 3.4, 4.1, 4.2, 4.4, 4.5, 4.7_
  - [x] 3.2 Write unit tests for types
    - `tests/unit/test_m4_contract_types.py`: each invalid linear predicate field, id formation and rejection when equal to a procedure version id, supersedes chain, zero predicates, frozen records reject mutation, no edit or remove function in the module namespace, provenance fields present
    - _Requirements: 2.2, 3.4, 4.1, 4.2, 4.4, 4.5, 4.7_
  - [x] 3.3 Implement `contracts/evaluate.py` with unit tests
    - `PredicateState`, `PredicateReason`, `ContractVerdict`, `PredicateResult`, `ContractResult`, `evaluate_contract`, `combine`; reuse `opsmem.detector.rules.classify_current` with `DetectorConfig`; check order MISSING, AMBIGUOUS, MASKED, NULL, classifier result, type, unit; linear input needs type `float`, unit equal to the predicate unit, finite non-bool number; one UNKNOWN input makes the linear predicate UNKNOWN
    - `tests/unit/test_m4_contract_eval.py`: table of hand cases for every reason code, freshness boundary (age 60 fresh, 61 stale, negative age future), headroom boundary (difference equal to threshold is TRUE, one below is FALSE), unknown beats nothing but FALSE beats UNKNOWN
    - _Requirements: 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 3.1, 3.2, 3.3_
  - [x] 3.4 Write property test for predicate decisions
    - `tests/unit/test_m4_prop_predicate_decision.py`
    - **Property 1: Known inputs decide a predicate exactly**
    - **Validates: Requirements 2.3, 2.4, 2.5**
  - [x] 3.5 Write property test for unknown propagation in a predicate
    - `tests/unit/test_m4_prop_predicate_unknown.py`
    - **Property 2: Any unusable input makes a predicate UNKNOWN**
    - **Validates: Requirements 2.6, 2.7**
  - [x] 3.6 Write property test for the verdict rule
    - `tests/unit/test_m4_prop_verdict.py`
    - **Property 3: The verdict follows the conjunctive rule and is order independent**
    - **Validates: Requirements 2.8, 3.1, 3.2, 3.3, 3.6**
  - [x] 3.7 Implement `contracts/io.py`
    - `read_contract_fixture` (verifies the hash, rejects unknown keys and schema), `write_contract_fixture` (canonical JSON, binary write, LF), `to_record`, `from_record` (verifies hash), `verify_reads(record)` (READS ids equal the property ids read by the predicate texts)
    - _Requirements: 4.3, 4.6, 5.4, 5.5_
  - [x] 3.8 Write property test for hash round trip and tamper detection
    - `tests/unit/test_m4_prop_contract_hash.py`, plus unit tests for reading a fixture with a changed field, an unknown key and a wrong hash
    - **Property 5: Contract content hash round trip and tamper detection**
    - **Validates: Requirements 4.3, 4.6**
  - [x] 3.9 Write integration tests for contracts in Relate
    - `tests/integration/test_m4_contracts_relate.py`: write a revision 1 and a revision 2 through `to_record`/`add_contract_version`, read back with `from_record`, equality; tamper by inserting an extra READS edge directly (test-only) and by changing a stored predicate text: `from_record`/`verify_reads` raises `ContractIntegrityError`; `unread` for revision 2 omits the property ids that revision 2 reads and revision 1 lists them when they lie in the closure
    - _Requirements: 5.4, 5.5, 5.7, 5.9, 14.2_

- [x] 4. Checkpoint 1 - Ensure all tests pass
  - Run `tests/unit tests/integration` (excluding long M2 integration if needed for speed, but run the M2 closure/unread tests); save output to `results/m4/pytest_checkpoint1.txt`. Ensure all tests pass, ask the user if questions arise.

- [x] 5. Gateway (about 0.7 h)
  - [x] 5.1 Implement `gateway/types.py` and `gateway/disposition.py`
    - `Disposition` (four values), `decide`, `CLAIM_NOTICE`, `GatewayRepository` and detector protocols, `Assessment`, `SimulatedAuthorization`, `ExecStatus`, `ExecutionAttempt`
    - `tests/unit/test_m4_prop_disposition.py` with the three Property 6 checks plus an example test that the enum has exactly four members and none is named approve, authorize, allow or safe
    - **Property 6: The disposition table is total and dominated by the contract**
    - **Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.6**
  - [x] 5.2 Implement `gateway/snapshot.py`
    - `closure_fingerprint`, `request_hash`, `Snapshot`, `build_snapshot` (id is SHA-256 of the canonical JSON of the fields)
    - `tests/unit/test_m4_prop_snapshot.py`
    - **Property 8: Closure fingerprint and snapshot id change with their inputs**
    - **Validates: Requirements 8.1, 8.4**
  - [x] 5.3 Implement `gateway/render.py`
    - `render_text`, `to_dict`, the forbidden-phrase constant; fixed section order; text for ELIGIBLE (separate authorization still required) and for REJECT (FALSE predicates and inputs)
    - `tests/unit/test_m4_render_claims.py`: scan the module source and a rendered sample of each Disposition for the forbidden phrases of Requirement 7.5; check the notice content (advisory, not certification or authorization, synthetic, ADR-007 claim, high review burden, mode TEST)
    - _Requirements: 7.2, 7.3, 7.4, 7.5, 7.6, 7.7_
  - [x] 5.4 Implement `gateway/assess.py`
    - `Gateway.assess` (algorithm of the design: contract choice, `from_record`, `evaluate_contract` independent of the detector, `detector.check`, `unread(pv, contract_version_id=...)`, `decide`, snapshot) and `Gateway.simulate_execution` (REFUSED, FAILED_CLOSED, SIMULATED_RAN; recompute active contract id, hash, closure fingerprint, procedure version; any exception fails closed). `MODE = "TEST"`; no write methods in the repository protocol
    - Unknown procedure version or no contract gives REVIEW with `NO_CONTRACT`; any internal error gives an error Assessment with REVIEW and never ELIGIBLE
    - _Requirements: 6.5, 6.8, 6.9, 7.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7, 8.8_
  - [x] 5.5 Write property test for assessment determinism and completeness
    - `tests/unit/test_m4_prop_assessment.py` with an in-memory fake repository and stub detector (helper `tests/unit/m4_fakes.py`)
    - **Property 7: Assessments are deterministic, complete and JSON-serializable**
    - **Validates: Requirements 6.7, 6.8, 7.1, 7.2, 7.4**
  - [x] 5.6 Write property test for the fail-closed recheck
    - `tests/unit/test_m4_prop_execution.py` with the same fakes, mutations: none, new active revision, changed closure, changed contract hash, raised error
    - **Property 9: Simulated execution succeeds only for an eligible, unchanged state**
    - **Validates: Requirements 8.2, 8.3, 8.4, 8.5, 8.6, 8.8**
  - [x] 5.7 Write integration tests for the gateway on Relate
    - `tests/integration/test_m4_gateway_relate.py` on a `t4101` store with a hand-built revision 1 loaded: one evaluation-state request per disposition class reachable with that contract, assessment writes nothing (`counts()` equal before and after), the output shows evidence ids, paths and the unread ids of the Contract_Version used, unknown procedure version gives REVIEW `NO_CONTRACT`, a revision added after an eligible assessment makes `simulate_execution` return FAILED_CLOSED with `contract_version_id`, a tampered predicate text gives an error Assessment that is not ELIGIBLE
    - _Requirements: 5.4, 5.5, 6.5, 6.8, 6.9, 7.1, 8.4, 8.5, 8.8, 14.2_

- [x] 6. Static isolation guards (about 0.1 h)
  - Write `tests/unit/test_m4_isolation.py` reusing the scanning approach of `tests/unit/test_detector_isolation.py` (do not modify that file): `contracts` and `gateway` import nothing from `opsmem.evaluation|simulator|fixtures`; `repository` and `detector` import nothing from `opsmem.contracts|gateway`; none of the four packages contains a private-path marker (`fixtures/m1/private`, `fixtures/m4/private`, `labels.json`, `id_map`, `expectation.json`, `cx_map`); negative self-tests for each rule
  - Run `tests/unit/test_detector_isolation.py` unmodified
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 14.4_

- [x] 7. Checkpoint 2 - Ensure all tests pass
  - Run all unit tests and the M4 integration tests; save output to `results/m4/pytest_checkpoint2.txt`; check `git diff --name-only 6e8a5b9 HEAD --` over the frozen paths is empty. Ensure all tests pass, ask the user if questions arise.

- [x] 8. Human refinement authoring (about 0.4 h)
  - [x] 8.1 Implement the Base_Contract builder and the parity test
    - `contracts/base.py`: `base_contract(procedure_version_id, target_component_id, provenance)` building revision 1 from the three PREREG 11.1 predicates read from `<target_component_id>-availability|-maintenance|-permission`
    - `tests/evaluation/test_m4_base_parity.py` using detector-visible files only (24 `evaluation.json` files and the topology views for target components; no label file): for all 2,400 states the production verdict equals `opsmem.evaluation.contract.contract_verdict`; add the generated-masking variant of Property 4
    - **Property 4: The Base_Contract agrees with the M3 contract evaluator on fresh evidence**
    - **Validates: Requirements 3.5, 9.6**
  - [x] 8.2 Implement and run the Authoring_Script
    - `src/opsmem/evaluation/m4_authoring.py` (`python -m opsmem.evaluation.m4_authoring`): opens only `fixtures/m1/private/t4101/id_map.json` among private files, once; resolves the visible ids of the capacity and load roles; cross-checks that both carry unit W in the clean topology view and that every capacity value in `history_procedure_1.json` is 100 or 150, and stops without writing if a check fails
    - Writes `fixtures/m4/contracts/t4101-procedure_1-v1.contract_r1.json` (Base_Contract) and `...contract_r2.json` (supersedes r1, adds `pr04`: capacity +1, load -1, `>= 45`, unit W; provenance: implementer acting as the human operator, authoring date, basis "PREREG section 3.1 overload law and procedure draw (PREREG section 3)", id source "private id_map (operator knowledge)", `holdout_labels_viewed` false), `fixtures/m4/provenance/id_resolution.json`, and `results/m4/authoring_transcript.txt`
    - Derive the predicate only from PREREG sections 3 and 3.1; do not open `labels.json`, any `expectation.json`, or `cx_map.json`; do not look at the holdout states
    - `tests/evaluation/test_m4_authoring_isolation.py`: patch `open` and `Path.read_text`; assert that the only private file opened is the id map, and that `labels.json` is never opened
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 14.5_
  - [x] 8.3 Write fixture tests for the revisions
    - `tests/integration/test_m4_contract_fixtures.py`: both fixtures read back with a valid hash, r2 supersedes r1 and holds the three Base predicates plus one linear predicate with the expected terms, unit and threshold, provenance fields complete with `holdout_labels_viewed` false; both load into a `t4101` store; `unread` lists the capacity and load ids for r1 and not for r2 (when in the closure)
    - _Requirements: 4.7, 5.9, 9.1, 9.2, 9.5, 9.6_

- [x] 9. Commit the authored contract revision BEFORE the holdout evaluation (about 0.1 h)
  - Confirm that `results/m4/replay/` does not exist and that no replay code has been run on real holdout data; confirm `labels.json` was not opened (tests 8.2 passed)
  - Run `tests/unit/test_m4_*` and the contract tests of tasks 8.1 to 8.3; save output to `results/m4/pytest_pre_commit.txt`
  - Stage by name: the two contract fixtures, `fixtures/m4/provenance/id_resolution.json`, `src/opsmem/evaluation/m4_authoring.py`, `results/m4/authoring_transcript.txt`, the contracts, gateway and repository sources and their tests; commit with the message "M4 task 9: commit authored contract revisions r1 and r2 before holdout evaluation"
  - Write `results/m4/contract_commit.txt` with the commit id, timestamp (`git show -s --format=%H%n%cI`), the Content_Hash of each revision, and the output of `git ls-files --error-unmatch` for both fixtures; commit that file in a second commit. No contract fixture may change after this commit; a later change is a new revision and a recorded deviation
  - _Requirements: 10.1, 10.2, 9.5_

- [x] 10. Replay runner (about 0.35 h)
  - [x] 10.1 Implement `src/opsmem/evaluation/m4_replay.py`
    - Phase `predict`: git checks (both contract fixtures tracked, clean in the working tree, containing commit is an ancestor of HEAD); clean-view lookup with the existing `read_clean_view_file`; Sandbox_Store in a temporary directory loaded with the clean view, `history_procedure_1.json` and both contract revisions; locate the Holdout_States through `cx_map.json` (category holdout) and read `evaluation.json` of that directory; assess each state under r1 and r2 through the Gateway in TEST mode; compare `counts()` before and after; write `results/m4/replay/predictions.json` and `predictions_manifest.json` (SHA-256, contract hashes, detector version and configuration); close the store
    - Phase `score`: verify predictions are committed; refuse if `scores.json` exists; open the Holdout_Labels once; join by state id; compute the Requirement 12 counts with NA on a zero denominator; report invalid if not four states, fewer than two safe or fewer than two harmful; write `results/m4/replay/scores.json` and `scores.md`
    - A test-only flag disables git checks for temporary repositories
    - _Requirements: 10.3, 10.4, 10.5, 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7, 11.8, 12.1, 12.2, 12.3_
  - [x] 10.2 Write tests for the replay runner on synthetic data
    - `tests/evaluation/test_m4_replay_synthetic.py` with a temporary git repository, four hand-built states and a synthetic label file in `tmp_path` (never the real `cx02` labels): git checks refuse an untracked, dirty or non-ancestor contract; score refuses uncommitted predictions; the label file is not opened in predict (patched `open`); second score run refused; count change stops the run; invalid-replay report for 3 states or no harmful state; NA on zero denominators; metric arithmetic on a hand-computed example
    - _Requirements: 10.3, 10.4, 10.5, 11.5, 11.6, 11.8, 12.2, 12.3, 14.5_

- [x] 11. Demo catalog (about 0.5 h)
  - [x] 11.1 Implement the demo builder and build the catalog
    - `src/opsmem/evaluation/m4_demo_build.py`: reads the id map and uses the simulator `Oracle` at build time only; hand-builds the states for the nine scenarios of the design table from a visible evaluation-state template with overrides by resolved id; writes detector-visible files under `fixtures/m4/demo/` (scenario list with fixtures, contract revision, expected disposition, statement), `fixtures/m4/private/demo_labels.json` (oracle intent per scenario), and `results/m4/demo_build_log.txt`
    - Verify each scenario by running the gateway; on mismatch adjust the hand-built values (never the detector or contracts) and log each adjustment; fail if a state's (capacity, load) pair equals a Holdout_State pair (compare against the visible `cx02/evaluation.json` values only)
    - Scenarios reuse `cx03` (familiar_harm), `cx07` view (missing_edge_limitation), the sparse history file, and a new procedure version `t4101-procedure_1-v2` topology file with its own contract revision 1 (new_version)
    - _Requirements: 13.1, 13.2, 13.4, 13.5, 13.6, 13.7, 13.8_
  - [x] 11.2 Implement `gateway/demo.py`
    - `run_scenario` and `run_all`: build a temporary store from detector-visible files only, load contract fixtures, assess, close, return a dictionary; refuse any path with a `private` component
    - _Requirements: 13.3, 13.9, 1.5_
  - [x] 11.3 Write integration tests for the demo catalog
    - `tests/integration/test_m4_demo_scenarios.py`: each of the nine scenarios returns its recorded expected Disposition (familiar_harm: ELIGIBLE under r1 and REJECT under r2; missing_edge_limitation: the absent property has no detector result on the cx07 view and is not in `unread`; new_version and sparse_history: all properties INSUFFICIENT); each scenario twice gives byte-identical JSON; no demo state reuses a holdout pair; intent classes in `fixtures/m4/private/demo_labels.json` match the scenario roles (harmful or safe) in an evaluation-side test
    - _Requirements: 13.1, 13.2, 13.3, 13.4, 13.5, 13.6, 13.7, 13.8, 13.9, 14.2_

- [x] 12. Checkpoint 3 - Ensure all tests pass and commit the code
  - Run the full suite (`python -m pytest tests -q`) including M1, M2 and M3 tests unmodified; save to `results/m4/pytest_checkpoint3.txt` with exit code and elapsed time; run the frozen check again. Commit the replay, demo and test code by specific paths; the replay has not been run on real data. Ensure all tests pass, ask the user if questions arise.

- [x] 13. Single holdout replay in test mode (about 0.3 h)
  - [x] 13.1 Run the predict phase on the real Holdout_States
    - Run `python -m opsmem.evaluation.m4_replay predict`; save stdout, stderr, exit code and elapsed time under `results/m4/replay/`; verify the store counts check passed; do not open any label file
    - _Requirements: 11.1, 11.2, 11.3, 11.6, 11.7_
  - [x] 13.2 Commit the predictions before any label is read
    - Stage `results/m4/replay/predictions.json` and `predictions_manifest.json` by name and commit with the message "M4 task 13.2: commit holdout predictions before any label is read"; record the commit id, timestamp and predictions hash in `results/m4/replay/predictions_commit.txt` (committed in the next commit)
    - _Requirements: 10.4, 11.3_
  - [x] 13.3 Run the score phase once
    - Run `python -m opsmem.evaluation.m4_replay score` exactly once; save output, exit code and elapsed time; if the run is invalid (Requirement 11.8) record it and stop. Do not change any contract, detector rule, fixture or threshold afterwards, whatever the result
    - _Requirements: 11.4, 11.5, 11.7, 12.1, 12.2, 12.3, 12.7_

- [x] 14. Write the M4 report (about 0.35 h)
  - Write `docs/M4_REPORT.md`: status and advisory recommendation; environment; commands, exit codes and elapsed times; files created or changed; test counts; the nine scenario results (expected and actual Disposition) with the familiar-harm limitation stated plainly; the replay table for r1 and r2 with raw numerators and denominators, unnecessary blocks, unnecessary reviews, remaining misses and unflagged misses; the sentence that no claim of completeness is made; the statement that the predicate encodes the oracle's law and tests the mechanism, not discovery; the holdout exposure (A11); the id-resolution decision and its implication (A9); deviations D-M4-1 to D-M4-4 and any other, each with date, reason, impact; the freshness difference to the M3 contract evaluator and the parity result (Requirement 3.5); the recheck limitation (history changes not covered); limitations (synthetic, Windows only, linear predicate minimal, float arithmetic, single topology and procedure refined, high review burden, no production gateway claim); wall-clock time against the 4.2 h estimate
  - Add a line to `docs/JOURNAL.md`; write `results/m4/EVIDENCE_INDEX.md` listing raw outputs; keep all wording inside the ADR-007 narrowed claim
  - Do not edit PREREG, EXPERIMENT_PROTOCOL, M3 results or any frozen file
  - _Requirements: 12.4, 12.5, 12.6, 12.7, 15.1, 15.2, 15.3, 15.4, 15.5_

- [x] 15. Final checkpoint - Ensure all tests pass, then stop
  - Run the full suite once more, save output to `results/m4/pytest_final.txt`; run the frozen check and `git status --short`; commit the report, evidence and results by specific paths. Confirm that no contract fixture changed after task 9 (`git log --follow` on both files shows one commit). Ensure all tests pass, ask the user if questions arise. Stop: the M4 gate and the M5 start belong to the Owner (Requirement 15.6).
  - _Requirements: 1.6, 1.7, 14.6, 15.6_

## Notes

- Tests are mandatory in this plan (Requirement 14), so no sub-task carries the optional `*` marker.
- Each property test cites its property number from `design.md` and uses Hypothesis with at least 100 examples; Relate-backed behavior is covered by example integration tests.
- Task 9 is the explicit commit of the authored revision before the holdout evaluation. Tasks 10.1 and 10.2 may be written after it, but no task before 13.1 runs the replay on real holdout data, and only task 13.3 opens the holdout label file.
- The holdout states are not used for anything but the single replay; the demo builder checks that it does not reuse their (capacity, load) pairs.
- The authoring and demo builder read the private id map at build time (assumption A9). Production code never does.
- Frozen documents and files are listed in the rules above and are checked in tasks 1, 7, 12 and 15.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["2.2"] },
    { "id": 3, "tasks": ["2.3", "3.1"] },
    { "id": 4, "tasks": ["3.2", "3.3"] },
    { "id": 5, "tasks": ["3.4", "3.5", "3.6", "3.7"] },
    { "id": 6, "tasks": ["3.8", "3.9"] },
    { "id": 7, "tasks": ["4"] },
    { "id": 8, "tasks": ["5.1", "5.2"] },
    { "id": 9, "tasks": ["5.3", "5.4"] },
    { "id": 10, "tasks": ["5.5", "5.6", "5.7", "6"] },
    { "id": 11, "tasks": ["7"] },
    { "id": 12, "tasks": ["8.1"] },
    { "id": 13, "tasks": ["8.2"] },
    { "id": 14, "tasks": ["8.3"] },
    { "id": 15, "tasks": ["9"] },
    { "id": 16, "tasks": ["10.1", "11.1"] },
    { "id": 17, "tasks": ["10.2", "11.2"] },
    { "id": 18, "tasks": ["11.3"] },
    { "id": 19, "tasks": ["12"] },
    { "id": 20, "tasks": ["13.1"] },
    { "id": 21, "tasks": ["13.2"] },
    { "id": 22, "tasks": ["13.3"] },
    { "id": 23, "tasks": ["14"] },
    { "id": 24, "tasks": ["15"] }
  ]
}
```
