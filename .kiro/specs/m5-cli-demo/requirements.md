# Requirements Document

## Introduction

Milestone M5 of OpsMem adds a one-command command line demo over the existing advisory gateway, and closes one fail-open finding left open at the M4 gate. It is authorized by ADR-008 (M4 gate accepted, PR #14 merged as `cfbdb49`, M5 started). It adds one production package, `src/opsmem/cli`, with the entry `python -m opsmem` and five subcommands: `seed`, `inspect`, `check`, `evaluate` and `demo` (names from `docs/ARCHITECTURE.md`, "CLI commands proposed"). It also changes `src/opsmem/gateway/assess.py` (hash recompute in the simulated-execution recheck), `src/opsmem/gateway/render.py` and `src/opsmem/contracts/evaluate.py` (small fail-closed fixes), adds tests, and ends with `docs/M5_REPORT.md`.

The CLI needs no key, no hardware, no network, no paid service and no LLM. It reads detector-visible files and committed result files only. On a clean clone it runs out of the box (Owner decision 1 of 2026-12-07, ADR-009): the detector-visible files that the demo catalog needs from the git-ignored `fixtures/m1` are committed as a small hash-verified bundle, `fixtures/m5/demo_bundle`, so no `python -m opsmem.fixtures generate` step is required. `demo` runs the nine M4 scenarios deterministically and prints each rendered assessment with the claim notice. `evaluate` prints the already committed M3 and M4 results and never re-runs a score. `check` assesses one state file against a procedure version and a contract revision in a local store. `inspect` shows closure, history, contract versions and unread properties of a procedure version. `seed` builds that local store from the demo fixtures into a directory the user chooses.

All text the CLI produces stays within the narrowed claim of ADR-007: in this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound), at a high review burden. OpsMem is advisory procedure-specific familiarity. It is not safety certification, not authorization, and not a production gateway. The disposition of an assessment never changes an exit code.

Out of scope: any UI, dashboard or web server; any LLM; real infrastructure or real authorization; any change to `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1` or its `.gitignore` rule, any detector rule or threshold, `src/opsmem/evaluation/contract.py`, `results/m3`, `results/m4`, or the contract fixtures under `fixtures/m4/contracts`; any re-run of M3 or M4 scoring; README, install documentation and video (M6); new features without owner approval. Work stops after `docs/M5_REPORT.md` and the pull request; the M5 gate belongs to the Owner.

### Assumptions (open points resolved in favor of the frozen documents)

