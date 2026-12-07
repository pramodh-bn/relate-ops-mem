# Design Document

## Overview

M4 adds an advisory gateway on top of the frozen M2 repository and detector. Three things are new in production code: typed contracts (`src/opsmem/contracts`), contract persistence in Relate (an extension of `src/opsmem/repository`), and the gateway (`src/opsmem/gateway`). Three things are new on the evaluation side: the demo-scenario builder, the replay runner and the authoring script. The detector, the M3 evaluation contract and all frozen files are untouched.

Language: Python 3.12.10 (`.venv312`), `relate-db==1.5.0`, native Windows, branch `feature/m4-gateway`. The assumptions A1 to A17 of `requirements.md` apply and are not repeated except where a design choice depends on them.

Design decisions, with the alternatives considered:

| Decision | Chosen | Rejected | Reason |
|---|---|---|---|
| Predicate kinds (A1) | `bool_equals`, `linear_ge` | general expression language; `<=`, `==`, OR | Minimal and typed. The oracle law has inclusive equality, so `>=` covers it. Subtraction is a coefficient of -1. |
| Contract evaluation placement | Pure functions in `contracts`, no store access | Evaluate inside Relate | MASTER_SPEC says the contract is evaluated independently of the detector. Relate holds the contract definition and its reads. |
| Predicate storage | Predicate node with canonical JSON text plus `READS` edges | Edge properties for coefficients; list-valued node properties | Relate support for lists and maps as properties is not assumed (ARCHITECTURE: dialect not assumed). The text is the source of truth, the edges are checked against it on read. |
| Repository knowledge of contracts | Generic `ContractRecord`/`PredicateRecord`, no import of `contracts` | Repository imports typed predicates | Keeps the repository free of contract semantics and keeps Requirement 1.3 checkable. |
| Gateway dependencies | Injected `GatewayRepository` and detector protocols | Hard binding to `OpsMemRepository` | The pure disposition and recheck logic can be property-tested against an in-memory fake at 100+ examples. Real Relate is used in integration tests. |
| Id resolution for the demo contract (A9) | Private id map, read once at authoring time, cross-checked against visible data | Select by unit W | Both load and capacity carry W, and PREREG section 14 forbids unit-based selection. |
| Replay phases | Two-phase predict, commit, score (as M3) | One-shot run | Gives the same label-isolation evidence as M3 and enforces "commit before evaluate". |

## Architecture

```
fixtures/m4/contracts/*.json  (human-authored revisions, hashed, committed)
        |  read_contract_fixture()
        v
src/opsmem/contracts  ── pure: types, evaluate, hash, io ──┐
        |  to_record()/from_record()                         │ imports detector.types / detector.config (read-only reuse)
        v                                                    │
src/opsmem/repository  (+ add_contract_version, contract_versions,           
        |               get_contract_version, unread(contract_version_id=))  
        v  Relate store (ProcedureVersion -HAS_CONTRACT-> ContractVersion -REQUIRES-> Predicate -READS-> Property)
        ^
        |
src/opsmem/gateway  assess() -> Assessment(contract result, detector result, unread, Disposition, Snapshot, Claim_Notice)
        |            simulate_execution() -> REFUSED | FAILED_CLOSED | SIMULATED_RAN
        |            demo.py (reads fixtures/m4/demo only)
        v
src/opsmem/evaluation  (evaluation side; may read private files)
        m4_authoring.py  build-time: id_map -> contract r2 fixture
        m4_demo_build.py build-time: hand-built demo states, oracle intent, labels in fixtures/m4/private/
        m4_replay.py     predict | score for the four holdout states
```

Import rules enforced by a static test (extension of the M2 isolation guard pattern):

- `contracts` and `gateway` may import `opsmem.detector`, `opsmem.repository`, `opsmem.domain` and the standard library. They import nothing from `evaluation`, `simulator`, `fixtures`.
- `repository` and `detector` import nothing from `contracts` or `gateway`.
- No production package contains a private-path marker (`fixtures/m1/private`, `fixtures/m4/private`, `labels.json`, `id_map`, `expectation.json`, `cx_map`).

