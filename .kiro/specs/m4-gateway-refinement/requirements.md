# Requirements Document

## Introduction

Milestone M4 of OpsMem adds the advisory gateway, human contract refinement and sandbox replay, authorized by ADR-007 (M3 gate NARROW accepted). It adds two production packages, `src/opsmem/contracts` and `src/opsmem/gateway`, a contract persistence extension to `src/opsmem/repository`, an evaluation-side replay and demo-building layer, fixtures under `fixtures/m4/`, tests, and `docs/M4_REPORT.md`.

The gateway combines a contract verdict (typed conjunctive predicates, persisted in Relate) with the existing familiarity detector result and returns one advisory disposition exactly as written in `docs/MASTER_SPEC.md` "Disposition". No familiarity verdict grants authorization. A demo contract revision adds a power-headroom predicate, is authored from the oracle's documented law (PREREG section 3.1) without reading holdout labels, is committed to git, and only then is evaluated once on the four Holdout_States in an explicit test-mode sandbox. The nine demo scenarios required by MASTER_SPEC "Acceptance" are runnable and deterministic and will feed the M5 CLI demo.

All text the system produces stays within the narrowed claim of ADR-007: in this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound), at a high review burden. OpsMem is advisory procedure-specific familiarity. It is not safety certification, not authorization, and not a production gateway.

