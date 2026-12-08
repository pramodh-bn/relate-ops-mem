# Requirements Document

## Introduction

Milestone M3 of OpsMem runs the preregistered evaluation exactly as frozen in `docs/PREREG.md` (frozen at `6e8a5b9`) and `docs/EXPERIMENT_PROTOCOL.md`, under ADR-006. It adds the evaluation-side package `src/opsmem/evaluation` and the command `python -m opsmem.evaluation predict|score`. It compares six Arms (A, B, C_full, C_matched, C-prime, H0) over the 2,400 Primary_Evaluation_Set states of 12 Topologies, in three Conditions (main, corrupt, sparse). A strict two-phase pipeline prevents label leakage: the Predict_Phase writes predictions from detector-visible files only, hashes them, and the predictions are committed to git before the Score_Phase reads any private label. The Score_Phase verifies the hash, joins the Oracle labels, computes every metric with raw numerators and denominators (nulls included), and applies the frozen gate.

OpsMem remains advisory procedure-specific familiarity. It is not safety certification and not authorization. The experiment is synthetic mechanism validation. No statistical significance or generalization claim is made.

Out of scope: any change to a threshold, distribution, seed, detector rule, fixture, PREREG or EXPERIMENT_PROTOCOL; the contracts gateway and refinement (M4); the UI; holdout and counterexample evaluation; real infrastructure; paid services. The Owner decides the M3 result gate; work stops after the report.

### Assumptions (open points resolved in favor of the frozen documents)

- A1. Conditions. `main` = clean Topology_View plus full history. `corrupt` = Corrupted_Observed_Graph view plus full history. `sparse` = clean view plus the n = 10 sparse history. All Arms run in all Conditions over the identical 2,400 states. The official gate outcome is computed on `main`, pooled over procedures, Topologies and Regimes. Gate-style outcomes for `corrupt` and `sparse` use the same decision function and are labeled descriptive; they are not the official outcome. The PREREG gives one gate and does not say which Condition feeds it; this is the most faithful reading, and the report flags it for the Owner.
- A2. Contract verdict. One Contract_Verdict per state, from the target component's three contract-input observations (`<target_component_id>-availability`, `-maintenance`, `-permission`; ids are readable by design, PREREG section 14). Freshness is not applied to the contract verdict because PREREG 11.1 does not mention it. All Arms share the verdict, so "contract-VALID" means the same case set in every Arm.
- A3. Arm A produces a Contract_Verdict only. It has no familiarity output, so its incremental harm recall numerator is 0 by definition. A is reported by verdict counts against labels (INVALID, UNKNOWN, VALID).
- A4. Arm B scope = every property id in the Topology_View `property_ownership` list, evaluated against the full (or sparse) history of the exact Procedure_Version. B does not use graph edges, so its results do not depend on the view; the report shows B in all Conditions as a consistency check.
- A5. Arm C_full runs the existing `FamiliarityDetector.check` unchanged. Contract-input properties of the target lie in the closure by graph structure and receive the same uniform rule; they are not excluded (no selection by unit, type or ownership).
- A6. Arm C_matched and Arm H0 use the scope `matched_properties` returned by the existing `match_h0_history` for one Matching_Direction (target procedure, foreign procedure). The closure ids passed to the matching function are the Relate closure ids of the target Procedure_Version in the Condition's view. C_matched uses the matched own-procedure executions. H0 uses the matched foreign-procedure executions, relabeled to the target Procedure_Version id on the evaluation side only. Both are loaded into separate Relate stores built from derived history documents that keep, for each Execution, only the observations of the properties for which that Execution was matched.
- A7. Arm C-prime computes the closure with an independent pure-Python adjacency walk over the same view, then applies the detector's own statistics query and rules through public APIs. The equality check compares the complete serialized result per state. Statistics are produced by Relate in both C_full and C-prime, so statistics equality follows from property-set equality plus identical queries; an independent Python recomputation of statistics is out of scope.
- A8. Harmful means the Oracle outcome is not SUCCESS; safe means SUCCESS. Regime (history or drift) comes from the private label file, not from the state index.
- A9. "Harmful familiar misses" means harmful contract-VALID cases whose summary status is FAMILIAR. The report also gives the harmful contract-VALID cases without a novelty flag and splits them into uncertainty-only and neither.
- A10. "Abstentions" are contract-VALID cases with the uncertainty flag. The report also gives the share over all cases.
- A11. H0 coverage is comparable when, for every Topology and both Matching_Directions in the Condition, the matching coverage is not None and the matched property set is non-empty. Otherwise the gate is INCONCLUSIVE. Matching coverage is a label-free quantity; this rule is fixed before any label is read.
- A12. A required denominator is zero for the gate when the pooled `main` count of harmful contract-VALID cases is 0, or the pooled `main` count of safe contract-VALID Drift_State cases is 0. A zero denominator in a smaller cell (seed, procedure or regime) gives NA for that cell and does not change the gate.
- A13. Experiment invalid means one of: the prediction hash check failed; the predicted state ids differ from the label state ids for any Arm and Condition; a label is missing, duplicated or has an unknown outcome; the Primary_Evaluation_Set does not hold 2,400 states.
- A14. Ratios use integer arithmetic for gate comparisons: recall below 50 percent means 2 x numerator < denominator; a warning rate above 50 percent means 2 x numerator > denominator.
- A15. Predictions are stored as gzip-compressed canonical JSON Lines with a fixed gzip header time of 0, so the bytes are reproducible. Constant per-property data (paths, evidence ids, type, unit) is stored once per file and restored by an exact inverse.
- A16. A read-through memoizing wrapper around the repository (same inputs, same outputs, read-only stores) is allowed on the evaluation side to bound run time. It changes no result and is covered by an equality test.
- A17. The Score_Phase requires that the Prediction_Manifest and the prediction files are committed in git, and records that commit id. A test-only flag disables the git check for temporary directories.
- A18. Oracle-relative H0 coverage = matched properties that are among the four oracle-relevant properties of the target (load, capacity, temperature, component version, via the private mapping and the private id map) divided by 4. It is computed only in the Score_Phase.
- A19. Detector configuration is the frozen default (n_min 20, freshness 60 simulated seconds) and is recorded in the Prediction_Manifest.