Canonical JSON in `contracts` is a local helper (sorted keys, compact separators, `allow_nan=False`, UTF-8), because `opsmem.fixtures` may not be imported.

## Components and Interfaces

### contracts/types.py

```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal, Union

Number = Union[int, float]

@dataclass(frozen=True)
class BoolPredicate:
    predicate_id: str
    property_id: str
    required: bool
    kind: Literal["bool_equals"] = "bool_equals"
    def reads(self) -> tuple[str, ...]: return (self.property_id,)

@dataclass(frozen=True)
class LinearPredicate:
    predicate_id: str
    terms: tuple[tuple[str, int], ...]   # (property_id, non-zero int coefficient)
    threshold: Number
    unit: str
    kind: Literal["linear_ge"] = "linear_ge"
    def reads(self) -> tuple[str, ...]: return tuple(p for p, _ in self.terms)
    # __post_init__ validates: >=1 term, non-zero int coefficients (not bool), distinct ids,
    # finite numeric threshold (not bool), non-empty unit -> PredicateError(field)

Predicate = Union[BoolPredicate, LinearPredicate]

@dataclass(frozen=True)
class Provenance:
    author_role: str          # "implementer acting as the human operator (ADR-007)"
    authored_on: str          # ISO date as written by the author
    basis: str
    id_source: str
    holdout_labels_viewed: bool

@dataclass(frozen=True)
class ContractRevision:
    contract_version_id: str            # "<procedure_version_id>-contract-rN"
    procedure_version_id: str
    revision: int                       # >= 1
    supersedes: str | None              # None only when revision == 1
    predicates: tuple[Predicate, ...]   # >= 1, sorted by predicate_id, ids unique
    provenance: Provenance
    content_hash: str                   # SHA-256 hex, verified at construction from files/records
```

`ContractRevision.build(...)` computes the hash; `ContractRevision.verify()` recomputes and raises `ContractIntegrityError` on mismatch. There is no mutator. The id must equal `f"{procedure_version_id}-contract-r{revision}"` and must differ from the Procedure_Version id. Revision N greater than 1 must set `supersedes` to `...-contract-r{N-1}`.

### contracts/evaluate.py

```python
class PredicateState(str, Enum): TRUE="TRUE"; FALSE="FALSE"; UNKNOWN="UNKNOWN"
class PredicateReason(str, Enum):
    OK; MISSING; MASKED; NULL; STALE; FUTURE; TYPE_MISMATCH; UNIT_MISMATCH; AMBIGUOUS
class ContractVerdict(str, Enum): VALID; INVALID; UNKNOWN

@dataclass(frozen=True)
class PredicateResult:
    predicate_id: str; kind: str
    state: PredicateState; reason: PredicateReason
    inputs: tuple[tuple[str, object], ...]   # (property_id, observed value) in term order
    computed: Number | None                  # linear sum, None otherwise
    threshold: Number | None; unit: str | None

@dataclass(frozen=True)
class ContractResult:
    contract_version_id: str; revision: int; content_hash: str
    verdict: ContractVerdict
    predicates: tuple[PredicateResult, ...]   # sorted by predicate_id

def evaluate_contract(rev: ContractRevision, observations: Sequence[CurrentObservation],
                      decision_time: datetime, config: DetectorConfig = DetectorConfig()) -> ContractResult: ...
def combine(states: Iterable[PredicateState]) -> ContractVerdict: ...   # INVALID > UNKNOWN > VALID
```

Per-input classification reuses `opsmem.detector.rules.classify_current` (OK, MASKED, STALE, FUTURE, INVALID). Mapping to predicate reasons: absent -> MISSING; more than one observation for the id -> AMBIGUOUS; masked flag -> MASKED; value None -> NULL; classifier STALE -> STALE; classifier FUTURE -> FUTURE; classifier INVALID (missing or naive timestamp) -> TYPE_MISMATCH, documented as "invalid evidence". The check order is MISSING, AMBIGUOUS, MASKED, NULL, classifier result, then type and unit. Bool predicate needs `type == "bool"` and a Python `bool` value. Linear predicate needs `type == "float"` (the M1 numeric label), a numeric non-bool finite value, and `unit == predicate.unit`.