Out of scope: any UI or CLI (M5), any LLM, real infrastructure or real authorization, any change to `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, the M1 generator, simulator, domain package, `fixtures/m1`, or any detector rule or threshold, any use of holdouts to tune the detector, any change to `src/opsmem/evaluation/contract.py` or to M3 results, automatic rule synthesis, new features without owner approval. Work stops after `docs/M4_REPORT.md`; the M4 result and the M5 transition belong to the Owner.

### Assumptions (open points resolved in favor of the frozen documents)

- A1. Predicate kinds. Exactly two typed kinds: `bool_equals` (one property id, required boolean) and `linear_ge` (a non-empty tuple of (property id, non-zero integer coefficient) terms, a numeric threshold and one unit string; satisfied when the sum of coefficient times value is greater than or equal to the threshold). Only `>=` exists because the oracle law treats equality as SUCCESS (PREREG 3.1). No `<=`, `==`, disjunction, negation, derived feature or multivariate model. The choice is recorded in the design and the report.
- A2. Freshness of contract inputs. The production evaluator applies the detector's freshness rule to every predicate input: age of 0 to 60 simulated seconds is fresh, age above 60 is stale, an observation later than the decision time is invalid, and each of these gives UNKNOWN for that predicate. `src/opsmem/evaluation/contract.py` (M3, A2 there) ignores freshness. This is a recorded deviation in behavior between the two modules. Every M1 evaluation observation is 5 s old, so both modules agree on all 2,400 Primary_Evaluation_Set states, and a parity test checks this without reading labels.
- A3. Versions. A Contract_Revision belongs to one Procedure_Version. The Contract_Version id is `<procedure_version_id>-contract-rN` with integer N of at least 1, distinct from the Procedure_Version id. Revision N+1 names revision N as `supersedes` and is a complete snapshot, not a delta. The active revision of a Procedure_Version is the highest N.
- A4. Repository separation. The repository stores generic contract records and never imports `opsmem.contracts`. A predicate is stored as a Predicate node carrying its canonical JSON text, plus one `READS` edge per property id the predicate reads. Relate support for list or map properties is not assumed. The graph shape and the Cypher constructs are confirmed by a probe before use.
- A5. `unread`. `OpsMemRepository.unread(proc_version)` keeps its M2 behavior (closure minus reads of every contract version of the Procedure_Version). An optional keyword `contract_version_id` restricts the reads to one Contract_Version. The gateway always passes it.
- A6. Closure version. The graph has no explicit version numbers. The Closure_Fingerprint is the SHA-256 of the canonical JSON of the closure entries (property id, path nodes, path relationships, type, unit) returned by the repository. The recheck covers the Procedure_Version id, the active Contract_Version id and its content hash, and the Closure_Fingerprint. It does not cover history changes; this is a recorded limitation.
- A7. "All FAMILIAR" means the detector summary is FAMILIAR and at least one property result exists. An empty closure gives summary UNKNOWN and therefore never eligible.
- A8. A Procedure_Version with no Contract_Version, or an unknown Procedure_Version, gives contract verdict UNKNOWN with reason `NO_CONTRACT` and therefore the review disposition.
- A9. Id resolution decision. The author of the demo contract is the implementer acting as the human operator (ADR-007), who knows which opaque id is load and which is capacity in their own system. Detector-visible metadata alone cannot resolve the two: both properties carry unit W, and PREREG section 14 forbids selecting by unit. The author therefore reads only `fixtures/m1/private/t4101/id_map.json`, once, in a build-time authoring script, and writes the resulting visible ids into the fixture. The script cross-checks the binding against detector-visible data (unit W, and observed history values). Implication, recorded in the report: the replay measures the mechanism given a correct binding, not binding discovery, and a wrong binding is not evaluated. No production module (`contracts`, `gateway`, `repository`, `detector`) reads the id map; a static test enforces this.
- A10. The draw constant. The headroom threshold is the procedure draw (45 W for procedure_1, PREREG section 3), a procedure constant and not an observed property. The predicate is `capacity - load >= 45` in unit W.
- A11. Holdout exposure, stated honestly. The author of this specification read the frozen text of PREREG section 8, which names the four Holdout_States as (capacity, load) pairs with classes, and the M2 report, which records one earlier label exposure accepted in ADR-005. This specification and the demo contract use only the law of PREREG section 3.1, and no task opens `labels.json`. "Unseen" therefore means not used for authoring or tuning, not secret. The report states this limit.
- A12. Replay definitions. Permitted: contract verdict is not INVALID. Unnecessary block: a safe Holdout_State whose disposition is reject. Unnecessary review: a safe Holdout_State whose disposition is review or advisory review. Remaining miss: a harmful Holdout_State whose disposition is not reject. Unflagged miss: a harmful Holdout_State whose disposition is eligible for separate normal authorization. Safe and harmful come from the Oracle outcome in the private label file, read only after the predictions are committed.
- A13. The single replay run evaluates revision 1 (baseline) and revision 2 (refined) on the same four states. The result file is written once; a second run is refused.
- A14. Demo scenarios are built by an evaluation-side builder that reads the private id map and the simulator oracle at build time. The runtime catalog contains only detector-visible files and the expected dispositions. Expected dispositions are design intents verified at build time; any adjustment of a hand-built value is recorded.
- A15. The only gateway mode is `TEST`. No production mode exists.
- A16. Test files use unique basenames (`test_m4_*.py`) because the M2 collection error showed that duplicate basenames break pytest collection.
- A17. Environment: Python 3.12.10 in `.venv312`, `relate-db==1.5.0`, native Windows, branch `feature/m4-gateway`.

## Glossary

- **Contracts_Module**: The package `src/opsmem/contracts` (types, evaluation, content hashing, fixture reading).
- **Gateway**: The package `src/opsmem/gateway` (assessment, disposition, snapshot, simulated execution, text rendering, demo runner).
- **Repository**: `OpsMemRepository` in `src/opsmem/repository`, including the contract persistence methods added in M4.
- **Detector**: The existing `FamiliarityDetector`; its rules are unchanged.
- **Procedure_Version**: A procedure version id such as `t4101-procedure_1-v1`.
- **Property_Id**: A detector-visible property id (opaque `t4101-pNN` or a readable contract-input id).
- **Bool_Predicate**: A predicate of kind `bool_equals`.
- **Linear_Predicate**: A predicate of kind `linear_ge`.
- **Predicate_State**: TRUE, FALSE or UNKNOWN for one predicate and one state, with a reason code and the input values used.
- **Contract_Verdict**: VALID, INVALID or UNKNOWN for one Contract_Revision and one state.
- **Contract_Revision**: One immutable, human-authored, versioned conjunction of predicates for one Procedure_Version, with provenance.
- **Contract_Version**: The id of a Contract_Revision (assumption A3).
- **Content_Hash**: SHA-256 over the canonical JSON of a Contract_Revision excluding the hash field itself.
- **Base_Contract**: Revision 1, the PREREG 11.1 contract (availability true, maintenance false, permission true).
- **Demo_Contract**: Revision 2 for `t4101-procedure_1-v1`, the Base_Contract plus the headroom Linear_Predicate.
- **Freshness_Window**: 60 simulated seconds, taken from the detector configuration.
- **Disposition**: One of REJECT, REVIEW, ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION, ADVISORY_REVIEW.
- **Assessment**: The Gateway result for one request: contract result, detector result, unread properties, Disposition, reasons, Snapshot and Claim_Notice.
- **Snapshot**: The captured state and versions of one Assessment (assumption A6).
- **Closure_Fingerprint**: SHA-256 of the canonical JSON of the closure entries.
- **Simulated_Execution**: A test-mode call that rechecks the Snapshot and either records a simulated run or fails closed. It performs no real action.
- **Test_Mode**: The explicit and only mode of the Gateway; never real authorization.
- **Claim_Notice**: The fixed text block that states the advisory limits and the ADR-007 narrowed claim.
- **Holdout_States**: The four states in `fixtures/m1/counterexamples/cx02/evaluation.json`, located through the private `cx_map.json` entry of category holdout.
- **Holdout_Labels**: `fixtures/m1/private/counterexamples/holdouts/labels.json`.
- **Id_Map**: `fixtures/m1/private/t4101/id_map.json`.
- **Authoring_Script**: The build-time script that resolves visible ids from the Id_Map and writes the Demo_Contract fixture.
- **Sandbox_Store**: A fresh Relate store in a temporary directory used only for replay.
- **Replay_Runner**: The evaluation-side two-phase code path (predict, then score) for the Holdout_States.
- **Demo_Catalog**: `fixtures/m4/demo/` scenarios plus `fixtures/m4/private/` labels.
- **Scenario**: One runnable, deterministic demo case with an expected Disposition.
- **Provenance_Record**: Fixture fields naming author, role, date, basis, id source and whether holdout labels were viewed.
- **M4_Report**: `docs/M4_REPORT.md`.

## Requirements

### Requirement 1: Module separation and scope guards

**User Story:** As the Owner, I want the production contracts and gateway kept separate from evaluation and frozen code, so that M3 results and frozen documents stay valid.

#### Acceptance Criteria

1. THE Contracts_Module SHALL reside in `src/opsmem/contracts` and import nothing from `opsmem.evaluation`, `opsmem.simulator` or `opsmem.fixtures`.
2. THE Gateway SHALL reside in `src/opsmem/gateway` and import nothing from `opsmem.evaluation`, `opsmem.simulator` or `opsmem.fixtures`.
3. THE Repository SHALL import nothing from `opsmem.contracts` or `opsmem.gateway`.
4. THE Detector SHALL import nothing from `opsmem.contracts` or `opsmem.gateway`.
5. THE Contracts_Module, THE Gateway, THE Repository and THE Detector SHALL contain no reference to `fixtures/m1/private`, `fixtures/m4/private`, `labels.json`, `id_map`, `expectation.json` or `cx_map`, and the Gateway demo runner SHALL read only detector-visible files.
6. WHEN the M4 change set is compared with commit `6e8a5b9`, THE frozen paths (PREREG, EXPERIMENT_PROTOCOL, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`) SHALL show zero changed lines.
7. THE `src/opsmem/evaluation/contract.py` file SHALL remain unmodified, and THE M3 results under `results/m3` SHALL remain unmodified.
8. THE M4 detector rule set SHALL remain unmodified: no change to `rules.py`, `config.py` or any threshold.

