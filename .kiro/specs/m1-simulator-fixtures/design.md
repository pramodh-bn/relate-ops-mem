# Design Document

## Overview

M1 builds the deterministic synthetic substrate that M2's detector will later be evaluated against. It has three deliverables: a Topology_Generator, an independent Simulator (containing the Oracle), and a Fixture_Generator that drives both to produce History_Fixtures, Evaluation_Fixtures, Label_Files, a Fixture_Manifest, and the JSON Schemas that validate all of them. No detector, contract evaluator, gateway, or Relate repository code is written in M1. `docs/PREREG.md` stays DRAFT; this design does not freeze it.

Everything is pure Python 3.12.10, standard library plus a single pinned RNG source (`random.Random`, documented as the single named RNG implementation) and `relate-db==1.5.0` is **not** imported anywhere in M1 — M1 fixtures are plain files on disk, not a Relate store. This keeps the Simulator's import isolation (Requirement 3) trivially satisfiable and avoids coupling fixture generation to `relate-db`'s dialect, consistent with `docs/ARCHITECTURE.md`'s note that Cypher support is illustrative only and with the "do not assume Cypher dialect support" project rule.

Two pinned development dependencies are approved: **Hypothesis** (property-based tests, used selectively) and a lightweight **JSON Schema validator** (`jsonschema`, pinned to an exact version, used for every fixture write). Neither is installed in `.venv312` as of this design; installation is a task, not a design decision.

The guiding constraint is the one stated in `docs/EXPERIMENT_PROTOCOL.md`: the Oracle must be able to answer questions the detector has not seen yet, using absolute domain distributions frozen before any detector exists. The design enforces this with a hard import boundary (Requirement 3), a file-layout boundary (Requirement 6) — detector-visible data and Oracle-only data are different files under different directories, never different fields of the same file — and a binding boundary (Requirement 3.16–3.20, P0-3): the Simulator's latent values are resolved from the True_Topology through a simple, explicit Private_Mapping, not a general physical simulation.

## Architecture

### Module layout

```
src/opsmem/
  domain/            # identifiers, Observation, Execution, Outcome, units (existing/only shared primitives)
  simulator/          # Topology_Generator, Oracle, Simulator, Private_Mapping — imports ONLY domain + stdlib
  fixtures/           # Fixture_Generator, schemas, manifest, canonical JSON, CLI entry point
    schemas/          # JSON Schema documents (detector-visible topology, true topology, history, evaluation, label, manifest, corruption)
tests/
  unit/               # oracle law tests, generator unit tests, schema round-trip tests, import-isolation tests
  properties/         # property-based tests (see Testing Strategy)
  integration/        # full-generation-run tests (manifest/hash/reproducibility)
fixtures/
  m1/                 # generated detector-visible fixture files (Detector_Visible_Topology, History_Fixture, Evaluation_Fixture) per topology
  m1/private/         # True_Topology, Private_Mapping, Label_File, Oracle_Records, corruption specs, Fixture_Manifest — never read by anything under src/opsmem/detector (future)
results/
  m1/                 # test run output (stdout/exit code capture), M1_Report evidence, freezing commit id file
spikes/m0/            # untouched
results/m0/            # untouched except the one M0 commit in Requirement 1
```

`src/opsmem/simulator/` contains the Oracle and the Private_Mapping and is the only module that computes ground truth. `src/opsmem/fixtures/` orchestrates generation: it calls the Simulator/Oracle, writes detector-visible files under `fixtures/m1/`, and writes every private artifact — including the Fixture_Manifest itself (Requirement 6.10) — under `fixtures/m1/private/`. Nothing under `src/opsmem/fixtures/` is itself detector code, but it is not subject to the Requirement 3 import ban — only `src/opsmem/simulator/` is.

### Import isolation rule (Requirement 3.1–3.3)

`src/opsmem/simulator/__init__.py` and every module under it may import:
- the Python standard library (`random`, `dataclasses`, `typing`, `math`, `json` for self-contained serialization only),
- `src/opsmem/domain`.

They may **not** import, directly or transitively: `src/opsmem/detector`, `src/opsmem/contracts`, `src/opsmem/repository`, `src/opsmem/gateway`, `src/opsmem/evaluation`, `src/opsmem/fixtures`, or `relate`.

This is enforced mechanically, not just by convention: `tests/unit/test_import_isolation.py` parses the AST of every `.py` file under `src/opsmem/simulator/` and fails the build if any `import`/`from ... import` statement names a forbidden module, including inspecting transitive imports by walking the import graph of `src/opsmem/domain` too (to catch an accidental indirect dependency). This is a static, example-style check (Requirement 3.3), not a property test — there is nothing to vary.

### Detector-import guard (Requirement 6.14, 11.11)

A second static AST check, `tests/unit/test_detector_isolation.py`, runs over `src/opsmem/detector` once that directory exists and fails the build if any module there imports `src/opsmem/simulator`, `src/opsmem/fixtures`, or references a path under `fixtures/m1/private/`. While `src/opsmem/detector` does not yet exist (true throughout M1), the check passes vacuously — it is written now so that the guard exists from the first commit that creates the detector package, rather than being added reactively later.

### Oracle location and self-containment (Requirement 3.13)

The Oracle is implemented as a single file, `src/opsmem/simulator/oracle.py`, with no imports beyond `src/opsmem/domain` and `dataclasses`/`enum`/`typing`. This file alone (plus the domain types it references) is what gets handed to the Independent_Reviewer (Requirement 3.14) — it must be readable top-to-bottom without following imports into the rest of the simulator package.

### Independent review status (Requirement 3.14, 3.15, 9.23, 9.29)

Codex is named as the Independent_Reviewer (Owner Decision 14, amendment A10). This design does not claim the review has occurred. `docs/M1_REPORT.md` and `docs/PREREG.md` state the review as **not performed** until Codex's written findings exist in the repository; freezing (Requirement 9.23) is blocked on this in addition to the Owner's written approval.

## Components and Interfaces

### `domain` (existing, extended minimally)

Adds no new concepts beyond what the Requirements imply are already present: `Observation(execution_id, property_id, value, type, unit, observed_at, masked, conflict)`, `Execution(id, procedure_version_id, topology_id, outcome, action_time)`, `Outcome` enum (`SUCCESS`, `OVERLOAD`, `THERMAL_FAILURE`, `VERSION_INCOMPATIBLE`), and identifier type aliases. These are plain `@dataclass(frozen=True)` types with no behavior — M1 does not add detector logic here.

### `simulator.topology.TopologyGenerator`

