# Design Document

## Overview

M2 adds two production packages to OpsMem: `src/opsmem/repository` (single-owner persistent Relate store) and `src/opsmem/detector` (frozen familiarity semantics). Implementation language is Python 3.12.10 (`.venv312`, native Windows), `relate-db==1.5.0`, tests with pytest, hypothesis and jsonschema pinned in `requirements-dev.txt`. The assumptions A1 to A13 in requirements.md are part of this design.

Key decisions, each chosen for fidelity to PREREG, MASTER_SPEC and ARCHITECTURE:

1. Relate does traversal, shortest-path selection, distinct counting, min/max and distinct-value collection. Python does parameter binding, the `unread` set difference, and the pure per-property decision rule.
2. The decision rule is a pure function over `(current observation, stats, config)`, so it is unit-testable and property-testable without a store. The detector class only fetches the closure and statistics through the repository interface and applies that function.
3. Conflict exclusion is derived from stored values in Relate (assumption A7). The fixture `conflict` flag is stored but not trusted; a test checks agreement.
4. Comparison kind comes from the value kind (assumption A1), so relabeling unit and type strings cannot change behavior. This keeps the "no selection by unit, type or ownership" rule structurally true.
5. The detector never reads files. The repository loader reads only detector-visible JSON and refuses private paths.
6. Cypher is not assumed. Task 1 runs a probe of every construct and writes raw output to `results/m2/probe/`. The queries below are the intended set. If a construct fails in the probe, the documented fallback is used and the deviation is recorded in the M2_Report.

Excluded: arms, metrics, gate (M3); contracts, gateway (M4); CLI (M5), UI, LLM.

## Architecture

```mermaid
flowchart LR
  subgraph visible[Detector-visible JSON]
    TV[topology_view_N.json]
    H[history_*.json]
    E[evaluation.json states]
  end
  L[repository.loader] --> R[OpsMemRepository]
  TV --> L
  H --> L
  R <--> RS[(Relate store directory)]
  E --> Q[DetectionRequest]
  Q --> D[FamiliarityDetector]
  R -->|closure, history_stats, has_procedure_version| D
  D --> RES[DetectionResult]
  subgraph evalside[tests/evaluation only]
    P[private expectations, cx_map, id_map]
    CP[C-prime adjacency closure]
  end
  RES -.compared after prediction.-> evalside
```

Dependency rule: `detector -> repository, domain`; `repository -> domain` and the standard library; neither imports `simulator` or `fixtures`. Evaluation tests may import the loader, the repository and the detector, and may read private files. The existing guard in `tests/unit/test_detector_isolation.py` is extended (allowlist for the detector, forbidden-import and private-path scan for the repository).

### Module layout

```
src/opsmem/repository/
  __init__.py     exports OpsMemRepository, RepositoryError subclasses, record types
  errors.py       RepositoryError, StoreLockedError, StoreClosedError, FixtureLoadError, PrivatePathError, UnknownIdError, DuplicateIdError
  records.py      frozen dataclasses: ClosureEntry, StatsGroup, ExecutionRecord, ObservationRecord, TopologyData
  queries.py      Cypher text constants only (no f-string values)
  loader.py       read_topology_view(path), read_history(path): validate and return plain records; refuse private paths
  store.py        OpsMemRepository
src/opsmem/detector/
  __init__.py
  config.py       DetectorConfig(n_min=20, freshness_seconds=60), DETECTOR_VERSION
  types.py        Status, ReasonCode, CurrentObservation, DetectionRequest, PropertyResult, DetectionResult
  rules.py        classify_current(...), decide_property(...), summarize(...), pure functions
  detector.py     FamiliarityDetector
tests/unit/       rules, loader, config, guard (extended)
tests/integration/ repository on real Relate, persistence across processes, detector end to end on t4101
tests/evaluation/ cx expectations, C-prime closure (reads private files, never imported by src)
tests/properties/ optional hypothesis tests
results/m2/       probe output, pytest logs, timings
docs/M2_REPORT.md
```

## Components and Interfaces

### Graph model in Relate

Nodes: `ProcedureVersion{id, procedure_id, version}`, `Component{id, kind}`, `Property{id, type, unit}`, `Execution{id, outcome, started_at, started_at_s}`, `Observation{id, value, type, unit, observed_at, observed_at_s, conflict}`. Optional contract nodes `ContractVersion{id, version}`, `Predicate{id}` (assumption A8).

