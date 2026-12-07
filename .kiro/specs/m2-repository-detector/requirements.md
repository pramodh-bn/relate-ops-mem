# Requirements Document

## Introduction

Milestone M2 of OpsMem (ROADMAP: 5 focused hours; owner authorization in ADR-004) delivers two production packages and their tests: a single-owner persistent Relate repository (`src/opsmem/repository`) and the familiarity detector (`src/opsmem/detector`). The repository loads detector-visible M1 fixtures (one topology view plus history) into the ARCHITECTURE graph model and answers closure, unread, and history-statistics queries with real Relate 1.5.0 Cypher. The detector applies the frozen semantics of MASTER_SPEC and PREREG (n_min = 20, freshness 60 s, exact procedure-version match, inclusive numeric bounds, categorical seen sets, UNKNOWN > INSUFFICIENT > UNFAMILIAR > FAMILIAR). The detector is advisory procedure-specific familiarity, not safety certification and not authorization.

Out of scope: arm evaluation, metrics and gate computation (M3); contract evaluation, gateway and refinement (M4); UI; LLM; any change to the frozen PREREG, EXPERIMENT_PROTOCOL or the M1 generator and fixtures. A full CLI is M5. No CLI is added in M2 unless a test needs one.

### Assumptions (open points resolved in favor of the frozen documents)

- A1. Property value kinds: a numeric value is a JSON number that is not a boolean; a categorical value is a string or a boolean. Comparison kind is chosen from the kind of the value, never from the declared type label or unit. Type and unit labels are compared only for equality.
- A2. Freshness: an observation is fresh when `0 <= decision_time - observed_at <= freshness_seconds`. Greater than the window is stale. Negative age (observed after the decision time) is a future timestamp and invalid.
- A3. A current value is invalid when it is non-finite, has a kind that disagrees with the property's declared type label in the graph, or has a type or unit that differs from the declared type or unit of that property in the graph.
- A4. Two or more current observations of one property in one request make that property UNKNOWN (ambiguous current value).
- A5. History type or unit that differs from the current value's type or unit is excluded from the count and bounds (not counted as evidence); the property then follows the INSUFFICIENT rule if fewer than 20 matching executions remain.
- A6. A history Execution counts only when its `outcome` equals `SUCCESS` exactly.
- A7. A conflicting execution-property pair is one Execution and one property with two or more distinct non-null values. The conflict is derived from the stored values inside Relate and also compared with the fixture `conflict` flag by a test.
- A8. Contract nodes (ContractVersion, Predicate, READS) belong to M4. In M2 the repository supports reading them if present so `unread` satisfies the ARCHITECTURE interface; M1 fixtures contain none, so `unread` equals the closure on fixture stores. Tests insert contract nodes through a test-only helper.
- A9. One Relate store holds one topology view plus the histories of that topology. Both views of a topology are loaded into separate stores.
- A10. Closure traversal uses a hop bound of 50 (M0 verified `*0..50`; the fixtures have at most 8 actuated components and 3 PSUs).
- A11. Deterministic shortest explanation path: shortest by edge count, ties broken by the lexicographically smallest list of node ids, starting from the procedure version id and ending at the property id.
- A12. Types in detector-visible files (`bool`, `float`, `category`) are stored as given.
- A13. The static guard allows the detector to import only the standard library, `opsmem.domain`, `opsmem.repository` and itself.

## Glossary

