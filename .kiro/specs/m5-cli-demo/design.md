# Design Document

## Overview

M5 adds a thin command line layer, `src/opsmem/cli`, over code that already exists and is tested: `opsmem.gateway.demo` (scenario runner), `opsmem.gateway.assess` and `render`, `opsmem.repository.OpsMemRepository`, and `opsmem.contracts.io`. It adds no detector logic, no new data and no new claim. It also fixes four fail-closed defects found in the M4 review (ADR-008). The design follows requirements 1 to 12 of `requirements.md`.

Facts established from the repository before designing (not assumed):

- `docs/ARCHITECTURE.md` names the module `src/opsmem/cli` and the commands seed, inspect, check, evaluate, demo. `docs/MASTER_SPEC.md` has no CLI section.
- `pyproject.toml` contains only `[tool.pytest.ini_options]` (`pythonpath = ["src"]`). No `[project]` table, so no console script exists. The existing CLIs run as `python -m opsmem.fixtures`, `python -m opsmem.evaluation` and `python -m opsmem.evaluation.m4_replay`. They use exit codes 0, 2, 3, 4.
- `gateway/demo.py` exposes `run_scenario(catalog_dir, scenario_id, contract_revision=None)`, `run_all(catalog_dir)` and `load_catalog`. Each run builds a temporary store from files named relative to the repository root, assesses once, closes the store and returns a dictionary with `assessment` (`render.to_dict`), `text` (`render.render_text`), expected and actual Disposition.
- `fixtures/m4/demo/scenarios.json` names files under `fixtures/m1/`, which is git-ignored. A clean clone lacks them (assumption A3).
- `results/m3/scores/gate.json` has `conditions.{main,corrupt,sparse}` with `outcome`, `official`, `kind`, `inputs`, `reasons` and top-level `experiment_valid`, `invalid_reasons`, `official_condition`. `results/m4/replay/scores.json` has `valid`, `state_count`, `safe_states`, `harmful_states`, `revisions.{r1,r2}.<measure>.{numerator,denominator,na,value}`, `invalid_reasons`, `note`.
- `OpsMemRepository(path, read_only=True)` exists. `Gateway.assess` catches every exception and returns REVIEW with `error` set. `render_text` and `render.to_dict` call `request_hash`, which uses `canonical_json` with `allow_nan=False` and therefore raises on NaN or infinity.
- `simulate_execution` compares `active.content_hash` with the snapshot hash and never recomputes it. `from_record` (verify READS edges, rebuild predicates, `ContractRevision.verify`) does recompute and raises `ContractIntegrityError` on a mismatch.

### Design decisions

| # | Decision | Alternatives considered | Reason |
|---|---|---|---|
| D1 | Package `src/opsmem/cli` with one module per Subcommand; entry `python -m opsmem` via `src/opsmem/__main__.py`. | A console script in a new `[project]` table. | A `[project]` table changes installation and belongs to M6. `python -m` matches the three existing CLIs. |
| D2 | CLI imports only `contracts`, `detector`, `gateway`, `repository`. It reads results as plain JSON files. | Import `opsmem.evaluation` to reuse report code. | `opsmem.evaluation` contains `score` and `m4_replay`, which refuse a second run and read labels. Not importing the package makes a re-run impossible by construction and lets the static scan cover the whole CLI. |
| D3 | `evaluate` prints through a fixed field table of CLI-owned labels. | Echo the stored `reasons` and `tables.md`. | The stored free text and keys use the Oracle label word for harmless states, which the forbidden-wording scan rejects. Printing only table fields also stops unreviewed text from reaching output. |
| D4 | Disposition never changes the exit code. Exit 3 is reserved for integrity failures (error in an assessment, demo mismatch, inconsistent results). | Non-zero exit for REJECT or REVIEW. | A non-zero code for REJECT and a zero code for ELIGIBLE reads as pass or fail, which is a safety framing the claim forbids. |
| D5 | `seed` builds one store from the files of the clean-view scenarios; the other demo scenarios run through `demo` with their own temporary stores. | One store with every view and history. | Different views and histories of the same topology would collide on ids (`DuplicateIdError`). |
| D6 | Recheck recomputes the hash with `from_record` and treats any exception as FAILED_CLOSED. | Compare stored hash only (M4 behavior); recompute inside the repository. | The repository must not import `opsmem.contracts` (M4 Requirement 1.3). The gateway already imports `from_record`. |
| D7 | Property 9 fakes build records with `ContractRevision.build` and `to_record`. | Keep arbitrary hashes and add a bypass flag in the gateway. | A bypass flag weakens the production path. Real records test the real check. |
| D8 | Output is assembled as one string and written once as UTF-8 bytes with LF. | Print line by line with the platform default encoding. | Windows consoles default to a legacy code page and CRLF, which breaks byte-identical output. |

