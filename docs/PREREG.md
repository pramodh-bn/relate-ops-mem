# Preregistration — FROZEN

**Status: FROZEN.** The conditions for freezing are met: the generator and Oracle are complete, the integrity checks pass, the Independent_Reviewer's written findings exist in the repository, and the Owner has approved in writing (Requirement 9.23).

**Freeze record.** Date: 2026-12-06. Approval: owner approved (ADR-004). The freezing commit id is recorded separately in `results/m1/freezing_commit.txt`, never inside this file or the manifest. After the freeze, any deviation is reported separately as exploratory (see section 13).

After M0, before the production detector: owner and implementer review and commit this file plus the generator, the Oracle and the fixture manifest hashes. Record the freezing commit ID externally in `results/m1/` and in the M1 report; it is never embedded in the Fixture_Manifest. Values below are taken from the implemented M1 source (`src/opsmem/fixtures/streams.py`, `generator.py`, `corruption.py`, `masking.py`, `h0.py`, `counterexamples.py`, `src/opsmem/simulator/*`). They are proposed, not executed against any detector, and not optimized.

## 1. Seeds, streams and RNG

- RNG implementation: the Python 3.12.10 standard-library `random.Random`. It is the single named RNG; its version is the Python version, recorded in the Fixture_Manifest. No other RNG is used.
- 12 Topology seeds: 4101, 4102, 4103, 4104, 4105, 4106, 4107, 4108, 4109, 4110, 4111, 4112. Topology identifier `t<seed>`.
- Five separate `random.Random` instances per Topology, each constructed independently from its own Stream_Seed:

| Stream | Seed formula | Values (12 Topologies) |
|---|---|---|
| topology | topology_seed | 4101..4112 |
| history | topology_seed + 4000 | 8101..8112 |
| evaluation | topology_seed + 1000 | 5101..5112 |
| corruption | topology_seed + 2000 | 6101..6112 |
| masking | topology_seed + 3000 | 7101..7112 |

- All 60 Stream_Seeds are pairwise distinct. A seed-distinctness guard compares them before any fixture is generated and fails naming the two streams and the value. The Fixture_Manifest records the same five Stream_Seeds per Topology.
- The streams are separate seeded generators whose outputs do not depend on each other's draw counts. No claim of statistical independence between streams is made.
- Each stream is one continuous generator per Topology and is never reseeded or reinitialized per state or per procedure.

### 1.1 Draw order per stream

**Topology stream** (`TopologyGenerator.generate`, `rng = random.Random(seed)`). Fixed order:

1. `n_psu = randint(2, 3)`
2. `n_actuated = randint(4, 8)`
3. `shared_psu = randrange(n_psu)`
4. `targets = sample(range(n_actuated), 2)` gives the procedure_1 target, then the procedure_2 target
5. `unrelated = choice(non-target actuated indices, ascending)` (the guaranteed unrelated component)
6. For procedure_1 then procedure_2: `flag = random() < 0.5`. Only if `flag` is true and candidates exist (actuated components that are neither target nor the unrelated component, ascending index): `intermediate = choice(candidates)`. The flag draw is always made.
7. `unrelated_psu = choice(non-shared PSU indices, ascending)`
8. For each remaining actuated component (not a target, not an intermediate, not the unrelated one), ascending index: `psu = randrange(n_psu)`
9. Private_Mapping resolution and property assignment make no draws.

Edges point from a dependent to what it depends on: target -> [intermediate ->] shared PSU, the unrelated component -> its PSU, and each remaining component -> its PSU. The Topology is rejected with an error naming the seed and the violated constraint if it breaks any constraint in section 2.

**History stream.** Procedure_1 attempts are generated first (attempt 0, 1, ...), then procedure_2 attempts, on the same continuous stream. Per attempt, one draw per property in ascending INTERNAL `property_id` order (every property is sampled on every attempt, none skipped). The internal ids are the generator's ids (section 14, naming projection); the detector-visible ids are a renaming applied after sampling and do not change this order:

| Property role | Draw |
|---|---|
| capacity_w | `choice([100, 150])` |
| load_w | `randint(15, 90)` for procedure_1; `randint(25, 100)` for procedure_2 |
| temperature_c | `randint(18, 35)` |
| component_version | `"v1" if random() < 0.9 else "v2"` |
| unrelated | `randint(15, 90)` |
| availability | `random() < 0.95` |
| maintenance | `random() < 0.05` |
| permission | `random() < 0.95` |

**Evaluation stream.** Procedures in order procedure_1 then procedure_2; `state_index` 0..99 within each procedure; indexes 0-49 are History_States and 50-99 are Drift_States. One draw per property in ascending internal `property_id` order per state.

- History_State: exactly the history draws above, with the same families (including the +10 W load shift for procedure_2).
- Drift_State: capacity `choice([80, 100, 150])`; load `randint(20, 110)`; temperature `randint(18, 45)`; component_version from `u = random()`: v1 if `u < 0.5`, v2 if `u < 0.8`, otherwise v3; unrelated `randint(15, 90)`; contract inputs as in history.

**Corruption stream.** The caller supplies one `random.Random` seeded with topology_seed + 2000. Draw 1: `sample(true_edges_sorted_by_canonical_edge_id, n_remove)`. Draw 2: `sample(non_edge_pairs_sorted, n_add)`, on the same instance, in this order. See section 7.

**Masking stream.** One `random() < 0.10` draw per observation, in the order procedure_id (procedure_1, then procedure_2), then evaluation state index, then internal property_id (ascending). A draw below 0.10 masks the observation. The stream is consumed continuously across all 200 states of the Topology.

## 2. Topologies

12 Topologies. Each has 2-3 PSUs and 4-8 actuated components, and two procedures (procedure_1, procedure_2) whose dependency closures overlap in at least one Shared PSU, so H0 is comparable. Each Topology contains at least one unrelated component with no dependency path from either procedure. Each procedure target carries the four Relevant_Properties (load W and capacity W on the Shared PSU; temperature C and component version on the target), eight Unrelated_Properties (vibration mm/s, humidity %, fan_speed rpm, voltage V, current A, pressure kPa, uptime h, error_count count), and the contract inputs availability, maintenance and permission (boolean). Both procedures share the same load and capacity property identifiers (one identifier per Shared_PSU_Property, no per-procedure copy). Internal identifiers are namespaced by topology id, so none appears in more than one Topology. The property identifiers in this section (and the role words used to describe them) are INTERNAL; detector-visible files use opaque property ids (section 14). A procedure whose closure has zero Relevant_Properties is rejected as invalid. If the fixture design differs from this section, document it before freeze.

Procedure versions: each procedure has the defined version `<topology_id>-<procedure>-v1`. Component version values are v1, v2, v3.

## 3. Distributions (synthetic, absolute units)

History (every Execution, per procedure): capacity 100 W or 150 W with equal probability; load uniform integer 15-90 W for procedure_1; temperature uniform integer 18-35 C; component version v1 with probability 0.9 and v2 with probability 0.1. Procedure-specific load shift of +10 W for the second procedure, fixed in advance and without clipping, so procedure_2 load is uniform integer 25-100 W. The action draw is 45 W for procedure_1 and 25 W for procedure_2.

Drift_States: capacity 80, 100 or 150 W with equal probability; load uniform integer 20-110 W; temperature uniform integer 18-45 C; component version v1, v2, v3 with probabilities 0.5, 0.3, 0.2.

Unrelated_Properties: every unrelated property is float-typed and drawn as uniform integer 15-90 in both the history and the drift regimes (see Known deviations, item 4). Contract inputs: availability true with probability 0.95, maintenance true with probability 0.05, permission true with probability 0.95, sampled independently and recorded as ordinary boolean Observations. These probabilities are proposed.