- A1. Command set and package. `docs/ARCHITECTURE.md` lists the module `src/opsmem/cli` and the commands seed, inspect, check, evaluate, demo. `docs/MASTER_SPEC.md` has no CLI or M5 section; its "Acceptance" section requires a reproduction with no keys and no hardware. `docs/ROADMAP.md` names M5 "minimal dashboard/CLI demo"; the Owner narrowed M5 to the CLI, so no dashboard is built. These names are used unchanged.
- A2. Entry point. `pyproject.toml` has only a `[tool.pytest.ini_options]` table and no `[project]` table, so no console script exists. M5 adds `src/opsmem/__main__.py` and the entry is `python -m opsmem` with `PYTHONPATH=src`. Packaging with a console script is not added (it would change the install story, which is M6).
- A3. Out-of-the-box demo through a committed bundle (Owner decision 1, resolved in favor of the frozen documents). Inspected facts: the nine scenarios in `fixtures/m4/demo/scenarios.json` name exactly six files under `fixtures/m1/`, all detector-visible: `t4101/topology_view_2.json` (3,292 bytes), `t4101/history_procedure_1.json` (149,332), `t4101/history_procedure_1_sparse.json` (36,543), `counterexamples/cx03/evaluation.json` (3,727), `counterexamples/cx03/history.json` (87,530) and `counterexamples/cx07/topology.json` (3,244), 283,668 bytes in total. All other catalog files are already committed under `fixtures/m4/` (64,742 bytes). `fixtures/m1/` (148 files) is git-ignored and frozen, so a clean clone lacks it. The committed `fixtures/m1_demo` (made by `python -m opsmem.fixtures generate --demo`, seed 4101) holds byte-identical copies of three of the six files (`topology_view_2`, `history_procedure_1`, `history_procedure_1_sparse`, verified by SHA-256) but has no `cx03` or `cx07`, so it cannot serve the catalog alone and is left unchanged. Decision: a new committed, detector-visible-only bundle `fixtures/m5/demo_bundle/` holds copies of exactly those six files under the same relative names (without the `fixtures/m1/` prefix) plus `bundle_manifest.json` (per file: relative name, SHA-256 of the raw bytes, size, source path `fixtures/m1/...`). It is built by an evaluation-side script (`python -m opsmem.evaluation.demo_bundle build`, reads `fixtures/m1`, never imported by the CLI). It contains no file from `fixtures/m1/private`, no label, `id_map`, `cx_map` or `expectation.json`, and no holdout state (`cx02`). `fixtures/m1`, its `.gitignore` rule and `src/opsmem/{simulator,domain,fixtures}` are not changed. `gateway/demo.py` gets an optional prefix mapping (default none, M4 behavior unchanged) that maps `fixtures/m1/` to the bundle; the CLI always passes it. The CLI verifies the bundle SHA-256 values against the manifest before any run and exits 3 on a mismatch. The old remedy (exit 4 naming `python -m opsmem.fixtures generate`) is removed from the primary path. A missing or unreadable bundle file or manifest still gives exit 4 with the message `demo bundle file missing: <name>`; the CLI does not name the generate command.
- A4. Exit codes, shared by all subcommands and consistent with the existing CLIs (0, 2, 3, 4): 0 success; 2 usage error; 3 integrity failure; 4 input, fixture or prerequisite error; 5 unexpected internal error. Integrity failure means: a demo run whose actual disposition differs from the recorded expected one, an assessment that carries an error (for example a contract whose recomputed hash differs from the stored hash), or a committed result file whose content is inconsistent. An advisory disposition (REJECT, REVIEW, ELIGIBLE, ADVISORY_REVIEW) is not a failure and not a pass: any disposition gives exit 0.
- A5. Output. Every subcommand has stable text output and, with `--json`, one JSON document (sorted keys, two-space indent, ASCII escapes, single trailing LF). Output contains no timestamp, no elapsed time, no absolute path, no host name and no temporary directory. Bytes are written as UTF-8 with LF line endings on every platform. Errors go to standard error as one line `error: <message>` and, with `--json`, standard output stays empty.
- A6. `evaluate` reads committed results only: `results/m3/scores/gate.json` and `results/m4/replay/scores.json`. It prints values through CLI-owned labels from a fixed field table, never free text copied from those files. The reason is the forbidden-wording scan: the committed files use the Oracle label word for harmless states in keys and in the reason string `safe drift warning rate above 50%`, and the CLI must not print that word. The label table calls these states "no-harm states". The numbers are unchanged. The Owner approved the "no-harm states" wording on 2026-12-07 (Owner decision 2, ADR-009).
- A7. `seed` store content. One store is built from exactly the detector-visible files of the demo scenarios `familiar_success` to `stale_evidence`: the bundle files `fixtures/m5/demo_bundle/t4101/topology_view_2.json` and `fixtures/m5/demo_bundle/t4101/history_procedure_1.json` (the same bytes as the `fixtures/m1` sources, checked against the manifest), and both contract fixtures `fixtures/m4/contracts/t4101-procedure_1-v1.contract_r1.json` and `..._r2.json`. The target path must not exist (exit 4 otherwise). `seed` never deletes or overwrites anything. The other demo scenarios (sparse history, new version, `cx03`, `cx07`) use different histories or views and are available through `demo` only, because loading conflicting views into one store would collide on ids.
- A8. `check` input. The state file has the detector-visible evaluation-state format used by `fixtures/m4/demo/states/*.json` (key `states`, a list of states with `procedure_version_id`, `decision_time`, `observations`). The option `--index` (default 0) picks the state. The state's `procedure_version_id` must equal `--procedure-version`, otherwise exit 2. The contract is chosen by `--contract-revision N`, matched against the stored `revision` of the procedure version (not by string-building an id). `check` and `inspect` open the store read-only; `seed` is the only writer.
- A9. Request parsing is shared, not copied. The private helper `_request` in `src/opsmem/gateway/demo.py` becomes the public `request_from_state` (the old name stays as an alias so M4 code and tests do not change).
- A10. Deferred M4 review findings (`results/m4/review_agy.md`). Included in M5 because each is small and directly about fail-closed correctness: finding 1 (hash recompute in `simulate_execution`), finding 2 (NaN or infinite observation values raise in `request_hash` and rendering), finding 10 (a linear sum that overflows to infinity is compared as a number) and finding 11 (`combine()` accepts values that are not Predicate_State members). Everything else stays deferred and out of scope: findings 4, 5, 6, 7, 8, 9 and 12. Finding 6 (error types of tampered records) is not changed in `io.py`; the recheck handles any exception from `from_record` as fail-closed, which is the only behavior that matters for M5. Findings 3, 13, 14, 15 and 16 were fixed in M4.
- A11. Recheck result vocabulary. The changed-field names of `ExecutionAttempt.changed_fields` stay `procedure_version_id`, `contract_version_id`, `contract_hash`, `closure_fingerprint` and `recheck_error`, and one name is added: `contract_integrity` (name approved by the Owner on 2026-12-07, Owner decision 3, ADR-009). The existing comparison of the stored hash with the snapshot hash is kept (`contract_hash`). The new recompute through `from_record` gives `contract_integrity` when it raises `ContractIntegrityError` (recomputed hash differs from the stored hash, READS edges differ from the stored predicate text, or stored text is not parseable) and `recheck_error` for any other exception. Every case gives status FAILED_CLOSED.
- A12. Non-finite handling. A non-finite observation value (NaN, plus or minus infinity) makes the request unhashable; the gateway already returns REVIEW with an error for it. M5 makes rendering robust: the request hash is shown as `unavailable` instead of raising. A linear sum that is not finite gives predicate state UNKNOWN with reason TYPE_MISMATCH (no new reason code).
- A13. Test prerequisites. Tests that run the CLI use the committed bundle and need no `fixtures/m1`, so they run on a clean clone. Only the bundle-equals-source test (Requirement 13.5) and the M4 integration tests need `fixtures/m1`; they skip with an explicit reason when `fixtures/m1` is absent, as the M4 integration tests already behave.
- A14. Test file basenames are unique and start with `test_m5_` (the M2 collection error showed that duplicate basenames break pytest collection). The existing M4 test `tests/unit/test_m4_prop_execution.py` is rewritten in place; its test names and the property it checks stay.
- A15. Environment: Python 3.12.10 in `.venv312`, `relate-db==1.5.0`, native Windows, branch `feature/m5-cli`, `PYTHONPATH=src`. The full suite takes about 9 minutes. Schedule: scope freeze Dec 9, code complete Dec 10, submission Dec 11 2026 9 PM ET. M5 is planned at about 4 focused hours (4.05 h in `tasks.md`, including the bundle and the clean-clone check).
- A16. Owner decisions of 2026-12-07, recorded as ADR-009 and resolved here: (1) the demo runs out of the box on a clean clone (A3); (2) the "no-harm states" wording of `evaluate` is approved (A6); (3) the `contract_integrity` changed-field name is approved (A11); (4) the leftover M4 files were committed separately (`91bba14`). The former open question "make a clean clone self-contained" (old A3, M6) is therefore resolved by the Owner and moved into M5. No open question to the Owner remains in this document.
- A17. Clean-clone acceptance check. A task makes a local `git clone` of the branch (no network) into a temporary directory outside the repository, runs `python -m opsmem demo`, `seed`, `check` and `inspect` with the existing `.venv312` interpreter and `PYTHONPATH` pointing at the clone's `src`, and records commands, exit codes and output under `results/m5/clean_clone/`. The clone has no `fixtures/m1`. The committed bundle size is reported.
- A18. Hostname redaction. The Owner's host name is kept out of every committed file; any captured output that contains it is redacted as `<redacted>` before it is committed.

