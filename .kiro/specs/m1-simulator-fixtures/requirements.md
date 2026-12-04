# Requirements Document

## Introduction

M1 builds the synthetic evaluation substrate for OpsMem: a deterministic topology generator, an independent simulator with an outcome oracle, historical execution generation, held-out evaluation scenario generation, machine-readable fixture schemas, unit tests, and a preregistration prepared for freezing. M1 does not implement the production familiarity detector or contract evaluator, run the final evaluation, or read held-out labels for any optimization purpose.

M0 is accepted by the owner. The owner authorized M1 only, with a four-hour timebox. Approved environment decisions: native Windows is the primary platform, Python 3.12.10, `relate-db==1.5.0`, and the G7 safe control is 65 W load plus 45 W demand against 150 W capacity. Linux reproducibility is a later requirement. M0 evidence (`spikes/m0`, `results/m0`) stays separate from production code (`src/opsmem`).

Engineering scope is lightweight: standard Python primitives, dataclasses, JSON and pytest, plus two pinned development dependencies approved by the Owner (Hypothesis, used selectively, and a lightweight JSON Schema validator), with no framework abstractions beyond what these requirements need.

This revision applies the Owner corrections P0-1 (RNG stream separation), P0-2 (no privileged information in detector-visible fixtures), P0-3 (simulator inputs bound to the true topology), P0-4 (H0 matching) and the additional amendments listed at the end of this document. Where a correction changes an earlier criterion, the change is recorded in "Deviations From the Previous Version of This Document".

Protocol details come from `docs/EXPERIMENT_PROTOCOL.md` and `docs/PREREG.md`. The fourteen items previously open for owner review are resolved by the Owner Decisions recorded at the end of this document, and each decision is traced to the acceptance criteria that implement it. The Preregistration remains DRAFT throughout M1 work in this document. Freezing requires a completed generator, a completed Oracle, passing integrity checks, a completed independent review and written Owner approval (Requirement 9).

## Glossary

- **OpsMem**: The advisory procedure-specific familiarity system described in `docs/MASTER_SPEC.md`.
- **Simulator**: The `src/opsmem/simulator` module that generates states and executes synthetic actions. It imports only `src/opsmem/domain` primitives.
- **Oracle**: The function inside the Simulator that decides the true outcome (SUCCESS, OVERLOAD, THERMAL_FAILURE, VERSION_INCOMPATIBLE) from the complete latent state and the action draw.
- **Oracle_Record**: The private per-state record written by the Oracle containing the returned outcome and the list of every triggered failure condition.
- **Topology_Generator**: The deterministic generator of synthetic topologies (components, dependency edges, properties, procedures).
- **Fixture_Generator**: The deterministic generator that produces history and evaluation fixtures from a Topology and seeds.
- **Fixture_Manifest**: The machine-readable file recording seeds, counts, library versions, generator and oracle hashes, and fixture file hashes.
- **Reproducible_Content**: The portion of the Fixture_Manifest that is identical across runs from the same inputs (seeds, counts, versions, hashes, input commit).
- **Runtime_Metadata**: Run-specific data such as wall-clock timestamps, host name and elapsed time. It is stored outside Reproducible_Content.
- **True_Topology**: The private ground-truth description of one synthetic system: 2 to 3 PSUs, 4 to 8 actuated components, two procedures with overlapping true dependency closure, true dependency edges, and unrelated properties. It is stored only in private files.
- **Topology**: Short for True_Topology where the context is generation or Oracle input; the detector-visible counterpart is the Detector_Visible_Topology.
- **Detector_Visible_Topology**: The detector-visible description of one system. It contains only components, property ownership, procedure targets and Observed_Graph edges. It contains no relevance flag, no precomputed dependency closure, no Oracle mapping and no expected outcome.
- **Observed_Graph**: The set of dependency edges the detector may see. For the uncorrupted condition it equals the true dependency edges. In M2, Relate derives dependency closure from the Observed_Graph.
- **Corrupted_Observed_Graph**: The Observed_Graph after applying the corruption specification. It is the only graph artifact the detector receives in the graph-corruption condition.
- **Private_Mapping**: The simple private mapping from procedure targets and true dependency edges in the True_Topology to the identified load, capacity, temperature and component-version properties that the Oracle consumes.
- **Private_Fixtures**: Every file or utility that holds or can derive privileged information: True_Topology, Private_Mapping, Label_File, Oracle_Records, latent states, corruption specifications, holdout and counterexample labels and expectations, and the Fixture_Manifest.
- **Stream_Seed**: The seed of one named random stream of one Topology. The five streams are topology, history, evaluation, corruption and masking.
- **Shared_PSU_Property**: A property of a PSU that both procedures of one Topology depend on, carrying one identical property identifier for both procedures.
- **C_full**: The primary, graph-scoped form of Arm C that uses the full history of the target procedure over the target procedure's observed closure.
- **C_matched**: The form of Arm C restricted to the matched own-procedure history and the property scope of the H0 matching, used only for the C versus H0 comparison.
- **Matching_Direction**: One of two directions of H0 matching: target procedure 1 with foreign procedure 2, or target procedure 2 with foreign procedure 1.
- **PSU**: A power supply component. Each Topology contains a PSU shared by both procedures.
- **Procedure_Version**: A procedure identifier plus a version. History never transfers between Procedure_Versions.
- **History_Fixture**: The set of pre-action Observations and outcomes of past Executions for one Topology.
- **Evaluation_Fixture**: The set of detector-visible held-out test states with masked observations, kept separate from the History_Fixture.
- **Outcome_Label**: The Oracle's true outcome for an evaluation state. Stored only in the Label_File.
- **Label_File**: The private file holding Outcome_Labels, Oracle_Records and unmasked latent states, plus the labels and expected outcomes of Holdout_States and counterexample fixtures, separate from the detector-visible Evaluation_Fixture.
- **Execution**: One attempted action of a Procedure_Version with an outcome.
- **Observation**: A timestamped value of a Property with type and unit, recorded before an action.
- **Relevant_Property**: One of the four properties the Oracle reads: load W, capacity W, temperature C, component version. Its identity is recorded only in the Private_Mapping.
- **Unrelated_Property**: A property not read by the Oracle, sampled from the same numeric or categorical families.
- **History_State**: An evaluation state sampled from the history distribution.
- **Drift_State**: An evaluation state sampled from the drift distribution.
- **Regime**: The distribution an evaluation state was sampled from: history-distribution (History_State) or drift-distribution (Drift_State).
- **Holdout_State**: One of the four fixed states in Requirement 5 used for human refinement evaluation.
- **Primary_Evaluation_Set**: The 2,400 evaluation states of 12 Topologies x 2 procedures x 100 states, excluding counterexample and Holdout_State fixtures.
- **Arm**: An experimental condition: A, B, C, C-prime, or H0, as defined in `docs/EXPERIMENT_PROTOCOL.md`. Arm C is reported as C_full (primary) and C_matched (comparator against H0).
- **H0**: The mandatory ablation arm that uses the other procedure's history within the same Topology.
- **Matched_Histories**: The pair produced by H0 matching for one Matching_Direction: the matched own-procedure history and the matched foreign-procedure history, holding the same number of distinct eligible successful Executions for every shared property.
- **Contract_Verdict_Rule**: The v1 rule that classifies contract inputs as VALID, INVALID or UNKNOWN for the primary denominators (Requirement 9).
- **Preregistration**: The `docs/PREREG.md` document. Its status is DRAFT until the freeze conditions in Requirement 9 are met.
- **Domain_Primitives**: Types in `src/opsmem/domain` (identifiers, Observation, Execution, Outcome, units) with no dependency on detector, contracts, gateway or repository.
- **Simulated_Clock**: The fixed, deterministic UTC clock used for every fixture timestamp.
- **Independent_Reviewer**: Codex, acting as a read-only coding agent, designated by the Owner to review the Oracle and generator before freeze.
- **Repository_Check**: The pre-M1 housekeeping procedure in Requirement 1.
- **Test_Suite**: The pytest tests for M1.
- **M1_Report**: `docs/M1_REPORT.md`.
- **Owner**: The human project owner who approves milestone transitions.