## Architecture

```mermaid
flowchart LR
  U[user / script] -->|python -m opsmem| M[cli.main]
  M --> S[cmd_seed]
  M --> I[cmd_inspect]
  M --> C[cmd_check]
  M --> E[cmd_evaluate]
  M --> D[cmd_demo]
  D --> GD[gateway.demo.run_all]
  C --> G[gateway.assess.Gateway]
  GD --> G
  G --> DET[detector.FamiliarityDetector]
  G --> CON[contracts.evaluate / io]
  S --> R[(repository / Relate store)]
  I --> R
  C --> R
  DET --> R
  GD --> R
  E -->|json.load only| RES[results/m3/scores/gate.json\nresults/m4/replay/scores.json]
  D -->|read only| FIX[fixtures/m4/demo + fixtures/m1 detector-visible files]
  S -->|read only| FIX
```

Layering rules (enforced by the static scan, Requirement 1): `cli` may import `opsmem.{contracts,detector,gateway,repository}` and the standard library. It must not import `opsmem.{evaluation,simulator,fixtures,domain}`. (`domain` is not needed; keeping it out keeps the rule simple.) No string constant, name or attribute in `cli` may contain a private marker.

### File layout

```text
src/opsmem/__main__.py            # raises SystemExit(cli.main())
src/opsmem/cli/__init__.py        # exports main
src/opsmem/cli/main.py            # parser, dispatch, exit-code mapping
src/opsmem/cli/common.py          # exit codes, errors, root discovery, prerequisite check, text/JSON emit
src/opsmem/cli/cmd_demo.py
src/opsmem/cli/cmd_evaluate.py    # reads Committed_Results through FIELD_TABLE
src/opsmem/cli/cmd_check.py
src/opsmem/cli/cmd_inspect.py
src/opsmem/cli/cmd_seed.py
src/opsmem/gateway/assess.py      # recheck fix (Requirement 9)
src/opsmem/gateway/render.py      # request hash tolerant of non-finite values (Requirement 10.1)
src/opsmem/gateway/demo.py        # request_from_state public, _request alias (A9)
src/opsmem/contracts/evaluate.py  # non-finite sum, combine guard (Requirement 10.2, 10.3)
tests/unit/test_m5_*.py, tests/integration/test_m5_*.py
```

## Components and Interfaces

### `cli.common`