Relationships: `ACTUATES` (ProcedureVersion to target Component), `DEPENDS_ON` (Component to Component, from observed edges: dependent to dependency), `HAS_PROPERTY`, `HAS_EXECUTION`, `HAS_OBSERVATION`, `OF_PROPERTY`; optional `HAS_CONTRACT`, `REQUIRES`, `READS`.

The ProcedureVersion node id is `procedure_targets[].version`, its `procedure_id` is `procedure_targets[].procedure_id`. Observation id is `<execution_id>-o<k>` where k is the position in the file's observation list, which preserves the raw generation sequence. Application-level uniqueness is checked before every write (ARCHITECTURE: constraints not assumed).

### Repository interface

```python
class OpsMemRepository:
    def __init__(self, path: str | os.PathLike, *, read_only: bool = False) -> None: ...
    def __enter__(self): ...   # context manager closes on exit
    def __exit__(self, *exc): ...
    def close(self) -> None: ...                      # idempotent

    # writes
    def load_topology_view(self, path) -> LoadSummary: ...
    def load_history(self, path) -> LoadSummary: ...
    def record_execution(self, record: ExecutionRecord) -> None: ...

    # reads (no method returns the whole graph)
    def has_procedure_version(self, proc_version: str) -> bool: ...
    def closure(self, proc_version: str) -> list[ClosureEntry]: ...
    def unread(self, proc_version: str) -> list[str]: ...
    def history_stats(self, proc_version: str, property_ids: Sequence[str]) -> HistoryStats: ...
    def property_meta(self, property_ids: Sequence[str]) -> dict[str, tuple[str, str | None]]: ...
    def counts(self) -> dict[str, int]: ...          # label counts, for tests and the report
```

`ClosureEntry(property_id, path_nodes: tuple[str, ...], path_rels: tuple[str, ...], type, unit)`. `HistoryStats` holds `groups: dict[property_id, list[StatsGroup]]` and `excluded_conflicts: dict[property_id, int]`. `StatsGroup(type, unit, n_exec, n_obs, vmin, vmax, seen: tuple, evidence: tuple[str, ...])` with min/max set only for numeric-kind values.

`has_procedure_version` and `property_meta` are scoped point lookups. `counts()` returns label counts only, not graph content.

Loading validations (requirement 2.4): JSON well-formed; required keys present; every `property_id` in history exists in the topology; every `procedure_version_id` exists; value kind matches the declared type (`float` needs a non-bool number, `bool` needs a boolean, `category` needs a string); `allow_nan` is not accepted. Validation completes in memory before the first write, so a rejected file leaves the store unchanged. A second load of the same file is detected by checking whether any execution id (history) or any component or procedure version id (topology) already exists.

Private path guard: `PrivatePathError` when any path part, case-insensitively, equals `private`.

Store ownership: `relate.connect(path)` for owner mode; the Relate writer lock exception is mapped to `StoreLockedError(path)`. `read_only=True` exists for the persistence test and for post-close inspection; the production demo uses owner mode only.

### Cypher (intended set, to be confirmed by the Task 1 probe)

All values are parameters. Constructs are limited to those M0 observed working (`MATCH`, variable-length `*0..50`, `WITH ... ORDER BY`, `collect(p)[0]`, `nodes(p)`, `relationships(p)`, `type(r)`, `count(DISTINCT)`, `min`, `max`, `collect(DISTINCT)`, `IS NOT NULL`, `UNWIND $rows`) plus these new ones that the probe must confirm: `WITH ... WHERE` after aggregation, `size(list)`, list indexing `list[0]`, `NOT x IN`, and `count(*)` after `WITH`.

Closure with deterministic path (adapted from the M0 spike, not reused as code):

```cypher
MATCH p = (pv:ProcedureVersion {id: $pv})-[:ACTUATES]->(:Component)-[:DEPENDS_ON*0..50]->(c:Component)-[:HAS_PROPERTY]->(prop:Property)
WITH prop, p ORDER BY length(p), [n IN nodes(p) | n.id]
WITH prop, collect(p)[0] AS best
RETURN prop.id AS pid, prop.type AS type, prop.unit AS unit,
       [n IN nodes(best) | n.id] AS ids, [r IN relationships(best) | type(r)] AS rels
ORDER BY pid
```

History statistics with conflict exclusion and distinct-execution counting:

```cypher
MATCH (:ProcedureVersion {id: $pv})-[:HAS_EXECUTION]->(e:Execution {outcome: 'SUCCESS'})
      -[:HAS_OBSERVATION]->(o:Observation)-[:OF_PROPERTY]->(p:Property)
WHERE p.id IN $pids AND o.value IS NOT NULL
WITH e, p, count(DISTINCT o.value) AS nv, collect(DISTINCT o.value) AS vals,
     collect(DISTINCT o.type) AS types, collect(DISTINCT o.unit) AS units
WHERE nv = 1 AND size(types) = 1 AND size(units) <= 1
WITH p.id AS pid, types[0] AS type, units[0] AS unit, e, vals[0] AS v
RETURN pid, type, unit, count(DISTINCT e) AS n_exec, count(v) AS n_obs,
       min(v) AS vmin, max(v) AS vmax, collect(DISTINCT v) AS seen, collect(DISTINCT e.id) AS evidence
ORDER BY pid, type, unit
```

Excluded conflict pairs (same match and `WITH`, then `WHERE nv > 1 RETURN p.id AS pid, count(e) AS n_conflict`).

Fallback if a post-aggregation `WITH ... WHERE` or list indexing fails the probe: query A returns conflicting `(execution id, property id)` pairs for the requested scope; query B runs the aggregation of the M0 shape with `WHERE NOT (e.id + '|' + p.id) IN $excluded`. Both stay scoped by procedure version and property ids, and aggregation stays in Relate. `min`/`max` over strings is lexicographic (M0), so the Python side uses them only when the group values are numeric kind; the detector ignores them for categorical groups.

Unread: Query 1 is the closure query. Query 2: `MATCH (:ProcedureVersion {id:$pv})-[:HAS_CONTRACT]->(:ContractVersion)-[:REQUIRES]->(:Predicate)-[:READS]->(prop:Property) RETURN DISTINCT prop.id AS pid ORDER BY pid`. Python subtracts and sorts. All contract versions of the procedure version are included; M4 may narrow by version.

### Detector interface

```python
@dataclass(frozen=True)
class DetectorConfig:
    n_min: int = 20
    freshness_seconds: int = 60          # validated: n_min >= 1, freshness_seconds >= 0

class Status(str, Enum): UNKNOWN, INSUFFICIENT, UNFAMILIAR, FAMILIAR
class ReasonCode(str, Enum): OK, MISSING, MASKED, STALE, FUTURE, INVALID, AMBIGUOUS,
                             SPARSE, OUTSIDE_BOUNDS, UNSEEN_CATEGORY, EMPTY_CLOSURE, UNKNOWN_PROCEDURE_VERSION

@dataclass(frozen=True)
class CurrentObservation:  property_id, value, type, unit, observed_at: datetime, masked: bool

@dataclass(frozen=True)
class DetectionRequest:    procedure_version_id: str, decision_time: datetime, observations: tuple[CurrentObservation, ...]

@dataclass(frozen=True)
class PropertyResult:      property_id, status, reason, n, lower, upper, seen, evidence_ids, path_nodes, path_rels,
                           current_value, type, unit, observed_at

@dataclass(frozen=True)
class DetectionResult:     procedure_version_id, decision_time, summary, summary_reason, novelty_flag, uncertainty_flag,
                           properties: tuple[PropertyResult, ...], excluded_conflicts: dict, config: DetectorConfig, detector_version: str

class FamiliarityDetector:
    def __init__(self, repo: OpsMemRepository, config: DetectorConfig = DetectorConfig()) -> None: ...
    def check(self, request: DetectionRequest) -> DetectionResult: ...
```

The request carries observations as an evaluation state provides them (property id, value, type, unit, observed_at, masked). A small adapter in tests converts an `evaluation.json` state into a request. The detector has no JSON or file code. The adapter is in the test helper module `tests/helpers.py`; a production adapter is deferred to M3/M5.

`check` flow:

1. `has_procedure_version` false: return summary UNKNOWN, reason `UNKNOWN_PROCEDURE_VERSION`, no properties, both flags: uncertainty true, novelty false.
2. `closure`; if empty: summary UNKNOWN, reason `EMPTY_CLOSURE`, uncertainty true.
3. One `history_stats(pv, closure property ids)` call.
4. For each closure entry (sorted by id): `decide_property(entry, current_obs_list, groups, config, decision_time)`.
5. `summarize(results)` returns summary, novelty, uncertainty.

### Pure rules (`rules.py`)

`decide_property` order, which is the MASTER_SPEC order:

1. No current observation: UNKNOWN/MISSING. More than one: UNKNOWN/AMBIGUOUS.
2. Masked flag or null value: UNKNOWN/MASKED.
3. Age `a = decision_time - observed_at` in seconds. `a < 0`: UNKNOWN/FUTURE. `a > freshness_seconds`: UNKNOWN/STALE.
4. Invalid value (assumption A3: non-finite, kind disagrees with declared type label, type or unit differs from the graph's declared type or unit): UNKNOWN/INVALID.
5. Select the stats group whose `(type, unit)` equals the current `(type, unit)`; `n` is its `n_exec`, or 0 if none (assumption A5). `n < n_min`: INSUFFICIENT/SPARSE.
6. Numeric-kind value: UNFAMILIAR/OUTSIDE_BOUNDS if `v < vmin or v > vmax`, else FAMILIAR. Categorical-kind value: UNFAMILIAR/UNSEEN_CATEGORY if not in the seen set (membership requires equal kind, so `True` does not match `1`), else FAMILIAR/OK.

A history group whose values are of a different kind than the current value (for example a numeric group and a string current) cannot occur after the type-label equality in step 5 because the loader enforces kind against the declared type; if it did, the rule treats the current value as not inside and returns UNFAMILIAR.

`summarize`: precedence list `[UNKNOWN, INSUFFICIENT, UNFAMILIAR, FAMILIAR]`; summary is the first status present; `novelty = any UNFAMILIAR`; `uncertainty = any UNKNOWN or INSUFFICIENT`. The empty-result cases are handled in `check`.

Timestamps: ISO-8601 with `Z` parsed to UTC-aware datetimes at the adapter and loader boundary. The detector receives `datetime` objects; an unparsable value is converted by the adapter into an `observed_at` of `None`, and `decide_property` returns UNKNOWN/INVALID for `observed_at is None`.

## Data Models

Fixture inputs (detector-visible only; the shapes are those of `src/opsmem/fixtures/schemas/*.schema.json`, which the loader does not import):

- Topology view: `components[{component_id, kind}]`, `observed_graph[{from_id, to_id}]`, `procedure_targets[{procedure_id, target_component_id, version}]`, `property_ownership[{component_id, property_id, type, unit}]`, `topology_id`.
- History: `executions[{execution_id, procedure_version_id, outcome, action_time, observations[{property_id, value, type, unit, observed_at, conflict}]}]`.
- Evaluation: `states[{state_id, procedure_version_id, decision_time, observations[{property_id, value, type, unit, observed_at, masked}]}]`. `evaluation.json` carries no outcome, so the adapter has nothing to leak.

Result serialization for later milestones is the JSON form of `DetectionResult` with sorted keys (ARCHITECTURE: stable sorting). It is a method `to_dict()`, with a round-trip check by test.

## Error Handling

| Condition | Behavior |
|---|---|
| Store locked by another process | `StoreLockedError` naming the path |
| Operation after `close()` | `StoreClosedError` |
| Private path | `PrivatePathError` before opening the file |
| Invalid fixture (bad JSON, missing key, unknown id, kind mismatch) | `FixtureLoadError` naming file and record; no write happened |
| Re-load of same file | `DuplicateIdError`; no write |
| `record_execution` with unknown id or duplicate id | `UnknownIdError` or `DuplicateIdError`; no write |
| Invalid detector config | `ConfigError` (ValueError subclass) at construction |
| Relate query error | wrapped as `RepositoryError` with the query name, not the parameter values of secrets (there are none) |

No detector input error raises; every bad current value becomes an UNKNOWN result with a reason code. This keeps the detector total over requests.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Reflection: criteria 4.x (unread) fold into Property 1; 8.9, 8.10 and 8.3, 8.4 fold into Property 3; 9.1 to 9.7 fold into Property 4; 10.2 to 10.5 fold into Property 5. Persistence, locking, loader validation, guard, counterexamples, C-prime and the report are example or smoke tests, not properties.

### Property 1: Relate closure equals an independent traversal

For any directed acyclic dependency graph of components with property ownership and any procedure target, the closure property ids returned by `closure` equal those of an independent pure-Python traversal, each Explanation_Path equals the shortest path with lexicographically smallest node-id list, and `unread` equals the closure minus any set of contract-read property ids.

**Validates: Requirements 3.1, 3.3, 3.6, 4.1, 4.2, 4.3**

### Property 2: Statistics equal a pure-Python model

For any generated history of executions (any mix of outcomes, procedure versions, nulls, identical duplicate observations and conflicting pairs), `history_stats` equals a pure-Python model that keeps only SUCCESS executions of the exact version, drops nulls and conflicting execution-property pairs, groups by type and unit, and counts distinct executions, min, max, seen set and evidence ids; adding an identical duplicate observation never changes the statistics.

**Validates: Requirements 5.1, 5.3, 5.4, 5.5, 5.6**

### Property 3: Freshness classification

For any decision time, observation time and window of non-negative size, a current observation is classified FUTURE when its age is negative, STALE when its age exceeds the window, and fresh otherwise, so ages exactly 0 and exactly the window are fresh.

**Validates: Requirements 8.3, 8.4, 8.9, 8.10**

### Property 4: Property decision rule

For any current observation and history statistics, the property status is UNKNOWN if the current value is missing, masked, ambiguous, future, stale or invalid regardless of history; otherwise INSUFFICIENT if fewer than N_Min matching executions exist; otherwise UNFAMILIAR if a numeric value is below the minimum or above the maximum or a categorical value is outside the seen set; otherwise FAMILIAR. Values equal to the minimum or maximum are FAMILIAR, a count of N_Min is evaluated, and a count of N_Min minus one is INSUFFICIENT.

**Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7**

### Property 5: Summary precedence and independent flags

For any non-empty list of Property_Status values, the summary equals the first present status in the order UNKNOWN, INSUFFICIENT, UNFAMILIAR, FAMILIAR, the novelty flag equals the presence of UNFAMILIAR, the uncertainty flag equals the presence of UNKNOWN or INSUFFICIENT, and neither flag depends on the summary.

**Validates: Requirements 10.2, 10.3, 10.4, 10.5**

### Property 6: Label relabeling invariance

For any detection scenario and any injective renaming of unit strings and type labels applied consistently to the graph, the history and the request, every Property_Status and reason code is unchanged.

**Validates: Requirements 9.10**

### Property 7: Determinism

For any fixed repository content and any Detection_Request, two calls to `check` return results that are equal field by field and in the same order, and the result records the configuration and decision time.

**Validates: Requirements 10.1, 11.2, 11.4**

## Testing Strategy

Dual approach. Unit tests and the integration, evaluation tests are required. Hypothesis property tests (Properties 1, 2, 3, 4, 5, 6, 7) are optional nice-to-have: the example tests already cover each boundary, so the property tests only add input variety. Each property test runs at least 100 examples and carries the tag `Feature: m2-repository-detector, Property N: <title>`. Properties 1 and 2 use in-memory Relate stores (`:memory:`, if the probe confirms support) to keep 100 examples fast; if not, they use a smaller example count and the reduction is recorded.

- **Unit (`tests/unit/`)**: rules boundaries (N_Min 19, 20, 21; min and max edges; freshness 0, 59, 60, 61, future; categorical seen and unseen; bool vs 1; masked; type and unit mismatch; ambiguous; invalid value; precedence for every status pair; independent flags; relabel invariance on a fixed scenario), config validation, loader validation (bad JSON, kind mismatch, unknown id, private path), guard self-tests.
- **Integration (`tests/integration/`)**: real Relate store in `tmp_path`: closure, unread (with test-inserted contract nodes), history_stats with hand-computed expected values for duplicates, conflicts, nulls, failed runs, other versions of one procedure; record_execution; lock error; persistence across processes using `subprocess` with the venv interpreter; detector end to end on `t4101` view and history.
- **Evaluation side (`tests/evaluation/`)**: reads private files only here. Counterexample tests: `cx01` unknown version, `cx04` empty closure, `cx03` mixed regime, `cx07` missing edge, `cx06` duplicates and conflicts, each mapped via `cx_map.json`. The clean view of t4101 is selected from the private corruption spec; the missing-edge and empty-closure fixtures carry their own `topology.json`. C-prime: independent adjacency closure over all 12 topologies and both views, comparing property sets and paths for both procedures. Mismatch fails with topology, view, procedure and property named.
- **Isolation guard**: extended allowlist and repository scan with self-tests that prove the scanner can fail.
- **Not claimed**: load time is measured and reported, not asserted tightly; Linux and WSL2 are not tested.

Commands (all run from the repository root with `.venv312`): `pytest tests/unit`, `pytest tests/integration`, `pytest tests/evaluation`, `pytest tests/properties`, and the full `pytest`. Raw output is saved under `results/m2/`.