### Requirement 2: Typed predicates and tri-state evaluation

**User Story:** As a reviewer, I want typed conjunctive predicates with explicit unknown handling, so that a contract verdict is derived only from known evidence.

#### Acceptance Criteria

1. THE Contracts_Module SHALL define Bool_Predicate and Linear_Predicate as immutable typed records with an id, kind and the fields given in assumption A1.
2. IF a Linear_Predicate has no terms, a zero coefficient, a repeated Property_Id, a non-numeric threshold, or an empty unit, THEN THE Contracts_Module SHALL reject the predicate with a validation error naming the field.
3. WHEN a Bool_Predicate input observation is fresh, unmasked, of type bool and equal to the required value, THE Contracts_Module SHALL return Predicate_State TRUE.
4. WHEN a Bool_Predicate input observation is fresh, unmasked, of type bool and different from the required value, THE Contracts_Module SHALL return Predicate_State FALSE.
5. WHEN every Linear_Predicate input observation is fresh, unmasked, numeric, of the declared unit and not a boolean, THE Contracts_Module SHALL return TRUE if the sum of coefficient times value is greater than or equal to the threshold and FALSE otherwise.
6. IF a predicate input observation is absent, masked, null, stale, later than the decision time, of the wrong type, of a different unit, or present more than once for the same Property_Id, THEN THE Contracts_Module SHALL return Predicate_State UNKNOWN with the matching reason code (MISSING, MASKED, NULL, STALE, FUTURE, TYPE_MISMATCH, UNIT_MISMATCH, AMBIGUOUS).
7. WHEN a Linear_Predicate has one UNKNOWN input, THE Contracts_Module SHALL return UNKNOWN for that predicate even if the known inputs alone would decide the comparison.
8. THE Contracts_Module SHALL return, for each predicate, the Predicate_State, the reason code, the observed input values and the computed sum, in stable predicate-id order.