- **OpsMem_Repository**: The `src/opsmem/repository` package and its `OpsMemRepository` class, the single owner of one Relate store.
- **Familiarity_Detector**: The `src/opsmem/detector` package that classifies current observations against repository history.
- **Relate_Store**: A persistent Relate 1.5.0 database at a configurable filesystem path.
- **Detector_Visible_Fixture**: A JSON file under `fixtures/m1/` that is not under `fixtures/m1/private/`: a `topology_view_N.json`, a history file, an `evaluation.json`, or a `counterexamples/cxNN/*.json` part.
- **Private_Fixture**: Any file under `fixtures/m1/private/`.
- **Topology_View**: One detector-visible topology file (`topology_view_1.json` or `topology_view_2.json`) holding components, observed edges, property ownership and procedure targets.
- **Procedure_Version**: A node identified by the procedure version id, for example `t4101-procedure_1-v1`.
- **Closure**: The set of Property ids reachable from a Procedure_Version through ACTUATES, zero or more DEPENDS_ON, and HAS_PROPERTY.
- **Explanation_Path**: The deterministic shortest node-id path from the Procedure_Version to a Property in the Closure (assumption A11).
- **Valid_History_Value**: A non-null observation value of a Property from an Execution of the exact Procedure_Version with outcome SUCCESS, with matching type and unit, and not in a conflicting execution-property pair.
- **N_Min**: The minimum number of distinct Executions with Valid_History_Values, fixed at 20.
- **Freshness_Window**: The maximum age in simulated seconds of a current observation, default 60, configurable and recorded.
- **Detection_Request**: Procedure version id, decision time, and the current observations of one evaluation state.
- **Property_Result**: The per-property record with status, reason code, count, bounds or seen set, evidence ids and Explanation_Path.
- **Property_Status**: One of UNKNOWN, INSUFFICIENT, UNFAMILIAR, FAMILIAR.
- **Summary_Status**: The Property_Status chosen by precedence UNKNOWN > INSUFFICIENT > UNFAMILIAR > FAMILIAR over all Property_Results.
- **Novelty_Flag**: True when at least one Property_Result is UNFAMILIAR.
- **Uncertainty_Flag**: True when at least one Property_Result is UNKNOWN or INSUFFICIENT.
- **Detector_Guard**: The static test `tests/unit/test_detector_isolation.py`.
- **Evaluation_Side_Test**: A test under `tests/evaluation/` that may read Private_Fixtures and never ships in `src/`.
- **C_Prime_Closure**: An independent pure-Python adjacency closure in `tests/evaluation/` used only to check the Relate Closure.
- **M2_Report**: The file `docs/M2_REPORT.md`.

## Requirements

### Requirement 1: Single-owner persistent store

**User Story:** As the repository owner, I want one process to own a persistent Relate store at a path I choose, so that history survives restarts without competing writers.

#### Acceptance Criteria

1. WHEN the OpsMem_Repository is opened with a filesystem path, THE OpsMem_Repository SHALL create or open the Relate_Store at that path and expose no hardcoded location.
2. WHEN the OpsMem_Repository is closed and a new process opens the same path, THE OpsMem_Repository SHALL return the same node counts, identifiers, closure results and history statistics that were present before closing.
3. IF a second process opens a Relate_Store for writing while another process owns it, THEN THE OpsMem_Repository SHALL raise a repository error that names the path and the locked state.
4. WHEN `close()` is called, THE OpsMem_Repository SHALL release the store, and a second `close()` call SHALL have no effect.
5. IF an operation is called after `close()`, THEN THE OpsMem_Repository SHALL raise a repository error naming the closed state.

### Requirement 2: Detector-visible fixture loading

**User Story:** As the detector author, I want the repository to load only detector-visible fixtures into the ARCHITECTURE graph model, so that the detector never sees labels or private data.

#### Acceptance Criteria

1. WHEN a Topology_View is loaded, THE OpsMem_Repository SHALL create ProcedureVersion, Component, Property nodes and ACTUATES, DEPENDS_ON, HAS_PROPERTY relationships with the ids, types and units given in the file.
2. WHEN a history file is loaded, THE OpsMem_Repository SHALL create Execution nodes with HAS_EXECUTION relationships and Observation nodes with HAS_OBSERVATION and OF_PROPERTY relationships, preserving every raw observation record including identical duplicates and conflicting pairs.
3. IF a path to be loaded has a path component equal to `private` or lies under `fixtures/m1/private`, THEN THE OpsMem_Repository SHALL refuse the load and raise a repository error naming the path.
4. IF a loaded file is not valid JSON, lacks a required field, references an unknown property id or component id, or carries a value whose kind disagrees with the declared property type, THEN THE OpsMem_Repository SHALL reject the file with an error naming the file and the offending record and SHALL leave the Relate_Store unchanged.
5. WHEN the same file is loaded twice into one Relate_Store, THE OpsMem_Repository SHALL reject the second load without creating duplicate nodes.
6. THE OpsMem_Repository SHALL NOT import `opsmem.simulator` or `opsmem.fixtures` and SHALL NOT read `evaluation.json` outcomes, labels, or any Private_Fixture.
7. WHEN seeding a Topology_View of the M1 fixtures, THE OpsMem_Repository SHALL batch writes per file or per Execution so that loading one topology with its full history completes within 120 seconds on the development machine.