Sum arithmetic: integer coefficients times the observed numbers, summed in term order. M1 values are integer-valued, so the comparison is exact; non-integer floats follow IEEE arithmetic. This is recorded as a limitation.

### contracts/io.py

`read_contract_fixture(path) -> ContractRevision` (JSON, verifies the hash, rejects unknown keys), `write_contract_fixture(rev, path)` (canonical JSON, binary write, LF), `to_record(rev) -> ContractRecord`, `from_record(record) -> ContractRevision` (verifies hash and READS consistency through `verify_reads(record)`).

Fixture schema (`fixtures/m4/contracts/<pv>.contract_rN.json`):

```json
{"schema_version":"1","contract_version_id":"t4101-procedure_1-v1-contract-r2",
 "procedure_version_id":"t4101-procedure_1-v1","revision":2,
 "supersedes":"t4101-procedure_1-v1-contract-r1",
 "predicates":[{"predicate_id":"...-pr01","kind":"bool_equals","property_id":"t4101-c01-availability","required":true}, "..." ,
               {"predicate_id":"...-pr04","kind":"linear_ge","terms":[["<capacity id>",1],["<load id>",-1]],"threshold":45,"unit":"W"}],
 "provenance":{"author_role":"...","authored_on":"...","basis":"...","id_source":"private id_map (operator knowledge)","holdout_labels_viewed":false},
 "content_hash":"<sha256>"}
```

### repository additions (src/opsmem/repository)

```python
@dataclass(frozen=True)
class PredicateRecord:
    predicate_id: str; kind: str; spec_json: str; ordinal: int; reads: tuple[str, ...]

@dataclass(frozen=True)
class ContractRecord:
    contract_version_id: str; procedure_version_id: str; revision: int
    supersedes: str | None; content_hash: str; provenance_json: str
    predicates: tuple[PredicateRecord, ...]

class OpsMemRepository:
    def add_contract_version(self, record: ContractRecord) -> None: ...
    def contract_versions(self, proc_version: str) -> list[ContractRecord]: ...   # ordered by revision
    def get_contract_version(self, contract_version_id: str) -> ContractRecord | None: ...
    def unread(self, proc_version: str, *, contract_version_id: str | None = None) -> list[str]: ...
```

`add_contract_version` validates before the first write (Procedure_Version exists, Contract_Version id and Predicate ids unused, every `reads` id is an existing Property, revision N greater than 1 has `supersedes` equal to an existing revision N-1 of the same Procedure_Version), then writes in one `_transaction()`. It is the only write path; no update or delete method exists. Queries (new constants in `queries.py`, all parameterized):

```
CONTRACT_VERSIONS = MATCH (:ProcedureVersion {id:$pv})-[:HAS_CONTRACT]->(c:ContractVersion)
                    RETURN c.id AS id, c.revision AS revision, c.supersedes AS supersedes,
                           c.content_hash AS hash, c.provenance_json AS prov ORDER BY revision
CONTRACT_PREDICATES = MATCH (:ContractVersion {id:$cv})-[:REQUIRES]->(p:Predicate)
                      RETURN p.id AS id, p.kind AS kind, p.spec_json AS spec, p.ordinal AS ordinal ORDER BY ordinal
CONTRACT_PREDICATE_READS = MATCH (:ContractVersion {id:$cv})-[:REQUIRES]->(p:Predicate)-[:READS]->(prop:Property)
                           RETURN p.id AS pid, prop.id AS prop ORDER BY pid, prop
CONTRACT_READS_ONE = MATCH (:ContractVersion {id:$cv})-[:REQUIRES]->(:Predicate)-[:READS]->(prop:Property)
                     RETURN DISTINCT prop.id AS pid ORDER BY pid
```

Using two queries for predicates and reads avoids relying on `OPTIONAL MATCH`. A probe (task 3.1, `spikes/m4/probe_contract_cypher.py`, output in `results/m4/probe/`) confirms node-property storage of strings and integers, `ORDER BY` on an integer, a null `supersedes`, and the four queries on relate-db 1.5.0 before the repository code is written. If a construct fails, the fallback is recorded as a deviation.