## Glossary

- **CLI**: The package `src/opsmem/cli` and the entry `python -m opsmem` (via `src/opsmem/__main__.py`).
- **Subcommand**: One of `seed`, `inspect`, `check`, `evaluate`, `demo`.
- **Gateway**: The package `src/opsmem/gateway` (assessment, disposition, snapshot, simulated execution, rendering, demo runner).
- **Demo_Catalog**: `fixtures/m4/demo/scenarios.json` and the files it names.
- **Scenario**: One catalog entry with one or more runs, each with an expected Disposition.
- **Demo_Store**: The local Relate store written by `seed` (assumption A7).
- **Committed_Results**: `results/m3/scores/gate.json` and `results/m4/replay/scores.json`.
- **Claim_Notice**: The fixed text `CLAIM_NOTICE` in `src/opsmem/gateway/types.py`.
- **Forbidden_Wording**: The phrases and words returned by `find_forbidden` in `src/opsmem/gateway/render.py` (Requirement 7.5 of M4).
- **Disposition**: One of REJECT, REVIEW, ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION, ADVISORY_REVIEW.
- **Recheck**: The checks in `Gateway.simulate_execution` that compare the captured Snapshot with the current store.
- **Stored_Contract_Record**: A `ContractRecord` as returned by `OpsMemRepository.contract_versions`.
- **Recomputed_Hash**: The content hash computed from a Stored_Contract_Record by `opsmem.contracts.io.from_record`.
- **Property_9**: The M4 property test `test_eligible_recheck_outcome_matches_mutation` in `tests/unit/test_m4_prop_execution.py`.
- **Demo_Bundle**: The committed directory `fixtures/m5/demo_bundle/` with the six detector-visible `fixtures/m1` files that the Demo_Catalog needs and the Bundle_Manifest.
- **Bundle_Manifest**: `fixtures/m5/demo_bundle/bundle_manifest.json`, listing per file the relative name, SHA-256 of the raw bytes, size and source path.
- **Frozen_Paths**: `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`, `src/opsmem/evaluation/contract.py`, `src/opsmem/detector/rules.py`, `src/opsmem/detector/config.py`, `results/m3`, `results/m4`, `fixtures/m4/contracts`.
- **M5_Report**: `docs/M5_REPORT.md`.

## Requirements

### Requirement 1: CLI package, entry point and isolation

**User Story:** As the Owner, I want the CLI to be a thin layer over the existing gateway that reads only detector-visible files, so that no private or label data can reach a demo and frozen results stay valid.

#### Acceptance Criteria

