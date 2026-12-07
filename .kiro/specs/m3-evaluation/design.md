# Design Document: M3 Evaluation

## Overview

M3 adds the evaluation-side package `src/opsmem/evaluation` and the command `python -m opsmem.evaluation predict|score`. It runs the frozen PREREG on the 2,400 Primary_Evaluation_Set states in three Conditions (`main`, `corrupt`, `sparse`) for six Arms. The pipeline has two phases separated by a git commit.

- Predict_Phase: reads detector-visible files and, per Topology, one field of `corruption.json` (Clean_View_Lookup). It writes Prediction_Files and the Prediction_Manifest. It never opens a label.
- Commit step: the implementer commits `results/m3/predictions/` and `results/m3/predictions_manifest.json`. This is an explicit task.
- Score_Phase: verifies hashes and the git state, then reads labels, `id_map.json` and `true_topology.json`, computes metrics and applies the frozen gate.

The only change outside the new package is one added detector method, `check_in_scope`, which applies the unchanged rule to an explicit property-id scope. No detector rule, threshold, distribution, seed, fixture or frozen document changes.

Implementation language: Python 3.12.10 (`.venv312`), `relate-db==1.5.0`, native Windows. Tests: pytest 9.2 and Hypothesis 6.155 (both already pinned).

### Design decisions

| Decision | Choice | Reason |
|---|---|---|
| Scope input for B and C_matched | New method `check_in_scope(request, property_ids, *, closure_paths=False)` reusing `decide_property`, `summarize`, `summary_reason` | Minimal; identical rule; no selection by unit, type or ownership (R2) |
| Matched histories | Derived history documents loaded into separate Relate stores | `match_h0_history` is per property; the detector reads whole Executions. Keeping only matched observations per Execution gives exact per-property matched statistics without touching the detector (R5) |
| H0 relabeling | Foreign Executions get the target `procedure_version_id` in the derived document | The detector requires the exact Procedure_Version; relabeling is evaluation-side only (A6) |
| C-prime | Pure-Python closure then repository statistics query and detector rules via public APIs | Independence is on the adjacency map, as PREREG 10 defines (A7) |
| Run time | Read-through memoizing repository wrapper if the measured run exceeds budget | Statistics do not depend on the state; the wrapper changes no output (A16) |
| Prediction size | gzip canonical JSON Lines plus per-file constant context | Full per-property detail without about 700 MB of repeated paths and evidence ids (A15) |
| Phase separation | Separate modules, static scan, patched-open test, hash check, git check | Defense in depth against label leakage (R1, R8, R10) |

## Architecture

```mermaid
flowchart LR
  subgraph visible[Detector-visible fixtures]
    V1[topology_view_1/2.json]
    V2[history_procedure_N.json, _sparse.json]
    V3[evaluation.json]
  end
  CV[Clean_View_Lookup: reads corruption.json clean_view_file only]
  subgraph P1[Phase 1: predict]
    ARMS[arms.py: A, B, C_full, C_matched, C-prime, H0]
    DET[FamiliarityDetector check / check_in_scope]
    REPO[(Relate stores in work dir)]
  end
  PRED[results/m3/predictions/*.jsonl.gz + predictions_manifest.json]
  GIT[[git commit of predictions]]
  subgraph P2[Phase 2: score]
    VER[verify hashes + git state]
    LAB[labels.json, id_map.json, true_topology.json]
    MET[metrics.py]
    GATE[gate.py]
  end
  OUT[results/m3/scores/ metrics.json, gate.json, tables]
  visible --> ARMS
  CV --> ARMS
  ARMS --> DET --> REPO
  ARMS --> PRED --> GIT --> VER --> MET
  LAB --> MET --> GATE --> OUT
```

### Modules

```
src/opsmem/evaluation/
  __init__.py
  __main__.py      # python -m opsmem.evaluation
  cli.py           # argparse, exit codes 0/2/3/4
  common.py        # constants (arms, conditions), canonical JSON + sha256 helpers, gzip writer (mtime 0)
  visible.py       # readers for Detector_Visible_Files, Clean_View_Lookup
  contract.py      # Contract_Verdict_Rule (Arm A)
  cprime.py        # independent adjacency closure, C-prime arm, result comparator
  matching.py      # match_h0_history adapter, derived history documents, coverage records
  arms.py          # store building, per-arm runners, ReadThroughRepository
  records.py       # PredictionRow, split_context / merge_context
  predict.py       # phase 1 driver, manifest writer
  verify.py        # phase 2 preconditions: hashes, git state (no label access)
  labels.py        # PHASE 2 ONLY: Label_File, id_map, true_topology readers
  metrics.py       # pure counting, ratios, NA
  gate.py          # pure gate decision
  score.py         # phase 2 driver
  report.py        # Markdown and CSV tables
```