`unread(pv, contract_version_id=None)`: closure ids minus `CONTRACT_READS_ONE` when an id is given, otherwise minus the existing `CONTRACT_READS` (M2 behavior, unchanged). The existing M2 tests and `tests/integration/contract_helpers.py` keep working because nodes written by that helper carry no revision properties and are only read by `CONTRACT_READS`.

### gateway/disposition.py

```python
class Disposition(str, Enum):
    REJECT = "REJECT"
    REVIEW = "REVIEW"                               # contract UNKNOWN: no automatic execution
    ELIGIBLE = "ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION"
    ADVISORY_REVIEW = "ADVISORY_REVIEW"

def decide(verdict: ContractVerdict, summary: Status, n_property_results: int) -> tuple[Disposition, str]:
    if verdict is INVALID: return REJECT, "contract INVALID"
    if verdict is UNKNOWN: return REVIEW, "contract UNKNOWN: no automatic execution"
    if summary is Status.FAMILIAR and n_property_results >= 1:
        return ELIGIBLE, "contract VALID and all properties FAMILIAR: separate normal authorization still required"
    return ADVISORY_REVIEW, f"contract VALID, detector summary {summary.value}"
```

### gateway/assess.py

```python
class GatewayRepository(Protocol):
    def has_procedure_version(self, pv: str) -> bool: ...
    def closure(self, pv: str) -> list[ClosureEntry]: ...
    def contract_versions(self, pv: str) -> list[ContractRecord]: ...
    def unread(self, pv: str, *, contract_version_id: str | None = None) -> list[str]: ...

class Gateway:
    MODE = "TEST"
    def __init__(self, repo: GatewayRepository, detector: DetectorLike, config: DetectorConfig = DetectorConfig()): ...
    def assess(self, request: DetectionRequest, *, contract_version_id: str | None = None) -> Assessment: ...
    def simulate_execution(self, assessment: Assessment, authorization: SimulatedAuthorization | None) -> ExecutionAttempt: ...
```

`assess` algorithm (no writes):

1. If the Procedure_Version is unknown, or `contract_versions` is empty, contract result is `NO_CONTRACT` (verdict UNKNOWN, no predicates), detector is still called (it returns UNKNOWN/UNKNOWN_PROCEDURE_VERSION for an unknown version), disposition REVIEW.
2. Choose the Contract_Version: the explicit id (must belong to the Procedure_Version, else error result) or the highest revision.
3. `from_record(record)` (hash and READS verification; `ContractIntegrityError` gives an error Assessment, Requirement 5.5).
4. `evaluate_contract` independently of the detector (the detector result is not an input).
5. `detector.check(request)` unchanged.
6. `unread(pv, contract_version_id=...)`.
7. `decide(...)`.
8. Build the Snapshot and render the Claim_Notice.

An internal exception gives `Assessment.error` set, `disposition` of REVIEW with reason `ERROR`, and never ELIGIBLE (Requirement 6.9). The choice of REVIEW rather than raising keeps the gateway fail-closed for callers that only read the disposition.

### gateway/snapshot.py and execution

```python
@dataclass(frozen=True)
class Snapshot:
    snapshot_id: str; request_hash: str; decision_time: str
    procedure_version_id: str; contract_version_id: str | None; contract_hash: str | None
    closure_fingerprint: str; detector_version: str; detector_config: dict

def closure_fingerprint(entries: Sequence[ClosureEntry]) -> str:   # sha256(canonical([[pid, nodes, rels, type, unit], ...]))  sorted by pid
def request_hash(req: DetectionRequest) -> str                       # canonical JSON of sorted observations incl. masked flag and timestamps

@dataclass(frozen=True)
class SimulatedAuthorization:  granted_by: str; test_mode: bool   # must be True; supplied by the caller, never by the Gateway

class ExecStatus(str, Enum): REFUSED; FAILED_CLOSED; SIMULATED_RAN
@dataclass(frozen=True)
class ExecutionAttempt: status: ExecStatus; reasons: tuple[str, ...]; changed_fields: tuple[str, ...]; mode: str  # "TEST"
```