1. THE CLI SHALL reside in `src/opsmem/cli`, and THE command `python -m opsmem` SHALL start it through `src/opsmem/__main__.py`.
2. THE CLI SHALL import nothing from `opsmem.evaluation`, `opsmem.simulator` or `opsmem.fixtures`.
3. THE CLI SHALL contain no reference to `fixtures/m1/private`, `fixtures/m4/private`, `labels.json`, `id_map`, `expectation.json`, `cx_map` or `true_topology`, and THE static isolation test SHALL scan the CLI package with the same scanner and marker list as the M4 isolation test.
4. WHEN the static isolation scan of the CLI package is given a package containing a forbidden import or a private marker, THE scanner SHALL report a violation (negative self-test).
5. THE CLI SHALL read no file whose path has a component named `private`.
6. THE CLI SHALL require no environment variable, credential, network access, hardware or LLM.
7. WHEN the M5 change set is compared with the commit at the start of M5, THE Frozen_Paths SHALL show zero changed lines.
8. THE M5 change set SHALL leave the detector rule set and thresholds unmodified.

### Requirement 2: Subcommand framework, exit codes and output modes

**User Story:** As a reviewer, I want one predictable command line with defined exit codes and a machine-readable mode, so that I can script and verify the demo.

#### Acceptance Criteria

1. THE CLI SHALL provide the Subcommands `seed`, `inspect`, `check`, `evaluate` and `demo`, each with a `--help` text.
2. WHEN a Subcommand succeeds, THE CLI SHALL exit with code 0.
3. IF the arguments are invalid or a required argument is missing, THEN THE CLI SHALL print one line to standard error and exit with code 2.
4. IF an input file, a store, a Committed_Results file or a fixture file named by the Demo_Catalog is missing or malformed, THEN THE CLI SHALL print one line naming the problem to standard error and exit with code 4.
5. IF an assessment carries an error or a demo run differs from its expected Disposition, THEN THE CLI SHALL still print the result and exit with code 3. IF a Committed_Results file is inconsistent (the official M3 outcome is not NARROW, an outcome is outside the gate set, or a numerator is above its denominator), THEN `evaluate` SHALL print nothing to standard output, SHALL print one line to standard error and SHALL exit with code 3.
   - Amendment (owner decision 2026-12-08, Codex review F2): the inconsistent-results case is a narrow exception to the print-then-exit-3 rule. The stored validity flags `experiment_valid` and `valid` being false are not inconsistency under this amendment: `evaluate` still prints the result and exits with code 3 for them.
6. IF an unexpected exception occurs, THEN THE CLI SHALL print one line with the exception type only (for example `error: RuntimeError`) to standard error, SHALL print no exception message, and SHALL exit with code 5.
   - Amendment (owner decision 2026-12-08): the message is withheld because it can carry absolute paths or other local text.
7. WHEN an assessment is returned, THE CLI SHALL exit with code 0 for each of the four Dispositions.
8. WHERE the option `--json` is given, THE CLI SHALL print exactly one JSON document with sorted keys, two-space indent, ASCII escapes and a single trailing LF to standard output.
9. THE CLI SHALL write standard output as UTF-8 with LF line endings and SHALL include no timestamp, elapsed time, absolute path or temporary directory name in any output.
   - Clarification (2026-12-08, from the Codex review, finding F3): no runtime-generated timestamp. Synthetic evidence times read from the committed fixtures (decision time and observation times) are shown.
10. THE CLI SHALL print the Claim_Notice at the start of the text output and in the `claim_notice` field of the JSON document of every Subcommand except `--help` and error lines.
11. WHEN a JSON document is produced, THE CLI SHALL include `schema_version`, `command`, `mode` (value `TEST`) and `claim_notice`.
12. WHEN the same Subcommand with the same arguments runs twice on unchanged inputs, THE CLI SHALL produce byte-identical standard output, in text mode and in `--json` mode.
13. IF the Demo_Bundle verification fails (a listed file has a different SHA-256, or a file other than the Bundle_Manifest is present and not listed), THEN THE CLI SHALL print one line naming the file to standard error, leave standard output empty and exit with code 3.

### Requirement 3: The `demo` subcommand

**User Story:** As a reviewer, I want to run the nine documented scenarios with one command, so that I can see familiar success, unfamiliar harm, harmless unfamiliarity, familiar harm, missing and stale evidence, a new version, sparse history and the missing-edge limitation.

#### Acceptance Criteria