Version-compatibility law (retained unchanged): procedure_1 is incompatible with v3, procedure_2 with v1. The resulting low historical success rate of procedure_2 is intended and is reported with its selection bias.

### 3.1 Oracle failure laws (synthetic laws, not equipment specifications)

Defined in `src/opsmem/simulator/oracle.py` and evaluated independently on the complete, unmasked latent state:

- OVERLOAD if `load_w + draw_w > capacity_w` (strict; equality is SUCCESS).
- THERMAL_FAILURE if `temperature_c > 40` (strict; 40 is SUCCESS, 41 is THERMAL_FAILURE).
- VERSION_INCOMPATIBLE if version is v3 for procedure_1, or v1 for procedure_2.
- Precedence when several conditions trigger: OVERLOAD, then THERMAL_FAILURE, then VERSION_INCOMPATIBLE. If none triggers the outcome is SUCCESS. The Oracle_Record lists every triggered condition in this order.
- The draw must equal the procedure definition (45 W / 25 W). An unknown procedure or an unknown version (anything other than v1, v2, v3) is rejected with an error and no state, Execution or label is produced.
- The Oracle never reads masked observations, contract inputs, the observed graph, detector output or any Unrelated_Property.
- Anchor example: 65 W load, 45 W draw, 100 W capacity gives OVERLOAD; the same load and draw with 150 W capacity gives SUCCESS.

## 4. History generation and sample sizes

- Up to 1000 attempts per procedure, stopping at 30 successful Executions. Every failed Execution is retained in the History_Fixture with its Oracle outcome in the `outcome` field.
- Sparse condition (n = 10): a derived history holding only the first 10 successful Executions per procedure, in generation order.
- If fewer than 30 successes occur within 1000 attempts, the shortfall is recorded in the Fixture_Manifest and seeds are not resampled.
- Observations are recorded only from before the action. No detector output, familiarity envelope or learned bound is used to choose, accept or reject a history state. Each Execution records pre-action Observations of every property in the Topology inventory.
- Attempt, success and failure counts per Topology and procedure are recorded in the Fixture_Manifest and reported with the selection bias (the difference between the sampled-state distribution of retained successes and that of all attempts).
- No fixture tuning after seeing results.

## 5. Simulated_Clock

- Origin: 2026-01-01T00:00:00Z (UTC), fixed.
- Spacing: Execution action times are exactly 120 seconds apart. History action index is the attempt number for procedure_1 and 1000 + attempt number for procedure_2; action time is origin + 120 s x index.
- Every history Observation is stamped exactly 5 seconds before the action time of its Execution.
- Evaluation decision time is origin + 120 s x (2000 + e), where e = 100 x (procedure position, 0 for procedure_1 and 1 for procedure_2) + state index. This lies strictly after every possible history action time (the latest is origin + 120 s x 1999). Each evaluation Observation is 5 seconds before its decision time, inside the 60-second freshness window, and later than every history action and observation time in the same Topology.

## 6. Evaluation scenarios and the Primary_Evaluation_Set

- 100 test states per Topology per procedure: 50 History_States and 50 Drift_States. 12 x 2 x 100 = **2,400 states** form the Primary_Evaluation_Set. Counterexample fixtures and Holdout_States are excluded from it.
- Oracle labels are computed from the unmasked latent state. The case classes "harmful" and "safe" derive solely from the Oracle outcome and never from a comparison with a historical envelope.
- 10% of current observations, including contract input observations, are masked independently per observation using the masking stream (section 1.1). A masked observation is an explicit null value with masked flag true; an unmasked observation has masked flag false. The Oracle sees the unmasked state; the detector sees masked observations. The original value of a masked observation appears in no detector-visible file.
- Identical evaluation states are used for every Arm. History precedes evaluation.
- If an evaluation state's Oracle label cannot be computed, generation fails naming the Topology seed and the state index.

## 7. Graph corruption condition