## Requirements

### Requirement 1: Pre-M1 Repository Housekeeping

**User Story:** As the Owner, I want the repository in a clean, auditable state before M1 begins, so that M0 evidence is preserved and M1 changes are traceable.

#### Acceptance Criteria

1. WHEN M1 work begins, THE Repository_Check SHALL record the output of `git status` in the M1_Report.
2. IF a secret, a virtual environment directory, or a generated database store directory is staged for commit, THEN THE Repository_Check SHALL unstage it and record the action in the M1_Report.
3. THE Repository_Check SHALL confirm that `.gitignore` excludes `.venv312/`, `results/m0/stores/`, and any M1 generated store directory.
4. THE Repository_Check SHALL preserve `results/m0/run_log.txt` and every `results/m0/g*_result.json` file unmodified.
5. WHEN the Owner has accepted M0, THE Repository_Check SHALL commit the accepted M0 files (`spikes/m0`, `results/m0` excluding stores, `docs/FEASIBILITY_REPORT.md`, `.gitignore`) as one commit separate from any M1 commit.
6. WHEN the M0 commit is made, THE Repository_Check SHALL update `docs/ARCHITECTURE.md` and `docs/DECISION_RECORD.md` with the approved decisions: native Windows primary, Python 3.12.10, `relate-db==1.5.0`, G7 interpretation, Linux reproducibility deferred.
7. IF the working tree contains changes whose origin the agent cannot identify, THEN THE Repository_Check SHALL stop and request Owner direction before committing.
8. WHEN the M1 decisions in this document are applied, THE Repository_Check SHALL record Owner Decisions 1 to 14, the corrections P0-1 to P0-4 and the additional approved decisions listed in this document in `docs/DECISION_RECORD.md` before the Preregistration is edited to reflect them.

### Requirement 2: Deterministic Topology Generation

**User Story:** As an evaluator, I want reproducible synthetic topologies, so that every arm sees identical systems and results can be regenerated.

#### Acceptance Criteria

1. THE Topology_Generator SHALL generate 12 Topologies using seeds 4101 through 4112, one seed per Topology.
2. WHEN the Topology_Generator is invoked twice with the same seed and the same library versions, THE Topology_Generator SHALL produce byte-identical serialized Topologies.
3. THE Topology_Generator SHALL generate for each Topology 2 to 3 PSUs and 4 to 8 actuated components.
4. THE Topology_Generator SHALL generate for each Topology two procedures whose dependency closures overlap in at least one shared PSU.
5. THE Topology_Generator SHALL generate for each Topology the four Relevant_Properties and eight Unrelated_Properties per procedure target, SHALL record the Relevant_Property identification only in the Private_Mapping, and SHALL generate contract input properties for availability, maintenance and permission.
6. THE Topology_Generator SHALL assign identifiers that are unique across all 12 Topologies so that no procedure, version, component or property identifier appears in more than one Topology.
7. IF the generated Topology violates any constraint in criteria 3 to 5, THEN THE Topology_Generator SHALL return an error naming the seed and the violated constraint.
8. THE Topology_Generator and Fixture_Generator SHALL use the Python 3.12.10 standard-library `random.Random` as the single named RNG implementation, SHALL record the Python version in the Fixture_Manifest, and SHALL document the exact draw order of every stream in the generator source and in the Preregistration.
9. WHERE a Topology requires an unrelated component with no dependency path from either procedure, THE Topology_Generator SHALL include at least one such component.
10. IF a procedure has zero Relevant_Properties in its dependency closure, THEN THE Topology_Generator SHALL reject that Topology as invalid, and THE Fixture_Generator SHALL include one explicit zero-relevant-property counterexample fixture outside the primary aggregate.
11. THE Topology_Generator and Fixture_Generator SHALL use five separate `random.Random` instances per Topology, with these distinct Stream_Seeds: topology stream = topology_seed (4101 to 4112); history stream = topology_seed + 4000 (8101 to 8112); evaluation stream = topology_seed + 1000 (5101 to 5112); corruption stream = topology_seed + 2000 (6101 to 6112); masking stream = topology_seed + 3000 (7101 to 7112).
12. THE Preregistration SHALL document the five Stream_Seeds of each Topology and the draw order within each stream before freeze, and THE Fixture_Manifest SHALL record the same five Stream_Seeds per Topology.
13. IF any two Stream_Seeds among all five streams of all 12 Topologies are equal, THEN THE Fixture_Generator SHALL return an error naming the two streams and the seed value before generating any fixture.
14. THE Preregistration and the M1_Report SHALL describe the streams as separate seeded generators whose outputs do not depend on each other's draw counts, and SHALL NOT claim statistical independence between streams.
15. THE Topology_Generator SHALL assign each Shared_PSU_Property one property identifier per Topology that is identical for both procedures, with no per-procedure copy of a PSU property.
16. THE Topology_Generator SHALL emit for each Topology a private True_Topology with the Private_Mapping, and a Detector_Visible_Topology that contains only components, property ownership, procedure targets and Observed_Graph edges.

### Requirement 3: Independent Simulator and Oracle

**User Story:** As an evaluator, I want an Oracle that cannot be influenced by detector or contract logic, so that outcome labels are an independent ground truth.

#### Acceptance Criteria