1. WHEN `demo` runs without `--scenario`, THE CLI SHALL run every Scenario of the Demo_Catalog in catalog order through `opsmem.gateway.demo.run_all`.
2. WHERE `--scenario ID` is given, THE CLI SHALL run only that Scenario, and WHERE `--revision N` is also given, THE CLI SHALL keep only the runs of contract revision N.
3. IF `--scenario` names a Scenario that is not in the Demo_Catalog, THEN THE CLI SHALL exit with code 2.
4. WHEN `demo` runs, THE CLI SHALL resolve every `fixtures/m1/` path named by the Demo_Catalog to the Demo_Bundle, verify the bundle (Requirement 13.3) and check that every file named by the Demo_Catalog exists before it runs a Scenario, and IF a file is missing, THEN THE CLI SHALL list the missing paths and exit with code 4, so that `demo` runs on a clean clone without `fixtures/m1` and without any generate step.
5. THE CLI SHALL print, for each run, the Scenario id and statement, the contract revision, the expected and the actual Disposition, and the rendered assessment produced by `opsmem.gateway.render.render_text` (REQUEST, CONTRACT, DETECTOR, UNREAD, DISPOSITION and SNAPSHOT sections).
6. THE CLI SHALL end the text output with a summary table of Scenario, revision, expected Disposition, actual Disposition and match, and a line with the count of matching runs over all runs.
7. WHEN every run matches its expected Disposition, THE CLI SHALL exit with code 0, and IF any run does not match, THEN THE CLI SHALL exit with code 3.
8. WHERE `--json` is given, THE CLI SHALL print the result list of `run_all` or `run_scenario` plus the summary counts, with every run containing the `assessment` dictionary from `opsmem.gateway.render.to_dict`.
9. FOR ALL runs of the default catalog, THE CLI SHALL report 13 runs over 9 Scenarios, each with a matching Disposition (the M4 result, reproduced), and THE `demo --json` result from the Demo_Bundle SHALL equal the M4 catalog result (`run_all` on the `fixtures/m1` files) in every scenario id, contract revision, expected and actual Disposition and `assessment` dictionary.
10. WHEN `demo --json` runs twice in separate processes, THE CLI SHALL produce byte-identical standard output.
11. THE `demo` Subcommand SHALL write no file in the repository and SHALL leave no temporary directory behind.
12. THE CLI SHALL print each Scenario statement verbatim from the Demo_Catalog, so that the stated limitation of the `familiar_harm` Scenario (the base contract and the familiarity check both pass a harmful state; only the refinement rejects it) appears in the output.

### Requirement 4: The `evaluate` subcommand

**User Story:** As a reviewer, I want to see the committed M3 and M4 results with their raw denominators from one command, without re-running any scoring, so that I can check what the demo claims rest on.

#### Acceptance Criteria

1. WHEN `evaluate` runs, THE CLI SHALL read only the Committed_Results files and SHALL NOT call any M3 or M4 predict or score code.
2. THE CLI SHALL print for the official M3 condition (`main`): the gate outcome, the experiment-valid flag, the incremental harm recall as numerator over denominator, the drift warning rate on no-harm states as numerator over denominator, the harm flags of `C_matched` and of `H0`, and the C-prime mismatches over checks.
3. THE CLI SHALL print the outcomes of the descriptive M3 conditions (`corrupt`, `sparse`), each labeled descriptive and not official.
4. THE CLI SHALL print the M4 replay per revision: permitted, unnecessary blocks, unnecessary reviews, rejected harmful, remaining misses and unflagged misses, as numerator over denominator, the number of states, the replay-valid flag and the note that the result covers four states and makes no claim of completeness.
5. THE CLI SHALL print each number exactly as stored, with no rounding other than the stored value, and SHALL show a zero denominator as `NA`.
6. THE CLI SHALL print the limitations line that the M4 refinement encodes the oracle's own law and tests the mechanism, not the discovery of an unknown failure mode.
7. IF a Committed_Results file is missing, unreadable, or lacks a field named in the field table, THEN THE CLI SHALL exit with code 4 without printing partial results.
8. IF `experiment_valid` is false in the M3 gate file or `valid` is false in the M4 scores file, THEN THE CLI SHALL print the stored invalid reasons by field table label and exit with code 3.
9. WHEN `evaluate` runs, THE CLI SHALL leave every file under `results/` byte-identical and SHALL create no file.
10. THE CLI SHALL print no text copied from a Committed_Results free-text field (the field table is the only source of labels).
11. WHERE `--json` is given, THE CLI SHALL print the same values as a JSON document under the keys `m3` and `m4`.

### Requirement 5: The `check` subcommand

**User Story:** As an operator, I want to assess one current-state file against a procedure version and a contract revision in a local store, so that I can see the contract verdict, the familiarity evidence with paths, and the advisory disposition.

#### Acceptance Criteria

1. WHEN `check --store DIR --state FILE --procedure-version PV --contract-revision N` runs, THE CLI SHALL open the Demo_Store read-only, build a request with `request_from_state`, assess it through `Gateway.assess` with the Stored_Contract_Record whose revision is N, and close the store.
2. THE CLI SHALL print the Gateway rendering (`render_text`) in text mode and `render.to_dict` in `--json` mode.
3. IF the state's `procedure_version_id` differs from `--procedure-version`, THEN THE CLI SHALL exit with code 2.
4. IF the store is missing or not a store, the state file is missing or malformed, the index is out of range, the procedure version is unknown, or no contract has revision N, THEN THE CLI SHALL exit with code 4.
5. WHEN the assessment carries an error, THE CLI SHALL print the REVIEW assessment with its error and exit with code 3.
6. THE `check` Subcommand SHALL NOT write to the store (the store counts SHALL be equal before and after) and SHALL NOT call `simulate_execution`.
7. FOR ALL six demo runs of the Scenarios `familiar_success`, `unfamiliar_harm`, `safe_unfamiliarity`, `missing_evidence` and `stale_evidence`, THE `check` output on the Demo_Store SHALL carry the same assessment dictionary as the `demo` output for the same state and revision.
8. WHERE `--index N` is given, THE CLI SHALL assess the state at that position in the state file, and otherwise the first state.