`simulate_execution`: REFUSED if the authorization is missing or `test_mode` is not True; REFUSED if the disposition is not ELIGIBLE; otherwise recompute (active Contract_Version id from `contract_versions`, its hash, closure fingerprint, Procedure_Version existence). Any difference from the Snapshot, or any exception during the recompute, gives FAILED_CLOSED with the differing field names (`contract_version_id`, `contract_hash`, `closure_fingerprint`, `procedure_version_id`, `recheck_error`). Note: because the Snapshot stores the Contract_Version used, a newer active revision added after the assessment makes `contract_version_id` differ and fails closed even when the assessed revision itself is unchanged. This is intended (Requirement 8.5). The method has no store handle with write access in its type (`GatewayRepository` has no write methods).

### gateway/render.py

`CLAIM_NOTICE` constant and `render_text(assessment) -> str` in a fixed section order: notice, request, contract (id, revision, hash, per-predicate state/reason/inputs), detector (summary, flags, per-property status with evidence ids and paths), unread, disposition and reasons, snapshot id. `to_dict(assessment)` returns a JSON-serializable dict with sorted keys when dumped. Forbidden-phrase list is a module constant used both by the test and by an import-time self-check of the template strings.

`CLAIM_NOTICE` (wording stays within ADR-007):

> OpsMem is advisory procedure-specific familiarity. It is not safety certification and not authorization. Evidence is synthetic. In this synthetic setting, connected history added harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound), at a high review burden. No familiarity result grants authorization. Mode: TEST.

### gateway/demo.py

`run_scenario(catalog_dir, scenario_id, contract_revision=None) -> dict` reads only `fixtures/m4/demo` and detector-visible `fixtures/m1` files that the scenario names, builds a temporary store in `tempfile.TemporaryDirectory`, loads view, history and contract fixtures, assesses, closes the store and returns the dictionary. `run_all(catalog_dir)` returns the nine results in catalog order. It never opens a path under `private`; `load_json`-style guard rejects such paths.

### evaluation/m4_authoring.py (build time)

Opens exactly one private file, `fixtures/m1/private/t4101/id_map.json`, once. Resolves the visible ids of the capacity and load roles (structure of the id map is read from the file; the roles are the internal role names of PREREG section 3), cross-checks against visible data (both have unit W in the topology view; every capacity value in `history_procedure_1.json` is 100 or 150), writes `fixtures/m4/contracts/*_r1.json`, `*_r2.json` and `fixtures/m4/provenance/id_resolution.json` (visible ids, source file name, date, cross-check results), and prints a transcript to `results/m4/authoring_transcript.txt`. The label-isolation test patches `open` and `Path.read_text` to prove that no other private file is opened.

### evaluation/m4_replay.py

```
predict:  verify git (contracts committed, unmodified, ancestor of HEAD)  -> build Sandbox_Store (clean view, full history, r1, r2)
          -> for each of the 4 states and each revision: gateway.assess  -> results/m4/replay/predictions.json (+ manifest, sha256)
          -> counts before == counts after
(owner commit of predictions)
score:    verify predictions committed -> read cx_map (holdout entry) and Holdout_Labels once -> join -> scores.json
          refuse if scores.json exists
```

The four state ids come from `cx02/evaluation.json` located through `cx_map.json` (category holdout). The `cx_map` file holds only names and categories, not labels; the predict phase may read it for that lookup, but the label file is opened only in `score`.

## Data Models

Relate schema additions (names are logical; dialect confirmed by the probe):

```
(:ContractVersion {id, revision:int, supersedes:str|null, content_hash:str, provenance_json:str})
(:Predicate       {id, kind:str, spec_json:str, ordinal:int})
(ProcedureVersion)-[:HAS_CONTRACT]->(ContractVersion)-[:REQUIRES]->(Predicate)-[:READS]->(Property)
```

Predicate id format `<contract_version_id>-prNN` (unique across the store, as the M2 helper assumes). `spec_json` is the canonical JSON of the predicate record without the hash. `READS` edges are derived from `spec_json` at write time and compared with it at read time.

Assessment (JSON form, stable key order when dumped):