1. THE Simulator SHALL import only the Python standard library, the pinned RNG library, and `src/opsmem/domain`.
2. THE Simulator SHALL contain no import, direct or transitive, of `src/opsmem/detector`, `src/opsmem/contracts`, `src/opsmem/repository`, `src/opsmem/gateway`, `src/opsmem/evaluation`, or `relate`.
3. WHEN a static import check runs over `src/opsmem/simulator`, THE Test_Suite SHALL fail the build if any import in criterion 2 is present.
4. WHEN the Oracle receives a latent state and an action draw with load plus draw strictly greater than capacity, THE Oracle SHALL include OVERLOAD among the triggered failure conditions.
5. WHEN the Oracle receives a latent state with temperature greater than 40 C, THE Oracle SHALL include THERMAL_FAILURE among the triggered failure conditions.
6. WHEN the Oracle receives component version v3 for procedure 1 or v1 for procedure 2, THE Oracle SHALL include VERSION_INCOMPATIBLE among the triggered failure conditions.
7. WHEN no failure condition is triggered, THE Oracle SHALL return SUCCESS.
8. WHEN more than one failure condition is triggered, THE Oracle SHALL return the outcome by the fixed precedence OVERLOAD, then THERMAL_FAILURE, then VERSION_INCOMPATIBLE, recorded in the generator source and in the Preregistration.
9. THE Simulator SHALL derive the action draw from the procedure definition in the True_Topology, 45 W for procedure 1 and 25 W for procedure 2, and THE Oracle SHALL NOT accept a draw value that differs from the procedure definition.
10. THE Oracle SHALL read the complete unmasked latent state and SHALL NOT read masked observations, contract inputs, or any detector output.
11. THE Simulator SHALL document the failure laws as synthetic laws and SHALL NOT present them as actual equipment specifications.
12. THE Oracle SHALL write for every labeled state an Oracle_Record that lists every triggered failure condition in precedence order together with the returned outcome, and THE Oracle_Record SHALL be stored only in private files, never in the History_Fixture or Evaluation_Fixture.
13. THE Oracle source SHALL be available as a single self-contained file for review by the Independent_Reviewer.
14. WHEN the Oracle and generator are ready for freeze, THE implementer SHALL provide the Independent_Reviewer with the Oracle source, the generator source, the relevant Preregistration sections and a short written review checklist covering the failure laws, strict and inclusive boundaries, precedence, draw values, version rules, stream independence and the absence of detector imports.
15. THE M1_Report and the Preregistration SHALL describe the independent review by Codex as not performed until Codex's written findings exist in the repository, and SHALL NOT claim that the review has occurred before then.
16. THE Simulator SHALL construct each LatentState from the property values identified by the Private_Mapping, which maps the procedure target and the true dependency edges of the True_Topology to the load, capacity, temperature and component-version properties the Oracle consumes, and THE Simulator SHALL NOT implement a general physical simulation.
17. THE Private_Mapping SHALL resolve the capacity and load of each procedure to the property identifiers of the PSU on which the procedure truly depends, so that both procedures resolve to the same property identifiers for a Shared_PSU_Property.
18. WHEN the true dependency edges of a procedure change so that the Private_Mapping resolves to a different PSU, THE Simulator SHALL build the LatentState from the newly resolved PSU property values.
19. WHEN the Observed_Graph or Corrupted_Observed_Graph differs from the true dependency edges, THE Oracle SHALL return the same outcome and the same Oracle_Record as for the true dependency edges.
20. THE Oracle SHALL NOT read the value of any Unrelated_Property, and a change to any Unrelated_Property value SHALL leave the Oracle outcome unchanged.

### Requirement 4: Historical Execution Generation

**User Story:** As an evaluator, I want histories generated from absolute domain distributions with both successes and failures retained, so that familiarity envelopes arise from the domain, not from tuning.

#### Acceptance Criteria

1. THE Fixture_Generator SHALL draw history states from these absolute distributions: capacity 100 W or 150 W with equal probability; load uniform integer 15 to 90 W; temperature uniform integer 18 to 35 C; component version v1 with probability 0.9 and v2 with probability 0.1.
2. THE Fixture_Generator SHALL apply a load shift of +10 W to the second procedure's history, fixed in advance, so that the second procedure's load is uniform integer 25 to 100 W, without clipping.
3. THE Fixture_Generator SHALL sample each unrelated property independently from the same numeric or categorical families.
4. THE Fixture_Generator SHALL sample the availability, maintenance and permission contract inputs independently with probabilities 0.95, 0.05 and 0.95 respectively, and SHALL record each as an Observation with property identifier, boolean type and observed time like any other Observation.
5. THE Fixture_Generator SHALL generate up to 1000 attempts per procedure and SHALL stop at 30 successful Executions per procedure.
6. THE Fixture_Generator SHALL label each history outcome by calling the Oracle on the sampled state and SHALL retain every failed Execution in the History_Fixture.
7. IF fewer than 30 successful Executions result within 1000 attempts, THEN THE Fixture_Generator SHALL record the shortfall in the Fixture_Manifest and SHALL NOT resample seeds.
8. WHERE the sparse condition is requested, THE Fixture_Generator SHALL provide a derived history containing only the first 10 successful Executions per procedure, in generation order.
9. THE Fixture_Generator SHALL record Observations only from before the action and SHALL assign each Observation a timestamp earlier than the Execution action time.
10. THE Fixture_Generator SHALL NOT use any detector output, familiarity envelope, or learned bound to choose, accept or reject a history state.
11. WHEN a History_Fixture contains two Observations with the same Execution identifier, property identifier and identical value, THE Fixture_Generator SHALL keep both rows as raw records, and the Fixture_Manifest SHALL count them as one distinct execution observation.
12. WHEN a History_Fixture contains two Observations with the same Execution identifier and property identifier and different values, THE Fixture_Generator SHALL keep both raw records and SHALL mark every record of the pair with a conflict flag in the fixture data.
13. THE Fixture_Generator SHALL include a deterministic counterexample fixture, outside the primary aggregate, with duplicate identical observations and conflicting duplicate observations, and SHALL order records of the same Execution identifier and property identifier by observed time, then by generation sequence number, then by the canonical JSON text of the value, so that tie-breaking is stable.
14. THE Fixture_Generator SHALL include a deterministic mixed-regime counterexample fixture, outside the primary aggregate, in which a familiar-looking state produces a harmful outcome, with its label and expectation stored only in private files.
15. THE Fixture_Generator SHALL include a deterministic missing-edge counterexample fixture, outside the primary aggregate, in which one true dependency edge is absent from the Observed_Graph while the Oracle state is unchanged, with its label and expectation stored only in private files.
16. THE Fixture_Generator SHALL retain the existing version distributions and compatibility laws, and SHALL accept the resulting low historical success rate of the second procedure as intended.
17. THE Fixture_Manifest SHALL record for each Topology and procedure the actual attempt count, success count and failure count, and THE M1_Report SHALL report these counts together with the resulting selection bias, meaning the difference between the sampled-state distribution of retained successes and that of all attempts.
18. THE Fixture_Generator SHALL place every history Execution on the Simulated_Clock, a fixed deterministic UTC clock whose origin is recorded in the Preregistration, with Execution action times exactly 120 seconds apart in a fixed order recorded in the generator source.
19. THE Fixture_Generator SHALL assign each history Observation a timestamp exactly 5 seconds before the action time of its Execution.
20. THE Fixture_Generator SHALL draw all history from the history stream seeded with the topology seed plus 4000, so that the number of history draws cannot change any evaluation state, which is drawn from the evaluation stream.
21. THE Fixture_Generator SHALL derive each history LatentState through the Private_Mapping of Requirement 3.16, so that history values of a Shared_PSU_Property are recorded under the single shared property identifier.