- Removes 30 percent of the true dependency edges and adds 10 percent spurious edges; fixed seed (corruption stream, topology_seed + 2000); Oracle labels unchanged. The Oracle is never called with the corrupted graph.
- Rounding rule. Let E be the count of true dependency edges. Removed count n_remove = floor(0.30 x E + 0.5) = (3 x E + 5) // 10. Added count n_add = floor(0.10 x E + 0.5) = (E + 5) // 10. Integer arithmetic is used. Achieved removal and addition rates are recorded in the private manifest and corruption specification together with E, n_remove and n_add.
- Algorithm: `random.Random.sample` only. Draw 1: `removed = sample(true_edges_sorted_by_canonical_edge_id, n_remove)`. Draw 2: `added = sample(non_edge_pairs_sorted, n_add)`, from the same corruption stream. The canonical edge id is `"from_id->to_id"`. Non-edge pairs are the ordered pairs of distinct components (PSUs included) that are not true edges and not self-loops, sorted by canonical edge id. Shuffle-and-slice is not used. Selected edges are stored in canonical-id order. Generation fails if n_add exceeds the number of candidate pairs.
- Observed graph in this condition = (true edges - removed) + added, sorted by canonical edge id.
- The detector receives only the Corrupted_Observed_Graph, written in the ordinary Observed_Graph schema. It never receives the true graph, the removed-edge list, the added-edge list, the corruption specification or any reference to it. The corruption specification is private.

## 8. Counterexample and holdout fixtures

All are deterministic, use no random numbers, are based on Topology seed 4101 and are kept outside the Primary_Evaluation_Set. Labels and expectations are stored only in private files. The bullet names below are for this document only: detector-visible parts are stored as `counterexamples/cx01..cx07/<part>.json` with neutral ids (section 14), and the name-to-`cx` mapping and categories are private. The state ids and execution ids quoted for fixtures in earlier drafts (`-h000`, `-m000`, `-u000`, `-dup0`, `-mix00`) are replaced by `t4101-procedure_1-cxNN-sMMM` and `t4101-procedure_1-cxNN-xMM`.

- Missing edge: one true dependency edge on procedure_1's path to the Shared PSU is absent from the Observed_Graph while the true topology and Oracle state are unchanged.
- Mixed regime: a familiar-looking state that is harmful. History holds 24 distinct SUCCESS executions in two regimes, both on procedure_1 (45 W draw), all at 25 C, v2, availability true, maintenance false, permission true: regime H (capacity 150 W, loads spanning 30 to 90 W) and regime L (capacity 100 W, loads spanning 20 to 50 W). Every history outcome is computed by the Oracle and must be SUCCESS. The successful-history envelope is therefore load [20, 90], capacity {100, 150}, temperature {25}, version {v2}, with 24 successful executions behind each property (n >= 20). The query is 90 W load on 100 W capacity, 25 C, v2: every value lies inside that envelope, yet 90 + 45 = 135 > 100 gives OVERLOAD. The private expectation records per-property n, envelope and inside flag, and the expected detector verdict FAMILIAR on all properties (familiar harm). That verdict is an expectation only, to be verified against the real detector in M2. Revised after the Codex review (docs/M1_CODEX_REVIEW.md finding 1); the earlier version had two successes and did not establish familiar harm.
- Empty closure: the detector-visible topology drops procedure_1 target's outgoing observed edge and its property ownership records, so the observed closure carries no properties. Expectation for a downstream detector: UNKNOWN (explicit uncertainty).
- Unknown Procedure_Version: a detector-visible evaluation record naming the procedure version `t4101-procedure_1-v9`, which the Topology does not define (the version id itself is the tested content and stays as is). Expectation: UNKNOWN. The Simulator still rejects the unknown version and produces no label.
- Zero relevant property: a hand-built Topology with no Relevant_Property in the closure, rejected by Topology validation. No detector-visible part exists.
- Duplicates and conflicts: three Executions with one identical duplicate observation and one conflicting pair (capacity 150 then 100 at the same observed time). 14 raw observations, 13 distinct, one conflict group, two flagged records.
- Holdout_States (procedure_1, 45 W draw), expanded with temperature 25 C, component version v2, availability true, maintenance false and permission true. As (capacity, load): (150 W, 65 W) safe; (100 W, 40 W) safe; (100 W, 85 W) harmful; (80 W, 50 W) harmful. Their labels and Oracle outcomes are private. Holdouts must not be used in refinement authoring or detector tuning.