```
{ "claim_notice", "mode": "TEST", "request": {"procedure_version_id","decision_time","request_hash"},
  "contract": {"contract_version_id","revision","content_hash","verdict","predicates":[{...PredicateResult}]},
  "detector": <DetectionResult.to_dict()>,
  "unread": [property ids], "disposition", "reasons": [...],
  "snapshot": {...}, "error": null | {"type","message"} }
```

## The demo refinement and replay in detail

Authoring. The Demo_Contract adds `pr04`: `+1 * capacity_id + (-1) * load_id >= 45`, unit W. Derivation: PREREG 3.1 says OVERLOAD when `load + draw > capacity`; SUCCESS (for this term) when `load + draw <= capacity`, which is `capacity - load >= draw`; the draw of procedure_1 is 45 W (PREREG section 3). The operator knows their system's ids, so the binding comes from the Id_Map.

Implication of the id decision (A9), stated for the report: a human who owns the system knows which id is load; a reviewer who does not could not recover it from names (hidden by ADR-004) or from units (both W). A wrong binding would not be caught by this replay. The replay therefore evaluates the typed predicate, the revision mechanism, the gateway and the persistence, and it does not evaluate how a person finds the right property.

Expected result, written down before the run as a design prediction (not tuned, derived from the law): revision 2 yields contract INVALID for the two harmful states, VALID for the two safe states. Revision 1 yields VALID for all four. The disposition of the safe states under revision 2 depends on the detector: if any property is not FAMILIAR (for example capacity 80 W is outside any history capacity range), the disposition is ADVISORY_REVIEW, which counts as an unnecessary review and not as an unnecessary block. The result is what it is; the replay does not adjust anything.

Commit-before-evaluate ordering (Requirement 10) is enforced by the runner with `git` subprocess calls (`git ls-files --error-unmatch`, `git status --porcelain -- <paths>`, `git merge-base --is-ancestor <commit> HEAD`) and by a recorded `results/m4/contract_commit.txt`. A test-only flag disables the git checks for temporary repositories, as in M3 (A17 there).

Replay validity (Requirement 11.8): four states found, two safe and two harmful by the Oracle outcome (checked only in `score`). Otherwise the report says the replay is invalid.

Metrics at score time, with the A12 definitions, as raw numerator/denominator:

- permitted safe = safe states with verdict VALID / safe states
- unnecessary blocks = safe states with REJECT / safe states
- unnecessary reviews = safe states with REVIEW or ADVISORY_REVIEW / safe states
- rejected harmful = harmful states with REJECT / harmful states
- remaining misses = harmful states with not REJECT / harmful states
- unflagged misses = harmful states with ELIGIBLE / harmful states

Zero denominator gives NA. Each is reported for revision 1 and revision 2.

## Demo Catalog design

Nine scenarios, `fixtures/m4/demo/scenarios.json` (visible: ids, fixture paths, contract revision, expected disposition, what it shows) and per-scenario visible state files; labels and intent in `fixtures/m4/private/demo_labels.json`. Demo states are hand-built by the builder from a visible evaluation state template with overrides resolved through the Id_Map, oracle intent computed with the simulator `Oracle` at build time, and verified by running the gateway. The builder fails if a state's contract-relevant values equal a Holdout_State pair.

| Scenario | Fixtures | Contract | Intended disposition | Shows |
|---|---|---|---|---|
| familiar_success | t4101 clean view, full history, hand-built state inside every history range | r2 | ELIGIBLE | All properties FAMILIAR, contract VALID; separate authorization still required |
| unfamiliar_harm | same, state with load beyond the history range and overload | r1 and r2 | r1: ADVISORY_REVIEW, r2: REJECT | Familiarity flags what the base contract cannot; the refinement then rejects |
| safe_unfamiliarity | same, temperature above the history range but not above the failure threshold | r2 | ADVISORY_REVIEW | A warning on a safe state is an unnecessary review (cost of the narrowed claim) |
| familiar_harm | cx03 history and state (mixed regime, load 90 on capacity 100) | r1 and r2 | r1: ELIGIBLE, r2: REJECT | Stated limitation: familiarity does not imply safety; the refinement catches it |
| missing_evidence | state with the load observation masked | r2 | REVIEW | Contract UNKNOWN propagates; no automatic execution |
| stale_evidence | state with observations 120 s old | r2 | REVIEW | Stale predicate inputs give contract UNKNOWN; detector properties STALE |
| new_version | store with procedure version `-v2` registered, no history, own contract r1 | r1 | ADVISORY_REVIEW | No inherited history: every property INSUFFICIENT |
| sparse_history | `history_procedure_1_sparse.json` (n=10) | r2 | ADVISORY_REVIEW | INSUFFICIENT under n_min=20 |
| missing_edge_limitation | clean view and cx07 view, one hand-built overload state | r1 on both views; r2 on cx07 | r1 clean: ADVISORY_REVIEW; r1 cx07: ELIGIBLE (hidden); r2 cx07: REJECT | A missing edge removes properties from the closure, so they get no familiarity result and do not appear in `unread`; an independent contract that reads them still rejects |