### Requirement 3: Closure with explanation paths

**User Story:** As the detector author, I want a closure query with deterministic explanation paths, so that every familiarity verdict can show why a property is in scope.

#### Acceptance Criteria

1. WHEN `closure(proc_version)` is called for a known Procedure_Version, THE OpsMem_Repository SHALL return, sorted by property id, every Property reachable through ACTUATES, DEPENDS_ON (zero or more hops, bounded at 50) and HAS_PROPERTY, each with its Explanation_Path of node ids and relationship types.
2. THE OpsMem_Repository SHALL execute the traversal and the shortest-path selection inside Relate and not by a Python graph walk.
3. WHEN several shortest paths reach one Property, THE OpsMem_Repository SHALL return the path whose node-id list is lexicographically smallest.
4. IF the Procedure_Version does not exist, THEN `closure` SHALL return an empty result.
5. IF the Procedure_Version exists and its ACTUATES target has no Property reachable, THEN `closure` SHALL return an empty result.
6. WHEN an observed edge is absent from the loaded Topology_View, THE OpsMem_Repository SHALL omit properties reachable only through that edge from the Closure.

### Requirement 4: Unread properties

**User Story:** As the detector author, I want the unread property set, so that properties the contract does not read are visible.

#### Acceptance Criteria

1. WHEN `unread(proc_version)` is called, THE OpsMem_Repository SHALL run two scoped Relate queries (closure property ids and contract-read property ids) and return the Python set difference sorted by property id.
2. WHEN the Relate_Store holds no contract nodes for the Procedure_Version, THE OpsMem_Repository SHALL return the full Closure property ids.
3. WHEN contract READS nodes exist for the Procedure_Version, THE OpsMem_Repository SHALL exclude the properties they read.

### Requirement 5: History statistics in Relate

**User Story:** As the detector author, I want per-property history statistics computed in Relate, so that counts and bounds come from the connected history.

#### Acceptance Criteria

1. WHEN `history_stats(proc_version, property_ids)` is called, THE OpsMem_Repository SHALL return, per property id and per (type, unit) group, the count of distinct Executions, the numeric minimum and maximum, the categorical seen set, and the sorted evidence Execution ids, using only Valid_History_Values of Executions of that exact Procedure_Version with outcome SUCCESS.
2. THE OpsMem_Repository SHALL compute counts, minimum, maximum and distinct values inside Relate queries parameterized by procedure version id and property ids.
3. WHEN an Execution has two or more observations of one property with the same value, THE OpsMem_Repository SHALL count that Execution once for that property.
4. IF an Execution has two or more distinct non-null values for one property, THEN THE OpsMem_Repository SHALL exclude that execution-property pair from the statistics for that property and SHALL report the number of excluded pairs per property.
5. WHEN an observation value is null, THE OpsMem_Repository SHALL exclude it from the statistics.
6. WHEN an Execution has outcome other than SUCCESS or belongs to a different Procedure_Version, THE OpsMem_Repository SHALL exclude it from the statistics, including a different version of the same procedure.
7. IF the Procedure_Version is unknown or has no matching history, THEN `history_stats` SHALL return no statistics for the requested properties.
8. WHERE a requested property id is not in the Relate_Store, THE OpsMem_Repository SHALL return no statistics for that id.

### Requirement 6: Record execution

**User Story:** As the owner of live history, I want to record a new execution, so that later checks include it.

#### Acceptance Criteria

1. WHEN `record_execution(record)` is called with a known Procedure_Version and known property ids, THE OpsMem_Repository SHALL persist the Execution and all of its Observations in one batched write.
2. IF the Execution id already exists, THEN THE OpsMem_Repository SHALL raise a repository error and SHALL NOT change the store.
3. IF the Procedure_Version or a property id is unknown, THEN THE OpsMem_Repository SHALL raise a repository error naming the unknown id and SHALL NOT change the store.
4. WHEN a recorded Execution has outcome SUCCESS, THE OpsMem_Repository SHALL include it in the next `history_stats` result.