## 9. Duplicate handling

Conflicting duplicate observations (same Execution identifier and property identifier, different values) are preserved as raw records and every record of the pair carries a conflict flag. Identical duplicates are kept as raw rows and count as one distinct execution observation. Records of one Execution and property are ordered by observed time, then generation sequence number, then canonical JSON text of the value, so tie-breaking is stable. In M2, conflicting execution-property pairs are excluded from historical aggregation and the conflict counts are reported.

## 10. Arms (definitions from `docs/EXPERIMENT_PROTOCOL.md`)

- **A**: contract only.
- **B**: A plus all observed inventory properties.
- **C**: A plus the Relate closure. Reported as **C_full** and **C_matched**.
  - **C_full** is the primary graph-scoped arm, reported over the full history.
  - **C_matched** is the comparator for H0: the matched own-procedure history restricted to the matched property scope.
- **C-prime**: the same as C using an independent adjacency map. Equivalence rule: exact equality on property sets, statistics, verdicts and deterministic paths. A C-prime mismatch blocks interpretation.
- **H0** (mandatory, kept even if optional sensitivity runs are cut): C with the other procedure's history, matched sample size and shared property identifiers.

Relate derives dependency closure from Observed_Graph edges in M2. The detector never receives a precomputed closure.

### 10.1 H0 definition, matching and confounding

- H0 uses the other procedure's history within the same Topology and compares shared property identifiers only. No mapping between unrelated properties is created.
- Matching is deterministic, defined before evaluation, and run once per Matching_Direction (target procedure_1 with foreign procedure_2, and target procedure_2 with foreign procedure_1). Each direction returns both the matched own-procedure history and the matched foreign-procedure history.
- Shared properties are the property identifiers present in both histories and in the target's observed closure. An Execution is eligible for a property only if its outcome is SUCCESS, it has at least one non-null observation of that property, and no observation of that property in that Execution is flagged as conflicting. Executions with the same identifier count once.
- For each shared property, n = the smaller of the two procedures' eligible-Execution counts. The earliest n Executions in Simulated_Clock order (action time, then execution id) are kept on each side, so both sides hold the same count of distinct eligible successful Executions.
- Matching coverage = matched properties (n > 0) divided by the size of the target procedure's observed closure in the Observed_Graph. Oracle-relative coverage is computed privately by the evaluator and never exposed to the detector. Both directions are reported separately. An empty closure or incomparable coverage yields an INCONCLUSIVE gate, not a pass.
- H0 is potentially confounded by the asymmetric version compatibility rules (v3 breaks procedure_1, v1 breaks procedure_2). Results are reported separately for procedure_1, procedure_2 and pooled.
- C_matched and H0 are compared on identical evaluation cases and identical property scope. C_full is reported as the primary arm. Harm detection, safe warnings and abstentions are reported for C_matched and H0.

## 11. Metrics

Each metric is reported with its raw numerator and denominator, per seed, per procedure and per Regime (history, drift):

- harmful familiar misses
- safe unfamiliar warnings
- abstentions (any UNKNOWN or INSUFFICIENT property)
- review burden
- novelty flag (any UNFAMILIAR property)
- uncertainty flag (any UNKNOWN or INSUFFICIENT property)

Full property-level statuses are preserved. The novelty flag and the uncertainty flag are computed independently of each other and of the summary status, and overlaps are counted.