Import rules (checked by tests): `predict.py`, `arms.py`, `visible.py`, `contract.py`, `cprime.py`, `matching.py`, `records.py`, `common.py` and `verify.py` import neither `labels.py` nor `score.py`, and contain no string `labels.json`, `id_map` or `true_topology`. The Evaluation_Package imports from `opsmem.fixtures` only `h0` and `canonical_json`. `src/opsmem/detector` never imports `opsmem.evaluation` (Detector_Guard, unchanged).

### Fixture layout read

Per Topology `fixtures/m1/<t>/`: `topology_view_1.json`, `topology_view_2.json`, `history_procedure_{1,2}.json`, `history_procedure_{1,2}_sparse.json`, `evaluation.json`. Private, phase 2 only: `private/<t>/labels.json`, `id_map.json`, `true_topology.json`. Private, phase 1, one field: `private/<t>/corruption.json` (`clean_view_file`).

## Components and Interfaces

### Detector addition (`src/opsmem/detector/detector.py`)

```python
def check_in_scope(
    self,
    request: DetectionRequest,
    property_ids: Sequence[str],
    *,
    closure_paths: bool = False,
) -> DetectionResult:
    """Apply the unchanged rule to an explicit property-id scope.

    Not a selection by unit, type or ownership: the caller supplies ids.
    """
```

Algorithm:

1. If the Procedure_Version is unknown, return `_empty(request, UNKNOWN_PROCEDURE_VERSION)`.
2. `ids = sorted(set(property_ids))`. If empty, return `_empty(request, EMPTY_CLOSURE)`.
3. `meta = repo.property_meta(ids)`. Any id missing from `meta` raises `UnknownIdError` naming it.
4. If `closure_paths`: `by_id = {e.property_id: e for e in repo.closure(pv)}`; any id not in `by_id` raises `ValueError`. Entries are the closure entries. Otherwise entries are `ClosureEntry(pid, (), (), type, unit)` from `meta`.
5. `stats = repo.history_stats(pv, ids)`. Decide each property with `decide_property`, then `summarize` and `summary_reason`, and build the `DetectionResult` exactly as `check` does (the shared tail is factored into a private helper used by both methods; `check` behavior is unchanged and covered by the existing M2 tests).

The method contains no file access and no path literal, so the Detector_Guard passes.

### `visible.py`

```python
@dataclass(frozen=True)
class TopologyInputs:
    topology_id: str
    views: dict[str, Path]           # {"clean": ..., "corrupt": ...}
    history: dict[tuple[str, str], Path]   # (procedure_role, "full"|"sparse") -> path
    evaluation: Path

def read_clean_view_file(private_dir: Path, topology_id: str) -> str:
    """The only function that opens a Private_File in phase 1.

    Reads private/<topology_id>/corruption.json, returns the value of
    clean_view_file after checking it is topology_view_1.json or
    topology_view_2.json, and discards every other field.
    """
def locate_inputs(fixtures: Path, topology_id: str, clean_view: str) -> TopologyInputs
def load_json(path: Path) -> dict       # rejects any path with a 'private' component
```

`load_json` refuses paths whose components include `private` (case-insensitive), so the only private access is `read_clean_view_file`.

### `contract.py`

```python
class Verdict(str, Enum): VALID; INVALID; UNKNOWN
PREDICATES = {"availability": True, "maintenance": False, "permission": True}   # required value

def predicate_state(obs_list) -> Literal["true","false","null","masked","absent","ambiguous"]
def contract_verdict(state_obs, target_component_id) -> tuple[Verdict, dict[str, str]]
```

Per predicate: no observation gives `absent`; more than one gives `ambiguous`; masked flag gives `masked`; value null gives `null`; a bool value gives `true` or `false`; any other kind gives `null`. Verdict: any predicate whose state is `true`/`false` and differs from its required value gives INVALID; else all three equal to the required value gives VALID; else UNKNOWN.