### Requirement 7: Scoped parameterized queries

**User Story:** As the product owner, I want queries scoped and parameterized, so that the production detector never dumps the graph and no value is concatenated into query text.

#### Acceptance Criteria

1. THE OpsMem_Repository SHALL bind every procedure version id, property id, and value as a Cypher parameter.
2. THE OpsMem_Repository SHALL expose no method that returns all nodes or all relationships of the Relate_Store to the Familiarity_Detector.
3. THE OpsMem_Repository SHALL use only Cypher constructs that a raw-evidence probe has executed successfully on Relate 1.5.0, and the probe output SHALL be stored under `results/m2/`.

### Requirement 8: UNKNOWN conditions

**User Story:** As an SRE, I want a property to be UNKNOWN whenever its current value cannot be trusted, so that missing evidence never reads as familiar.

#### Acceptance Criteria

1. IF a Closure property has no current observation in the Detection_Request, THEN THE Familiarity_Detector SHALL set its Property_Status to UNKNOWN with reason code `MISSING`.
2. IF a current observation has masked flag true or a null value, THEN THE Familiarity_Detector SHALL set its Property_Status to UNKNOWN with reason code `MASKED`.
3. IF `decision_time - observed_at` is greater than the Freshness_Window, THEN THE Familiarity_Detector SHALL set the Property_Status to UNKNOWN with reason code `STALE`.
4. IF `observed_at` is later than `decision_time`, THEN THE Familiarity_Detector SHALL set the Property_Status to UNKNOWN with reason code `FUTURE`.
5. IF a current observation is invalid under assumption A3 or has an unparsable timestamp, THEN THE Familiarity_Detector SHALL set the Property_Status to UNKNOWN with reason code `INVALID`.
6. IF a property has two or more current observations in one request, THEN THE Familiarity_Detector SHALL set the Property_Status to UNKNOWN with reason code `AMBIGUOUS`.
7. IF the Closure is empty, THEN THE Familiarity_Detector SHALL return Summary_Status UNKNOWN with reason code `EMPTY_CLOSURE` and no Property_Results.
8. IF the Procedure_Version does not exist in the Relate_Store, THEN THE Familiarity_Detector SHALL return Summary_Status UNKNOWN with reason code `UNKNOWN_PROCEDURE_VERSION` and SHALL use no history of any other version.
9. WHEN the age equals the Freshness_Window exactly, THE Familiarity_Detector SHALL treat the observation as fresh.
10. WHEN the age equals 0 seconds, THE Familiarity_Detector SHALL treat the observation as fresh.

### Requirement 9: Preregistered familiarity rule

**User Story:** As an SRE, I want the familiarity rule applied exactly as preregistered, so that results are comparable across arms.

#### Acceptance Criteria

1. WHEN a Closure property has a valid fresh current value and fewer than N_Min distinct Executions with Valid_History_Values, THE Familiarity_Detector SHALL set the Property_Status to INSUFFICIENT and report the count.
2. WHEN a numeric current value is below the history minimum or above the history maximum, and the count is at least N_Min, THE Familiarity_Detector SHALL set the Property_Status to UNFAMILIAR.
3. WHEN a numeric current value equals the history minimum or the history maximum, THE Familiarity_Detector SHALL treat it as inside the bounds.
4. WHEN a categorical current value is not in the history seen set and the count is at least N_Min, THE Familiarity_Detector SHALL set the Property_Status to UNFAMILIAR.
5. WHEN a current value is inside the bounds or in the seen set and the count is at least N_Min, THE Familiarity_Detector SHALL set the Property_Status to FAMILIAR.
6. WHEN the count equals N_Min exactly, THE Familiarity_Detector SHALL evaluate the bounds or seen set and not report INSUFFICIENT.
7. WHEN the count equals N_Min minus 1, THE Familiarity_Detector SHALL report INSUFFICIENT.
8. WHEN a property is classified, THE Familiarity_Detector SHALL use history only from the exact Procedure_Version in the request, with no inheritance from other versions and no semantic-version inference.
9. WHEN a property is classified, THE Familiarity_Detector SHALL use no multivariate model and no derived feature.
10. THE Familiarity_Detector SHALL apply one identical rule to every Closure property and SHALL NOT select, filter or weight properties by unit, type label or component ownership.