### Requirement 3: Conjunctive contract verdict

**User Story:** As a reviewer, I want unknown evidence to propagate unless a known false predicate decides INVALID, so that missing data never reads as valid.

#### Acceptance Criteria

1. WHEN at least one predicate is FALSE, THE Contracts_Module SHALL return Contract_Verdict INVALID, regardless of any UNKNOWN predicate.
2. WHEN no predicate is FALSE and at least one predicate is UNKNOWN, THE Contracts_Module SHALL return Contract_Verdict UNKNOWN.
3. WHEN every predicate is TRUE, THE Contracts_Module SHALL return Contract_Verdict VALID.
4. WHEN the Contract_Revision has zero predicates, THE Contracts_Module SHALL reject the revision at construction.
5. WHEN the Base_Contract for a Procedure_Version is evaluated on any of the 2,400 Primary_Evaluation_Set states, THE Contracts_Module SHALL return the same Contract_Verdict as `opsmem.evaluation.contract.contract_verdict`.
6. THE Contracts_Module SHALL evaluate the same inputs to the same output on every call (no clock, no randomness, no I/O).

### Requirement 4: Immutable, versioned, human-authored revisions

**User Story:** As the Owner, I want contract revisions to be immutable and distinct from procedure versions, so that every decision is traceable to the exact contract that produced it.

#### Acceptance Criteria

1. THE Contracts_Module SHALL define Contract_Revision as a frozen record holding the Contract_Version id, the Procedure_Version id, the revision number, the superseded Contract_Version id (or none for revision 1), the predicates, the Provenance_Record and the Content_Hash.
2. THE Contracts_Module SHALL form the Contract_Version id as `<procedure_version_id>-contract-rN` and SHALL reject any id that equals a Procedure_Version id.
3. WHEN a Contract_Revision is read from a fixture file, THE Contracts_Module SHALL recompute the Content_Hash over the canonical JSON and SHALL reject the file if the stored hash differs.
4. IF a Contract_Revision with revision N greater than 1 does not name revision N-1 of the same Procedure_Version as superseded, THEN THE Contracts_Module SHALL reject the revision.
5. THE Contracts_Module SHALL expose no function that edits or removes a stored Contract_Revision.
6. WHEN a Contract_Revision is serialized and read back, THE Contracts_Module SHALL return an equal Contract_Revision with an equal Content_Hash.
7. THE Provenance_Record SHALL name the author role (the implementer acting as the human operator), the authoring date, the basis (the document section the predicates derive from), the id source, and a boolean `holdout_labels_viewed`.