### `cprime.py`

```python
def cprime_closure(view_doc: dict, version: str) -> dict[str, tuple[str, ...]]
def cprime_entries(view_doc: dict, version: str) -> list[ClosureEntry]
def run_cprime(repo, view_doc, request, config) -> DetectionResult
def compare_results(a: dict, b: dict) -> list[str]   # differing field paths, [] when equal
```

`cprime_closure` is a from-scratch breadth-first walk over `observed_graph` (the same algorithm family as the M2 evaluation test, rewritten in the package, importing nothing from `opsmem.repository`). `cprime_entries` builds `ClosureEntry` with `path_rels = ("ACTUATES",) + ("DEPENDS_ON",) * k + ("HAS_PROPERTY",)`, type and unit from the view's `property_ownership`. `run_cprime` mirrors the body of `check` after the closure step: `property_meta`, `history_stats`, `decide_property`, `summarize`, `summary_reason`, using only public repository and `opsmem.detector.rules` functions. It also reproduces the `UNKNOWN_PROCEDURE_VERSION` and `EMPTY_CLOSURE` paths. `compare_results` walks both `to_dict()` structures and returns the list of differing field paths.

### `matching.py`

```python
@dataclass(frozen=True)
class DirectionPlan:
    topology_id: str; condition: str
    target_procedure: str; foreign_procedure: str
    matched: MatchedHistories
    own_doc: dict          # derived history document (matched own observations)
    foreign_doc: dict      # derived, relabeled to the target Procedure_Version id
    coverage_record: dict  # coverage, matched/shared/closure counts, n per property

def plan_direction(target_hist, foreign_hist, closure_ids, target_version) -> DirectionPlan
def derive_history(history: dict, per_property_ids: Mapping[str, Sequence[str]],
                   relabel_version: str | None) -> dict
```

`plan_direction` calls `match_h0_history(target_hist, foreign_hist, closure_ids, direction=...)` unchanged. `derive_history` keeps an Execution only if it appears in `per_property_ids` for at least one property, and keeps only the observations of the properties for which it appears. Execution fields (id, action time, outcome, observation timestamps, `conflict` flags) are copied verbatim; only `procedure_version_id` changes when `relabel_version` is given. Because every kept Execution is SUCCESS with non-conflicting non-null observations for its kept properties, the repository statistics for a kept property equal the statistics over the matched Executions of that property.

### `arms.py`

```python
CONDITIONS = ("main", "corrupt", "sparse")
ARMS = ("A", "B", "C_full", "C_matched", "C-prime", "H0")

class ReadThroughRepository:   # same read API as OpsMemRepository, memoized
    def __init__(self, repo): ...
    def has_procedure_version(self, pv): ...
    def property_meta(self, ids): ...
    def closure(self, pv): ...
    def history_stats(self, pv, ids): ...

def build_store(work_dir, view_path, history_paths) -> OpsMemRepository
def run_condition(topology_inputs, condition, config, work_dir) -> Iterator[PredictionRow | CoverageRecord]
```

Per Condition and Topology, `run_condition`:

1. Loads view (clean or corrupted per Condition) and both histories (full or sparse) into `store_main`. Arms A, B, C_full and C-prime use it.
2. For each target procedure `P` in (procedure_1, procedure_2): computes `closure_ids` from `store_main.closure(version_P)`, calls `plan_direction` with the other procedure as foreign, and builds two stores: `store_own_P` (topology view plus `own_doc`) and `store_foreign_P` (topology view plus `foreign_doc`). Arms C_matched and H0 use them with `check_in_scope(request, matched_properties, closure_paths=True)`.
3. For each state of `evaluation.json` (procedure given by `procedure_version_id`): builds the `DetectionRequest` by the same field mapping as `tests/helpers.py::request_from_state` (re-implemented in `visible.py`, no test import), computes the Contract_Verdict once, runs each Arm and yields rows.

Stores live under `--work-dir` (default `results/m3/stores/`, added to `.gitignore`) and are closed after each Topology and Condition. One owner process per store.

Arm summary:

| Arm | Store | Call | Scope | Paths |
|---|---|---|---|---|
| A | none | `contract_verdict` | none | none |
| B | main | `check_in_scope(req, all inventory ids, closure_paths=False)` | all `property_ownership` ids | none |
| C_full | main | `check(req)` | closure | closure |
| C_matched | own_P | `check_in_scope(req, matched, closure_paths=True)` | matched ∩ closure | closure |
| C-prime | main | `run_cprime(...)` | C-prime closure | C-prime |
| H0 | foreign_P | `check_in_scope(req, matched, closure_paths=True)` | same matched set | closure |

### `records.py`

```python
@dataclass(frozen=True)
class PredictionRow:
    state_id: str; topology_id: str; procedure_id: str; procedure_version_id: str
    condition: str; arm: str
    contract_verdict: str; contract_predicates: dict[str, str]
    summary: str | None; summary_reason: str | None
    novelty_flag: bool | None; uncertainty_flag: bool | None
    scope_size: int | None
    properties: tuple[dict, ...]       # full per-property dicts (PropertyResult.to_dict shape)
    cprime_equal: bool | None; cprime_diff: tuple[str, ...]   # only on arm C-prime

def split_context(rows) -> tuple[dict, list[dict]]   # (file context, compact rows)
def merge_context(context, compact_rows) -> list[PredictionRow-as-dict]
```

For Arm A the summary and flag fields are `null`: A has no familiarity output. `split_context` moves, per property id, the constant fields (`type`, `unit`, `path_nodes`, `path_rels`, `evidence_ids`, `lower`, `upper`, `seen`) into the file `context` when every row agrees, and keeps a per-property override in the row when a row differs. `merge_context(split_context(x)) == x` for all inputs (Property 6). `current_value` and `observed_at` stay in the row.

### Prediction files and manifest

Layout: `results/m3/predictions/<condition>/<topology_id>/<arm>__<procedure_id>.jsonl.gz`, plus `results/m3/predictions/<condition>/<topology_id>/coverage.json` (per Matching_Direction coverage records). The first line of each JSONL file is the context object; each following line is one compact row. Files are written with `gzip.GzipFile(mtime=0, compresslevel=6)` over canonical JSON lines (sorted keys, compact separators, UTF-8, LF, `allow_nan=False`). Arm A files hold only contract fields.

`predictions_manifest.json`:

```json
{
  "schema": "m3-predictions-manifest-1",
  "predictions_hash": "<sha256>",
  "files": [{"path": "...", "sha256": "...", "rows": 100, "bytes": 1234}],
  "detector_version": "opsmem-detector-m2-0.1.0",
  "detector_config": {"n_min": 20, "freshness_seconds": 60},
  "conditions": ["main", "corrupt", "sparse"],
  "topologies": ["t4101", "..."],
  "inputs": {"visible_files": {"t4101/evaluation.json": "<sha256>"}, "corruption_files": {"t4101": "<sha256>"}},
  "clean_view_lookup": {"t4101": "topology_view_2.json"},
  "cprime": {"main": {"checks": 2400, "mismatches": 0}},
  "environment": {"python": "3.12.10", "relate_db": "1.5.0", "git_head": "<id>", "src_clean": true}
}
```

`predictions_hash` is the SHA-256 of the canonical JSON of the list of `[path, sha256]` pairs sorted by path. The manifest contains no label, outcome or Regime.

### `verify.py` (phase 2 entry, no label access)

```python
def verify_predictions(predictions_dir, manifest_path) -> list[str]     # problems, [] when ok
def verify_git_committed(repo_root, paths) -> tuple[bool, str]          # (ok, head commit or message)
```

`verify_predictions` recomputes each file hash, the `predictions_hash`, and lists any file on disk under `predictions/` that is absent from the manifest. `verify_git_committed` runs `git ls-files --error-unmatch` and `git status --porcelain -- <paths>` through `subprocess` with an argument list (no shell) and returns the HEAD id.

### `labels.py` (phase 2 only)

```python
def read_labels(private_dir, topology_id) -> dict[str, LabelRow]    # state_id -> outcome, regime
def read_oracle_relevant(private_dir, topology_id) -> dict[str, list[str]]  # procedure_id -> 4 visible ids
```

`read_oracle_relevant` reads `true_topology.json` `private_mapping` (capacity, load, temperature, version property ids per procedure) and maps them through `id_map.json`.

### `metrics.py` (pure)