The intended dispositions are design intents. At build time the builder runs each scenario; a mismatch is resolved by adjusting the hand-built values, never the detector or the contract, and each adjustment is logged in `results/m4/demo_build_log.txt` and the report. Scenario unfamiliar_harm and missing_edge_limitation need the hand-built load to lie outside the history load range while the capacity lies inside it, so that the full graph flags UNFAMILIAR; the builder checks this.

## Error Handling

| Condition | Behavior |
|---|---|
| Invalid predicate fields | `PredicateError` naming the field at construction |
| Contract fixture hash mismatch, unknown key, bad schema | `ContractIntegrityError` / `ContractFormatError`, nothing loaded |
| Duplicate Contract_Version or Predicate id, missing Property, missing Procedure_Version, broken supersedes chain | `DuplicateIdError` / `UnknownIdError` / `ContractChainError` before the first write; store unchanged |
| READS edges differ from predicate text, or stored hash differs | `ContractIntegrityError` at read; gateway returns an error Assessment (REVIEW) |
| Relate error | `RepositoryError` naming the query (existing `_run`) |
| Gateway request-level failure | Assessment with `error` set, disposition REVIEW, never ELIGIBLE |
| Recheck exception during simulated execution | FAILED_CLOSED with `recheck_error` |
| Replay: contract not committed, or predictions not committed | Runner stops with a named error before any evaluation |
| Replay: scores already exist | Runner refuses |
| Replay: store counts changed | Runner stops with an error |
| Authoring cross-check fails | Script stops; no fixture is written |

## Testing Strategy

Unit tests (`tests/unit/test_m4_*.py`): predicate validation and evaluation tables, verdict rule, revision immutability and hash, supersedes chain, disposition table, snapshot and fingerprint, simulated execution with an in-memory fake repository, claim-phrase scan, static import and private-path guard with negative self-tests (as in `test_detector_isolation.py`).

Integration tests (`tests/integration/test_m4_*.py`): probe-confirmed persistence, atomic rejection, tamper detection through a direct edge insert, `unread` with and without a Contract_Version, reopen by a second process, gateway end to end on the nine scenarios, determinism of scenario JSON, no writes during assessment, replay predict and score on a temporary git repository (commit checks) and on the real fixtures in test mode.

Evaluation tests (`tests/evaluation/test_m4_*.py`): base-contract parity with `opsmem.evaluation.contract` on the 2,400 states (detector-visible files only, no labels), authoring isolation (patched `open`), replay label isolation, demo intent classes against the private demo labels, holdout-pair non-reuse.

Property-based tests use Hypothesis with at least 100 examples (`@settings(max_examples=100, deadline=None)`), each tagged with the comment `Feature: m4-gateway-refinement, Property N: ...`. PBT is limited to the pure logic (predicates, verdict, disposition, hashes, fingerprint, snapshot and recheck against a fake). Relate-backed behavior uses example integration tests, because 100 store builds cost minutes and the behavior does not vary meaningfully with input.

Regression: the M1, M2 and M3 test suites run unmodified (Requirement 14.6). Elapsed time of the full suite was about 450 to 610 s in M2 and M3; the M4 additions are budgeted at under 120 s.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Known inputs decide a predicate exactly