### Requirement 5: Contract persistence in Relate

**User Story:** As a developer, I want contracts stored in Relate beside the history, so that the unread report reflects real contract reads.

#### Acceptance Criteria

1. THE Repository SHALL persist a Contract_Revision as `ProcedureVersion -HAS_CONTRACT-> ContractVersion -REQUIRES-> Predicate -READS-> Property`, writing all nodes and edges of one revision in one transaction.
2. IF a Contract_Version id already exists, or a Predicate id already exists, or a READS target Property id does not exist, or the Procedure_Version does not exist, THEN THE Repository SHALL reject the write with a named error and leave the store unchanged.
3. THE Repository SHALL provide no method that updates or deletes a ContractVersion, Predicate or READS edge.
4. WHEN a Contract_Revision is read back from the Repository, THE Repository SHALL return the stored record, and THE Contracts_Module SHALL verify the Content_Hash and that the READS edges equal the property ids read by the stored predicate texts.
5. IF the stored READS edges differ from the property ids read by the stored predicate text, or the recomputed Content_Hash differs, THEN THE Contracts_Module SHALL raise an integrity error and THE Gateway SHALL fail closed.
6. THE Repository SHALL list the Contract_Versions of a Procedure_Version ordered by revision number.
7. WHEN `unread(proc_version, contract_version_id=X)` is called, THE Repository SHALL return the closure property ids not read by predicates of Contract_Version X, sorted.
8. WHEN `unread(proc_version)` is called without a Contract_Version, THE Repository SHALL return the M2 result (closure minus reads of every Contract_Version of that Procedure_Version).
9. WHEN the Demo_Contract is added after the Base_Contract, THE Repository SHALL report the headroom Property_Ids as read for revision 2 and as unread for revision 1, if those properties lie in the closure.
10. WHEN the store is closed and reopened by a second process, THE Repository SHALL return the same Contract_Revisions and the same unread lists.
11. THE Repository SHALL execute every contract query with bound parameters and without a full graph dump.

### Requirement 6: Advisory disposition

**User Story:** As an operator, I want one advisory disposition per request that follows the frozen table, so that no familiarity result is mistaken for authorization.

#### Acceptance Criteria

1. WHEN the Contract_Verdict is INVALID, THE Gateway SHALL return Disposition REJECT, regardless of the detector summary.
2. WHEN the Contract_Verdict is UNKNOWN, THE Gateway SHALL return Disposition REVIEW with the reason "no automatic execution", regardless of the detector summary.
3. WHEN the Contract_Verdict is VALID and the detector summary is FAMILIAR with at least one property result, THE Gateway SHALL return Disposition ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION.
4. WHEN the Contract_Verdict is VALID and the detector summary is UNKNOWN, INSUFFICIENT or UNFAMILIAR, THE Gateway SHALL return Disposition ADVISORY_REVIEW.
5. IF the Procedure_Version is unknown or has no Contract_Version, THEN THE Gateway SHALL return Disposition REVIEW with reason `NO_CONTRACT` (assumption A8).
6. THE Gateway SHALL define exactly four Disposition values and no value named approve, authorize, allow or safe.
7. THE Gateway SHALL return the same Assessment for the same request, store contents and Contract_Version on every call.
8. WHEN the Gateway assesses a request, THE Gateway SHALL write nothing to the store, record no Execution and promote no observation to history.
9. IF the Repository, the Detector or the Contracts_Module raises an error during an assessment, THEN THE Gateway SHALL return an error result with no Disposition of ELIGIBLE and SHALL NOT raise past its public API for a request-level failure.

### Requirement 7: Evidence output and claim discipline

**User Story:** As a reviewer, I want every assessment to show its evidence, paths and unread properties inside the narrowed claim, so that the output cannot be read as a safety statement.

#### Acceptance Criteria