```python
@dataclass(frozen=True)
class Case:            # one joined state for one Arm and Condition
    verdict: str       # VALID | INVALID | UNKNOWN
    harmful: bool
    regime: str        # history | drift
    summary: str | None
    novelty: bool | None
    uncertainty: bool | None

@dataclass(frozen=True)
class Counts:          # additive
    n: int; by_verdict_label: dict[(verdict, label), int]
    valid_harmful: int; valid_safe: int
    valid_harmful_novelty: int; valid_safe_novelty: int
    valid_harmful_uncertainty: int; valid_safe_uncertainty: int
    valid_harmful_both: int; valid_safe_both: int
    valid_harmful_familiar: int      # summary FAMILIAR
    valid_safe_drift: int; valid_safe_drift_novelty: int
    ...
    def __add__(self, other): ...

def count_cases(cases) -> Counts
def ratio(num: int, den: int) -> Fraction | None            # None is NA
def derive_metrics(counts: Counts) -> dict[str, MetricCell]  # numerator, denominator, value
```

`MetricCell` is `(name, numerator, denominator, value_or_NA)`. Metrics derived from `Counts`: `incremental_harm_recall`, `harmful_familiar_misses`, `harmful_uncertainty_only`, `harmful_neither`, `safe_drift_warning_rate`, `safe_history_warning_rate` (secondary), `safe_unfamiliar_warnings`, `abstention_rate_valid`, `abstention_rate_all`, `review_burden_union` with overlap counts, and verdict breakdowns per label. Pooling is `sum(Counts)`; ratios are always derived from summed counts.

### `gate.py` (pure)

```python
@dataclass(frozen=True)
class GateInputs:
    experiment_valid: bool; invalid_reasons: tuple[str, ...]
    cprime_mismatches: int
    harmful_valid_den: int; safe_valid_drift_den: int
    h0_coverage_comparable: bool; noncomparable: tuple[str, ...]
    recall_num: int; recall_den: int
    cm_harm_flags: int; h0_harm_flags: int
    warn_num: int; warn_den: int

@dataclass(frozen=True)
class GateResult: outcome: str; reasons: tuple[str, ...]

def decide(g: GateInputs) -> GateResult
```

```
reasons = []
if not experiment_valid: reasons += invalid_reasons
if cprime_mismatches > 0: reasons.append("C-prime mismatch")
if harmful_valid_den == 0 or safe_valid_drift_den == 0: reasons.append(zero denominators)
if not h0_coverage_comparable: reasons += noncomparable
if reasons: return INCONCLUSIVE
if 2*recall_num < recall_den: STOP ("recall below 50%")
if cm_harm_flags <= h0_harm_flags: STOP ("C_matched does not exceed H0")
if 2*warn_num > warn_den: NARROW
return GO
```

(Both STOP reasons are collected before returning STOP.)

### `score.py`

1. `verify_predictions`, then `verify_git_committed` unless `--no-git-check`. Failure exits 3 before any label is opened.
2. For each Topology: read labels, `id_map`, `true_topology`; read the Prediction_Files with `merge_context`.
3. Join by state id. A missing or extra state id, a duplicate label, or an unknown outcome adds an `invalid_reasons` entry (assumption A13).
4. Build `Case` lists per (Arm, Condition, Topology, procedure, Regime); `count_cases` and sums give every grouping; `derive_metrics` gives Metric_Cells.
5. Compute C versus H0 cross-tabs on identical case ids (flag vectors from C_matched and H0 rows), H0 coverage (observed and Oracle-relative), C-prime mismatch counts from the manifest and rows, and the comparability decision (A11).
6. Build `GateInputs` from `main` pooled and call `decide`; call `decide` again for `corrupt` and `sparse` (descriptive).
7. Write `metrics.json`, `cross_tabs.json`, `coverage.json`, `gate.json`, `tables.md`, and CSV files under `results/m3/scores/`, plus `score_run.json` (predictions commit id, timestamp, elapsed time).

### CLI

```
python -m opsmem.evaluation predict --fixtures fixtures/m1 --out results/m3 --work-dir results/m3/stores [--topologies t4101,...] [--force]
python -m opsmem.evaluation score   --fixtures fixtures/m1 --predictions results/m3 --out results/m3/scores [--topologies ...] [--no-git-check]
```

Exit codes: 0 success, 2 usage, 3 integrity failure (hash, unlisted file, git state), 4 detector or fixture error.

## Data Models

Prediction row (compact line, after the context line):