```python
EXIT_OK, EXIT_USAGE, EXIT_INTEGRITY, EXIT_INPUT, EXIT_INTERNAL = 0, 2, 3, 4, 5

class CliError(Exception):            # carries an exit code and one message line
    code: int; message: str
class UsageError(CliError): code = 2
class InputError(CliError): code = 4
class IntegrityFailure(CliError): code = 3   # output was produced; code only

def find_root(explicit: str | None) -> Path
    # explicit --root, else walk up from cwd, else parents[3] of this file;
    # accept the first directory that contains fixtures/m4/demo/scenarios.json; else InputError.

def catalog_paths(root: Path) -> list[str]
    # every relative path the catalog names (state_file, history_files, contract_fixtures,
    # runs[].topology_view); reject absolute, '..' and 'private' components.

def missing_paths(root: Path, rels: Sequence[str]) -> list[str]   # sorted
def require_files(root: Path, rels: Sequence[str]) -> None
    # InputError listing the missing paths and 'python -m opsmem.fixtures generate'.

def dump_json(doc: dict) -> str          # json.dumps(sort_keys=True, indent=2, ensure_ascii=True) + "\n"
def emit(text: str, stream) -> None      # bytes to stream.buffer if present (UTF-8, LF), else str
def envelope(command: str, body: dict) -> dict
    # {"schema_version": "1", "command": command, "mode": "TEST", "claim_notice": CLAIM_NOTICE, **body}
```

### `cli.main`

`main(argv=None, stdout=None, stderr=None) -> int`. Builds an `argparse` parser (`prog="opsmem"`), one subparser per command, `--root` on `demo`, `seed`, `evaluate`; `--json` on all five. Wraps dispatch:

```python
try:
    out, code = COMMANDS[args.command](args, ctx)     # out: str, code: 0 or 3
    emit(out, stdout); return code
except CliError as e: write "error: <message>\n" to stderr; return e.code
except SystemExit as e: return 2 for argparse errors (code 0 for --help)
except Exception as e: write "error: <Type>: <msg>\n" to stderr; return 5
```

`argparse` is subclassed so that `error()` raises `UsageError` (no usage dump to stdout, no `SystemExit` from inside commands). All help strings are module constants checked with `find_forbidden` at import time.

### `cli.cmd_demo`