- Review burden is the union of novelty-flagged and uncertainty-flagged cases, counting each case once.
- Incremental harm recall = harmful contract-VALID cases with at least one UNFAMILIAR property, divided by all harmful contract-VALID cases. UNKNOWN and INSUFFICIENT do not count as novelty detection.
- Harm-flag comparison between C_matched and H0 = the count of harmful contract-VALID cases flagged by each Arm on identical cases. A tie does not establish that C_matched is superior to H0.
- Primary denominator: harmful contract-VALID cases. Safe warning denominator: safe contract-VALID Drift_State cases.
- A zero required denominator is reported as NA, and the dependent metric and the gate as INCONCLUSIVE, not as zero or one.
- Arm A catches only INVALID. UNKNOWN is reported separately and is not a harm detection.

### 11.1 Contract_Verdict_Rule

A case is VALID when availability is true, maintenance is false and permission is true. A known violated predicate establishes INVALID. Otherwise, missing required evidence establishes UNKNOWN. The production contract evaluator is not built in M1.

## 12. Exploratory gate

Decision precedence:

1. INCONCLUSIVE if the experiment is invalid, the C-prime check mismatches, a required denominator is zero, or H0 coverage is incomparable.
2. Otherwise STOP if incremental harm recall is below 50 percent or C_matched does not exceed H0 in harm flags.
3. Otherwise NARROW if the safe drift warning rate exceeds 50 percent.
4. Otherwise GO for demo.

INCONCLUSIVE results go to the Owner and support no positive claim. The gate is always advisory; its thresholds are not production standards. No statistical significance or generalization claim is made.

## 13. Existing thresholds (unchanged)

n_min = 20; freshness = 60 simulated seconds; exact version partition; numeric inclusive min/max; categories seen set; incremental harm recall STOP threshold 50 percent; safe drift warning NARROW threshold 50 percent. Holdout refinement: a separate authored demo contract, at least two safe and two harmful unseen states; report unnecessary blocks and remaining misses. Do not use holdouts to tune the detector. No threshold, feature or distribution changes after the Fixture_Manifest is committed; post-freeze deviations are reported as exploratory with date, reason, impact and Owner approval.

## 14. Private and detector-visible separation