1. THE Gateway SHALL include in every Assessment the per-predicate results, the contract id, revision and Content_Hash, the per-property detector results with evidence execution ids and explanation paths, the detector summary and flags, the unread property ids for the Contract_Version used, the Disposition and the reasons.
2. THE Gateway SHALL include the Claim_Notice in every Assessment and in every rendered text.
3. THE Claim_Notice SHALL state that OpsMem is advisory procedure-specific familiarity, is not safety certification or authorization, that the evidence is synthetic, and the ADR-007 narrowed claim including the high review burden.
4. THE Gateway SHALL render each Assessment as plain text in stable order and as a JSON-serializable dictionary.
5. THE Gateway rendering code SHALL contain none of the phrases "is safe", "safe to", "approved", "certified", "guaranteed", "validated by", "authorized by" or "production-ready" (case-insensitive), and a test SHALL scan the rendering templates for them.
6. WHEN the Disposition is ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION, THE Gateway text SHALL state that a separate normal authorization is still required and that familiarity grants none.
7. WHEN the Disposition is REJECT, THE Gateway text SHALL name the FALSE predicates and their input values.

### Requirement 8: Snapshot and fail-closed simulated execution

**User Story:** As the Owner, I want any simulated authorized execution to recheck versions and fail closed on change, so that a stale advisory can never carry over to a changed system.

#### Acceptance Criteria

1. WHEN the Gateway produces an Assessment, THE Gateway SHALL capture a Snapshot holding the request hash, decision time, Procedure_Version id, Contract_Version id, contract Content_Hash, Closure_Fingerprint, detector version and detector configuration, and a Snapshot id equal to the SHA-256 of the canonical JSON of those fields.
2. WHEN a Simulated_Execution is requested, THE Gateway SHALL require an explicit simulated authorization object supplied by the caller, and SHALL return REFUSED if it is absent.
3. IF the Assessment Disposition is not ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION, THEN THE Gateway SHALL return REFUSED for the Simulated_Execution.
4. WHEN a Simulated_Execution is requested for an eligible Assessment, THE Gateway SHALL recompute the active Contract_Version id, its Content_Hash and the Closure_Fingerprint from the Repository and SHALL compare them with the Snapshot.
5. IF any recomputed value differs from the Snapshot (including a newer active revision), or the recompute raises an error, THEN THE Gateway SHALL return FAILED_CLOSED with the differing field names.
6. WHEN every recomputed value equals the Snapshot, THE Gateway SHALL return SIMULATED_RAN, labeled Test_Mode, without writing to the store.
7. THE Gateway SHALL provide no mode other than Test_Mode and no code path that performs a real action.
8. THE Simulated_Execution SHALL record no Execution, no observation and no outcome in the Repository.

### Requirement 9: Human refinement authoring

**User Story:** As a human operator, I want to add a power-headroom predicate to the contract from the documented law, so that a modeled overload is rejected without reading any holdout label.

#### Acceptance Criteria

1. THE Demo_Contract SHALL be a fixture file `fixtures/m4/contracts/t4101-procedure_1-v1.contract_r2.json` that supersedes revision 1 and holds the three Base_Contract predicates plus one Linear_Predicate (assumptions A1 and A10).
2. THE Linear_Predicate SHALL have terms (capacity Property_Id, +1) and (load Property_Id, -1), unit W, and threshold 45.
3. THE Authoring_Script SHALL open only `fixtures/m1/private/t4101/id_map.json` among private files, once, and SHALL NOT open `labels.json`, any `expectation.json` or `cx_map.json` of the holdout entry.
4. WHEN the Authoring_Script resolves the binding, THE Authoring_Script SHALL cross-check that both resolved properties carry unit W and that the capacity property takes only the values 100 and 150 in `fixtures/m1/t4101/history_procedure_1.json`, and SHALL stop with an error if either check fails.
5. THE Provenance_Record of the Demo_Contract SHALL state author role, authoring date, basis "PREREG section 3.1 overload law and procedure draw (PREREG section 3)", id source "private id_map (operator knowledge)" and `holdout_labels_viewed` false.
6. THE Base_Contract fixture `fixtures/m4/contracts/t4101-procedure_1-v1.contract_r1.json` SHALL hold the three PREREG 11.1 predicates read from the readable contract-input ids of the target component.
7. THE M4_Report SHALL record the id-resolution decision and its implication of assumption A9.