```json
{"arm":"C_full","condition":"main","contract":{"predicates":{"availability":"true","maintenance":"false","permission":"true"},"verdict":"VALID"},
 "novelty_flag":true,"procedure_id":"t4101-procedure_1","procedure_version_id":"t4101-procedure_1-v1",
 "properties":[{"current_value":33,"n":30,"observed_at":"...","property_id":"t4101-p01","reason":"OK","status":"FAMILIAR"}],
 "scope_size":12,"state_id":"t4101-procedure_1-e000","summary":"UNFAMILIAR","summary_reason":"OUTSIDE_BOUNDS",
 "topology_id":"t4101","uncertainty_flag":false}
```

Coverage record (per Condition, Topology and Matching_Direction): `target_procedure`, `foreign_procedure`, `closure_size`, `shared_properties`, `matched_properties`, `n_per_property`, `coverage` (null when the closure is empty).

## Error Handling

| Situation | Behavior |
|---|---|
| `corruption.json` missing or unexpected `clean_view_file` | Predict stops naming the Topology, exit 4, no file for it (R7.7) |
| Detector or repository error | Predict stops naming Topology, Condition, Arm, state id; exit 4; files already written stay (R8.6) |
| Unknown Topology id in `--topologies` | Usage error, exit 2, no output change (R8.7) |
| Hash mismatch, missing or unlisted prediction file | Score exits 3 naming the first mismatch; no label opened (R10.2) |
| Predictions not committed (git check) | Score exits 3; no label opened (R10.4) |
| State-id mismatch between predictions and labels | Score completes; `experiment_valid` false; gate INCONCLUSIVE with reasons (A13) |
| Zero denominator in a cell | NA with numerator and denominator (R11.7) |
| Work-dir store locked by another process | `StoreLockedError` mapped to exit 4 with the path |
| Defect found after labels were read | No re-run with changes. Record the deviation, keep `scores_v1`, produce `scores_v2` with the fix, report both (R15.4) |

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Scoped check applies the identical rule

For any scope that is a subset of a procedure's closure and any state, the per-property results of `check_in_scope(request, scope, closure_paths=True)` equal the results of `check(request)` for those property ids, and the summary and flags equal those derived by `summarize` over exactly those results.

**Validates: Requirements 2.1, 2.2, 2.4, 2.9**

### Property 2: Contract verdict rule

For any combination of states (`true`, `false`, `null`, `masked`, `absent`, `ambiguous`) of the three predicates, the verdict is INVALID when at least one predicate is known and violates its required value; otherwise VALID when all three are known and satisfy it; otherwise UNKNOWN.

**Validates: Requirements 3.1, 3.2, 3.3, 3.5**

### Property 3: Matched derived histories

For any two histories and any closure id set, the derived own and foreign documents hold, for each matched property, the same number of distinct SUCCESS Executions, equal to the matching count n, contain only observations of matched properties, carry the target Procedure_Version id on the foreign side, and the matched scope used for C_matched equals the scope used for H0.

**Validates: Requirements 5.1, 5.2, 5.3, 5.6**

### Property 4: C-prime closure paths are valid shortest paths

For any directed graph, target and property ownership, every C-prime path starts at the Procedure_Version id, follows consecutive observed edges, ends at the property id, has the minimum edge count among all paths to the owner, and is lexicographically smallest among those, and the property set equals the properties owned by components reachable from the target.

**Validates: Requirements 6.1, 6.2**

### Property 5: Result comparator detects every difference

For any serialized detector result, the comparator reports no difference against an identical copy, and for any single-field mutation of the copy it reports at least one difference naming that field.

**Validates: Requirements 6.4, 6.5, 6.6**

### Property 6: Prediction context round trip

For any list of prediction rows of one file, `merge_context(split_context(rows))` equals the original rows, including rows whose constant fields differ from the others.

**Validates: Requirements 8.3, 8.5**

### Property 7: Predictions hash

For any set of (path, bytes) files, the Predictions_Hash is independent of listing order and deterministic, and changing any single byte of any file or adding or removing a file changes the hash.

**Validates: Requirements 9.1, 10.1, 10.2, 15.1**

### Property 8: Counting partition and flag arithmetic

For any list of cases, valid harmful plus valid safe equals the valid count; the verdict counts sum to the case count; novelty-only, uncertainty-only, both and neither sum to the valid count; Review_Burden equals novelty plus uncertainty minus both and equals the count of valid cases with either flag; the recall numerator never exceeds its denominator.