### Requirement 5: Held-Out Evaluation Scenario Generation

**User Story:** As an evaluator, I want held-out test states generated independently of history and detector, so that harmful-familiar and safe-unfamiliar cases arise from domain rules.

#### Acceptance Criteria

1. THE Fixture_Generator SHALL use test seeds equal to the Topology seed plus 1000 (5101 through 5112).
2. THE Fixture_Generator SHALL generate, per Topology and per procedure, 100 test states: 50 History_States and 50 Drift_States, so that the Primary_Evaluation_Set contains 12 x 2 x 100 = 2,400 states.
3. THE Fixture_Generator SHALL draw Drift_States from these absolute distributions: capacity 80, 100 or 150 W with equal probability; load uniform integer 20 to 110 W; temperature uniform integer 18 to 45 C; component version v1, v2 or v3 with probabilities 0.5, 0.3 and 0.2.
4. THE Fixture_Generator SHALL mask 10 percent of current observations, including contract input observations, independently per observation, using one continuous masking stream per Topology seeded with the Topology seed plus 3000 (7101 through 7112), consumed in the deterministic observation order of procedure identifier, then evaluation state index, then property identifier, and SHALL NOT reinitialize the masking stream per state.
5. THE Fixture_Generator SHALL compute each Outcome_Label from the unmasked latent state using the Oracle.
6. THE Fixture_Generator SHALL derive the case classes "harmful" and "safe" solely from the Oracle outcome, and SHALL NOT derive them from a comparison with the historical envelope.
7. THE Fixture_Generator SHALL produce a private corruption specification and a Corrupted_Observed_Graph for the graph-corruption condition, using the corruption stream seeded with the Topology seed plus 2000 (6101 through 6112), that removes 30 percent of true dependency edges and adds 10 percent spurious edges, and SHALL leave Oracle labels unchanged.
8. THE Fixture_Generator SHALL compute the number of removed edges as floor(0.30 x E + 0.5) and the number of added edges as floor(0.10 x E + 0.5), where E is the count of true dependency edges in the Topology, with the integer arithmetic and rounding rule recorded in the Preregistration.
9. THE Fixture_Generator SHALL use `random.Random.sample` as the single corruption algorithm: first draw the removed edges with `sample(true_edges_sorted_by_canonical_edge_id, n_remove)`, then draw the spurious edges with `sample(non_edge_pairs_sorted, n_add)` from the same corruption stream, where non-edge pairs are the ordered component pairs that are not true edges and not self-loops, and SHALL document this algorithm and its draw order in the generator source and in the Preregistration. The shuffle-and-slice algorithm is not used.
10. THE private Fixture_Manifest SHALL record for each corruption specification the true edge count, the removed count, the added count, and the achieved removal rate and achieved addition rate.
11. THE Fixture_Generator SHALL generate the four Holdout_States as the capacity/load pairs (150 W, 65 W) and (100 W, 40 W) as safe, and (100 W, 85 W) and (80 W, 50 W) as harmful for the 45 W action.
12. THE Fixture_Generator SHALL expand every Holdout_State with temperature 25 C, component version v2, availability true, maintenance false and permission true.
13. THE Fixture_Generator SHALL keep Holdout_States out of the Primary_Evaluation_Set and out of any fixture used for refinement authoring, and SHALL store Holdout_State labels (safe or harmful) and Oracle outcomes only in private files.
14. THE Fixture_Generator SHALL generate identical evaluation states for every Arm.
15. IF an evaluation state has a Drift_State whose Oracle label cannot be computed, THEN THE Fixture_Generator SHALL return an error naming the Topology seed and the state index.
16. IF the Fixture_Generator or the Simulator receives a procedure identifier or Procedure_Version that the True_Topology does not define, THEN THE Fixture_Generator or the Simulator SHALL return an error naming the identifier and version, and SHALL NOT produce a state, an Execution or a label.
17. THE Fixture_Generator SHALL include, outside the Primary_Evaluation_Set, a deterministic empty-dependency-closure fixture and a deterministic unknown-Procedure_Version fixture, each with a recorded expectation that the downstream detector reports explicit uncertainty (UNKNOWN) for it, stored only in private files, and SHALL NOT implement detector logic to produce that expectation. The unknown-Procedure_Version fixture SHALL be a detector-visible record only; the Simulator SHALL still reject the unknown version as in criterion 16.
18. THE Fixture_Generator SHALL write each masked observation as an explicit null value with masked flag true, and SHALL write each unmasked observation with masked flag false.
19. THE Fixture_Generator SHALL assign evaluation timestamps on the Simulated_Clock such that every evaluation observation lies 5 seconds before its evaluation state's decision time, every unmasked observation lies within the 60-second freshness window of that decision time, and every evaluation observation is later than every history action time in the same Topology.

### Requirement 6: Separation of History and Evaluation Outcomes and of Private Information

**User Story:** As an evaluator, I want history and evaluation outcomes physically and logically separated, so that no label or future information can reach the detector.

#### Acceptance Criteria

1. THE Fixture_Generator SHALL write the History_Fixture, the Evaluation_Fixture (observations only) and the Label_File as three distinct file sets.
2. THE Evaluation_Fixture SHALL contain no Outcome_Label, Oracle_Record, Oracle intermediate value, case class, expected counterexample or holdout outcome, corruption specification reference, or original value for a masked observation.
3. THE Label_File SHALL be keyed by Topology identifier, procedure identifier and evaluation state identifier, and SHALL contain the Oracle outcome, the Oracle_Record and the unmasked latent state.
4. WHEN the Fixture_Generator writes fixtures, THE Fixture_Generator SHALL assign every evaluation observation a timestamp later than every history Observation and history action timestamp in the same Topology.
5. THE Test_Suite SHALL fail IF any evaluation observation timestamp is less than or equal to the maximum history timestamp of its Topology.
6. THE Test_Suite SHALL fail IF any Procedure_Version, Topology, component or property identifier appears in more than one Topology.
7. THE Test_Suite SHALL fail IF a held-out evaluation state identifier appears in any History_Fixture.
8. WHILE M1 is in progress, THE implementer SHALL NOT open the Label_File for any purpose other than generator validation, hash computation and the unit tests in Requirement 8.
9. THE Fixture_Generator SHALL preserve failed Executions in the History_Fixture, marked with the Oracle outcome, and the history files SHALL carry these outcomes in a field distinct from any evaluation label.
10. THE Fixture_Generator SHALL store every Private_Fixture under a path that is separate from every detector-visible input path, and THE Preregistration SHALL state that M2 detector code SHALL NOT import or load any Private_Fixture, `src/opsmem/simulator` or the fixture generation utilities.
11. THE Test_Suite SHALL fail IF the Evaluation_Fixture or History_Fixture serialization contains any key of the Label_File schema other than the shared identifier keys.
12. THE Detector_Visible_Topology SHALL contain only components, property ownership, procedure targets and Observed_Graph edges, and SHALL NOT contain an Oracle-derived relevance flag, a precomputed dependency closure, the Private_Mapping, a latent value or an expected outcome.
13. WHERE the graph-corruption condition is run, THE Fixture_Generator SHALL give the detector only the Corrupted_Observed_Graph in the Observed_Graph schema, and SHALL NOT expose the original true graph, the removed-edge list, the added-edge list, the corruption specification or any reference to it in a detector-visible file.
14. WHEN a static check runs over `src/opsmem/detector` (once that directory exists), THE Test_Suite SHALL fail IF any module imports `src/opsmem/simulator`, `src/opsmem/fixtures` or loads a path under the private fixture directory, and the check SHALL pass vacuously while the directory is absent.
15. THE Test_Suite SHALL fail IF any detector-visible file contains a key or value that identifies a Relevant_Property, a dependency closure, a removed or added edge, or an Oracle outcome.