### Requirement 10: Commit before evaluation

**User Story:** As the Owner, I want the authored revision committed before the holdouts are evaluated, so that the refinement cannot have been shaped by the result.

#### Acceptance Criteria

1. THE implementer SHALL commit the Demo_Contract and Base_Contract fixtures, the Authoring_Script and its recorded output to git in a commit that contains no holdout evaluation result.
2. THE implementer SHALL record that commit id and its timestamp in `results/m4/contract_commit.txt` before any replay command is run.
3. WHEN the Replay_Runner starts the predict phase, THE Replay_Runner SHALL verify that both contract fixture files are tracked in git, unmodified in the working tree, and contained in a commit that is an ancestor of HEAD, and SHALL stop with an error otherwise.
4. WHEN the Replay_Runner starts the score phase, THE Replay_Runner SHALL verify that the prediction file and its manifest are committed, and SHALL stop with an error otherwise.
5. THE Replay_Runner SHALL open the Holdout_Labels only in the score phase, after the check of acceptance criterion 4.

### Requirement 11: Sandbox replay on the holdouts

**User Story:** As the Owner, I want the refined contract replayed once on the four unseen states in an explicit test-mode sandbox, so that the human refinement is tested without any real authorization.

#### Acceptance Criteria

1. WHEN the predict phase runs, THE Replay_Runner SHALL build a fresh Sandbox_Store from the clean view of Topology t4101 (located through the existing clean-view lookup), `history_procedure_1.json` and both contract revisions, and SHALL close the store at the end.
2. THE Replay_Runner SHALL assess each of the four Holdout_States through the Gateway in Test_Mode under Contract_Version revision 1 and under revision 2, using the unmodified Detector.
3. THE Replay_Runner SHALL write the Assessments (without any label) to `results/m4/replay/predictions.json` with a SHA-256 and the Contract_Version content hashes, and SHALL record detector version and configuration.
4. WHEN the score phase runs, THE Replay_Runner SHALL read the Holdout_Labels once, join the Oracle outcomes by state id, and write `results/m4/replay/scores.json`.
5. IF `results/m4/replay/scores.json` already exists, THEN THE Replay_Runner SHALL refuse a second score run.
6. THE Replay_Runner SHALL compare the store counts (Execution and Observation nodes) before and after the replay and SHALL stop with an error if they differ.
7. THE Replay_Runner SHALL use no holdout label, outcome or score to change any detector rule, threshold, contract or fixture.
8. IF the number of Holdout_States found is not four, or fewer than two are safe, or fewer than two are harmful, THEN THE Replay_Runner SHALL report the replay as invalid.

### Requirement 12: Replay reporting

**User Story:** As the Owner, I want unnecessary blocks and remaining misses reported with raw counts and no completeness claim, so that the refinement result is read at its real size.

#### Acceptance Criteria

1. THE score phase SHALL report for revision 1 and revision 2 the Contract_Verdict and Disposition of each Holdout_State next to its Oracle outcome.
2. THE score phase SHALL report as raw counts with denominators: permitted safe states, unnecessary blocks, unnecessary reviews, rejected harmful states, remaining misses and unflagged misses (assumption A12).
3. WHEN a denominator is zero, THE score phase SHALL report NA and not zero.
4. THE M4_Report SHALL state the result for the four states only and SHALL include the sentence that no claim of completeness is made.
5. THE M4_Report SHALL state that the predicate encodes the oracle's own law and that rejection of a modeled overload therefore tests the mechanism and the typed predicate, and not discovery of an unknown failure mode.
6. THE M4_Report SHALL state the holdout exposure of assumption A11.
7. IF a harmful Holdout_State is not rejected by revision 2, THEN THE M4_Report SHALL list it as a remaining miss and SHALL NOT change the contract after the fact.

### Requirement 13: Demo catalog