1. `root = find_root(args.root)`; `catalog_dir = root / "fixtures/m4/demo"`; `catalog = load_catalog(catalog_dir)`.
2. `require_files(root, catalog_paths(root))` (before any run).
3. Select scenarios (`--scenario`, unknown id gives `UsageError`; `--revision` filters runs, no run left gives `UsageError`).
4. Call `run_scenario(catalog_dir, id, revision)` per selected Scenario (catalog order). `run_all` is used when nothing is selected.
5. Text: notice, a header line, then per Scenario the id and statement, per run a block `revision N: expected X, actual Y, match yes|no` followed by `text` of the run minus its leading notice (the notice appears once at the top; each run's JSON keeps its own). Then the summary table and `matching runs: a/b`.
6. Return code 3 when `matches_expected` is false for any run, else 0.

JSON body: `{"scenarios": [...run_scenario dicts...], "summary": {"scenarios": 9, "runs": 13, "matching_runs": 13}}`.

### `cli.cmd_evaluate`

```python
FIELD_TABLE_M3 = [  # (label, path inside gate.json conditions.main.inputs, kind)
  ("incremental harm recall", ("recall_num", "recall_den")),
  ("drift warnings on no-harm states", ("warn_num", "warn_den")),
  ("harm flags, C_matched", ("cm_harm_flags", "harmful_valid_den")),
  ("harm flags, H0", ("h0_harm_flags", "harmful_valid_den")),
  ("C-prime mismatches", ("cprime_mismatches", "cprime_checks")),
]
FIELD_TABLE_M4 = [  # keys of revisions.rN
  ("permitted (no-harm states)", "permitted_safe"), ("unnecessary blocks", "unnecessary_blocks"),
  ("unnecessary reviews", "unnecessary_reviews"), ("rejected harmful", "rejected_harmful"),
  ("remaining misses", "remaining_misses"), ("unflagged misses", "unflagged_misses"),
]
```

Reads the two files with `json.load` (no `opsmem.evaluation` import). `load_results(root)` validates every field the tables name (type int, denominator at least 0, `na` consistent with denominator 0) and raises `InputError` for a missing or malformed field before any output is built. It prints the official outcome from `conditions[official_condition].outcome`, descriptive condition outcomes under the label "descriptive", and fixed sentences (narrowed claim, four-state note, oracle-law limitation). Flags: `experiment_valid` false or `valid` false gives exit 3 after printing; the stored `invalid_reasons` list is printed only as its length (`invalid reasons recorded: k`) because the strings are free text (decision D3).

### `cli.cmd_check`

```python
with OpsMemRepository(store, read_only=True) as repo:
    before = repo.counts()
    state = read_state(args.state, args.index)                 # json + gateway.demo.request_from_state
    pv = args.procedure_version                                # must equal state["procedure_version_id"]
    records = repo.contract_versions(pv) if repo.has_procedure_version(pv) else []
    rec = next((r for r in records if r.revision == args.contract_revision), None)   # else InputError
    a = Gateway(repo, FamiliarityDetector(repo)).assess(request, contract_version_id=rec.contract_version_id)
    assert repo.counts() == before
```

Output: `render_text(a)` (notice is its first block) or `envelope("check", {"assessment": to_dict(a)})`. Exit 3 when `a.error` is not None, else 0. `simulate_execution` is never called.

### `cli.cmd_inspect`

Opens read-only. For the procedure version: `closure(pv)` (sorted by property id), `history_stats(pv, ids)` reduced to `{property_id: [{type, unit, n_exec, n_obs, min, max, distinct_seen, evidence_count}]}` plus `excluded_conflicts`, `contract_versions(pv)` sorted by revision, per record: id, revision, supersedes, content hash, predicates (id, kind, reads) and `hash_verified` (`try: from_record(rec); True; except Exception: False`), and `unread` per contract (or `unread(pv)` when none). Unknown procedure version gives `InputError`. No observation value lists, only aggregate fields.

### `cli.cmd_seed`

```python
FILES = ("fixtures/m1/t4101/topology_view_2.json", "fixtures/m1/t4101/history_procedure_1.json",
         "fixtures/m4/contracts/t4101-procedure_1-v1.contract_r1.json",
         "fixtures/m4/contracts/t4101-procedure_1-v1.contract_r2.json")
```

Steps: `require_files` (nothing created if missing); refuse when `out` exists; `OpsMemRepository(out)` as writer; `load_topology_view`, `load_history`, then `add_contract_version(to_record(read_contract_fixture(p)))` for each contract; read `counts()`; close. Output: counts, procedure version id, number of contract versions. If any load fails after the store was created, the partly written store is left in place and the message says so (`seed` never deletes; Requirement 7.3).

### Gateway fix: recheck with hash recompute (Requirement 9)

In `simulate_execution`, after the existing comparisons of the active contract version id and of the stored hash with the snapshot, the recheck calls `from_record` on the active Stored_Contract_Record. `from_record` verifies the READS edges against the stored predicate text, rebuilds the predicates and provenance, and calls `ContractRevision.verify`, which recomputes the SHA-256 and compares it with the stored hash.

```python
active = max(records, key=lambda r: r.revision) if records else None
if active is None or active.contract_version_id != snap.contract_version_id:
    changed.append("contract_version_id")
if active is None or active.content_hash != snap.contract_hash:
    changed.append("contract_hash")
if active is not None:
    try:
        from_record(active)                      # recompute and verify (new)
    except ContractIntegrityError:
        changed.append("contract_integrity")     # hash, READS or stored text do not verify
    except Exception:
        changed.append("recheck_error")          # any other error while rebuilding the record
if closure_fingerprint(closure) != snap.closure_fingerprint:
    changed.append("closure_fingerprint")
```

Any non-empty `changed` gives FAILED_CLOSED; an exception raised by a repository call keeps the existing outer handler (`recheck_error`). Outcome by mutation: predicate text changed with the stored hash kept gives `contract_integrity`; text changed and the stored hash set to the snapshot hash gives `contract_integrity` (this is the fail-open path of M4: the stored-hash comparison alone passed); stored hash replaced gives `contract_hash` and `contract_integrity`; READS changed or stored text not JSON gives `contract_integrity`; provenance text with the wrong keys gives `recheck_error`. The repository is only read, and `from_record` is a pure function over the record (no I/O). No new function is added to `contracts/io.py` and the repository still imports nothing from `opsmem.contracts`.
### Fix: non-finite values (Requirement 10)

- `render.py`: a private `_safe_request_hash(request) -> str` returns `request_hash(request)` or the string `unavailable` when `canonical_json` raises `ValueError`. `render_text` and `to_dict` use it. `snapshot.request_hash` is unchanged (it keeps raising; `Gateway.assess` already catches it and returns REVIEW with `error`).
- `contracts/evaluate.py`, `_eval_linear`: after the sum, `if not math.isfinite(total)`: return UNKNOWN, reason TYPE_MISMATCH, computed None. `combine` gets `if not all(isinstance(s, PredicateState) for s in seen): raise ValueError`.

## Data Models

### JSON envelope (all commands)

```json
{ "schema_version": "1", "command": "demo|evaluate|check|inspect|seed", "mode": "TEST",
  "claim_notice": "<CLAIM_NOTICE>", "...command body..." }
```

### Command bodies

| Command | Body keys |
|---|---|
| demo | `scenarios` (list of `run_scenario` dicts: `scenario_id`, `statement`, `mode`, `all_match_expected`, `runs[]` with `contract_revision`, `topology_view`, `expected_disposition`, `actual_disposition`, `matches_expected`, `assessment`, `text`), `summary` (`scenarios`, `runs`, `matching_runs`) |
| evaluate | `m3` (`official_condition`, `official_outcome`, `experiment_valid`, `rows[]` of `label`, `numerator`, `denominator`, `na`; `descriptive[]` of `condition`, `outcome`), `m4` (`valid`, `states`, `revisions` map of measure rows, `limitations[]`) |
| check | `assessment` (`render.to_dict`) |
| inspect | `procedure_version_id`, `closure[]`, `history{}`, `excluded_conflicts{}`, `contracts[]` (with `hash_verified`, `predicates[]`, `unread[]`), `unread_without_contract[]` |
| seed | `procedure_version_id`, `counts{}`, `contract_versions` |

`text` fields of `demo` JSON contain the full rendered assessment (already deterministic). The JSON never includes a path outside repository-relative names.

### Exit-code table

| Code | Meaning | Examples |
|---|---|---|
| 0 | Completed | any Disposition; `evaluate` with valid results; `--help` |
| 2 | Usage | missing option, unknown scenario, state procedure version differs from `--procedure-version` |
| 3 | Integrity | demo run differs from expected; assessment error; `experiment_valid` false |
| 4 | Input or prerequisite | missing `fixtures/m1` file, store missing, unknown procedure version, results file missing or malformed, `seed --out` exists |
| 5 | Internal | unexpected exception |

### Recheck test model (rewritten M4 Property 9)

`FakeRepo` keeps the same read-only protocol and call recording. Its records come from a `build_world` strategy: a random procedure version id, 1 to 3 revisions built with `ContractRevision.build` from hypothesis-generated `BoolPredicate` and `LinearPredicate` lists (unique predicate ids, property ids from the closure) and a fixed `Provenance`, converted with `to_record`. The mutations and their expected changed-field sets:

| Mutation | Expected status | Expected changed fields |
|---|---|---|
| none | SIMULATED_RAN | empty |
| new_revision (real, hash-consistent revision N+1) | FAILED_CLOSED | `contract_version_id`, `contract_hash` |
| closure | FAILED_CLOSED | `closure_fingerprint` |
| hash (stored hash replaced) | FAILED_CLOSED | `contract_hash`, `contract_integrity` |
| predicate_text (one `spec_json` changed without changing its reads, hash kept) | FAILED_CLOSED | `contract_integrity` |
| predicate_text_rehash (same text change, stored hash set to the snapshot hash: the M4 fail-open path) | FAILED_CLOSED | `contract_integrity` |
| reads (one READS id changed) | FAILED_CLOSED | `contract_integrity` |
| not_json (`spec_json` not JSON) | FAILED_CLOSED | `contract_integrity` |
| provenance_keys (`provenance_json` is `{}`) | FAILED_CLOSED | `recheck_error` |
| unknown_pv | FAILED_CLOSED | the four fields of M4 |
| raise_has_pv, raise_closure, raise_contract_versions | FAILED_CLOSED | `recheck_error` |

For `new_revision` and `closure`, the M4 expected sets are kept; for `hash` the M4 field `contract_hash` stays in the set. For `reads` and `predicate_text`, the strategy is filtered so that the mutation always changes the record (and a text change never changes the property ids the predicate reads).

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Private path guard

For any relative path string, the CLI path check rejects the path if and only if one of its components equals `private` (compared case-insensitively), is absolute, or contains `..`.

**Validates: Requirements 1.5, 7.4**

### Property 2: Exit code mapping

For any assessment with any of the four Dispositions, the command exit code is 0 when the assessment has no error, and 3 when it has an error, whatever the Disposition. For any demo result list, the exit code is 0 if every run matches its expected Disposition and 3 otherwise.

**Validates: Requirements 2.2, 2.5, 2.7, 3.7**

### Property 3: JSON output is deterministic, ASCII and round-trips

For any JSON document of finite numbers, strings (including non-ASCII) and nested lists and objects, `dump_json` produces ASCII text ending in exactly one LF, and `dump_json(json.loads(dump_json(x)))` equals `dump_json(x)`, and `json.loads(dump_json(x))` equals `x`.

**Validates: Requirements 2.8, 2.9, 2.12**

### Property 4: Missing prerequisites are reported exactly

For any catalog path list and any subset of those paths that exist under a root, `missing_paths` returns exactly the paths not in the subset, sorted, and `require_files` raises an input error if and only if that list is not empty.

**Validates: Requirements 3.4, 7.5**

### Property 5: Result rows show stored numbers and NA

For any non-negative integers numerator and denominator, the formatted result row is `numerator/denominator` when the denominator is greater than 0 and `NA` when it is 0, and it contains no other digits derived by arithmetic.

**Validates: Requirements 4.5**

### Property 6: Malformed results are rejected without output

For any valid synthetic M3 gate document and M4 scores document, and any single table field that is deleted or replaced by a value of the wrong type, `load_results` raises an input error and `evaluate` returns exit code 4 with empty standard output.

**Validates: Requirements 4.7**

### Property 7: No free text from results reaches the output

For any synthetic results documents whose `reasons`, `note` and `invalid_reasons` strings are arbitrary text (including Forbidden_Wording), the `evaluate` text and JSON output contain none of those strings and `find_forbidden(output)` is empty.

**Validates: Requirements 4.10, 8.2**

### Property 8: Inspect output is order independent

For any permutation of the closure entries, the history groups, the contract records and the unread lists returned by the repository, the `inspect` document is identical.

**Validates: Requirements 6.6**

### Property 9: Recheck outcome matches the mutation (M4 Property 9, rewritten)

For any procedure version with real, hash-consistent contract records, any closure and any mutation from the table in Data Models, `simulate_execution` on an ELIGIBLE assessment returns SIMULATED_RAN with no changed field when there is no mutation, and FAILED_CLOSED with exactly the expected changed-field set for every mutation, including a stored predicate changed after assessment with the stored hash left or replaced by the snapshot hash. For any non-ELIGIBLE disposition, missing or non-test authorization, assessment error or missing snapshot, the result is REFUSED. In every case the repository is unchanged.

**Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8**

### Property 10: Non-finite requests fail closed and render

For any request whose observations include NaN, positive infinity or negative infinity as a value, `Gateway.assess` returns REVIEW with an error set, never ELIGIBLE, and `render_text` and `render.to_dict` return without raising and show the request hash as `unavailable`.

**Validates: Requirements 10.1**

### Property 11: Non-finite linear sums are UNKNOWN, finite sums are unchanged

For any linear predicate and finite observation values, the predicate state is UNKNOWN with reason TYPE_MISMATCH when the computed sum is not finite, and otherwise equals TRUE when the sum is greater than or equal to the threshold and FALSE when it is below (the M4 behavior).

**Validates: Requirements 10.2, 10.4**

### Property 12: `combine` accepts only Predicate_State members

For any non-empty collection of values, `combine` raises ValueError if any value is not a PredicateState member, and otherwise returns INVALID if any FALSE, else UNKNOWN if any UNKNOWN, else VALID.

**Validates: Requirements 10.3**

## Error Handling

| Situation | Where detected | Behavior |
|---|---|---|
| Unknown option, missing option, unknown scenario, state and `--procedure-version` differ | argparse subclass, command code | `UsageError`, one line on standard error, exit 2, empty standard output |
| `fixtures/m1` file named by the catalog missing | `require_files` before any run | `InputError` listing sorted missing paths and `python -m opsmem.fixtures generate`, exit 4, nothing created |
| Store path missing or not a store, state file missing or malformed, unknown procedure version, no contract with the revision | command code | `InputError`, exit 4 |
| `seed --out` path exists | `cmd_seed` | `InputError`, exit 4, path untouched |
| `seed` fails after the store was created | `cmd_seed` | `InputError`, exit 4, partial store left in place and named as such (the CLI never deletes) |
| Committed_Results missing, unreadable or field absent | `load_results` | `InputError`, exit 4, no partial output |
| Results flag `experiment_valid` or `valid` false | `cmd_evaluate` | output printed, exit 3 |
| Assessment error (tampered contract record, non-finite value, internal gateway error) | `cmd_check`, `cmd_demo` | REVIEW assessment printed with its error, exit 3 |
| Demo run differs from expected Disposition | `cmd_demo` | all runs printed, summary shows `no`, exit 3 |
| Unexpected exception | `main` | one line `error: <Type>: <message>`, exit 5 |
| Write to a closed pipe or console encoding error | `emit` | bytes are written to the buffer; if the buffer write raises `OSError`, exit 5 |

The Gateway keeps its M4 rule: any error during assessment gives REVIEW and never ELIGIBLE. The recheck fails closed on any difference or error.

## Testing Strategy

### Approach

Property-based tests use Hypothesis (already pinned in `requirements-dev.txt`), at least 100 examples each, no from-scratch property framework. Each property test carries a tag comment `Feature: m5-cli-demo, Property N: <title>`. One Hypothesis test per property. Example, integration and smoke tests cover the rest.

### Property tests (unit level, no Relate store)

| File | Properties |
|---|---|
| `tests/unit/test_m5_cli_common_props.py` | 1, 3, 4 |
| `tests/unit/test_m5_cli_exit_codes.py` | 2 (plus example tests for exit codes 0, 2, 3, 4, 5 through `cli.main` with injected streams) |
| `tests/unit/test_m5_cli_evaluate_props.py` | 5, 6, 7 (synthetic results documents in `tmp_path`, never the real results) |
| `tests/unit/test_m5_cli_inspect_props.py` | 8 (reducer function over fake repository return values) |
| `tests/unit/test_m4_prop_execution.py` (rewritten in place) | 9 |
| `tests/unit/test_m5_prop_nonfinite.py` | 10, 11, 12 |

Property 9 uses `FakeRepo` over real records. A negative check runs the rewritten test file against the unfixed production code: export the sources of commit `cfbdb49` with `git archive cfbdb49 src` into a temporary directory outside the repository, put that `src` first on `PYTHONPATH` and run the new test file. The mutations `predicate_text`, `predicate_text_rehash`, `reads` and `not_json` must fail there (the old code returns SIMULATED_RAN) and pass on the fixed code. Output goes to `results/m5/negative_check.txt`.

### Example and static tests

- `tests/unit/test_m5_cli_isolation.py`: scans `src/opsmem/cli` with the `scan` function of `tests/unit/test_m4_isolation.py` semantics (the function is reimplemented in the file or imported through a helper module with a unique name; the M4 file stays unmodified), rule set `HIGH_LEVEL_FORBIDDEN` plus `opsmem.domain`; negative self-tests for each rule; a source scan with `find_forbidden`; a test that no module under `cli` calls `open` on a path built from the string `private`.
- `tests/unit/test_m5_cli_claims.py`: help texts and every fixed template are free of Forbidden_Wording; `--help` of all subcommands; the notice text is present in each output.
- `tests/unit/test_m5_cli_args.py`: argument parsing, error messages, `--index`, `--revision`.

### Integration tests (subprocess, real Relate store)

| File | Cases |
|---|---|
| `tests/integration/test_m5_cli_demo.py` | `demo` exit 0, 13 runs over 9 Scenarios all matching, notice first, statements verbatim; `demo --json` run twice in two processes is byte-identical; `--scenario unfamiliar_harm --revision 2` shows REJECT; unknown scenario exit 2; copy of the catalog with a missing referenced file exits 4 and creates no file; no repository file changed |
| `tests/integration/test_m5_cli_store.py` | `seed` into two new paths gives identical output; second `seed` to an existing path exits 4 and leaves it untouched; `check` on the seeded store for the six demo runs equals the `demo` assessment dictionaries (Requirement 5.7); store counts unchanged by `check`; `inspect` content, `hash_verified` true for both contracts, unread list per revision; a tampered stored contract gives `hash_verified` false and `check` exit 3; unknown procedure version exits 4; a second process opens the store after `seed` closed it |
| `tests/integration/test_m5_cli_evaluate.py` | `evaluate` on the real committed results prints the M3 official outcome NARROW with `809/931` and `128/204`, C-prime `0/2400`, M4 r1 and r2 counts; text and JSON; hashes of every file under `results/` equal before and after; `sys.modules` of the subprocess contains no `opsmem.evaluation` module (the command runs `python -c` wrapper that imports `opsmem.cli` and calls `main` then prints the module list to a side file); malformed copy of the results exits 4 |
| `tests/integration/test_m5_cli_claims.py` | text and JSON of every command pass `find_forbidden` and the owner's word regex; `ELIGIBLE` outputs contain the separate-authorization sentence |
| `tests/integration/test_m5_recheck_store.py` | seed a store, assess an ELIGIBLE state (`familiar_success`, revision 2), tamper with a stored predicate in a copy of the store through a second writer after closing the reader, then `simulate_execution` gives FAILED_CLOSED with `contract_integrity`; unchanged store gives SIMULATED_RAN |

Tests that need `fixtures/m1` use a module-level `pytest.mark.skipif` with an explicit reason only when the directory is missing (assumption A13).

### Regression and checkpoints

- The full suite (`python -m pytest tests -q`, about 9 minutes) runs at three checkpoints; M1 to M4 tests run unmodified except `tests/unit/test_m4_prop_execution.py`.
- `tests/evaluation/test_m4_base_parity.py` (2,400 states, 0 mismatches) and `tests/integration/test_m4_demo_scenarios.py` are named in the checkpoint after the non-finite fixes (Requirement 10.4).
- Frozen-path check: `git diff --name-only <M5 start commit> HEAD -- <Frozen_Paths>` must print nothing.

### Not covered by property tests (and why)

Argument parsing, help text, file layout and process exit codes of subprocesses vary little with input and use external processes and a Relate store, so they use 1 to 3 examples. Rendering of the Gateway output is covered by the M4 tests and is not repeated.