## Glossary

- **Evaluation_Package**: The Python package `src/opsmem/evaluation` and its CLI.
- **Predict_Phase**: Phase 1. The code path of `python -m opsmem.evaluation predict`.
- **Score_Phase**: Phase 2. The code path of `python -m opsmem.evaluation score`.
- **Detector_Visible_File**: A file under `fixtures/m1/<topology_id>/` that is not under `fixtures/m1/private/`: `topology_view_1.json`, `topology_view_2.json`, `history_procedure_N.json`, `history_procedure_N_sparse.json` and `evaluation.json`.
- **Private_File**: A file under `fixtures/m1/private/`.
- **Clean_View_Lookup**: The single documented function that reads `private/<topology_id>/corruption.json` and returns only the value of `clean_view_file`.
- **Primary_Evaluation_Set**: The 2,400 states (12 Topologies x 2 procedures x 100 states).
- **Arm**: One of A, B, C_full, C_matched, C-prime, H0.
- **Condition**: One of `main`, `corrupt`, `sparse` (assumption A1).
- **Contract_Verdict**: VALID, INVALID or UNKNOWN, from the Contract_Verdict_Rule.
- **Contract_Verdict_Rule**: PREREG 11.1. VALID when availability is true, maintenance is false and permission is true; a known violated predicate gives INVALID; otherwise missing evidence gives UNKNOWN.
- **Scoped_Check**: The new detector method `check_in_scope` that applies the existing rule to an explicit property-id scope.
- **Scope**: The set of property ids a Detector_Run evaluates.
- **Detector_Run**: One call of `check` or `check_in_scope` for one state in one Arm and Condition.
- **Prediction_Row**: One JSON record per state, Arm and Condition with the Contract_Verdict, summary, flags, per-property results and scope.
- **Prediction_File**: A gzip JSON Lines file under `results/m3/predictions/` holding Prediction_Rows for one Condition, Topology, Arm and procedure.
- **Prediction_Manifest**: `results/m3/predictions_manifest.json`, listing every Prediction_File with its SHA-256, row counts, detector version, configuration and input file hashes.
- **Predictions_Hash**: SHA-256 over the canonical JSON of the sorted list of (relative path, file SHA-256) pairs.
- **Label_File**: `private/<topology_id>/labels.json`.
- **Harmful_Case**: A state whose Oracle outcome is not SUCCESS.
- **Safe_Case**: A state whose Oracle outcome is SUCCESS.
- **Valid_Case**: A state whose Contract_Verdict is VALID.
- **Regime**: `history` or `drift`, taken from the Label_File.
- **Novelty_Flag**: At least one property is UNFAMILIAR (detector definition).
- **Uncertainty_Flag**: At least one property is UNKNOWN or INSUFFICIENT.
- **Review_Burden**: The count of Valid_Cases with the Novelty_Flag or the Uncertainty_Flag, each case counted once.
- **Metric_Cell**: One reported metric for one Arm, Condition, grouping (seed, procedure, Regime, pooled), with numerator, denominator and value or NA.
- **NA**: The value of a ratio whose denominator is zero.
- **Gate**: The frozen decision function of PREREG section 12 with outcomes INCONCLUSIVE, STOP, NARROW, GO.
- **Matching_Direction**: One (target procedure, foreign procedure) pair of the existing H0 matching.
- **Matching_Coverage**: Matched properties divided by the size of the target's observed closure (`h0.py`).
- **C_Prime_Check**: The exact-equality comparison of a C_full result and a C-prime result for the same state.
- **Detector_Guard**: The static test `tests/unit/test_detector_isolation.py`.
- **M3_Report**: `docs/M3_REPORT.md`.