### Requirement 6: The `inspect` subcommand

**User Story:** As a reviewer, I want to see what the store knows about a procedure version, so that I can verify that closure, history and contracts come from Relate and not from hardcoded outcomes.

#### Acceptance Criteria

1. WHEN `inspect --store DIR --procedure-version PV` runs, THE CLI SHALL open the Demo_Store read-only and print the closure (property id, type, unit, explanation path), the per-property history statistics from `history_stats` (distinct executions, observations, range or number of seen values, excluded conflict counts) and the contract versions (id, revision, supersedes, content hash, predicate ids and the property ids each reads).
2. THE CLI SHALL print, for each contract version, the unread properties from `unread(pv, contract_version_id=...)`, and for a procedure version without contract the unread properties of `unread(pv)`.
3. THE CLI SHALL print, for each contract version, whether the stored hash equals the Recomputed_Hash (`hash_verified` true or false) and SHALL print false when recomputation raises.
4. IF the procedure version is unknown, THEN THE CLI SHALL exit with code 4.
5. THE CLI SHALL print no individual history observation values (counts, ranges and evidence counts only) and SHALL write nothing to the store.
6. THE CLI SHALL sort every list by a stable key so that repeated output is byte-identical.

### Requirement 7: The `seed` subcommand

**User Story:** As a reviewer, I want to build a local Relate store from the demo fixtures into a directory I choose, so that `check` and `inspect` run on real persistent Relate queries.

#### Acceptance Criteria

1. WHEN `seed --out PATH` runs, THE CLI SHALL create a new store at PATH, load the topology view, the history and the two contract revisions named in assumption A7 through the repository, close the store, and print the loaded counts (`counts()` of the repository) and the procedure version id.
2. IF PATH exists, THEN THE CLI SHALL exit with code 4 and leave PATH untouched.
3. THE CLI SHALL not delete, overwrite or move any file.
4. THE CLI SHALL read only the detector-visible files named in assumption A7 and apply the same `private` path refusal as the demo runner.
5. IF a file named in assumption A7 is missing, THEN THE CLI SHALL exit with code 4 and the message of Requirement 3.4, and SHALL create nothing at PATH, and IF the Demo_Bundle verification fails, THEN THE CLI SHALL exit with code 3 and create nothing at PATH.
6. WHEN the same `seed` runs into two different new paths, THE CLI SHALL print byte-identical output, because the path is not printed (Requirement 2.9).
7. THE Demo_Store SHALL be closed by the time the command ends, so that a following `check` or `inspect` by another process can open it (single owner at a time).

### Requirement 8: Claim discipline

**User Story:** As the Owner, I want every word the CLI prints to stay inside the ADR-007 narrowed claim, so that no output suggests safety, approval or authorization.

#### Acceptance Criteria

1. THE CLI source files SHALL contain none of the Forbidden_Wording (assembled from fragments in `render.py`, not duplicated in CLI files); THE CLI SHALL use `find_forbidden` from `opsmem.gateway.render` for its own scans.
2. FOR ALL Subcommands and for `--help`, THE output text and the JSON document SHALL contain no Forbidden_Wording, in the default catalog run and on the Demo_Store runs.
3. THE CLI SHALL check each of its fixed templates (help texts, labels, headings) for Forbidden_Wording at import time, as `render.py` does.
4. THE `evaluate` output SHALL state that the M3 result is the official gate outcome NARROW with the narrowed claim, and SHALL NOT state a general positive claim.
5. WHEN a Disposition is ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION, THE CLI output SHALL contain the sentence that a separate normal authorization is still required and that familiarity grants none (already produced by `render_text`).
6. THE CLI SHALL describe every `--help` text as advisory and SHALL not call any output a pass, a fail, an approval or a certification.

### Requirement 9: Fail-closed hash recompute in the simulated-execution recheck

**User Story:** As the Owner, I want the recheck to detect a contract record whose predicates were altered after assessment, so that a tampered record can never lead to a simulated run (ADR-008, item 2).

#### Acceptance Criteria