```python
@dataclass(frozen=True)
class PrivateMapping:
    # Resolves each procedure target + true dependency edge to the property
    # identifiers the Oracle consumes. Shared_PSU_Property resolves to the
    # SAME property_id for both procedures (Requirement 2.15, 3.17).
    load_property_id: dict[str, str]        # procedure_id -> property_id
    capacity_property_id: dict[str, str]     # procedure_id -> property_id (shared PSU property_id when applicable)
    temperature_property_id: dict[str, str]  # procedure_id -> property_id
    version_property_id: dict[str, str]      # procedure_id -> property_id

@dataclass(frozen=True)
class TrueTopology:
    topology_id: str
    seed: int
    psus: tuple[Component, ...]
    components: tuple[Component, ...]
    procedures: tuple[ProcedureSpec, ...]    # exactly 2
    properties: tuple[PropertySpec, ...]     # 4 relevant + 8 unrelated per procedure target, relevance recorded here only
    true_edges: tuple[Edge, ...]             # true dependency edges
    private_mapping: PrivateMapping

@dataclass(frozen=True)
class DetectorVisibleTopology:
    topology_id: str
    components: tuple[Component, ...]         # no relevance flag
    property_ownership: tuple[PropertyOwnership, ...]  # {property_id, component_id, type, unit} — no `relevant` field
    procedure_targets: tuple[ProcedureTarget, ...]     # {procedure_id, version, target_component_id} — no dependency closure
    observed_graph: tuple[Edge, ...]           # equals true_edges in the uncorrupted condition

class TopologyGenerator:
    def generate(self, seed: int) -> TrueTopology: ...
    def generate_all(self, seeds: Sequence[int] = range(4101, 4113)) -> tuple[TrueTopology, ...]: ...
    def to_detector_visible(self, topology: TrueTopology) -> DetectorVisibleTopology: ...
```

`generate` is a pure function of `seed` (Requirement 2.2). It uses one `random.Random(seed)` instance per call, consumed in a single documented draw order (component count, PSU count, dependency edges, property assignment, unrelated-component placement, Private_Mapping resolution — exact order fixed in the source and mirrored in `docs/PREREG.md` before freeze, Requirement 2.8/2.12/9.1). It validates its own output against Requirement 2.3–2.5, 2.9, and 2.10 before returning; on violation it raises `TopologyGenerationError(seed, constraint)` (Requirement 2.7) rather than returning a malformed `TrueTopology`.

`to_detector_visible` is a pure projection: it strips every field a `DetectorVisibleTopology` must not carry (Requirement 6.12) — no relevance flag, no precomputed dependency closure, no Private_Mapping entry, no latent value, no expected outcome — leaving only components, property ownership, procedure targets, and the Observed_Graph edges. This projection function is the single place that enforces Requirement 6.12, so the invariant has one implementation to review rather than being re-derived at every call site.

Identifiers are namespaced by `topology_id` (e.g. `t4101-c03`) so that uniqueness across the 12 Topologies (Requirement 2.6) is true by construction, not by a post-hoc check — though the property test in the Testing Strategy still verifies it holds for the full generated set.

### `simulator.clock.SimulatedClock`

```python
class SimulatedClock:
    ORIGIN: ClassVar[datetime] = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)  # Requirement 9.1, amendment A8
    def history_action_time(self, topology_seed: int, index: int) -> datetime: ...   # ORIGIN + 120*index seconds, per-topology sequence
    def history_observation_time(self, action_time: datetime) -> datetime: ...        # action_time - 5s
    def eval_decision_time(self, topology_seed: int, state_index: int) -> datetime: ... # fixed offset strictly after all history times for that topology
    def eval_observation_time(self, decision_time: datetime) -> datetime: ...          # decision_time - 5s
```

Using one shared, injectable clock object (rather than ad hoc `timedelta` math scattered through the generator) makes the ordering invariant in Requirement 4.18/4.19/5.19/6.4 a single point of truth to test and to review. The origin `2026-01-01T00:00:00Z` is recorded here and must be transcribed into `docs/PREREG.md` verbatim (Requirement 9.1).

### `simulator.oracle.Oracle`

```python
class FailureCondition(Enum):
    OVERLOAD = "OVERLOAD"
    THERMAL_FAILURE = "THERMAL_FAILURE"
    VERSION_INCOMPATIBLE = "VERSION_INCOMPATIBLE"

PRECEDENCE: tuple[FailureCondition, ...] = (
    FailureCondition.OVERLOAD,
    FailureCondition.THERMAL_FAILURE,
    FailureCondition.VERSION_INCOMPATIBLE,
)

ACTION_DRAW_W: dict[str, float] = {"procedure_1": 45.0, "procedure_2": 25.0}  # Requirement 3.9, A5

@dataclass(frozen=True)
class LatentState:
    procedure_id: str
    load_w: float
    draw_w: float          # must equal ACTION_DRAW_W[procedure_id]; Simulator enforces this before calling evaluate
    capacity_w: float
    temperature_c: float
    component_version: str

@dataclass(frozen=True)
class OracleRecord:
    triggered: tuple[FailureCondition, ...]  # in precedence order
    outcome: Outcome

class UnknownProcedureError(Exception): ...
class UnknownVersionError(Exception): ...

class Oracle:
    def evaluate(self, state: LatentState) -> OracleRecord: ...
```