### Requirement 7: Machine-Readable Fixture Schemas and Manifest

**User Story:** As a downstream implementer, I want versioned schemas and a hashed manifest, so that fixtures can be validated and reproduced exactly.

#### Acceptance Criteria

1. THE Fixture_Generator SHALL publish a JSON Schema for each of: Detector_Visible_Topology, True_Topology with Private_Mapping, History_Fixture, Evaluation_Fixture, Label_File, Fixture_Manifest, and corruption specification, and the History_Fixture and Evaluation_Fixture schemas SHALL include contract input observations and the masked flag and null value behavior defined in Requirement 5.
2. THE Fixture_Generator SHALL stamp every fixture file with a schema version and a fixture identifier.
3. WHEN a fixture file is written, THE Fixture_Generator SHALL validate the file against its schema and SHALL fail the run IF validation fails.
4. FOR ALL valid fixture objects, serializing then parsing then serializing SHALL produce byte-identical output (round-trip property).
5. THE Fixture_Generator SHALL serialize with deterministic canonical JSON: sorted keys, fixed separators, UTF-8 encoding, fixed newline convention, `allow_nan=False`, and stable record sort order.
6. THE Fixture_Manifest SHALL record for each Topology: the five Stream_Seeds (topology, history, evaluation, corruption, masking), attempt counts, success counts, failure counts, evaluation state counts, and the SHA-256 hash of every fixture file.
7. THE Fixture_Manifest SHALL record the SHA-256 hashes of the Oracle source, the generator source, every supporting source module that influences fixture content (including topology, clock, masking, corruption, canonical JSON and domain modules), the schema files, `docs/PREREG.md` and `docs/EXPERIMENT_PROTOCOL.md`, the Python version, the pinned versions of the JSON Schema validator and Hypothesis, and the identifier of the input (parent) git commit.
8. THE Fixture_Manifest SHALL exclude itself from its own file hash map, SHALL NOT contain the hash of the commit that contains the manifest itself, and THE implementer SHALL record the final freezing commit identifier separately after that commit is made (Requirement 9).
9. IF a fixture file hash differs from the hash in the Fixture_Manifest, THEN THE verification command SHALL report the file and exit with a non-zero code.
10. WHEN `generate` is run twice from a clean directory with the same inputs, THE Fixture_Generator SHALL produce identical Reproducible_Content, including identical file hashes.
11. THE Fixture_Generator SHALL store Runtime_Metadata, including wall-clock timestamps, outside Reproducible_Content, and THE hash comparison in criterion 10 SHALL exclude Runtime_Metadata.
12. THE Fixture_Generator SHALL produce fixtures without network access, API keys, hardware, or a Relate store.
13. THE fixture records SHALL carry these fields where applicable: fixture identifier, seed, topology identifier, procedure identifier, version, state identifier, property identifier, value, type, unit, observed time, outcome (history only), masked flag (evaluation only).
14. THE Fixture_Generator SHALL validate fixtures with a lightweight JSON Schema validator package pinned to an exact version in the project's development requirements and recorded in the Fixture_Manifest.

### Requirement 8: Unit Tests with Actual Output

**User Story:** As the Owner, I want automated tests with recorded output, so that I can verify simulator correctness without trusting claims.

#### Acceptance Criteria

1. THE Test_Suite SHALL be runnable on native Windows with Python 3.12.10 using a single documented pytest command.
2. THE Test_Suite SHALL test each Oracle law with at least one passing and one failing example, including the exact-capacity boundary (load plus draw equals capacity returns SUCCESS) and the temperature boundary (40 C returns SUCCESS and 41 C returns THERMAL_FAILURE).
3. THE Test_Suite SHALL test the G7 pair: 65 W load, 45 W draw, 100 W capacity returns OVERLOAD; the same load and draw with 150 W capacity returns SUCCESS.
4. THE Test_Suite SHALL test the Oracle precedence OVERLOAD, THERMAL_FAILURE, VERSION_INCOMPATIBLE, SUCCESS for every combination of two or three triggered conditions, and SHALL test that the Oracle_Record lists every triggered condition.
5. THE Test_Suite SHALL test determinism: same seed produces identical output; different seeds produce different output.
6. THE Test_Suite SHALL test distribution bounds: every sampled value lies within the declared absolute range, including the 25 to 100 W load range of the second procedure, and every declared category and probability is as specified, using fixed seeds and a documented tolerance for category frequencies.
7. THE Test_Suite SHALL test data integrity: unique identifiers, history-before-evaluation timestamps, 120-second action spacing, 5-second observation offset, no label field in the Evaluation_Fixture, and failed Executions present in history.
8. THE Test_Suite SHALL test duplicate handling: identical duplicates keep raw rows and count once; conflicting duplicates are flagged.
9. THE Test_Suite SHALL test the shortfall path, the sparse n=10 derived history, the zero-relevant-property rejection, the unknown procedure error, the missing-edge fixture, the empty-closure fixture and the unknown-Procedure_Version fixture, with their expectations read from private files.
10. THE Test_Suite SHALL test the import isolation of Requirement 3 and the schema round-trip of Requirement 7.
11. THE Test_Suite SHALL test the Holdout_States labels against the Oracle using the expanded values in Requirement 5.
12. THE Test_Suite SHALL test stream isolation: changing the number of draws in one stream leaves the output of every other stream unchanged, and the seed-distinctness guard of Requirement 2.13 rejects an identical seed assignment.
13. THE Test_Suite SHALL test graph corruption: the removed and added counts equal the specified rounding, selected edges are reproducible from the seed using the `random.Random.sample` algorithm of Requirement 5.9, no spurious edge duplicates a true edge or is a self-loop, the achieved rates are reported, and the detector-visible output contains only the Corrupted_Observed_Graph.
14. THE Test_Suite SHALL test masking: masked observations, including contract input observations, are explicit null with masked flag true, the original value appears in no detector-visible file, and the masking stream is one continuous stream per Topology that yields the same mask for the same observation order and is not reinitialized per state.
15. THE Test_Suite SHALL test that the Primary_Evaluation_Set contains exactly 2,400 states and that no counterexample or Holdout_State appears in it.
16. THE Test_Suite SHALL test that two runs produce identical Reproducible_Content and that Runtime_Metadata is excluded from the compared hashes.
17. WHEN the Test_Suite runs, THE Test_Suite SHALL write its raw output and exit code to `results/m1/`.
18. THE implementer SHALL NOT weaken, skip or delete a failing test to obtain a pass; any change to a test SHALL be recorded in the M1_Report with date and reason.
19. THE Test_Suite SHALL test the topology binding: changing an actual PSU dependency in the True_Topology can change the Oracle outcome; changing only the Observed_Graph cannot change the Oracle outcome; both procedures can observe the same Shared_PSU_Property identifier; and changing any Unrelated_Property value cannot change the Oracle outcome.
20. THE Test_Suite SHALL test that the Detector_Visible_Topology and every other detector-visible file contain no relevance flag, dependency closure, Private_Mapping entry, removed-edge list, corruption specification or expected outcome.
21. THE Test_Suite SHALL test H0 matching in both Matching_Directions: both Matched_Histories are returned, every shared property has the same count of distinct eligible successful Executions in both, conflicting execution-property observations are excluded, the earliest Executions in Simulated_Clock order are retained, and the two directions are reported separately.
22. THE Test_Suite SHALL test that the Oracle rejects an unknown procedure identifier and an unknown Procedure_Version, and that the action draw equals the value in the procedure definition.
23. THE Test_Suite SHALL test canonical JSON with `allow_nan=False` by confirming that NaN and infinity values are rejected, and SHALL test stable tie-breaking of conflicting duplicate records.
24. THE Test_Suite SHALL test that the Fixture_Manifest omits itself from its own hash map and hashes every source module listed in Requirement 7.7.
25. THE Test_Suite SHALL use Hypothesis, pinned as a development dependency, selectively for Oracle boundaries, masking and serialization round-trip, and SHALL use parametrized pytest for the 12 Topology seeds, the fixed counterexample fixtures, H0 matching and deterministic generation.
26. THE Test_Suite SHALL NOT run hundreds of full generation pipelines, and SHALL NOT run more than two full-pipeline generations for the reproducibility test of Requirement 8.16.