**Validates: Requirements 11.1, 11.2, 11.3, 11.4, 11.5, 11.6**

### Property 9: NA exactly at zero denominators and pooling by sums

For any numerator and denominator, the ratio is NA exactly when the denominator is 0 and otherwise equals the exact fraction; for any partition of a case list into cells, the pooled counts equal the sum of the cell counts and the pooled ratio equals the ratio of the summed numerator and denominator.

**Validates: Requirements 11.7, 11.8**

### Property 10: C_matched versus H0 cross-tab

For any two flag vectors over the same harmful Valid_Cases, flagged-by-both plus only-C_matched plus only-H0 plus neither equals the case count, the C_matched flag count equals both plus only-C_matched, the H0 flag count equals both plus only-H0, and a tie is reported exactly when the two counts are equal.

**Validates: Requirements 12.3, 12.5**

### Property 11: Gate precedence

For any gate inputs, the outcome is INCONCLUSIVE exactly when the experiment is invalid, or a C-prime mismatch exists, or a required denominator is 0, or H0 coverage is incomparable; otherwise STOP exactly when 2 x recall numerator < recall denominator or C_matched harm flags <= H0 harm flags; otherwise NARROW exactly when 2 x warning numerator > warning denominator; otherwise GO. The outcome is always exactly one of the four values.

**Validates: Requirements 13.1, 13.2, 13.3, 13.4, 13.5, 13.6**

## Testing Strategy

Dual approach. Property tests (Hypothesis, `max_examples >= 100`, tagged `Feature: m3-evaluation, Property N: ...`) cover the pure logic: contract rule, derived histories, C-prime paths, comparator, record round trip, hash, metrics and gate. Example and integration tests cover wiring and isolation.

| Test file | Content |
|---|---|
| `tests/unit/test_m3_contract.py` | Property 2 plus hand cases |
| `tests/unit/test_m3_metrics.py` | Properties 8, 9, 10 plus hand-built cases: zero denominators NA, union burden, overlaps, per-verdict counts |
| `tests/unit/test_m3_gate.py` | Property 11 plus boundaries: recall exactly 50 percent, warning exactly 50 percent, tie in harm flags, INCONCLUSIVE over STOP |
| `tests/unit/test_m3_records.py` | Properties 6 and 7, canonical encoding, gzip determinism |
| `tests/unit/test_m3_matching.py` | Property 3 on small hand histories and generated ones |
| `tests/unit/test_m3_cprime.py` | Properties 4 and 5, tie-break diamond |
| `tests/integration/test_m3_scoped_detector.py` | Property 1 on a real store; empty, unknown id and unknown version cases; memo wrapper equals plain repository |
| `tests/evaluation/test_m3_isolation.py` | Patched `open`, `Path.open`, `Path.read_text`, `Path.read_bytes` fail on `labels.json`, `id_map.json`, `true_topology.json`; `predict` completes; the only `corruption.json` opens come from `read_clean_view_file`; static scan of phase 1 modules |
| `tests/evaluation/test_m3_pipeline.py` | Subset of `t4101` copied to a tmp dir (a few states per procedure, labels filtered to the same ids): `predict`, one-byte tamper gives exit 3 and no label open, then `score` with `--no-git-check`; hand-computed counts; byte-identical second run |

Property tests are not used for the I/O layer, the Relate wiring or the CLI. Those use examples and integration tests. The M2 detector tests and the Detector_Guard run unmodified as a regression gate for R1.3 and R2.9.

### Run-time budget

Per Condition and Topology about 200 states, 5 detector Arms, 5 repository queries per check. The measured M2 query cost is a few milliseconds per statement, so an unmemoized run is about 36,000 Detector_Runs times 30 to 50 ms, roughly 20 to 30 minutes. The task plan measures one Topology first; if the full run is projected above 30 minutes, `ReadThroughRepository` is enabled. It memoizes by argument tuples on read-only stores, and Property 1 plus the wrapper equality test guard it.

### Evidence

Raw outputs go to `results/m3/`: `predict_run.txt`, `score_run.txt`, `pytest_*.txt` with exit codes and elapsed times, `frozen_check.txt` (git diff against `6e8a5b9` for frozen paths), `predictions_commit.txt` (commit id, date), and the score outputs.