1. WHEN `Gateway.simulate_execution` rechecks an assessment, THE Gateway SHALL recompute the content hash of the active Stored_Contract_Record from its stored predicates, READS edges and provenance through `opsmem.contracts.io.from_record`, and SHALL compare the Recomputed_Hash with the stored hash and with the Snapshot hash.
2. IF `from_record` raises `ContractIntegrityError` for the active record (Recomputed_Hash differs from the stored hash, READS edges differ from the stored predicate text, or stored text is not parseable), THEN THE Gateway SHALL return status FAILED_CLOSED with changed field `contract_integrity` and SHALL NOT return SIMULATED_RAN.
3. IF `from_record` raises any other exception for the active record, THEN THE Gateway SHALL return status FAILED_CLOSED with changed field `recheck_error`.
4. WHEN the stored hash, the Recomputed_Hash and the Snapshot hash are equal and the other checks pass, THE Gateway SHALL return SIMULATED_RAN as before.
5. THE Recheck SHALL write nothing to the repository and SHALL keep the refusals of M4 (no authorization, non-test mode, non-eligible Disposition, assessment error, missing snapshot).
6. THE Property_9 test SHALL be rewritten so that its fake repository serves real Stored_Contract_Records built with `ContractRevision.build` and `opsmem.contracts.io.to_record` (hash-consistent, with real predicates and READS), and every mutation and assertion of the M4 property SHALL remain: unchanged state gives SIMULATED_RAN; a new revision, a closure change, a tampered hash, an unknown procedure version and an exception in each repository call each give FAILED_CLOSED with the expected changed-field set; nothing is written.
7. THE rewritten Property_9 SHALL add mutations that the M4 fakes could not express: predicate text changed with the stored hash kept (FAILED_CLOSED with `contract_integrity`), predicate text changed and the stored hash replaced by the Snapshot hash (FAILED_CLOSED with `contract_integrity`), READS edges changed (FAILED_CLOSED with `contract_integrity`), a stored predicate that is not JSON (FAILED_CLOSED with `contract_integrity`) and a provenance text with wrong keys (FAILED_CLOSED with `contract_integrity`).
8. THE rewritten Property_9 SHALL run at least 100 examples and SHALL pass against the fixed code and SHALL fail against the code of commit `cfbdb49` on the added mutations (negative check recorded in the report).
9. THE integration test SHALL tamper with a stored contract in a real Demo_Store copy (a Relate store written by `seed`) and show FAILED_CLOSED.

### Requirement 10: Small fail-closed fixes from the M4 review

**User Story:** As the Owner, I want non-finite numbers to fail closed everywhere, so that no value can produce an eligible disposition or a crash.

#### Acceptance Criteria

1. WHEN a request contains a non-finite observation value, THE Gateway SHALL return REVIEW with an error (as before) AND `render_text` and `render.to_dict` SHALL render the assessment with the request hash shown as `unavailable` instead of raising.
2. WHEN a Linear_Predicate sum is not finite, THE Contracts_Module SHALL return predicate state UNKNOWN with reason TYPE_MISMATCH and no computed value.
3. IF `combine` receives a value that is not a PredicateState member, THEN THE Contracts_Module SHALL raise ValueError.
4. THE changes of this requirement SHALL leave the M4 parity test (`tests/evaluation/test_m4_base_parity.py`, 2,400 states, 0 mismatches) and the M4 demo results unchanged.
5. THE report SHALL list findings 4, 5, 6, 7, 8, 9 and 12 of `results/m4/review_agy.md` as not addressed in M5.

### Requirement 11: Tests

**User Story:** As the Owner, I want the CLI and the fixes covered by deterministic tests, so that the M5 gate rests on evidence.

#### Acceptance Criteria

1. THE test suite SHALL include unit tests of each Subcommand's argument handling and exit codes (0, 2, 3, 4, 5) through `cli.main(argv)` with injected streams.
2. THE test suite SHALL include subprocess integration tests of `python -m opsmem` (`seed`, `inspect`, `check`, `evaluate`, `demo`) that check exit codes, the claim notice and the Forbidden_Wording scan on text and JSON output.
3. THE test suite SHALL include a subprocess test that runs `demo --json` twice and asserts byte-identical output, and a test that it reports 13 runs over 9 Scenarios, all matching.
4. THE test suite SHALL include a test that `evaluate` leaves a snapshot of file hashes of `results/` unchanged and imports no `opsmem.evaluation` module (checked in a subprocess through `sys.modules`).
5. THE test suite SHALL include a static test that scans `src/opsmem/cli` for forbidden imports and private markers, with negative self-tests, and a source scan for Forbidden_Wording.
6. THE test suite SHALL include a missing-prerequisite test for `demo` and `seed` (a copy of the repository layout with a missing bundle or catalog file gives exit 4 and creates nothing) and the bundle tests of Requirement 13.
7. THE test suite SHALL include Hypothesis property tests (at least 100 examples each) for: JSON output determinism and round trip (parse then dump gives identical bytes), the rewritten Property_9, and the non-finite handling of Requirement 10.
8. THE test suite SHALL run the full existing suite unmodified except for `tests/unit/test_m4_prop_execution.py`, and the full suite SHALL pass at each checkpoint.
9. THE test files SHALL use unique basenames prefixed `test_m5_`.

### Requirement 12: Evidence, review, report and stop