`evaluate` takes only a `LatentState` — no masked observations, no contract inputs, no detector output (Requirement 3.10). It computes the full triggered set (`load_w + draw_w > capacity_w`, `temperature_c > 40`, version-incompatibility per procedure) independently, orders it by `PRECEDENCE`, and returns `outcome = triggered[0]` or `SUCCESS` if empty (Requirement 3.4–3.8). `draw_w` is never sampled; the Simulator derives it strictly from `ACTION_DRAW_W[procedure_id]` (45 W for procedure 1, 25 W for procedure 2) and the Oracle rejects (via the Simulator's construction path, before `evaluate` is ever called with a mismatched value) any `LatentState` whose `draw_w` differs from the procedure definition (Requirement 3.9, A5). A `LatentState` built for a procedure identifier or `Procedure_Version` the `TrueTopology` does not define causes `UnknownProcedureError`/`UnknownVersionError` to be raised by the Simulator before an `OracleRecord` is produced (Requirement 5.16, A5) — the Oracle itself never silently labels an undefined procedure.

`OracleRecord` is never written into a detector-visible file; the Fixture_Generator is the only caller and it routes the record into the private Label_File. Changing only the Observed_Graph/Corrupted_Observed_Graph (never the true dependency edges the Private_Mapping resolves against) leaves the Oracle's outcome and `OracleRecord` unchanged (Requirement 3.19); changing any Unrelated_Property value also leaves it unchanged (Requirement 3.20), because `LatentState` is built exclusively from the four property identifiers the Private_Mapping names.

### `simulator.binding` — Private_Mapping resolution (Requirement 3.16–3.20, P0-3)

```python
def resolve_latent_state(
    topology: TrueTopology,
    procedure_id: str,
    property_values: Mapping[str, float | str],
) -> LatentState:
    mapping = topology.private_mapping
    if procedure_id not in {p.procedure_id for p in topology.procedures}:
        raise UnknownProcedureError(procedure_id)
    return LatentState(
        procedure_id=procedure_id,
        load_w=property_values[mapping.load_property_id[procedure_id]],
        draw_w=ACTION_DRAW_W[procedure_id],
        capacity_w=property_values[mapping.capacity_property_id[procedure_id]],
        temperature_c=property_values[mapping.temperature_property_id[procedure_id]],
        component_version=property_values[mapping.version_property_id[procedure_id]],
    )
```

This is the single function that binds a sampled property-value set to a `LatentState`, and it is deliberately a lookup through `PrivateMapping`, not a physical model (Requirement 3.16: "SHALL NOT implement a general physical simulation"). Because `PrivateMapping.capacity_property_id` maps both procedures to the *same* `property_id` string when they share a PSU (Requirement 2.15, 3.17), a Shared_PSU_Property's value is read from one property, satisfying Requirement 3.18 ("if the true dependency edges change so that the mapping resolves to a different PSU, the Simulator builds the LatentState from the newly resolved PSU property values") without any special-case code — `resolve_latent_state` always re-reads through the current mapping.

## Fixture_Generator Components

### `fixtures.generator.FixtureGenerator`

Owns the end-to-end pipeline per Topology: draw history, draw evaluation states, draw corruption spec, mask, label via Oracle, serialize, hash, write manifest. It is explicitly **not** part of `simulator/` and may import `simulator`, `domain`, `json`, `hashlib`, and the schema validation helpers — never `detector`/`contracts`/`repository`/`gateway`/`relate` either (Requirement 11.1), though that boundary is enforced by project convention and a repo-wide grep check in the Test_Suite rather than the stricter AST walk used for `simulator/`.

Five separate `random.Random` instances per Topology, each seeded from a distinct, documented formula so that no stream shares entropy with another, resolving Deviation 1 (history stream reuse removed):

| Stream | Seed formula | Range | Consumes draws for |
|---|---|---|---|
| topology | `topology_seed` | 4101..4112 | Topology structure (component/PSU/edge/property layout, Private_Mapping resolution) |
| history | `topology_seed + 4000` | 8101..8112 | History state sampling, attempt/success loop |
| evaluation | `topology_seed + 1000` | 5101..5112 | History_State / Drift_State sampling for the 100 test states |
| corruption | `topology_seed + 2000` | 6101..6112 | Edge removal/addition via `random.Random.sample` |
| masking | `topology_seed + 3000` | 7101..7112 | Per-observation mask decisions, one continuous stream per Topology |

Each stream is a separate `random.Random` object constructed independently from its own seed — the five streams are **not** claimed to be statistically independent (Requirement 2.14 forbids that claim); they are five separate seeded generators whose output sequences do not change with another stream's draw count (Requirement 2.11, 2.14, 4.20). Before generating any fixture, the Fixture_Generator checks all five Stream_Seeds across all 12 Topologies (60 values) for pairwise equality and raises `DuplicateStreamSeedError(stream_a, stream_b, seed_value)` naming the two colliding streams and the seed if any two match (Requirement 2.13) — with the formulas above this check is a static sanity guard that always passes, but it runs before generation regardless, so a future formula change cannot silently collide. All five Stream_Seeds per Topology are recorded in both the Fixture_Manifest (Requirement 2.12, 7.6) and `docs/PREREG.md` (Requirement 2.12, 9.1), together with the exact draw order within each stream.

### `fixtures.corruption`

```python
def canonical_edge_id(edge: Edge) -> str:
    return f"{edge.from_id}->{edge.to_id}"

def corruption_spec(topology: TrueTopology, seed: int) -> CorruptionSpec:
    true_edges_sorted = sorted(topology.true_edges, key=canonical_edge_id)
    e = len(true_edges_sorted)
    n_remove = math.floor(0.30 * e + 0.5)
    n_add = math.floor(0.10 * e + 0.5)
    rng = random.Random(seed)
    removed = rng.sample(true_edges_sorted, n_remove)                 # draw 1: removed edges
    non_edge_pairs_sorted = sorted(all_non_edges(topology), key=canonical_edge_id)  # ordered pairs, true edges and self-loops excluded
    added = rng.sample(non_edge_pairs_sorted, n_add)                   # draw 2: added edges, same rng/stream, in this order
    ...
```

`random.Random.sample` is the single corruption algorithm (Requirement 5.9, A1) — the shuffle-and-slice algorithm is explicitly not used. The draw order is fixed and documented here: first `sample` over the true edges sorted by canonical edge id to pick removed edges, then `sample` over the non-edge pairs sorted by canonical pair id (ordered component pairs that are not true edges and are not self-loops) to pick added edges, both draws from the same corruption-stream `Random` instance. This order is transcribed into `docs/PREREG.md` before freeze (Requirement 5.9, 9.18). The Fixture_Manifest's private corruption record stores `true_edge_count`, `removed_count`, `added_count`, achieved removal rate, and achieved addition rate (Requirement 5.10).

The Oracle is never called with the corrupted graph — `CorruptionSpec` and the `Corrupted_Observed_Graph` only ever accompany an Evaluation_Fixture as separate artifacts, and only the `Corrupted_Observed_Graph` (in the same schema as the ordinary Observed_Graph) is written to the detector-visible file for the graph-corruption condition; the original true graph, the removed-edge list, the added-edge list, the corruption specification, and any reference to it are never exposed there (Requirement 5.13, 6.13). Oracle labels are computed from the true latent state exactly as for the uncorrupted case (Requirement 5.7).

### `fixtures.masking`

```python
def mask_observations(
    observations_in_deterministic_order: Sequence[Observation],  # ordered: procedure_id, then state index, then property_id
    masking_stream: random.Random,   # one continuous Random instance per Topology, NOT reseeded per state
    rate: float = 0.10,
) -> tuple[Observation, ...]:
    return tuple(
        replace(obs, value=None, masked=True) if masking_stream.random() < rate else replace(obs, masked=False)
        for obs in observations_in_deterministic_order
    )
```

The masking stream is constructed once per Topology from seed `topology_seed + 3000` and passed by reference through the whole evaluation-state generation pass for that Topology — it is never reconstructed per state (Requirement 5.4). Observations, including the contract-input observations (availability, maintenance, permission), are consumed in the fixed deterministic order: procedure identifier, then evaluation state index, then property identifier (Requirement 5.4). One `masking_stream.random() < rate` draw happens per observation in that order. Masked observations keep every field except `value`, which becomes an explicit JSON `null` with `masked=true` (Requirement 5.18); the original value is held only in the `LatentState`/Label_File path and is never passed to this function's output.

### `fixtures.h0.match_h0_history`

```python
@dataclass(frozen=True)
class MatchedHistories:
    own_matched: dict[str, tuple[Execution, ...]]       # per shared property, target procedure's matched executions
    foreign_matched: dict[str, tuple[Execution, ...]]   # per shared property, foreign procedure's matched executions
    coverage: float  # relative to the target procedure's observed closure in the Observed_Graph

def match_h0_history(
    target_history: HistoryFixture,
    foreign_history: HistoryFixture,
    target_observed_closure: frozenset[str],
) -> MatchedHistories:
    shared_properties = target_history.property_ids & foreign_history.property_ids
    own_matched: dict[str, tuple[Execution, ...]] = {}
    foreign_matched: dict[str, tuple[Execution, ...]] = {}
    for prop in shared_properties:
        own_eligible = distinct_eligible_successful_executions(target_history, prop)     # conflicting obs excluded
        foreign_eligible = distinct_eligible_successful_executions(foreign_history, prop)  # conflicting obs excluded
        n = min(len(own_eligible), len(foreign_eligible))
        own_matched[prop] = earliest_n_by_simulated_clock(own_eligible, n)
        foreign_matched[prop] = earliest_n_by_simulated_clock(foreign_eligible, n)
    coverage = len(shared_properties) / len(target_observed_closure) if target_observed_closure else float("nan")
    return MatchedHistories(own_matched, foreign_matched, coverage)
```

This resolves Deviation 8: the function now returns **both** the own-procedure matched history and the foreign-procedure matched history, each holding the same count of distinct eligible successful Executions per shared property (Requirement 9.4, P0-4), with conflicting execution-property observations excluded from eligibility before the earliest-`n` selection runs. It is called once per `Matching_Direction` (target=procedure 1/foreign=procedure 2, and target=procedure 2/foreign=procedure 1), and both directions are reported separately, never pooled into one number (Requirement 9.4, 9.5, 8.21). `coverage` is computed relative to the target procedure's observed closure in the Observed_Graph (Requirement 9.5) — this is the detector-facing, oracle-agnostic coverage number; a second, privately-computed oracle-relative coverage (using the true dependency closure) is computed only by the evaluator in `fixtures/private` tooling and is never exposed to the detector (Requirement 9.5). If `target_observed_closure` is empty, coverage is reported as not-a-number and the caller (evaluation tooling, not M1) treats that as INCONCLUSIVE rather than zero — M1 itself does not compute or report a gate decision (Requirement 11.3).

This function lives in `fixtures/` (not `simulator/`) because it is an evaluation-arm concern, not ground truth — it only rearranges already-generated history, never calls the Oracle, and is exercised at generation time only to the extent M1 needs to prove the matching procedure is well-defined and deterministic (Requirement 9.3/9.4); M1 does not run the actual H0 evaluation, nor does it compute the C_full/C_matched/H0 comparison itself (Requirement 11.3) — this function and its unit test exist so that later M2 code can call it unchanged for both the H0 arm and for selecting the `C_matched` comparator (the same matched-own-procedure history restricted to the matched property scope, as distinct from `C_full`, which is the primary graph-scoped arm reported over the full history. `docs/PREREG.md` records that `C_matched` and `H0` are compared only on identical cases and identical property scope, Requirement 9.7).

### Fixture Manifest and canonical JSON (`fixtures.manifest`, `fixtures.canonical_json`)

```python
def canonical_dumps(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"

def sha256_file(path: Path) -> str: ...

SOURCE_MODULES_HASHED = (
    "src/opsmem/simulator/topology.py",
    "src/opsmem/simulator/oracle.py",
    "src/opsmem/simulator/clock.py",
    "src/opsmem/simulator/binding.py",
    "src/opsmem/domain/__init__.py",       # and every other domain module
    "src/opsmem/fixtures/generator.py",
    "src/opsmem/fixtures/corruption.py",
    "src/opsmem/fixtures/masking.py",
    "src/opsmem/fixtures/h0.py",
    "src/opsmem/fixtures/canonical_json.py",
    "src/opsmem/fixtures/manifest.py",
    # ... every schema file under src/opsmem/fixtures/schemas/
)

@dataclass(frozen=True)
class ReproducibleContent:
    stream_seeds: dict[str, dict[str, int]]   # per topology: {topology, history, evaluation, corruption, masking}
    attempt_counts: dict[str, dict[str, int]]
    success_counts: dict[str, dict[str, int]]
    failure_counts: dict[str, dict[str, int]]
    evaluation_state_counts: dict[str, int]
    file_hashes: dict[str, str]               # relative_path -> sha256, EXCLUDES the manifest file itself (Req 7.8)
    source_hashes: dict[str, str]              # module path -> sha256, covers SOURCE_MODULES_HASHED
    prereg_hash: str
    protocol_hash: str
    python_version: str
    jsonschema_version: str
    hypothesis_version: str
    input_commit: str

@dataclass(frozen=True)
class RuntimeMetadata:
    generated_at: datetime
    host_name: str
    elapsed_seconds: float

@dataclass(frozen=True)
class FixtureManifest:
    reproducible: ReproducibleContent
    runtime: RuntimeMetadata
```

`canonical_dumps` sets `allow_nan=False` (Requirement 7.5, A2) so a stray `NaN`/`Infinity` in a fixture object fails serialization loudly rather than producing non-interoperable JSON; the property/unit test for this constructs an object with a `float("nan")` field and asserts the write raises rather than succeeds (Requirement 8.23).

`ReproducibleContent` and `RuntimeMetadata` are modeled as two separate dataclasses nested in one manifest object specifically so that the reproducibility test (Requirement 7.10/7.11) can diff `ReproducibleContent` structurally and ignore `RuntimeMetadata` entirely, rather than relying on a hand-maintained field-exclusion list that could silently rot. `file_hashes` excludes the manifest's own file (Requirement 7.8, A4) — the hash map is built from every other fixture file before the manifest itself is serialized, so there is no self-reference to resolve. `source_hashes` covers every module in `SOURCE_MODULES_HASHED`, i.e. every supporting module whose code can affect fixture content (Requirement 7.7, A4), plus the Oracle and generator source, the schema files, `docs/PREREG.md`, and `docs/EXPERIMENT_PROTOCOL.md`. The freezing commit identifier is never embedded in the manifest (Requirement 7.8); it is written to `results/m1/freezing_commit.txt` only after the freeze commit exists (Requirement 9.26).

The entire `FixtureManifest` — being itself listed as a `Private_Fixture` (Requirement 6.10) — is written under `fixtures/m1/private/manifest.json`, not under the detector-visible `fixtures/m1/` tree. This resolves Deviation 6.

Record sort order for canonical JSON (Requirement 7.5) is: fixture arrays are sorted by their declared natural key (`execution_id` for Executions, `(execution_id, property_id, observed_at)` for Observations, `state_id` for evaluation states) before serialization, so that two independently-ordered-but-equal in-memory collections always serialize identically. For conflicting duplicate Observations (same execution id and property id, different values), stable tie-breaking orders records of that pair by observed time, then by generation sequence number, then by the canonical JSON text of the value (Requirement 4.13, A3), so output order is deterministic even among records with identical timestamps.

## Data Models

### Detector-visible files (per Topology, per procedure where noted)

**Detector_Visible_Topology** (two files per Topology, `fixtures/m1/{topology_id}/topology_view_1.json` and `topology_view_2.json`, one carrying the true edges and one the Corrupted_Observed_Graph; both use identical neutral naming, with fixture_id suffixes `-topology-view-1` / `-topology-view-2`; which slot holds the clean variant is fixed per Topology by seed parity (even: view 1; odd: view 2) and recorded only in the private corruption spec) — schema `topology.schema.json`:
fields: `schema_version`, `fixture_id`, `topology_id`, `components[]` (`{component_id, kind}` — no relevance flag), `property_ownership[]` (`{property_id, component_id, type, unit}` — no `relevant` field, no Relevant_Property identification), `procedure_targets[]` (`{procedure_id, version, target_component_id}` — no dependency closure), `observed_graph[]` (`{from, to}` — the true edges in the uncorrupted condition, or the Corrupted_Observed_Graph edges in the graph-corruption condition; never both, never a reference to which). This resolves Deviation 5: there is no `relevant` flag and no precomputed dependency closure anywhere in this file (Requirement 6.12).

**Naming projection (ADR-004, owner approved 2026-12-06).** Internal property ids (for example `t4101-psu02-load_w`, `t4101-c01-vibration`) end in role words and are used unchanged by the generator, the Oracle, the binding and every private file. In every detector-visible file, property ids are renamed by one projection step (`src/opsmem/fixtures/projection.py`, scheme `sha256-sorted-opaque-v1`): each non-contract property gets `<topology_id>-pNN`, numbered in ascending `sha256(internal_id)` order; contract inputs (availability, maintenance, permission) keep their readable internal ids. `property_ownership` and observation lists are sorted by the visible id. The internal-to-visible map is private (`fixtures/m1/private/{topology_id}/id_map.json`, schema `id_map.schema.json`) and is recorded in the manifest (`naming_projection`). Sampling is unchanged because the projection runs after generation.

**History_Fixture** (`fixtures/m1/{topology_id}/history_{procedure_id}.json`, plus a `_sparse` variant) — schema `history.schema.json`:
array of `Execution` records: `{execution_id, procedure_version_id, topology_id, action_time, outcome, observations: [{property_id, value, type, unit, observed_at, conflict: bool}]}`, where `observations` includes the contract-input observations (availability, maintenance, permission) recorded like any other boolean-typed Observation (Requirement 4.4, 7.1). `outcome` is the Oracle's returned `Outcome` string — present here because history outcomes are *not* held-out labels, they are the record of what already happened (Requirement 6.9); this is distinct from an Evaluation `Outcome_Label`. Identical duplicate Observations (same execution id, property id, and value) keep both raw rows but count as one distinct execution observation in manifest counts (Requirement 4.11); conflicting duplicates (same execution id and property id, different values) keep both raw rows and are marked with `conflict: true` on every record of the pair (Requirement 4.12).

**Evaluation_Fixture** (`fixtures/m1/{topology_id}/eval_{procedure_id}.json`) — schema `evaluation.schema.json`:
array of state records: `{state_id, procedure_version_id, topology_id, regime: "history"|"drift", decision_time, observations: [{property_id, value_or_null, type, unit, observed_at, masked: bool}]}`, where `observations` includes the contract-input observations subject to the same masking as any other observation (Requirement 5.4, 7.1). **Never contains, and no key from the Label_File schema other than shared identifier keys**: `outcome`, `outcome_label`, `oracle_record`, `case_class`, `corruption_spec_id` or any corruption specification reference, the original value of a masked observation, or an expected counterexample/holdout outcome (Requirement 6.2, 6.11, 6.13). This resolves Deviation 5's `corruption_spec_id` removal. This exclusion is a property-tested invariant (see Correctness Properties, Property 18), not just a documentation note.

**Fixture_Manifest schema** (`fixtures/schemas/manifest.schema.json`) validates the *private* manifest object (see Data Models, Private files) even though the schema file itself lives alongside the other schemas under `src/opsmem/fixtures/schemas/` — schemas are source, not fixture output, so they are not subject to the detector-visible/private file split.

### Private files

All of the following live under `fixtures/m1/private/`, a path prefix that `src/opsmem/detector` must not import or load (Requirement 6.10, 11.11), enforced by the static check in `tests/unit/test_detector_isolation.py`.

**True_Topology** (`fixtures/m1/private/{topology_id}/true_topology.json`) — schema `true_topology.schema.json`:
everything in `DetectorVisibleTopology` plus `true_edges[]`, `relevant: bool` per property, and the `private_mapping` object (`load_property_id`, `capacity_property_id`, `temperature_property_id`, `version_property_id`, each a `{procedure_id: property_id}` map, with the Shared_PSU_Property's `capacity_property_id` identical across both procedures per Requirement 2.15/3.17).

**Label_File** (`fixtures/m1/private/{topology_id}/labels_{procedure_id}.json`) — schema `label.schema.json`:
keyed by `(topology_id, procedure_id, state_id)`, each entry: `{outcome, oracle_record: {triggered: [...], outcome}, latent_state: {procedure_id, load_w, draw_w, capacity_w, temperature_c, component_version}}`. Also holds the labels and expected outcomes of Holdout_States and every counterexample fixture (Requirement 5.13, 5.17, A7). `docs/PREREG.md` states that M2 detector code must not load anything under `fixtures/m1/private/`.

**Corruption spec** (`fixtures/m1/private/{topology_id}/corruption.json`) — schema `corruption.schema.json`:
`{corruption_id, topology_id, seed, true_edge_count, removed_edges: [...], added_edges: [...], removal_rate_achieved, addition_rate_achieved}`. Private because it names the true graph and the removed/added edges directly (Requirement 6.13).

**Fixture_Manifest** (`fixtures/m1/private/manifest.json`) — schema `manifest.schema.json`:
per-topology block with `stream_seeds: {topology, history, evaluation, corruption, masking}`, `attempt_counts, success_counts, failure_counts, evaluation_state_counts`, file hash map `{relative_path: sha256}` covering every detector-visible and private fixture file except the manifest itself, plus top-level `source_hashes` (one entry per module in `SOURCE_MODULES_HASHED`), `prereg_hash, protocol_hash, python_version, jsonschema_version, hypothesis_version, input_commit`. Does **not** contain the freezing commit id (Requirement 7.8) — that is written to `results/m1/freezing_commit.txt` only after the freeze commit exists.

### Counterexample and holdout fixtures

Stored under `fixtures/m1/counterexamples/cx01..cx07/<part>.json` with neutral ids (ADR-004): the `cx` numbers follow ascending `sha256(fixture name)`, so neither the number nor the path names the category. Fixture_ids, state_ids and execution_ids use the same `cxNN` (for example `t4101-cx02-evaluation`, `t4101-procedure_1-cx02-s000`). The name-to-`cx` mapping and each fixture's category (`primary | counterexample | holdout`) are private (`fixtures/m1/private/counterexamples/cx_map.json`, and the manifest's `file_categories`), so the "excluded from Primary_Evaluation_Set" invariant (Requirement 5.13, 9.19) is enforced by the manifest category rather than by visible names. Private parts stay under `fixtures/m1/private/counterexamples/<name>/`. Per Requirement 5.17/Deviation 9, the unknown-Procedure_Version counterexample is a **detector-visible** record only (it lives under `fixtures/m1/`, not `fixtures/m1/private/`) — the Simulator still rejects the unknown version when asked to label it (raising `UnknownVersionError`, exercised by this fixture's unit test), so the fixture never requires the Oracle to label an undefined version; its *expectation* (that the downstream detector reports UNKNOWN) is recorded only in the private Label_File, not in the fixture itself. The empty-closure, missing-edge, mixed-regime, and duplicate-observation counterexamples remain private end-to-end, with their expectations stored only in `fixtures/m1/private/`.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Topology generation is deterministic

For any seed, generating a TrueTopology twice with the same seed and library versions produces byte-identical canonical-JSON serializations, and the derived DetectorVisibleTopology is likewise byte-identical.

**Validates: Requirements 2.2**

### Property 2: Topology structural invariants hold

For any seed used to generate a TrueTopology, the result has 2 to 3 PSUs, 4 to 8 actuated components, exactly two procedures whose dependency closures share at least one PSU, exactly four relevant properties and eight unrelated properties assigned per procedure target, and at least one component with no dependency path from either procedure.

**Validates: Requirements 2.3, 2.4, 2.5, 2.9**

### Property 3: Identifiers are globally unique

For the full set of 12 generated Topologies, no procedure, version, component, or property identifier appears in more than one Topology.

**Validates: Requirements 2.6**

### Property 4: Random streams are separately seeded and draw-count independent

For any Topology and any pair of distinct named streams among {topology, history (seed+4000), evaluation (seed+1000), corruption (seed+2000), masking (seed+3000)}, increasing the number of draws consumed from one stream before the other streams are used leaves the sequence of values produced by every other stream unchanged. No claim of statistical independence is made or tested.

**Validates: Requirements 2.11, 2.14, 4.20**

### Property 5: Stream seeds are pairwise distinct

For the full set of five Stream_Seeds across all 12 Topologies (60 values), no two are equal; if a hypothetical seed assignment produced a collision, generation raises `DuplicateStreamSeedError` naming both streams and the seed before any fixture is written.

**Validates: Requirements 2.13**

### Property 6: Sampled values respect declared distributions

For any generated History_State or Drift_State, every sampled numeric property lies within its declared inclusive bounds (including the 25–100 W shifted load range for the second procedure's history) and every sampled categorical property is one of its declared categories.

**Validates: Requirements 4.1, 4.2, 5.3**

### Property 7: History generation loop respects its bounds

For any history generation run, the number of attempts never exceeds 1000 and the number of retained successful Executions never exceeds 30, and generation stops as soon as the 30th success is recorded.

**Validates: Requirements 4.5**

### Property 8: Execution outcome always equals the Oracle's judgment

For any sampled state used to build a history Execution, the Execution's recorded `outcome` equals `Oracle.evaluate(resolve_latent_state(...)).outcome`, and every Execution — success or failure — is retained in the History_Fixture.

**Validates: Requirements 4.6, 6.9**

### Property 9: Sparse history is a deterministic prefix

For any full History_Fixture with 30 or more successful Executions per procedure, the sparse derived history equals the first 10 successful Executions in generation order, for both procedures.

**Validates: Requirements 4.8**

### Property 10: History observations precede their action

For any History_Fixture, every Observation's `observed_at` is strictly earlier than the `action_time` of the Execution it belongs to.

**Validates: Requirements 4.9**

### Property 11: Manifest counts match actual generation counts

For any generation run, the attempt, success, and failure counts recorded in the Fixture_Manifest for a Topology/procedure equal the counts of attempted, successful, and failed Executions actually present in that procedure's history output.

**Validates: Requirements 4.17**

### Property 12: Simulated clock ordering and offsets are exact

For any Topology, consecutive history Execution action times occur in the fixed generation order exactly 120 seconds apart; every history Observation occurs exactly 5 seconds before its Execution's action time; every evaluation Observation occurs exactly 5 seconds before its state's decision time; every unmasked evaluation Observation falls within 60 seconds of its state's decision time; and every evaluation Observation's timestamp is strictly later than every history action timestamp in the same Topology.

**Validates: Requirements 4.18, 4.19, 5.19, 6.4**

### Property 13: Oracle precedence and record completeness

For any latent state, the Oracle's returned outcome equals the first condition triggered among OVERLOAD (`load + draw > capacity`), THERMAL_FAILURE (`temperature > 40`), VERSION_INCOMPATIBLE (v3 for procedure 1 or v1 for procedure 2), in that fixed precedence order, or SUCCESS if none is triggered; and the Oracle_Record's `triggered` list equals exactly the set of conditions actually met by that state, in precedence order.

**Validates: Requirements 3.4, 3.5, 3.6, 3.7, 3.8, 3.12**

### Property 14: Action draw is fixed by procedure definition

For any `LatentState` built by `resolve_latent_state`, `draw_w` equals `ACTION_DRAW_W[procedure_id]` (45 W for procedure 1, 25 W for procedure 2) regardless of any sampled value; a `LatentState` constructed with a mismatched `draw_w` is never passed to `Oracle.evaluate` by the Simulator.

**Validates: Requirements 3.9**

### Property 15: Evaluation labels always equal the Oracle's judgment on the unmasked state

For any generated evaluation state, its `Outcome_Label` in the Label_File equals `Oracle.evaluate(unmasked_latent_state).outcome`, independent of which observations were masked for the detector-visible copy.

**Validates: Requirements 5.5**

### Property 16: Graph corruption is deterministic and well-formed

For any Topology and corruption seed, the number of removed edges equals `floor(0.30 * E + 0.5)` and the number of added edges equals `floor(0.10 * E + 0.5)` where E is the true edge count; the same seed always selects the same removed and added edges via `random.Random.sample` in the documented draw order (removed edges first, then added edges, from one `Random` instance); no added edge duplicates a true edge or is a self-loop; and the Oracle label for any state is unaffected by whether the corrupted or true graph is used.

**Validates: Requirements 5.7, 5.8, 5.9, 5.10**

### Property 17: Masking is deterministic and never leaks the original value

For any Topology's full ordered observation sequence (procedure, then state index, then property) and masking seed, running the one continuous masking stream over that sequence is reproducible from the seed; every masked observation is written with an explicit null value and `masked=true`; every unmasked observation is written with its real value and `masked=false`; and no detector-visible file contains the pre-masking value of a masked observation.

**Validates: Requirements 5.4, 5.18**

### Property 18: Detector-visible fixtures never contain private-only fields

For any generated Evaluation_Fixture, History_Fixture, or DetectorVisibleTopology, serializing it contains no `outcome_label`, `oracle_record`, `case_class`, `relevant` flag, dependency closure, Private_Mapping entry, `corruption_spec_id`, removed/added edge list, or masked-observation original value, and contains no key that belongs to the True_Topology or Label_File schema but not to the shared identifier keys.

**Validates: Requirements 6.2, 6.11, 6.12, 6.13, 6.15**

### Property 19: Label_File entries are complete and correctly keyed

For any generated Label_File, every entry is addressable by its `(topology_id, procedure_id, state_id)` key and contains a non-null `outcome`, `oracle_record`, and unmasked `latent_state`.

**Validates: Requirements 6.3**

### Property 20: Fixture serialization round-trips

For any valid fixture object (DetectorVisibleTopology, TrueTopology, History_Fixture, Evaluation_Fixture, Label_File, Fixture_Manifest, corruption spec) with no NaN/Infinity field, serializing, parsing, and serializing again produces byte-identical output.

**Validates: Requirements 7.4**

### Property 21: Non-finite values are rejected, not serialized

For any fixture object containing a NaN or infinite float field, canonical serialization raises rather than producing output.

**Validates: Requirements 7.5, 8.23**

### Property 22: Generation is fully reproducible except for runtime metadata

For any fixed set of inputs (seeds, counts, library versions, input commit), running the full generation pipeline twice from a clean output directory produces identical `ReproducibleContent` in the manifest, including identical per-file hashes and identical source-module hashes, while `RuntimeMetadata` (wall-clock timestamps, host name, elapsed time) is excluded from that comparison and may differ. The manifest's own file hash map never contains an entry for the manifest file itself.

**Validates: Requirements 7.8, 7.10, 7.11**

### Property 23: Fixture records carry their required fields

For any generated fixture record of a given type (Topology component/edge/property, Execution, Observation, evaluation state), the record contains every field required for that type: identifier, seed lineage, topology/procedure/version identifiers, property identifier, value, type, unit, observed time, and — where applicable — `outcome` (history only) or `masked` (evaluation only).

**Validates: Requirements 7.13**

### Property 24: H0 matching produces equal, conflict-free, directionally-separate matched histories

For any Topology and either Matching_Direction, `match_h0_history` returns both an own-procedure matched history and a foreign-procedure matched history such that, for every shared property, both contain the same number of distinct eligible successful Executions (the smaller of the two procedures' per-property eligible counts), no execution with a conflicting execution-property observation appears in either matched history, the retained Executions are the earliest in Simulated_Clock order, and the two Matching_Directions (procedure 1 target / procedure 2 foreign, and procedure 2 target / procedure 1 foreign) produce independently computed, independently reported results.

**Validates: Requirements 9.3, 9.4, 8.21**

### Property 25: Unknown procedure and version identifiers are rejected before labeling

For any procedure identifier or Procedure_Version not defined by a Topology, requesting a latent state, an Execution, or a label for it raises `UnknownProcedureError` or `UnknownVersionError` and produces no state, Execution, or label.

**Validates: Requirements 5.16**

## Error Handling

- `TopologyGenerationError(seed, constraint)` — raised by `TopologyGenerator.generate` when a generated TrueTopology violates a structural constraint, including the zero-relevant-property case (Requirement 2.7, 2.10). Caught at the top-level `fixtures` CLI entry point and reported with the seed and constraint name; generation for that seed aborts, other seeds are unaffected. The zero-relevant-property counterexample fixture is constructed deliberately to trigger this path and asserts the error, rather than bypassing it (Requirement 2.10).
- `DuplicateStreamSeedError(stream_a, stream_b, seed_value)` — raised before any fixture is generated if two Stream_Seeds among the five streams of all 12 Topologies collide (Requirement 2.13).
- `HistoryShortfallWarning` — not an exception; when fewer than 30 successes occur within 1000 attempts, `FixtureGenerator` records the shortfall in the manifest and continues (Requirement 4.7). No resampling occurs.
- `UnknownProcedureError(procedure_id)` / `UnknownVersionError(procedure_id, version)` — raised by `resolve_latent_state` and by evaluation-state generation when asked to produce a state, Execution, or label for an identifier the TrueTopology does not define (Requirement 5.16, A5); the corresponding deterministic counterexample fixtures (empty-closure, unknown-version) construct this condition intentionally and assert the error is raised, they do not bypass it. The unknown-Procedure_Version fixture is detector-visible as a record, but the Simulator still raises this error when asked to label it (Requirement 5.17).
- `OracleLabelError(topology_seed, state_index)` — raised if a Drift_State's latent values are somehow incomplete and the Oracle cannot compute a label (Requirement 5.15); given the fixed distributions this should be unreachable in normal generation and exists as a defensive guard exercised only by a constructed test input.
- `SchemaValidationError` — raised by the schema-validation step (using the pinned `jsonschema` validator, Requirement 7.14, A6) on every fixture write (Requirement 7.3); a failed write aborts the run rather than writing a partially-valid file. The CLI surfaces the file path and the JSON Schema error path.
- `ManifestHashMismatchError` — raised by the separate verification command (not the generator) when a fixture file's SHA-256 no longer matches the manifest; the command prints the offending file and exits non-zero (Requirement 7.9). It is deliberately a separate command from `generate`, so that verification can run against a fixture set without re-running generation.
- `NonFiniteValueError` — surfaced as a `ValueError` from `json.dumps(..., allow_nan=False)` inside `canonical_dumps` when a NaN or infinite float reaches serialization (Requirement 7.5, A2); not caught and suppressed, since a non-finite value in a fixture indicates a generation bug, not a recoverable condition.
- Import-isolation and network/dependency-boundary violations (Requirements 3.1–3.3, 6.14, 7.12) are caught at test-collection time, not at runtime — there is no runtime guard inside `simulator/` against importing a forbidden module, since the static AST checks in `tests/unit/test_import_isolation.py` and `tests/unit/test_detector_isolation.py` are the enforcement mechanism and are treated as build-breaking tests, not recoverable error paths.

## Testing Strategy

### Unit and example-based tests (`tests/unit/`)

Cover everything classified EXAMPLE or EDGE_CASE in the prework, including: the exact-capacity and 40°C/41°C Oracle boundaries and the G7 pair (65 W load / 45 W draw at 100 W vs 150 W capacity) (Requirement 8.2, 8.3); the fixed action draw (45 W procedure 1, 25 W procedure 2) and its rejection path (Requirement 8.22, A5); import isolation via AST walk for `src/opsmem/simulator` and the vacuous-pass detector-isolation check for `src/opsmem/detector` (Requirement 3.1–3.3, 6.14, 8.10); the deterministic counterexample fixtures (duplicates/conflicts, mixed-regime, missing-edge, empty-closure, unknown-version) and their recorded expectations (Requirement 2.10, 4.13–4.15, 5.17); the shortfall path and sparse n=10 path (Requirement 4.7, 4.8 — the latter double-checked here as a concrete example in addition to the general property); the four Holdout_States checked against the Oracle with their expanded field values (Requirement 5.11, 5.12, 8.11); schema-per-fixture-type write-and-validate tests using the pinned `jsonschema` validator, including contract-input observations and the masked-null behavior (Requirement 7.1–7.3, 7.14, A6); manifest content tests comparing recorded fields to actual run data, confirming the manifest excludes its own file hash and includes every `SOURCE_MODULES_HASHED` entry (Requirement 7.6–7.8, 8.24, A4); the hash-mismatch verification command test (Requirement 7.9); canonical JSON's `allow_nan=False` rejection of NaN/Infinity and stable tie-breaking of conflicting duplicate records (Requirement 8.23, A2, A3); the H0 matching function on a small constructed pair of histories, for both Matching_Directions, confirming equal per-property counts and conflict exclusion (Requirement 9.3, 9.4, 8.21); frequency/tolerance checks for category and contract-input probabilities under fixed seeds (Requirement 4.4, 8.6); the Stream_Seed duplicate guard (Requirement 2.13, 8.12).

Unit tests stay deliberately few per behavior — one or two representative examples each — because the property tests below are what cover the input space; this follows the project's own testing-strategy balance (avoid redundant example tests once a property test covers the general case). Per Requirement 8.25, the 12 Topology seeds, the fixed counterexample fixtures, H0 matching, and deterministic generation are exercised with **parametrized pytest**, not Hypothesis — these are fixed, enumerable cases, not a space to randomize over.

### Property-based tests (`tests/properties/`)

PBT is appropriate here: the Oracle, generators, masking, and corruption are pure functions over large structured input spaces (seeds, latent states, observation sets), and round-trip/invariant/metamorphic properties apply directly — this is the parsers-and-transformations case PBT is designed for, not IaC, UI, or CRUD. Per Requirement 8.25, Hypothesis is used **selectively** — for Oracle boundaries, masking, and serialization round-trip — not for every property; properties that are really about the fixed 12-seed enumeration (Property 3, Property 4b) are implemented as parametrized pytest instead of Hypothesis, since there is no infinite input space to randomize there.

Library: **Hypothesis** (`hypothesis>=6`, pinned to an exact version recorded in the Fixture_Manifest), the standard Python property-based testing library, added as a pinned dev dependency (Requirement 8.25, 11.10; not yet installed in `.venv312` as of this design — installation is a task, not a design decision). Each Hypothesis-based property test is configured with `@settings(max_examples=100)` at minimum (Requirement's 100-iteration minimum), and tagged with a comment naming the design property it implements, in the form:

`# Feature: m1-simulator-fixtures, Property {n}: {property title}`

Each property in Correctness Properties that is suited to randomized generation is implemented as one Hypothesis test using a generator (Hypothesis `strategies`) for the relevant input type (seeds as `st.integers()`, latent states as a composite strategy over the declared bounds, observation lists as `st.lists(...)`, etc.). Where a property requires two independent runs of the generator (determinism, reproducibility), the test strategy generates one input and the test body runs the function twice and compares.

Property-to-requirement traceability for tagging purposes is the numbered list already given in the Correctness Properties section above; `tests/properties/` file layout mirrors it one test module per property group (`test_topology_properties.py`, `test_oracle_properties.py`, `test_history_properties.py`, `test_evaluation_properties.py`, `test_schema_properties.py`, `test_manifest_properties.py`, `test_h0_properties.py`).

### Integration tests (`tests/integration/`)

Full-pipeline tests that are too expensive or too holistic for a 100-iteration property test, kept to **at most two full generation runs total** across the whole suite (Requirement 8.26, 11.10): running `generate` twice from a clean directory and diffing `ReproducibleContent` (Property 19 is unit-level per-function; this integration test is the end-to-end version across the whole manifest, and these two runs are the two full pipelines the suite allows) (Requirement 7.10, 8.16, 8.26); confirming the Primary_Evaluation_Set contains exactly 2,400 states with no counterexample or holdout among them (Requirement 5.2, 8.15); confirming identical evaluation states are produced regardless of which Arm would consume them, i.e. evaluation-state generation takes no Arm parameter at all (Requirement 5.14); confirming `results/m1/` captures the Test_Suite's own raw stdout and exit code (Requirement 8.17).

### Running the suite

Single documented command on native Windows, Python 3.12.10 (Requirement 8.1):

```
python -m pytest tests/ -v
```

run from the repository root with `.venv312` activated; raw output and exit code are redirected to `results/m1/pytest_output.txt` and `results/m1/pytest_exit_code.txt` by the M1 report-generation step, not by pytest itself (Requirement 8.17).

### Deviation discipline

No test is weakened, skipped, or deleted to obtain a pass; any change to a test's assertions or scope is recorded in `docs/M1_REPORT.md` with date and reason (Requirement 8.18). This applies during implementation (a later phase), but the test plan above is written so that each test's purpose is traceable to one acceptance criterion or property, making an unrecorded weakening easy to spot in review.

## Resolution of Deviations From the Previous Design

This design supersedes the prior version on exactly the points `requirements.md`'s "Deviations From the Previous Version of This Document" section calls out:

1. **History stream seed** is `topology_seed + 4000` everywhere above (Stream table in `fixtures.generator.FixtureGenerator`, Correctness Property 4), not a reused topology-stream instance.
2. (Independence language) — Property 4 above states draw-count independence only, never statistical independence, matching Requirement 2.11/2.14.
3. **Masking** uses one continuous `random.Random` instance per Topology, constructed once and threaded through the whole evaluation pass in the fixed deterministic observation order (`fixtures.masking.mask_observations`), not a per-state reseed.
4. **Corruption selection** uses `random.Random.sample` exclusively, with the exact two-draw order documented in `fixtures.corruption.corruption_spec`; the shuffle-and-slice approach is explicitly disclaimed.
5. **Detector-visible schema** (`DetectorVisibleTopology`, Data Models) carries no `relevant` flag, no precomputed dependency closure, and the Evaluation_Fixture carries no `corruption_spec_id`.
6. **Fixture_Manifest** is defined and written as a private artifact under `fixtures/m1/private/manifest.json`, not under the detector-visible `fixtures/m1/` tree.
7. (Arm C split) — `fixtures.h0.match_h0_history`'s docstring and surrounding prose distinguish `C_full` (primary, graph-scoped, not computed by M1) from `C_matched` (the matched-own-procedure/matched-property-scope comparator against H0); M1 implements only the matching function both arms need, not the comparison itself (Requirement 11.3).
8. **`match_h0_history`** returns both `own_matched` and `foreign_matched` histories with equal per-property distinct eligible successful counts and conflict exclusion, for both Matching_Directions, reported separately (Correctness Property 21).
9. **Unknown-Procedure_Version fixture** is stored under `fixtures/m1/` (detector-visible) while its expectation stays in the private Label_File, and the Simulator still raises `UnknownVersionError` when asked to label it.
10. **Hypothesis and `jsonschema`** are named as pinned dev dependencies in Overview and Testing Strategy, with an explicit note that neither is yet installed.
11. **Codex** is named as the sole Independent_Reviewer throughout (Components and Interfaces, "Independent review status"), replacing the earlier "Codex or Claude Code" phrasing.

## Open Placeholders Requiring Owner Approval Before Freeze

These are carried over from `docs/PREREG.md`'s own "proposed, not executed or optimized" language and its freeze checklist, plus items this design surfaces concretely. None of them is decided by this design document; `docs/PREREG.md` remains DRAFT and nothing here changes its status.

1. **RNG library/version to pin.** This design proposes `random.Random` (stdlib) rather than a third-party RNG, to avoid an extra pinned dependency and keep the Simulator's import list trivial. The Owner must confirm this satisfies "single named RNG implementation, with its library version recorded" (Requirement 2.8) — the "version" would be the Python version itself (3.12.10) since `random` ships with the interpreter.
2. **Exact draw order within each stream**, per Topology/History/Evaluation/Corruption/Masking — this design names the streams, seed formulas, and the corruption draw order concretely, but the full literal sequence of `rng.random()`/`rng.randint()`/`rng.sample()` calls within `TopologyGenerator.generate` and `FixtureGenerator`'s history/evaluation loops must be finalized in source and then transcribed into `docs/PREREG.md` verbatim (Requirement 2.12, 9.1).
3. **Hypothesis and `jsonschema` exact pinned versions** — proposed in Testing Strategy/Overview above; not yet installed or approved as dependency additions, and their version strings are recorded in the Fixture_Manifest only once chosen.
4. **Independent_Reviewer scheduling** — Codex is named (Requirement 3.14/9.29) but the review has not occurred; this design does not claim it has (Requirement 3.15).
5. **Contract-input probabilities (0.95/0.05/0.95)** and **history/drift distribution parameters** are carried forward unchanged from `docs/PREREG.md`'s "proposed" values — this design implements them as stated but they are still Preregistration content pending the same freeze review as everything else in Requirement 9.
6. **Freeze checklist completion** (M0 accepted ✓ already per requirements.md; distributions/topology exact; oracle independently reviewed; fixture hashes; H0 coverage; metrics/gate; owner approval) — all remain unchecked. This design does not mark any of them complete.

This design document does not implement any of the above; it only identifies them so the Owner can resolve them before or during implementation, and before `docs/PREREG.md` changes from DRAFT to FROZEN.