### Requirement 10: Property results, summary and flags

**User Story:** As an evaluator, I want every property result kept and two independent flags, so that warnings never disappear behind a summary.

#### Acceptance Criteria

1. THE Familiarity_Detector SHALL return one Property_Result for every Closure property, sorted by property id.
2. THE Familiarity_Detector SHALL compute Summary_Status by the precedence UNKNOWN > INSUFFICIENT > UNFAMILIAR > FAMILIAR over all Property_Results.
3. THE Familiarity_Detector SHALL compute the Novelty_Flag as true when any Property_Result is UNFAMILIAR, independent of the Summary_Status and of the Uncertainty_Flag.
4. THE Familiarity_Detector SHALL compute the Uncertainty_Flag as true when any Property_Result is UNKNOWN or INSUFFICIENT, independent of the Summary_Status and of the Novelty_Flag.
5. WHEN a Detection_Request has one UNFAMILIAR and one UNKNOWN property, THE Familiarity_Detector SHALL report Summary_Status UNKNOWN with both flags true.
6. THE Familiarity_Detector SHALL include in each Property_Result the count, the bounds or seen set, the evidence Execution ids, the Explanation_Path, the current value and the reason code.

### Requirement 11: Recorded configuration

**User Story:** As a reviewer, I want configuration recorded with every result, so that runs are reproducible and auditable.

#### Acceptance Criteria

1. THE Familiarity_Detector SHALL read N_Min (default 20) and Freshness_Window (default 60 seconds) from a configuration object.
2. THE Familiarity_Detector SHALL record N_Min, the Freshness_Window, the decision time and the detector version string in every detection result.
3. IF the configured Freshness_Window is negative or N_Min is below 1, THEN THE Familiarity_Detector SHALL raise a configuration error.
4. WHEN the same repository content and the same Detection_Request are given twice, THE Familiarity_Detector SHALL return results equal field by field and in the same order.

### Requirement 12: Detector isolation

**User Story:** As the owner, I want the detector structurally isolated from the simulator and private data, so that evaluation integrity is enforced by tests.

#### Acceptance Criteria

1. THE Familiarity_Detector SHALL import only the standard library, `opsmem.domain`, `opsmem.repository` and its own modules.
2. THE Detector_Guard SHALL fail when any module under `src/opsmem/detector` imports a module outside the allowed set of assumption A13, or references a path under `fixtures/m1/private`.
3. THE Detector_Guard SHALL also scan `src/opsmem/repository` for imports of `opsmem.simulator` or `opsmem.fixtures` and for private-path references.
4. THE Familiarity_Detector SHALL receive evaluation observations only through the Detection_Request and SHALL NOT read files.
5. WHEN a new self-test feeds the Detector_Guard a module with a forbidden import, THE Detector_Guard SHALL report a violation.

### Requirement 13: Detector unit tests

**User Story:** As the implementer, I want unit tests for each detector rule with boundary cases, so that frozen semantics are protected.

#### Acceptance Criteria

1. THE Evaluation_Side_Test suite and the unit suite SHALL include boundary tests for N_Min at 19, 20 and 21.
2. THE unit suite SHALL include boundary tests for numeric values at min, max, just below min and just above max.
3. THE unit suite SHALL include boundary tests for the Freshness_Window at 0, 59, 60 and 61 seconds and for a future timestamp.
4. THE unit suite SHALL include tests for categorical seen and unseen values, bool values, masked values, type mismatch, unit mismatch, duplicate current observations, and unknown procedure version.
5. THE unit suite SHALL include a test that relabeling all unit strings and all type labels consistently across graph, history and request leaves every Property_Status unchanged.
6. THE unit suite SHALL include precedence tests covering every pair of statuses and independence tests for the two flags.

### Requirement 14: Repository integration tests

**User Story:** As the implementer, I want integration tests against a real Relate store, so that no query result is faked.

#### Acceptance Criteria