- Private_Fixtures are the True_Topology with Private_Mapping, the Label_File, Oracle_Records, latent states, corruption specifications, holdout and counterexample labels and expectations, the property id map (`private/<topology_id>/id_map.json`), the counterexample map (`private/counterexamples/cx_map.json`) and the Fixture_Manifest. All live under `fixtures/m1/private/`. M2 detector code must not import or load any Private_Fixture, `src/opsmem/simulator` or the fixture generation utilities.
- Detector-visible files are, per Topology `fixtures/m1/<topology_id>/`: two topology files, the full and sparse history files for each procedure, and `evaluation.json`; plus `fixtures/m1/counterexamples/cx01..cx07/` parts (`cx` ids, no category words; the directory for the zero-relevant-property fixture is absent because that fixture has no visible part). They contain no label, Oracle_Record, relevance flag, precomputed dependency closure, Private_Mapping entry, latent value, removed or added edge, corruption reference, holdout or counterexample expectation, or original value of a masked observation. History files carry historical outcomes in the `outcome` field; evaluation and topology files carry no outcome.
- Naming projection (ADR-004, owner approved 2026-12-06). Detector-visible ids must not reveal relevance roles and counterexample ids and paths must not reveal categories. Internal ids stay unchanged in the generator, the Oracle, the binding, every sampled draw and every private file (True_Topology, labels, corruption specification), so no sampled value, draw order, Oracle label or stream changes. A single projection (`src/opsmem/fixtures/projection.py`, scheme `sha256-sorted-opaque-v1`) renames property ids only when a detector-visible file is written:
  - Every property that is not a contract input gets the opaque id `<topology_id>-pNN` (`t4101-p01`..`t4101-p22`). Numbers are assigned in ascending order of `sha256(internal_property_id)` (hex of the UTF-8 bytes), so the number reveals neither role nor generation order.
  - Contract inputs (availability, maintenance, permission) keep their readable internal ids `<target_component_id>-<name>`: the contract declares what it reads, and the component in the id is the procedure target, which `procedure_targets` already shows. They are not renumbered, so each Topology has 22 opaque ids and 6 readable contract-input ids.
  - Lists keyed by `property_id` (`property_ownership`, observations) are sorted by the visible id, so list order does not follow internal (role) order. The same id is used in the topology, history and evaluation files of one Topology, so H0 matching by identical id and Relate loading work unchanged.
  - The internal-to-visible map is private (`private/<topology_id>/id_map.json`, schema `id_map.schema.json`) and is recorded in the manifest (`naming_projection`: scheme, id map files, counterexample map file, counterexample ids).
  - Counterexample visible parts use `cx01`..`cx07`, numbered by ascending `sha256(fixture name)` (a fixed order that encodes neither category nor definition order). Fixture ids are `<topology_id>-cxNN-<kind>` (`-evaluation`, `-history`, `-topology`); state ids `<topology_id>-procedure_1-cxNN-sMMM`; execution ids `<topology_id>-procedure_1-cxNN-xMM`. Component ids, procedure ids and procedure version ids are unchanged. File names `evaluation.json`, `history.json` and `topology.json` name the data kind, not the category.
  - No detector-visible id, fixture_id, path or file name contains a role suffix, relevance word or category word (load, capacity, temperature, version, vibration, unrelated, holdout, mixed, regime, missing, edge, empty, closure, unknown, duplicate, conflict, corrupt); `tests/unit/test_leakage.py` checks this.
  - Accepted limitation (d), residual metadata leak (not names; owner accepted as a documented limitation, ADR-004 closing decisions): units W and C appear only on relevant properties, type `category` appears only on the component version property, and the Shared PSU owns only relevant properties. Units were not changed. Rationale: the registered detector applies one uniform rule to every reachable property and never selects or weights by unit, type or ownership. Units are realistic observed metadata, and ownership and reachability are the graph structure Relate legitimately traverses.
  - Rule: M2 detector code must not select, filter or weight properties by unit, type or ownership.
- Neutral topology names. The two detector-visible topology files per Topology are named `topology_view_1.json` and `topology_view_2.json`, with fixture_id suffixes `-topology-view-1` and `-topology-view-2`. One holds the true edges and one holds the Corrupted_Observed_Graph; neither name reveals which. The slot of the true-edge file is fixed per Topology by seed parity (even seed: view 1; odd seed: view 2), so the assignment is deterministic and alternates across Topologies. The assignment is recorded only in the private corruption specification (`clean_view_file`, `corrupted_view_file`). No detector-visible file name or fixture_id contains "corrupt". Private files may keep descriptive names.
- The Private_Mapping binds simulator inputs to the True_Topology: it maps each procedure target and the true dependency edges to the identified load, capacity, temperature and component-version properties the Oracle consumes. Both procedures resolve to the same identifiers for the Shared_PSU_Property. Changing only the Observed_Graph or the Corrupted_Observed_Graph cannot change an Oracle outcome.
- Evaluation observations are later than every history observation and action timestamp in the same Topology.
- Canonical JSON for all fixtures: sorted keys, fixed separators, UTF-8, LF, `allow_nan=False`. Fixture file hashes are SHA-256 over raw bytes; source, schema and document hashes are SHA-256 over bytes with CRLF replaced by LF.

## 15. Independent review

Codex is named as the Independent_Reviewer of the Oracle and the generator. **The independent review was performed by Codex (2026-12-06, commit `b32b41d`); its written findings are in `docs/M1_CODEX_REVIEW.md`** (two findings, both fixed in the repository; Codex has not re-checked the fixes). The Owner accepted the review (ADR-004). The later id projection (section 14) was reviewed by Antigravity, not Codex; Codex did not re-review it. The review package covers the failure laws, strict and inclusive boundaries, precedence, draw values, version rules, stream independence and the absence of detector imports.

## 16. Freeze procedure and hash refresh