**User Story:** As the M5 demo author, I want runnable deterministic scenarios for each required demonstration, so that the demo shows real gateway output.

#### Acceptance Criteria

1. THE Demo_Catalog SHALL contain nine Scenarios: familiar_success, unfamiliar_harm, safe_unfamiliarity, familiar_harm (the mixed-regime fixture cx03), missing_evidence, stale_evidence, new_version, sparse_history and missing_edge_limitation.
2. THE Demo_Catalog SHALL record for each Scenario the fixtures used, the contract revision, the expected Disposition, a one-sentence statement of what the Scenario shows, and the intent class (harmful or safe) as derived by the oracle at build time and stored only in `fixtures/m4/private/`.
3. WHEN a Scenario is run through the Gateway demo runner, THE Gateway SHALL build its own temporary store from detector-visible files, and SHALL return the recorded expected Disposition.
4. THE familiar_harm Scenario SHALL show Disposition ELIGIBLE under revision 1 and REJECT under revision 2, and THE report SHALL present the first as the stated limitation of familiarity.
5. THE missing_edge_limitation Scenario SHALL run one state on the clean view and on the cx07 view and SHALL show that the property absent from the closure of the cx07 view receives no familiarity result and does not appear in the unread list.
6. THE new_version Scenario SHALL show that a Procedure_Version without history receives INSUFFICIENT for every property and no inherited history.
7. THE sparse_history Scenario SHALL use the n=10 history file and SHALL show INSUFFICIENT.
8. THE builder SHALL not reuse any (capacity, load) pair of the Holdout_States for a demo state, and a test SHALL check this on detector-visible values.
9. WHEN a Scenario is run twice, THE Gateway demo runner SHALL return byte-identical JSON.

### Requirement 14: Tests

**User Story:** As a maintainer, I want unit, integration and replay tests, so that each behavior above is verified.

#### Acceptance Criteria

1. THE test suite SHALL include unit tests for predicate validation and evaluation, the verdict rule, revision immutability and hashing, the disposition table, the snapshot, the fail-closed recheck and the claim scan.
2. THE test suite SHALL include integration tests for contract persistence in Relate, `unread` with and without a Contract_Version, reopening by a second process, the Gateway on the nine demo Scenarios, and the replay in test mode on the four Holdout_States.
3. THE test suite SHALL include property-based tests for the verdict rule, the linear predicate, the disposition table, the content-hash round trip and the closure fingerprint, with at least 100 examples each.
4. THE test suite SHALL include a static test that the Contracts_Module, the Gateway, the Repository and the Detector contain no private-path reference and no forbidden import (Requirement 1).
5. THE test suite SHALL include a label-isolation test that patches file opening and shows that neither the Authoring_Script nor the predict phase opens `labels.json`, and that the Authoring_Script opens only the Id_Map among private files.
6. WHEN the existing M1, M2 and M3 tests run unmodified, THE test suite SHALL pass them.
7. THE new test files SHALL use unique basenames prefixed `test_m4_`.

### Requirement 15: Report, evidence and stop point

**User Story:** As the Owner, I want a report with commands, exit codes, results, deviations and limitations, so that I can decide the M4 gate and the M5 transition.

#### Acceptance Criteria

1. THE M4_Report SHALL list each command run with its exit code, elapsed time, the files created or changed, the test counts and the raw output locations under `results/m4/`.
2. THE M4_Report SHALL include the nine Scenario results (expected and actual Disposition), the holdout replay results of Requirement 12, deviations with date, reason and impact, limitations and an advisory recommendation.
3. THE M4_Report SHALL state the A2 deviation between the production and the M3 evaluation contract evaluators and the parity result of Requirement 3.5.
4. THE M4_Report SHALL state the A6 recheck limitation (history changes are not rechecked) and the A9 binding implication.
5. THE M4_Report SHALL use only wording within the ADR-007 narrowed claim and SHALL make no safety, authorization, production or completeness claim.
6. WHEN the M4_Report is complete, THE implementer SHALL stop; the M4 gate and the M5 start belong to the Owner.