### Requirement 9: Preregistration Content and Freeze Conditions

**User Story:** As the Owner, I want a preregistration that records every protocol definition and is frozen only after review, so that results cannot be tuned after the fact.

#### Acceptance Criteria

1. THE Preregistration SHALL record the 12 Topology seeds, the five Stream_Seed formulas (topology_seed, +4000, +1000, +2000, +3000) with their values, the exact draw order of each stream, sample sizes (30 successes, up to 1000 attempts, 100 test states, 10 sparse successes), the distributions, the Simulated_Clock origin 2026-01-01T00:00:00Z and its spacing, and the RNG implementation (Python 3.12.10 `random.Random`).
2. THE Preregistration SHALL record Arms A, B, C (as C_full and C_matched), C-prime and H0 using the definitions in `docs/EXPERIMENT_PROTOCOL.md`, SHALL mark H0 as mandatory, and SHALL mark C_full as the primary graph-scoped arm.
3. THE Preregistration SHALL define H0 as using the other procedure's history within the same Topology, comparing shared property identifiers only, and SHALL state that no mapping between unrelated properties is created.
4. THE Preregistration SHALL define a deterministic H0 matching procedure before evaluation that, for each Matching_Direction, returns both the matched own-procedure history and the matched foreign-procedure history, uses for every shared property the same count of distinct eligible successful Executions in both (the smaller of the two procedures' counts), excludes conflicting execution-property observations, and retains the earliest Executions in Simulated_Clock order.
5. THE Preregistration SHALL state that matching coverage is reported relative to the target procedure's observed closure in the Observed_Graph, that oracle-relative coverage is computed privately by the evaluator and never exposed to the detector, that both Matching_Directions are reported separately, and that incomparable coverage yields an INCONCLUSIVE gate and not a pass.
6. THE Preregistration SHALL state that H0 is potentially confounded by the asymmetric version compatibility rules, and SHALL require results reported separately for procedure 1, procedure 2, and pooled.
7. THE Preregistration SHALL require that C_matched and H0 are compared on identical evaluation cases and identical property scope, that C_full is reported as the primary arm, and that harm detection, safe warnings and abstentions are reported for C_matched and H0.
8. THE Preregistration SHALL record the metrics: harmful familiar misses, safe unfamiliar warnings, abstentions (UNKNOWN or INSUFFICIENT), review burden, novelty flag, uncertainty flag, and per seed, per procedure and per Regime breakdowns, each with its raw numerator and denominator.
9. THE Preregistration SHALL require that full property-level statuses are preserved, that the novelty flag (any UNFAMILIAR property) and the uncertainty flag (any UNKNOWN or INSUFFICIENT property) are computed independently of each other and of the summary status, and that overlaps are counted.
10. THE Preregistration SHALL define review burden as the union of novelty-flagged cases and uncertainty-flagged cases, counting a case once.
11. THE Preregistration SHALL define incremental harm recall as the count of harmful contract-VALID cases with at least one UNFAMILIAR property divided by the count of all harmful contract-VALID cases, and SHALL state that UNKNOWN and INSUFFICIENT do not count as novelty detection.
12. THE Preregistration SHALL define the harm-flag comparison between C_matched and H0 as the count of harmful contract-VALID cases flagged by each Arm on identical cases, and SHALL state that a tie does not establish that C_matched is superior to H0.
13. THE Preregistration SHALL record the primary denominator as harmful contract-VALID cases and the safe warning denominator as safe contract-VALID Drift_State cases.
14. THE Preregistration SHALL record the Contract_Verdict_Rule: a case is VALID WHEN availability is true, maintenance is false and permission is true; a known violated predicate establishes INVALID; otherwise missing required evidence establishes UNKNOWN. THE Preregistration SHALL state that the production contract evaluator is not built in M1.
15. THE Preregistration SHALL specify that a zero required denominator is reported as NA and the dependent metric and gate as INCONCLUSIVE, and not as zero or one.
16. THE Preregistration SHALL record the exploratory gate decision precedence: INCONCLUSIVE IF the experiment is invalid, the C-prime check mismatches, a required denominator is zero or H0 coverage is incomparable; otherwise STOP IF incremental harm recall is below 50 percent or C_matched does not exceed H0 in harm flags; otherwise NARROW IF the safe drift warning rate exceeds 50 percent; otherwise GO for demo. INCONCLUSIVE results go to the Owner.
17. THE Preregistration SHALL record the C-prime equivalence rule (exact equality on property sets, statistics, verdicts and deterministic paths) and SHALL state that a C-prime mismatch blocks interpretation.
18. THE Preregistration SHALL record the graph-corruption condition with its rounding rules, its single `random.Random.sample` selection algorithm and draw order, and the rule that the detector receives only the Corrupted_Observed_Graph, the sparse n=10 condition, the missing-edge, mixed-regime, empty-closure and unknown-Procedure_Version counterexample fixtures, and the holdout definitions with their expanded values.
19. THE Preregistration SHALL record the Primary_Evaluation_Set as 2,400 states excluding counterexample and Holdout_State fixtures.
20. THE Preregistration SHALL record that conflicting duplicate observations are preserved as raw records, that M2 excludes conflicting execution-property pairs from historical aggregation and reports conflict counts, and that identical duplicates count as one distinct execution.
21. THE Preregistration SHALL record that no threshold, feature or distribution is changed after the Fixture_Manifest is committed, and that post-freeze deviations are reported as exploratory with date, reason, impact and Owner approval.
22. THE Preregistration SHALL record the previously approved numerical thresholds unchanged.
23. THE Preregistration SHALL keep its status as DRAFT, and no document produced by M1 SHALL mark it FROZEN, UNTIL the generator is complete, the Oracle is complete, the integrity checks pass, the Independent_Reviewer's written findings exist and the Owner has approved in writing.
24. WHEN the freeze conditions in criterion 23 are met, THE Preregistration SHALL change its status from DRAFT to FROZEN only after every item in its freeze checklist is complete.
25. THE Preregistration SHALL be committed together with the generator, the Oracle and the Fixture_Manifest in a commit that precedes any commit under `src/opsmem/detector`.
26. WHEN the freezing commit is made, THE implementer SHALL record its identifier in `results/m1/` and in the M1_Report in a later commit, and SHALL NOT embed it in the Fixture_Manifest.
27. IF the Owner has not approved the freeze, THEN THE Preregistration SHALL remain DRAFT and THE M1_Report SHALL record M1 as not complete.
28. THE Preregistration SHALL record the separation of private and detector-visible information (Requirements 6.10 to 6.15), the Private_Mapping binding of simulator inputs to the True_Topology (Requirements 3.16 to 3.20), and the rule that Relate derives dependency closure from Observed_Graph edges in M2.
29. THE Preregistration SHALL name Codex as the Independent_Reviewer and SHALL record the review as not performed until Codex's written findings exist in the repository.

### Requirement 10: Reporting and Milestone Gate

**User Story:** As the Owner, I want an evidence-based report with a GO/NO-GO recommendation, so that I can decide on M2.

#### Acceptance Criteria

1. THE M1_Report SHALL list every command run, its exit code, the files created or changed, the actual results, deviations, limitations and elapsed time against the four-hour timebox.
2. THE M1_Report SHALL redact secrets and SHALL state that no network cost, paid service or hardware was used.
3. THE M1_Report SHALL list each deviation from the protocol or from this document with date, reason, impact and Owner approval status.
4. THE M1_Report SHALL list every unresolved item, including the status of the independent review and of the freeze.
5. THE M1_Report SHALL end with a GO or NO-GO recommendation for M2 and the evidence for it.
6. WHEN the M1_Report is complete, THE implementer SHALL stop and wait for Owner authorization before any M2 work.
7. IF the four-hour timebox ends before all acceptance criteria are met, THEN THE M1_Report SHALL state which criteria are unmet and the recommendation SHALL be NO-GO or conditional GO as the evidence supports.
8. THE M1_Report SHALL list every item under "Deviations From the Previous Version of This Document" that affects `docs/EXPERIMENT_PROTOCOL.md`, `docs/PREREG.md` or the approved design, with its approval status.

### Requirement 11: Out-of-Scope Boundaries

**User Story:** As the Owner, I want explicit exclusions, so that M1 stays within its authorized scope.

#### Acceptance Criteria

1. THE M1 implementation SHALL NOT contain a production familiarity detector, contract evaluator, gateway or Relate repository code under `src/opsmem`.
2. THE M1 implementation SHALL NOT include a dashboard or UI, an LLM, Arduino or Raspberry Pi code, or cloud services.
3. THE M1 implementation SHALL NOT run the final evaluation of any Arm.
4. THE M1 implementation SHALL NOT inspect held-out labels to choose features, thresholds or detector behavior.
5. THE M1 implementation SHALL NOT change the product architecture, success criteria, gate thresholds or experimental design without Owner approval recorded in `docs/DECISION_RECORD.md`.
6. THE M1 implementation SHALL NOT incur paid expenses or use employer assets or real infrastructure.
7. THE M1 implementation SHALL NOT modify `spikes/m0` or `results/m0` content, except through the M0 commit in Requirement 1.
8. THE M1 implementation SHALL NOT reuse code from the previous triage workspace.
9. THE M1 implementation SHALL NOT claim safety certification or authorization from any simulator result.
10. THE M1 implementation SHALL use standard Python primitives, dataclasses, JSON, pytest, a pinned Hypothesis development dependency and a pinned lightweight JSON Schema validator, and SHALL stay within the four-hour M1 timebox.
11. THE M1 implementation SHALL NOT make Private_Fixtures or generation utilities importable or loadable by future detector code.
12. THE M1 implementation SHALL NOT edit `design.md` or `tasks.md` of this spec as part of this requirements revision; the design changes implied by the Deviations section are made in a later, separately approved step.

## Owner Decisions

The fourteen items formerly listed as open are resolved as follows. Each decision is implemented by the listed criteria.

| # | Item | Decision | Implemented by |
|---|------|----------|----------------|
| 1 | Oracle precedence | OVERLOAD, THERMAL_FAILURE, VERSION_INCOMPATIBLE, SUCCESS; preserve all triggered conditions in the private Oracle_Record | 3.4 to 3.8, 3.12, 8.4 |
| 2 | Procedure 2 load shift | Extend history range to 25 to 100 W, no clipping | 4.2, 8.6 |
| 3 | Procedure 2 success rate | Keep distributions and laws; low success rate intentional; report attempts, successes, failures and selection bias; no seed resampling | 4.7, 4.16, 4.17 |
| 4 | Timestamp scheme | Fixed deterministic UTC clock; Executions 120 s apart; observations 5 s before action; history precedes evaluation; 60 s freshness | 4.18, 4.19, 5.19, 6.4, 8.7 |
| 5 | Masked observations | Explicit null with masked=true; originals not exposed | 5.18, 6.2, 8.14 |
| 6 | H0 matching (amended by P0-4) | Other procedure's history in same Topology; shared property IDs only; both matched own and foreign histories returned with equal distinct eligible successful counts per shared property; conflicts excluded; deterministic matching defined before evaluation | 9.3, 9.4, 9.5, 8.21 |
| 7 | Incremental harm recall and harm flags | Harmful contract-VALID cases with at least one UNFAMILIAR property over all harmful contract-VALID cases; UNKNOWN and INSUFFICIENT excluded; ties do not establish superiority | 9.11, 9.12 |
| 8 | Regime | History-distribution and drift-distribution evaluation states | Glossary (Regime), 9.8 |
| 9 | Contract-VALID rule | VALID when availability true, maintenance false, permission true; known violation is INVALID; otherwise missing evidence is UNKNOWN; evaluator not built in M1 | 9.14 |
| 10 | Decision precedence | INCONCLUSIVE conditions first, then STOP, NARROW, GO; thresholds unchanged | 9.15, 9.16, 9.22 |
| 11 | Holdout expansion | Temperature 25 C, version v2, availability true, maintenance false, permission true | 5.11, 5.12, 8.11 |
| 12 | Conflicting duplicates | Preserve raw; M2 excludes conflicting pairs and reports counts; identical duplicates count once | 4.11, 4.12, 9.20 |
| 13 | Hash and serialization | SHA-256 and canonical JSON; no self-referencing commit hash in manifest; record input commit; record freezing commit separately | 7.5, 7.7, 7.8, 9.26 |
| 14 | Independent reviewer | Codex, read-only, reviews Oracle and generator before freeze; checklist provided; no claim before it occurs | 3.13 to 3.15, 9.23, 9.29 |

Additional amendments are implemented by: H0 confounding and per-procedure reporting (9.6); C_matched versus H0 comparison (9.7); property-level statuses and independent flags (9.9); review burden union (9.10); 2,400-state primary set (5.2, 8.15, 9.19); graph corruption rounding and achieved rates (5.8 to 5.10, 8.13); empty-closure and unknown-version expectations (5.17); separate random streams (2.11 to 2.14, 8.12); private label separation (6.10, 6.11); reproducible content versus runtime metadata (7.10, 7.11, 8.16).

### Owner Corrections and Additional Approved Decisions

| Ref | Decision | Implemented by |
|-----|----------|----------------|
| P0-1 | Distinct Stream_Seeds: topology = seed, history = +4000, evaluation = +1000, corruption = +2000, masking = +3000; all five recorded in manifest and Preregistration; one continuous masking stream per Topology in deterministic observation order; stream isolation tests and identical-seed guard; no claim of statistical independence; Python 3.12.10 `random.Random`; draw order documented in source and Preregistration | 2.8, 2.11 to 2.14, 4.20, 5.4, 7.6, 8.12, 8.14, 9.1 |
| P0-2 | Detector-visible topology holds only components, property ownership, procedure targets and observed edges; true topology, relevance mapping, latent states, labels and counterexample expectations are private; corrupted-graph runs expose only the corrupted observed graph; Relate derives closure from observed edges in M2 | 2.16, 5.7, 5.13, 5.17, 6.2, 6.10 to 6.15, 7.1, 8.20, 9.28 |
| P0-3 | Simulator inputs bound to the True_Topology by a simple Private_Mapping; Shared_PSU_Property has one identifier across procedures; binding tests; no general physical simulator | 2.15, 3.16 to 3.20, 4.21, 8.19 |
| P0-4 | H0 returns both matched histories, equal counts per shared property, conflicts excluded; C_matched compared with H0 on identical cases and scope; C_full remains primary; coverage reported relative to the target's observed closure with oracle-relative coverage computed privately; both directions reported separately; incomparable coverage is INCONCLUSIVE | 9.2 to 9.7, 9.12, 9.16, 8.21 |
| A1 | One corruption algorithm: `random.Random.sample` | 5.9, 8.13, 9.18 |
| A2 | Canonical JSON with `allow_nan=False` | 7.5, 8.23 |
| A3 | Stable tie-breaking for conflicting duplicate records | 4.12, 4.13, 8.23 |
| A4 | Manifest excluded from its own hash map; all generator, Oracle and supporting source modules hashed | 7.7, 7.8, 8.24 |
| A5 | Unknown procedure identifiers and versions rejected explicitly; action draw derived from procedure definition | 3.9, 5.16, 8.22 |
| A6 | Pinned lightweight JSON Schema validator; schemas include contract input observations and masking | 7.1, 7.14 |
| A7 | Holdout and counterexample labels private; private fixtures and generation utilities not importable by detector code | 5.13, 5.17, 6.10, 6.14, 11.11 |
| A8 | Clock origin 2026-01-01T00:00:00Z | 9.1 |
| A9 | Hypothesis approved as pinned dev dependency, used selectively; parametrized pytest elsewhere; no hundreds of full pipelines | 8.25, 8.26, 11.10 |
| A10 | Codex performs the independent read-only review; not claimed to have occurred | 3.15, 9.29 |
| A11 | Prior distributions and thresholds retained; four-hour timebox retained | 4.1, 4.2, 5.3, 9.22, 11.10 |

## Deviations From the Previous Version of This Document

Each item changes an earlier criterion or an earlier design or protocol statement. Essential criteria are retained. None is applied to `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `design.md` or `tasks.md` by this revision, and `docs/PREREG.md` remains DRAFT.

1. History stream seed changed from topology_seed (shared with the topology stream) to topology_seed + 4000. `design.md` currently describes the older reuse and needs a separate update.
2. Requirement 2.11 and 4.20 no longer claim "independent" streams. They claim separate seeded generators whose outputs do not change with another stream's draw count, and Requirement 2.14 forbids a claim of statistical independence.
3. Masking changed from per-state or unspecified initialization to one continuous stream per Topology (Requirement 5.4). The design's `mask_observations(..., seed)` signature needs an update.
4. Corruption selection changed from "seeded shuffle, take first n" to `random.Random.sample` (Requirement 5.9). This matches `design.md` but replaces the wording of the earlier requirement and of `docs/PREREG.md` once edited.
5. The detector-visible Topology schema no longer carries `relevant` flags or dependency closures, and `corruption_spec_id` is removed from detector-visible Evaluation_Fixtures (Requirements 6.2, 6.12, 6.13). `design.md` data models currently include both and need an update.
6. The Fixture_Manifest is treated as a Private_Fixture (Requirements 5.10, 6.10) and so is moved out of the detector-visible fixture directory. `design.md` currently places it at `fixtures/m1/manifest.json`.
7. Arm C is split into C_full (primary) and C_matched (comparator against H0) (Requirements 9.2, 9.7, 9.12, 9.16). This refines `docs/EXPERIMENT_PROTOCOL.md`; Owner approval is recorded by this instruction and must be copied into `docs/DECISION_RECORD.md` (Requirement 1.8). Gate thresholds are unchanged.
8. H0 matching now returns both matched histories and excludes conflicting observations (Requirement 9.4). `design.md`'s `match_h0_history` returns only foreign matched executions and needs an update.
9. Unknown-Procedure_Version fixtures are detector-visible records only, and the Simulator still rejects the unknown version (Requirement 5.17), so that the fixture does not require the Oracle to label an undefined version.
10. Hypothesis and a JSON Schema validator are added as pinned development dependencies (Requirements 8.25, 11.10). Neither is installed in `.venv312` at the time of this revision.
11. Codex replaces "Codex or Claude Code" as the Independent_Reviewer.