Status is FROZEN; every checklist item is complete. After the independent review and the Owner-approved freeze, the Fixture_Manifest must be refreshed and every hash re-verified, so that no stale preregistration hash remains: the manifest records the hashes of this file and of `docs/EXPERIMENT_PROTOCOL.md`, so any edit to either after generation, including the status change from DRAFT to FROZEN, requires regenerating the fixtures and re-running verification. The freezing commit identifier is recorded in `results/m1/` and in the M1 report in a later commit, never inside the manifest. This file is committed together with the generator, the Oracle and the Fixture_Manifest in a commit that precedes any commit under `src/opsmem/detector`.

## 17. Known deviations between spec text and implementation

1. `streams.py` docstring still calls the topology, evaluation, corruption and masking consumers "placeholders"; the code is implemented. This file transcribes the code.
2. `h0.py` returns `coverage = None` for an empty closure; `design.md` describes NaN. Either way the gate is INCONCLUSIVE.
3. `design.md` names the label path `private/<topology_id>/labels_<procedure_id>.json`; the generator writes one `private/<topology_id>/labels.json` per Topology.
4. Requirement 4.3 allows "numeric or categorical" unrelated families; every unrelated property is float-typed and drawn as `randint(15, 90)`.
5. Detector-visible topology file names are `topology_view_1.json` and `topology_view_2.json` (section 14); earlier drafts of the spec text used `topology.json` plus a second, descriptive name. The single-topology counterexample fixtures (`missing_edge`, `empty_closure`) still use the detector-visible key `topology.json`, because each carries one topology file with no clean/corrupted pair.
6. H0 matching coverage counts only shared properties with n > 0 (`h0.py`, `matched_properties`); the earlier definition counted all shared properties. Recorded in `results/m1/deviations.txt` (2026-12-04, orchestrator approved). Section 10.1 uses the n > 0 definition.
7. The `mixed_regime` counterexample was rebuilt after the Codex review (2026-12-06, see `results/m1/deviations.txt` and section 8): 24 successful two-regime history executions replace the earlier three-execution history. `generate_history` now raises `HistoryLabelError` (topology seed, procedure role, attempt index) when a history label cannot be computed; sampling and history output are unchanged (`results/m1/history_byte_identity.txt`).
8. Naming projection (ADR-004, 2026-12-06, owner approved): detector-visible property ids are opaque (`<topology_id>-pNN`) except contract inputs, and counterexample fixtures use neutral `cx01`..`cx07` ids and paths (section 14). Internal ids, sampling, labels and the true topologies are byte-identical to the fixtures generated before this change (`results/m1/naming_leak_identity.txt`). Detector-visible files, the counterexample files and the manifest change. Text elsewhere that names ids such as `t4101-psu02-load_w` or fixture names such as `holdouts` refers to internal or private names.
9. Accepted limitation (d), residual metadata leak (owner accepted, ADR-004 closing decisions): units W and C appear only on relevant properties, type `category` only on the component version property, and the Shared PSU owns only relevant properties. Rationale: the registered detector applies one uniform rule to every reachable property and never selects or weights by unit, type or ownership; units are realistic observed metadata, and ownership and reachability are the graph structure Relate legitimately traverses. Rule: M2 detector code must not select, filter or weight properties by unit, type or ownership.

## Freeze checklist

- [x] M0 accepted: ADR-002.
- [x] distributions and topology exact: sections 1-3 match code; see `results/m1/prereg_hash_check.txt`.
- [x] oracle independently reviewed: `docs/M1_CODEX_REVIEW.md`, owner accepted (ADR-004). The later id projection was reviewed by Antigravity, not Codex.
- [x] fixture hashes: Fixture_Manifest generated from the freezing commit; see `results/m1/manifest_reproducible.json`.
- [x] H0 coverage: section 10.
- [x] metrics/gate: sections 11-13.
- [x] owner approval: ADR-004.

Status is FROZEN: all items are complete.