**User Story:** As the Owner, I want raw evidence, an independent read-only review and a report, so that I can decide the M5 gate.

#### Acceptance Criteria

1. THE M5 work SHALL save raw command outputs, exit codes and elapsed times under `results/m5/`, with an `EVIDENCE_INDEX.md`.
2. THE M5 work SHALL run an Antigravity read-only review (`agy -p ... --mode plan --print-timeout 1500s --output-format json`) after the final full suite and SHALL record the findings and their dispositions in `results/m5/review_agy.md`, and no production code SHALL change after the review without a rerun of the affected tests.
3. THE M5_Report SHALL contain: status and advisory recommendation; environment; commands, exit codes and elapsed times; files created or changed; test counts; the demo run result (13 runs, 9 Scenarios); the `evaluate` output; the Property_9 rewrite and its negative check; the Demo_Bundle (file list, sizes, committed size, manifest hash) and the clean-clone check result; the list of deferred review findings; deviations with date, reason and impact (including that the bundle copies detector-visible `fixtures/m1` files and that `fixtures/m4/demo/scenarios.json` keeps its `fixtures/m1/` paths); limitations (the bundle is a copy and is verified against `fixtures/m1` only where `fixtures/m1` exists, and the oracle-law limitation of M4); wall-clock time against the estimate.
4. THE M5 work SHALL add one line to `docs/JOURNAL.md` and commit by specific paths only (no `git add -A`, `.review_tmp` never staged), with separate commands for add, commit and push.
5. THE M5 work SHALL open a pull request from `feature/m5-cli` to `dev` and stop; THE M5 gate and the M6 start belong to the Owner.
6. THE M5_Report SHALL keep all wording inside the ADR-007 narrowed claim.
7. THE M5 work SHALL run a clean-clone acceptance check (assumption A17) and save the commands, exit codes and outputs under `results/m5/clean_clone/`, and `python -m opsmem demo` in the clone SHALL exit with code 0 and report 13 matching runs over 9 Scenarios.
8. THE M5 work SHALL replace the hostname of the Owner's machine by `<redacted>` in every committed file, and a test or check SHALL find no occurrence in the files that M5 commits.

### Requirement 13: Self-contained demo bundle

**User Story:** As a reviewer, I want `demo`, `seed`, `check` and `inspect` to run on a clean clone after installing the requirements only, so that I can reproduce the demo without generating the frozen `fixtures/m1` data.

#### Acceptance Criteria

1. THE Demo_Bundle SHALL contain exactly the six files named by the Demo_Catalog under `fixtures/m1/` (topology view 2, history of procedure 1, sparse history of procedure 1, and the `cx03` evaluation state, `cx03` history and `cx07` topology), each a byte-identical copy of its `fixtures/m1` source, plus the Bundle_Manifest with name, SHA-256, size and source path for each file.
2. THE Demo_Bundle SHALL contain no file from `fixtures/m1/private`, no label file, `id_map`, `cx_map` or `expectation.json`, and no state of the holdout `cx02`, and a static test SHALL fail when the bundle directory holds any file outside the Bundle_Manifest list, any path with a component named `private` or `cx02`, or any file name or content marker from the private marker list of the M4 isolation test.
3. WHEN a Subcommand needs a bundle file, THE CLI SHALL verify the SHA-256 of every Demo_Bundle file against the Bundle_Manifest before it reads any of them, and IF a hash differs or an unlisted file is present, THEN THE CLI SHALL exit with code 3 (Requirement 2.13).
4. THE CLI and the demo runner SHALL resolve bundle files only inside `fixtures/m5/demo_bundle` and SHALL keep refusing any path with a component named `private`.
5. WHERE `fixtures/m1` exists on the machine, THE test suite SHALL check that each Demo_Bundle file is byte-identical to its source in `fixtures/m1` and that the build script reproduces the manifest, and WHERE `fixtures/m1` is absent, THE test SHALL skip with the stated reason `fixtures/m1 not present (clean clone)` so that a clean clone passes.
6. THE build script SHALL reside in `src/opsmem/evaluation/demo_bundle.py`, SHALL read `fixtures/m1` only for the six catalog paths, SHALL write only inside `fixtures/m5/demo_bundle` and SHALL refuse to overwrite an existing bundle without an explicit `--allow-overwrite` option.
7. THE test suite SHALL include a test that `demo --json` from the Demo_Bundle equals the M4 expectations: 9 Scenarios, 13 runs, the expected and actual Dispositions recorded in `fixtures/m4/demo/scenarios.json`, all matching.
8. THE test suite SHALL include a test that a bundle file modified by one byte makes `demo` and `seed` exit with code 3 and create nothing.
9. WHEN `git ls-files fixtures/m5/demo_bundle` lists the bundle, THE bundle SHALL be tracked (not ignored), and THE report SHALL state its committed size in bytes.
10. THE `.gitignore` rule for `fixtures/m1/` and the files under `fixtures/m1` SHALL remain unchanged.