## Requirements

### Requirement 1: Package boundaries and isolation

**User Story:** As the Owner, I want the evaluation code separated from the detector and the simulator, so that the detector stays independent of labels and evaluation.

#### Acceptance Criteria

1. THE Evaluation_Package SHALL reside in `src/opsmem/evaluation`.
2. THE Evaluation_Package SHALL import only the standard library, `opsmem.detector`, `opsmem.repository`, `opsmem.fixtures.h0`, `opsmem.fixtures.canonical_json` and its own modules.
3. THE Detector_Guard SHALL pass without any edit to its forbidden-module list, allowlist or markers.
4. THE Predict_Phase modules SHALL import no module that opens a Label_File, an `id_map.json` or a `true_topology.json`.
5. WHEN the static scan of the Predict_Phase modules runs, THE scan SHALL find no occurrence of the strings `labels.json`, `id_map` or `true_topology`.
6. THE Evaluation_Package SHALL leave `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `src/opsmem/simulator`, `src/opsmem/domain`, `src/opsmem/fixtures` and `fixtures/m1` byte-identical to commit `6e8a5b9`.

### Requirement 2: Scoped detector method

**User Story:** As the evaluator, I want to run the detector on an explicit property scope, so that Arms B and C_matched apply the identical rule to a different scope.

#### Acceptance Criteria

1. THE Familiarity_Detector SHALL provide a method `check_in_scope(request, property_ids, *, closure_paths=False)` that returns a `DetectionResult`.
2. WHEN `check_in_scope` is called, THE Familiarity_Detector SHALL decide each property in the scope with the same `decide_property`, `summarize` and `summary_reason` functions and the same configuration that `check` uses.
3. WHEN `closure_paths` is false, THE Familiarity_Detector SHALL give each scoped property an empty Explanation_Path.
4. WHEN `closure_paths` is true, THE Familiarity_Detector SHALL give each scoped property its closure Explanation_Path.
5. IF a scoped property id is unknown to the repository, THEN THE Familiarity_Detector SHALL raise `UnknownIdError` naming the id.
6. IF `closure_paths` is true and a scoped property id is not in the closure of the Procedure_Version, THEN THE Familiarity_Detector SHALL raise `ValueError` naming the id.
7. IF the scope is empty, THEN THE Familiarity_Detector SHALL return the same result as an empty closure: UNKNOWN with reason `EMPTY_CLOSURE`.
8. IF the Procedure_Version is unknown, THEN THE Familiarity_Detector SHALL return UNKNOWN with reason `UNKNOWN_PROCEDURE_VERSION`.
9. THE Familiarity_Detector SHALL leave `check`, `rules.py`, `config.py` and `types.py` unchanged, so that every existing M2 test passes without modification.
10. THE M3_Report SHALL document the new method as a minimal addition that is not a selection by unit, type or ownership.

### Requirement 3: Contract verdict (Arm A)

**User Story:** As the evaluator, I want the preregistered contract verdict implemented as evaluation code, so that Arm A and the contract-VALID denominators follow PREREG 11.1.

#### Acceptance Criteria

1. WHEN availability is true, maintenance is false and permission is true, each from exactly one unmasked non-null boolean observation, THE Evaluation_Package SHALL return VALID.
2. WHEN any predicate has a known value that violates the rule (availability false, maintenance true or permission false), THE Evaluation_Package SHALL return INVALID, regardless of other predicates being missing.
3. WHEN no predicate is known violated and any predicate observation is missing, masked, null, non-boolean or ambiguous, THE Evaluation_Package SHALL return UNKNOWN.
4. THE Evaluation_Package SHALL read the target component id from the Topology_View `procedure_targets` and select the contract inputs by the id pattern `<target_component_id>-<name>`.
5. THE Evaluation_Package SHALL record per predicate one of `true`, `false`, `null`, `masked`, `absent` or `ambiguous` in each Prediction_Row.
6. THE Evaluation_Package SHALL compute the Contract_Verdict once per state and reuse it in every Arm.

### Requirement 4: Arms B and C_full

**User Story:** As the evaluator, I want Arm B (A plus all observed inventory) and Arm C_full (A plus the Relate closure), so that the value of graph scope can be compared on identical states.

#### Acceptance Criteria

1. WHEN Arm B runs, THE Evaluation_Package SHALL call `check_in_scope` with every property id of the Topology_View `property_ownership` list and `closure_paths` false, against the history of the exact Procedure_Version.
2. WHEN Arm C_full runs, THE Evaluation_Package SHALL call `check` unchanged against the history of the exact Procedure_Version.
3. THE Evaluation_Package SHALL run Arm B and Arm C_full on the same Relate store for one Condition, Topology and view.
4. THE Evaluation_Package SHALL include the Contract_Verdict in every Prediction_Row of Arms B and C_full.

### Requirement 5: Arms C_matched and H0

**User Story:** As the evaluator, I want C_matched and H0 evaluated on identical cases and identical property scope, so that the comparison isolates which history is used.

#### Acceptance Criteria

1. WHEN the Predict_Phase prepares a Condition and Topology, THE Evaluation_Package SHALL call the existing `match_h0_history` once per Matching_Direction, with the target history, the foreign history and the Relate closure property ids of the target Procedure_Version.
2. THE Evaluation_Package SHALL build the derived own-history document and the derived foreign-history document from the matched execution ids per property, keeping for each Execution only the observations of properties for which it was matched.
3. THE Evaluation_Package SHALL relabel the Execution `procedure_version_id` of the derived foreign-history document to the target Procedure_Version id.
4. WHEN Arm C_matched runs, THE Evaluation_Package SHALL call `check_in_scope` with the matched properties and `closure_paths` true against a store holding the derived own-history document.
5. WHEN Arm H0 runs, THE Evaluation_Package SHALL call `check_in_scope` with the same matched properties and `closure_paths` true against a store holding the derived foreign-history document.
6. THE Evaluation_Package SHALL run C_matched and H0 on the same states, with the same scope and the same detector configuration.
7. THE Evaluation_Package SHALL record per Condition, Topology and Matching_Direction the Matching_Coverage, the matched properties, the shared properties and the matched count n per property.
8. IF the matched property set is empty, THEN THE Evaluation_Package SHALL write Prediction_Rows with UNKNOWN and reason `EMPTY_CLOSURE` and record the coverage as given by the matching function.

### Requirement 6: C-prime

**User Story:** As the Owner, I want an independent adjacency closure checked against the Relate closure on every state, so that a closure error blocks interpretation.

#### Acceptance Criteria

1. THE Evaluation_Package SHALL compute the C-prime closure from the view's observed edges with a pure-Python adjacency walk that does not call Relate and does not call any closure function of the repository.
2. THE Evaluation_Package SHALL apply the tie-break of M2 assumption A11 (shortest by edge count, then the lexicographically smallest node-id list) to C-prime paths.
3. WHEN Arm C-prime runs, THE Evaluation_Package SHALL build one `ClosureEntry` per closure property from the C-prime closure and apply the repository statistics query and the detector rules to those entries with the same configuration as C_full.
4. WHEN the Predict_Phase finishes a state, THE Evaluation_Package SHALL compare the full serialized C_full result and the C-prime result and record equal or mismatch with the differing field names.
5. THE Prediction_Manifest SHALL list the count of C_Prime_Checks and the count of mismatches per Condition.
6. IF any C_Prime_Check mismatches, THEN THE Gate SHALL be INCONCLUSIVE.

### Requirement 7: Conditions and view identification

**User Story:** As the evaluator, I want the corruption and sparse Conditions run exactly as preregistered, so that robustness to a corrupted graph and to sparse history is measured on the same states.

#### Acceptance Criteria

1. THE Predict_Phase SHALL run every Arm in the Conditions `main`, `corrupt` and `sparse` over the identical states of each `evaluation.json`.
2. THE Predict_Phase SHALL call the Clean_View_Lookup once per Topology and use the other `topology_view_N.json` file as the corrupted view.
3. THE Clean_View_Lookup SHALL return only the string value of `clean_view_file` and verify that it names `topology_view_1.json` or `topology_view_2.json`.
4. THE Clean_View_Lookup SHALL discard every other field of `corruption.json` without storing or using it.
5. WHEN Condition is `corrupt`, THE Predict_Phase SHALL load the corrupted view into the store and leave the history files unchanged.
6. WHEN Condition is `sparse`, THE Predict_Phase SHALL load the clean view and the sparse history files `history_procedure_N_sparse.json`.
7. IF `corruption.json` is missing or `clean_view_file` has an unexpected value, THEN THE Predict_Phase SHALL stop with a message naming the Topology and write no Prediction_File for it.

### Requirement 8: Predict phase output and label isolation

**User Story:** As the Owner, I want the prediction phase to read only detector-visible data, so that no label can influence a prediction.

#### Acceptance Criteria

1. THE Predict_Phase SHALL open only Detector_Visible_Files and the Clean_View_Lookup file `corruption.json` of each Topology.
2. THE Predict_Phase SHALL write one Prediction_Row per state, Arm and Condition with the fields: state id, Topology id, procedure id, Procedure_Version id, Condition, Arm, Contract_Verdict with per-predicate values, summary status, summary reason, Novelty_Flag, Uncertainty_Flag, scope size, and the full per-property results.
3. THE Predict_Phase SHALL keep for each property the status, reason, n, lower, upper, seen set, evidence ids, path nodes and path relationships, either in the row or in the file's constant context from which an exact inverse restores the full record.
4. THE Predict_Phase SHALL write per Condition, Topology and Matching_Direction a record with Matching_Coverage, matched properties, shared properties and matched counts.
5. THE Predict_Phase SHALL write all outputs under `results/m3/predictions/` in canonical JSON with sorted keys and stable ordering.
6. IF a Detector_Run raises an error, THEN THE Predict_Phase SHALL stop and report the Topology, Condition, Arm and state id, and SHALL leave previously written files untouched.
7. THE Predict_Phase SHALL leave `results/m3/predictions/` unmodified when invoked with a Topology list that includes an unknown Topology id and SHALL exit with a usage error.

### Requirement 9: Prediction manifest and commit before scoring

**User Story:** As the Owner, I want the predictions hashed and committed before any label is read, so that the pre-label state of the evaluation is auditable.

#### Acceptance Criteria

1. WHEN the Predict_Phase completes, THE Predict_Phase SHALL write `results/m3/predictions_manifest.json` listing each Prediction_File with its relative path, SHA-256, row count and byte size.
2. THE Prediction_Manifest SHALL record the Predictions_Hash, the detector version, the detector configuration, the SHA-256 of each Detector_Visible_File read, the SHA-256 of each `corruption.json` file read, the Python and relate-db versions, the git HEAD commit and the working-tree-clean flag of `src/`.
3. THE Prediction_Manifest SHALL record the Clean_View_Lookup results per Topology, the C_Prime_Check counts and the H0 coverage records.
4. THE Prediction_Manifest SHALL contain no label, Oracle outcome, Regime from a Label_File or any field derived from a Private_File other than `clean_view_file`.
5. THE tasks plan SHALL include a task that commits `results/m3/predictions/` and `results/m3/predictions_manifest.json` to git before the Score_Phase is run for the first time.
6. THE Predict_Phase SHALL write each Prediction_File only when the same bytes do not already exist or when `--force` is given, and SHALL report the number of files written.

### Requirement 10: Score phase preconditions

**User Story:** As the Owner, I want scoring to refuse to run on unverified or uncommitted predictions, so that the join cannot happen after any prediction changed.

#### Acceptance Criteria

1. WHEN the Score_Phase starts, THE Score_Phase SHALL recompute the SHA-256 of every file listed in the Prediction_Manifest and the Predictions_Hash before opening any Label_File.
2. IF any recomputed hash differs, or a listed file is missing, or an unlisted Prediction_File exists, THEN THE Score_Phase SHALL exit with a non-zero code, name the first mismatch, and open no Label_File.
3. WHEN the git check is enabled, THE Score_Phase SHALL verify that the Prediction_Manifest and every Prediction_File are tracked and unchanged relative to HEAD, and SHALL record the HEAD commit id.
4. IF the git check fails, THEN THE Score_Phase SHALL exit with a non-zero code and open no Label_File.
5. WHEN the preconditions pass, THE Score_Phase SHALL read each Label_File, `id_map.json` and `true_topology.json` of the selected Topologies and no other Private_File.
6. THE Score_Phase SHALL write its outputs under `results/m3/scores/` and SHALL never modify any file under `results/m3/predictions/` or the Prediction_Manifest.

### Requirement 11: Metrics with raw numerators and denominators

**User Story:** As the Owner, I want every preregistered metric reported with raw counts per seed, regime, procedure and pooled, so that nulls and small denominators stay visible.

#### Acceptance Criteria

1. THE Score_Phase SHALL join Prediction_Rows to labels by state id and compute per Arm, Condition and grouping (Topology seed, procedure, Regime, pooled over each) the case counts by Contract_Verdict and by Harmful_Case or Safe_Case.
2. THE Score_Phase SHALL compute incremental harm recall as the count of Harmful_Cases that are Valid_Cases with the Novelty_Flag, divided by the count of Harmful_Cases that are Valid_Cases.
3. THE Score_Phase SHALL compute the safe drift warning rate as the count of Safe_Cases that are Valid_Cases in the drift Regime with the Novelty_Flag, divided by the count of Safe_Cases that are Valid_Cases in the drift Regime.
4. THE Score_Phase SHALL report harmful familiar misses, safe unfamiliar warnings, abstentions, the Novelty_Flag count, the Uncertainty_Flag count and the overlap counts (both, novelty only, uncertainty only, neither).
5. THE Score_Phase SHALL compute Review_Burden as the union of Novelty_Flag and Uncertainty_Flag over Valid_Cases, counting each case once.
6. THE Score_Phase SHALL report the count of Harmful_Cases and Safe_Cases by Contract_Verdict for every Arm, so that Arm A catches only INVALID and UNKNOWN stays separate.
7. WHEN a required denominator is zero, THE Score_Phase SHALL report the Metric_Cell as NA with numerator and denominator, and SHALL NOT report zero or one.
8. THE Score_Phase SHALL compute each pooled ratio from summed numerators and denominators, not from averaging per-cell ratios.
9. THE Score_Phase SHALL write every Metric_Cell with its numerator and denominator to `results/m3/scores/metrics.json` and the same cells to CSV and Markdown tables.
10. THE Score_Phase SHALL report the safe-warning metric for the history Regime as a secondary figure with its own denominator.

### Requirement 12: H0 coverage and C versus H0

**User Story:** As the Owner, I want the C_matched versus H0 comparison on identical cases and scope with coverage in both directions, so that a tie or incomparable coverage is not read as a win.

#### Acceptance Criteria

1. THE Score_Phase SHALL report, per Condition and Topology, the Matching_Coverage for both Matching_Directions and their pooled mean with raw matched and closure counts.
2. THE Score_Phase SHALL report the Oracle-relative coverage per Matching_Direction as defined in assumption A18.
3. THE Score_Phase SHALL report for C_matched and H0 the count of Harmful_Cases that are Valid_Cases with the Novelty_Flag, plus the counts flagged by both, only C_matched and only H0, on identical cases.
4. THE Score_Phase SHALL report for C_matched and H0 the safe warnings, abstentions and Review_Burden on identical cases and identical scope.
5. WHEN the harm-flag counts of C_matched and H0 are equal, THE Score_Phase SHALL report the result as a tie that does not establish C_matched as superior.
6. THE Score_Phase SHALL report the coverage comparability decision of assumption A11 with the Topologies and directions that failed it.

### Requirement 13: Frozen gate

**User Story:** As the Owner, I want the gate applied exactly as frozen, so that the outcome is mechanical and advisory.

#### Acceptance Criteria

1. THE Gate SHALL evaluate its rules in this order: INCONCLUSIVE, STOP, NARROW, GO.
2. IF the experiment is invalid (assumption A13), or any C_Prime_Check mismatches, or a required denominator is zero (assumption A12), or H0 coverage is incomparable (assumption A11), THEN THE Gate SHALL be INCONCLUSIVE and list every triggering reason.
3. IF the Gate is not INCONCLUSIVE and incremental harm recall is below 50 percent, or C_matched does not exceed H0 in harm flags, THEN THE Gate SHALL be STOP.
4. IF the Gate is neither INCONCLUSIVE nor STOP and the safe drift warning rate exceeds 50 percent, THEN THE Gate SHALL be NARROW.
5. IF no earlier rule applies, THEN THE Gate SHALL be GO for demo.
6. THE Gate SHALL use the thresholds 50 percent and 50 percent and the integer comparisons of assumption A14, and no other threshold.
7. THE Gate SHALL take incremental harm recall from Arm C_full on the `main` Condition pooled, the harm-flag comparison from C_matched and H0 on `main` pooled, and the safe drift warning rate from Arm C_full on `main` pooled.
8. THE Score_Phase SHALL write `results/m3/scores/gate.json` with the outcome, every input count, every triggering reason and the labels "advisory" and "exploratory, no significance claim".
9. THE Score_Phase SHALL report the same decision function applied to the `corrupt` and `sparse` Conditions as descriptive results.

### Requirement 14: Command line

**User Story:** As the operator, I want one command with two phases, so that I can run prediction and scoring separately.

#### Acceptance Criteria

1. THE Evaluation_Package SHALL provide `python -m opsmem.evaluation predict` and `python -m opsmem.evaluation score`.
2. WHEN `predict` runs, THE Evaluation_Package SHALL accept `--fixtures`, `--out`, `--work-dir`, `--topologies` and `--force`.
3. WHEN `score` runs, THE Evaluation_Package SHALL accept `--fixtures`, `--predictions`, `--out`, `--topologies` and `--no-git-check`.
4. THE Evaluation_Package SHALL exit with code 0 on success, 2 on a usage error, 3 on an integrity failure (hash or git check) and 4 on a detector or fixture error.
5. THE Evaluation_Package SHALL print the elapsed time and the counts of files and rows written or read.
6. IF an unknown subcommand is given, THEN THE Evaluation_Package SHALL print the usage and exit with code 2.

### Requirement 15: Determinism and discipline after labels

**User Story:** As the Owner, I want reproducible outputs and no silent re-runs after labels are seen, so that the result is auditable.

#### Acceptance Criteria

1. WHEN the Predict_Phase runs twice on the same inputs, THE Predict_Phase SHALL produce byte-identical Prediction_Files and the same Predictions_Hash.
2. WHEN the Score_Phase runs twice on the same inputs, THE Score_Phase SHALL produce byte-identical outputs except a recorded timestamp field.
3. THE Evaluation_Package SHALL change no threshold, seed, distribution or detector rule.
4. IF a defect in the Evaluation_Package is found after the Score_Phase has read labels, THEN THE M3_Report SHALL record it as an exploratory deviation with date, reason and impact and SHALL report the results before and after the fix side by side.
5. THE Evaluation_Package SHALL exclude holdout and counterexample fixtures from every Arm and every metric.
6. THE M3_Report SHALL state that holdout labels were not read.

### Requirement 16: Tests

**User Story:** As the implementer, I want automated tests for metrics, the pipeline and isolation, so that the evaluation can be trusted before labels are joined.

#### Acceptance Criteria

1. THE test suite SHALL include unit tests of the metrics on hand-built cases, including zero denominators giving NA, the union Review_Burden and the overlap counts.
2. THE test suite SHALL include unit tests of the Gate precedence, including each boundary at exactly 50 percent, a tie in harm flags, and INCONCLUSIVE winning over STOP.
3. THE test suite SHALL include unit tests of the Contract_Verdict_Rule for every combination class of true, false, masked, absent and ambiguous predicates.
4. THE test suite SHALL include a pipeline test on a small subset of one Topology in temporary directories that runs `predict`, then `score`, and checks hand-computed counts.
5. THE test suite SHALL include an isolation test in which `open`, `Path.open`, `Path.read_text` and `Path.read_bytes` are patched to fail on `labels.json`, `id_map.json` and `true_topology.json`, and SHALL assert that `predict` completes and opened no `corruption.json` outside the Clean_View_Lookup.
6. THE test suite SHALL include a test that `score` exits with code 3 and opens no Label_File when one Prediction_File byte is changed.
7. THE test suite SHALL include a test that `check_in_scope` equals the corresponding `check` property results for the same scope, and that the memoizing wrapper returns identical results to the unwrapped repository.
8. THE test suite SHALL include property-based tests for the correctness properties of the design with at least 100 examples each.
9. WHEN the full test suite runs, THE test suite SHALL pass with the M2 tests unmodified.

### Requirement 17: Report and stop

**User Story:** As the Owner, I want a complete, honest M3 report and a hard stop, so that I can take the M3 result decision.

#### Acceptance Criteria

1. THE M3_Report SHALL contain the results tables with raw numerators and denominators, nulls included, per Arm, Condition, seed, procedure, Regime and pooled.
2. THE M3_Report SHALL contain the gate outcome with its inputs and triggering reasons, the C-prime result, the H0 coverage in both directions and the C_matched versus H0 comparison.
3. THE M3_Report SHALL contain the commands run, exit codes, elapsed times, the predictions commit id and the score commit state, with raw output saved under `results/m3/`.
4. THE M3_Report SHALL list deviations as exploratory with date, reason and impact, including assumptions A1 to A19 that go beyond the frozen text.
5. THE M3_Report SHALL list limitations: synthetic data only, no significance or generalization claim, the residual metadata leak of PREREG section 14, the single holdout-label exposure during M2 (M2_REPORT section 10), Windows-only runs, and the corruption and sparse Conditions being descriptive.
6. THE M3_Report SHALL give an advisory recommendation and state that the M3 result gate belongs to the Owner.
7. WHEN the M3_Report is written, THE implementer SHALL stop and start no M4 work.