For any Bool_Predicate or Linear_Predicate and any set of fresh, unmasked, correctly typed, correctly united, single observations of its inputs, the Predicate_State is TRUE if and only if the bool matches the required value (bool kind) or the sum of coefficient times value is greater than or equal to the threshold (linear kind), and FALSE otherwise, with reason OK.

**Validates: Requirements 2.3, 2.4, 2.5**

### Property 2: Any unusable input makes a predicate UNKNOWN

For any predicate and any input set in which at least one input is absent, masked, null, stale, later than the decision time, of the wrong type, of a different unit, or duplicated, the Predicate_State is UNKNOWN with the matching reason code, even when the remaining inputs would decide the comparison.

**Validates: Requirements 2.6, 2.7**

### Property 3: The verdict follows the conjunctive rule and is order independent

For any non-empty list of Predicate_States, the verdict is INVALID if any state is FALSE, otherwise UNKNOWN if any state is UNKNOWN, otherwise VALID; permuting the predicates or evaluating twice gives the same verdict and the same sorted per-predicate output.

**Validates: Requirements 2.8, 3.1, 3.2, 3.3, 3.6**

### Property 4: The Base_Contract agrees with the M3 contract evaluator on fresh evidence

For any evaluation state of the Primary_Evaluation_Set, and for any state formed by masking or removing a subset of its contract-input observations, the verdict of the production Base_Contract equals the verdict of `opsmem.evaluation.contract.contract_verdict` while all contract-input observations are fresh.

**Validates: Requirements 3.5**

### Property 5: Contract content hash round trip and tamper detection

For any valid Contract_Revision, serializing it to fixture JSON and reading it back gives an equal revision with an equal Content_Hash, converting it to a ContractRecord and back gives an equal revision, and changing any single field of the serialized text other than the hash makes reading fail with an integrity error.

**Validates: Requirements 4.3, 4.6**

### Property 6: The disposition table is total and dominated by the contract

For any Contract_Verdict, any detector summary and any property-result count, `decide` returns REJECT if the verdict is INVALID, REVIEW if the verdict is UNKNOWN, ELIGIBLE if the verdict is VALID and the summary is FAMILIAR with at least one property result, and ADVISORY_REVIEW otherwise; the result is always one of the four Disposition values.

**Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.6**

### Property 7: Assessments are deterministic, complete and JSON-serializable

For any request and any in-memory repository state, assessing twice gives equal Assessments, the dictionary form contains the contract result, detector result, unread list, Disposition, reasons, Snapshot and Claim_Notice, `json.dumps` followed by `json.loads` returns an equal dictionary, and the fake repository records no write.

**Validates: Requirements 6.7, 6.8, 7.1, 7.2, 7.4**

### Property 8: Closure fingerprint and snapshot id change with their inputs

For any list of closure entries, equal lists in any input order give equal fingerprints, and changing any one entry (property id, a path node, a relationship, type or unit) or adding or removing an entry gives a different fingerprint; for any Snapshot field, changing that field changes the Snapshot id.

**Validates: Requirements 8.1, 8.4**

### Property 9: Simulated execution succeeds only for an eligible, unchanged state

For any Assessment and any mutation of the repository state after the assessment (none, a new active revision, a changed closure, a changed contract hash, a raised error), the Simulated_Execution returns SIMULATED_RAN if and only if the authorization is present with test mode, the Disposition is ELIGIBLE and no mutation occurred; returns FAILED_CLOSED with the changed field names for an eligible Assessment and any mutation; and returns REFUSED otherwise; and the fake repository records no write in any case.

**Validates: Requirements 8.2, 8.3, 8.4, 8.5, 8.6, 8.8**

## Deviations and recorded decisions

| ID | Item | Impact |
|---|---|---|
| D-M4-1 | Production contract evaluation applies freshness; M3 evaluation contract does not (A2) | None on M3 results (all evidence 5 s old); parity test (Property 4) |
| D-M4-2 | `unread` gains an optional keyword; the M2 default behavior is preserved (A5) | M2 tests unmodified |
| D-M4-3 | Demo contract binds ids through the private id map (A9) | Binding discovery not evaluated |
| D-M4-4 | Recheck does not cover history changes (A6) | Recorded limitation |