1. THE integration suite SHALL run closure, unread, history_stats and record_execution against a real Relate_Store created in a pytest temporary directory.
2. THE integration suite SHALL include a persistence test in which one process writes and closes, and a separate Python process reopens and verifies identical counts, ids, closure and statistics.
3. THE integration suite SHALL include a test of identical-duplicate counting once, conflicting-pair exclusion and null exclusion using a hand-computed expected value written in the test, not derived from the code under test.
4. THE integration suite SHALL include a test of exact version match with one procedure that has two versions.
5. THE integration suite SHALL include a test of the lock error when a second writer opens an owned store.
6. THE integration suite SHALL run the Detector end to end on fixtures from `fixtures/m1/t4101/` using only Detector_Visible_Fixtures.

### Requirement 15: Counterexample expectations on the real detector

**User Story:** As the owner, I want the M1 counterexample expectations checked against the real detector, so that known limitations are demonstrated and not assumed.

#### Acceptance Criteria

1. THE Evaluation_Side_Test suite SHALL map `cx01` through `cx07` to their meanings only through `fixtures/m1/private/counterexamples/cx_map.json`, and only in test code.
2. WHEN the `empty_closure` fixture is checked, THE Evaluation_Side_Test SHALL assert Summary_Status UNKNOWN with reason code `EMPTY_CLOSURE`.
3. WHEN the `unknown_version` fixture is checked, THE Evaluation_Side_Test SHALL assert Summary_Status UNKNOWN with reason code `UNKNOWN_PROCEDURE_VERSION`.
4. WHEN the `mixed_regime` fixture is checked, THE Evaluation_Side_Test SHALL assert Property_Status FAMILIAR on every Closure property, and SHALL assert from the private expectation file that the Oracle outcome is OVERLOAD, so that familiar harm is shown.
5. WHEN the `missing_edge` fixture is checked, THE Evaluation_Side_Test SHALL assert that the property reachable only through the omitted edge is absent from the Closure and that the Closure equals the private `observed_closure_of_procedure_target` projection.
6. WHEN the `duplicates_conflicts` fixture is checked, THE Evaluation_Side_Test SHALL assert 14 raw observations, 13 distinct, one conflict group, that the conflicting pair is excluded from the statistics and that the identical duplicate is counted once.
7. IF the real detector result differs from a private expectation, THEN THE Evaluation_Side_Test SHALL report the difference in the M2_Report as a finding and SHALL NOT change the expectation, the detector rule or the fixture to force a pass.
8. THE Evaluation_Side_Test SHALL NOT call the Oracle or the simulator and SHALL NOT feed any private value to the detector.

### Requirement 16: C-prime closure precondition

**User Story:** As the evaluator, I want an independent closure to match the Relate closure, so that the C-prime precondition for M3 is established.

#### Acceptance Criteria

1. THE Evaluation_Side_Test suite SHALL implement C_Prime_Closure as a pure-Python adjacency traversal that shares no code with the repository.
2. FOR each of the 12 topologies and both Topology_Views, THE Evaluation_Side_Test SHALL assert that the Relate Closure property ids for both procedures equal the C_Prime_Closure property ids.
3. FOR each of the 12 topologies and both Topology_Views, THE Evaluation_Side_Test SHALL assert that the Explanation_Paths from the Relate Closure equal the C_Prime_Closure paths under assumption A11.
4. IF any pair mismatches, THEN THE Evaluation_Side_Test SHALL fail and name the topology, view, procedure and property.

### Requirement 17: M2 report and gate

**User Story:** As the owner, I want a milestone report with raw evidence, so that I can decide the M3 gate.

#### Acceptance Criteria

1. THE M2_Report SHALL list every command run with exit code, elapsed time and the location of raw output under `results/m2/`.
2. THE M2_Report SHALL list test counts by suite (unit, integration, evaluation, property) with pass, fail and skip numbers.
3. THE M2_Report SHALL list deviations from the frozen documents, each marked exploratory with date, reason and impact, and limitations including the residual metadata leak of PREREG section 14 and untested platforms.
4. THE M2_Report SHALL state an advisory GO or NO-GO for M3 and SHALL state that the M3 gate decision belongs to the owner.
5. WHEN the M2_Report is written, THE implementer SHALL stop and SHALL NOT start M3 work.
6. THE M2_Report SHALL record that no file of `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, the M1 generator or `fixtures/m1/` was modified, with `git diff --stat` output as evidence.
