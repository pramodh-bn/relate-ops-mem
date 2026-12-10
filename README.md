# OpsMem — Experience has boundaries

A Relate-backed pre-execution advisory for reusable agent procedures. All Vibes · Pramodh Nanjayya.

## What it is

OpsMem is advisory procedure-specific familiarity. For one exact version of a reusable procedure, it reads connected history from a Relate graph and reports whether today's conditions resemble past successful runs of that version. It is not safety certification and it is not authorization. A result never replaces a separate normal authorization. The evaluation is synthetic: every number below comes from a simulator, not from a real system.

Claim, as recorded in ADR-007 (`docs/DECISION_RECORD.md`). All other text in this repository stays inside it:

> in this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound noted), at a high review burden

OpsMem runs in TEST mode only. The runtime needs no key, no network access (after the one-time package install), no hardware and no LLM.

## Quick start

Tested on native Windows 11 with Python 3.12.10 (PowerShell). The supported install is an editable install from a clone.

```powershell
git clone https://github.com/pramodh-bn/relate-ops-mem.git
cd relate-ops-mem
py -3.12 -m venv .venv312
.venv312\Scripts\Activate.ps1
python -m pip install -e .
python -m opsmem demo
```

Expected result: the demo prints 13 runs over 9 scenarios, the summary ends with `matching runs: 13/13`, and the exit code is 0. It takes about 5 seconds. Details, troubleshooting and Linux or WSL2 notes are in [docs/INSTALL.md](docs/INSTALL.md).

## The five commands

Each excerpt below is copied from the committed evidence in `results/m5/evidence/`. Commands in the evidence were run from a clone with `python -m opsmem`; temporary paths are shown as `<dir>`.

### `demo`: nine synthetic scenarios

```powershell
python -m opsmem demo
```

Closing summary of the output (`results/m5/evidence/demo_text.stdout.txt`):

<!-- excerpt: partial -->
```text
SUMMARY
scenario                 revision  expected         actual           match
familiar_success         2         ELIGIBLE         ELIGIBLE         yes
unfamiliar_harm          1         ADVISORY_REVIEW  ADVISORY_REVIEW  yes
unfamiliar_harm          2         REJECT           REJECT           yes
safe_unfamiliarity       2         ADVISORY_REVIEW  ADVISORY_REVIEW  yes
familiar_harm            1         ELIGIBLE         ELIGIBLE         yes
familiar_harm            2         REJECT           REJECT           yes
missing_evidence         2         REVIEW           REVIEW           yes
stale_evidence           2         REVIEW           REVIEW           yes
new_version              1         ADVISORY_REVIEW  ADVISORY_REVIEW  yes
sparse_history           2         ADVISORY_REVIEW  ADVISORY_REVIEW  yes
missing_edge_limitation  1         ADVISORY_REVIEW  ADVISORY_REVIEW  yes
missing_edge_limitation  1         ELIGIBLE         ELIGIBLE         yes
missing_edge_limitation  2         REJECT           REJECT           yes
matching runs: 13/13
```

`ELIGIBLE` means eligible for a separate normal authorization. It grants none. One scenario can be run alone, for example `python -m opsmem demo --scenario familiar_harm`.

### `evaluate`: committed M3 and M4 results

```powershell
python -m opsmem evaluate
```

The command reads the committed score files and prints the gate and replay summary (`evaluate_text.stdout.txt`):

<!-- excerpt: partial -->
```text
M3 gate (official condition: main)
experiment valid: yes
  incremental harm recall: 809/931
  drift warnings on no-harm states: 128/204
  harm flags, C_matched: 809/931
  harm flags, H0: 604/931
  C-prime mismatches: 0/2400
Descriptive conditions (not official):
  corrupt: NARROW
  sparse: STOP

M4 replay (4 states)
replay valid: yes
revision 1:
  permitted (no-harm states): 2/2
  rejected harmful: 0/2
revision 2:
  permitted (no-harm states): 2/2
  rejected harmful: 2/2

The M4 replay covers four states only and makes no claim of completeness.
Limitation: the M4 refinement encodes the oracle's own law. It tests the mechanism, not the discovery of an unknown failure mode.
```

### `seed`: build a persistent local Relate store

```powershell
python -m opsmem seed --out <dir>
```

`<dir>` must not exist yet. `seed` writes the demo store from synthetic fixtures (`seed.stdout.txt`):

<!-- excerpt: partial -->
```text
Demo store built from synthetic demo fixtures (TEST mode).

procedure version: t4101-procedure_1-v1
contract versions: 2
counts:
  Component: 7
  ContractVersion: 2
  Execution: 41
  Observation: 1148
  Predicate: 7
  ProcedureVersion: 2
  Property: 28
  rel_total: 2389
```

### `inspect`: closure, history and contracts of one procedure version

```powershell
python -m opsmem inspect --procedure-version t4101-procedure_1-v1 --store <dir>
```

The output lists the closure with an explanation path per property, history statistics (counts and ranges only), and the contract versions with the properties they leave unread (`inspect.stdout.txt`):

<!-- excerpt: partial -->
```text
CLOSURE (property id, type, unit, explanation path)
  t4101-p15  type=float  unit=W
    path: t4101-procedure_1-v1 -[ACTUATES]-> t4101-c01 -[DEPENDS_ON]-> t4101-c05 -[DEPENDS_ON]-> t4101-psu02 -[HAS_PROPERTY]-> t4101-p15
  t4101-p18  type=float  unit=W
    path: t4101-procedure_1-v1 -[ACTUATES]-> t4101-c01 -[DEPENDS_ON]-> t4101-c05 -[DEPENDS_ON]-> t4101-psu02 -[HAS_PROPERTY]-> t4101-p18
CONTRACT VERSIONS
  t4101-procedure_1-v1-contract-r1  revision=1  supersedes=NA
    predicate t4101-procedure_1-v1-contract-r1-pr03 (bool_equals) reads: t4101-c01-permission
    unread: t4101-p01, t4101-p05, t4101-p08, t4101-p09, t4101-p10, t4101-p11, t4101-p13, t4101-p14, t4101-p15, t4101-p16, t4101-p17, t4101-p18
  t4101-procedure_1-v1-contract-r2  revision=2  supersedes=t4101-procedure_1-v1-contract-r1
    predicate t4101-procedure_1-v1-contract-r2-pr04 (linear_ge) reads: t4101-p15, t4101-p18
```

### `check`: advisory disposition for one state

```powershell
python -m opsmem check --store <dir> --state fixtures/m4/demo/states/unfamiliar_harm.json --procedure-version t4101-procedure_1-v1 --contract-revision 1 --json
```

With contract revision 1 the contract alone passes, but one property of the state lies outside its history, so the disposition is a review warning (`check_unfamiliar_harm_r1.stdout.txt`):

<!-- excerpt: partial -->
```text
      "summary": "UNFAMILIAR",
      "summary_reason": "OUTSIDE_BOUNDS",
    "disposition": "ADVISORY_REVIEW",
    "error": null,
    "mode": "TEST",
    "reasons": [
      "contract VALID, detector summary UNFAMILIAR"
    ],
```

With `--contract-revision 2` (the human-authored refinement) the same state gets `"disposition": "REJECT"` (`check_unfamiliar_harm_r2.stdout.txt`):

<!-- excerpt: partial -->
```text
    "disposition": "REJECT",
```

Exit codes: 0 completed, 2 usage error, 3 integrity failure, 4 input or prerequisite error, 5 unexpected internal error. The advisory disposition never changes an exit code. Exit 3 also covers committed results that are inconsistent: `evaluate` then prints nothing on standard output. Exit 5 prints only the exception type, not its message.

The dev branch includes the fixes from the independent Codex review (`results/codex_review/DISPOSITIONS.md`, PR #16). `simulate_execution` re-runs the assessment and fails closed (`assessment_mismatch`) when a supplied assessment differs from the recomputed one.

## Why Relate

- Closure traversal: the properties that matter for a procedure version are found by following `ACTUATES`, `DEPENDS_ON` and `HAS_PROPERTY` edges, so a property two hops away (for example `t4101-p15`) is covered even when no contract reads it.
- Aggregation per exact procedure version: history counts and ranges are computed for one version, not for a procedure family.
- Persistent local store: `seed` writes an embedded Relate database (`relate-db==1.5.0`) to a directory on disk.
- Evidence paths: every familiarity result lists the executions it rests on and the graph path from the procedure version to the property.

## Storage

`seed` creates a local Relate store in a directory you choose. One process owns the store while it writes. `check` and `inspect` open it read-only. There is no cloud service and no server.

## Results summary

Raw counts, with denominators, from the committed score files. Sources: `results/m3/scores/gate.json`, `results/m4/replay/scores.json`, `results/m6/pytest_final_rerun.txt`.

| Measure | Result |
|---|---|
| M3 gate outcome (official condition: main) | NARROW |
| Incremental harm recall | 809/931 |
| Drift warnings on no-harm states | 128/204 |
| Harm flags, connected history (C_matched) | 809 of 931 |
| Harm flags, other-procedure history (H0) | 604 of 931 |
| C-prime mismatches | 0/2400 |
| Sparse-history condition (descriptive, not official) | STOP |
| M4 replay on 4 states, contract revision 1: rejected harmful | 0/2 |
| M4 replay, revision 1: no-harm states permitted | 2/2 |
| M4 replay, contract revision 2: rejected harmful | 2/2 |
| M4 replay, revision 2: no-harm states permitted | 2/2 |
| Full test suite (latest recorded run, `results/m6/pytest_final_rerun.txt`, commit 186cb73, with the locally generated `fixtures/m1`) | 1708 passed |

NARROW means the general claim was not supported and the narrowed claim above is the one that stands. The 128 of 204 warnings on no-harm states are the high review burden. No significance claim is made.

## Limitations

- The evaluation is synthetic only. No real system, operator or incident was used.
- The review burden is high: 128 of 204 no-harm drift states receive a warning.
- `familiar_harm` is a stated limitation: under contract revision 1 the harmful state is familiar and the disposition is ELIGIBLE. Only the revision 2 refinement rejects it.
- The M4 refinement encodes the oracle's own law. It tests the mechanism, not the discovery of an unknown failure mode.
- Tested on native Windows 11 with Python 3.12.10 only. Python 3.12 is the only supported version. Linux and WSL2 are untested.
- TEST mode only. There is no production mode and OpsMem is not a production gateway.
- The supported install is an editable install from a clone. A wheel-only install does not contain the demo data.
- No significance claim is made for any result.

Deferred review findings (ADR-010 item 2; sources `results/m4/review_agy.md` and `results/m5/review_agy.md`):

- M5 finding 8 (`contracts/evaluate.py`): `int * coef + float` can raise `OverflowError` before the finiteness check. `Gateway.assess` already fails closed with a REVIEW result and an error; the case needs a value near the float limit.
- M5 finding 12 (tests): two M5 test files call `main(...)` in-process instead of in a subprocess. Subprocess evidence runs and `test_m5_cli_demo.py` cover the behavior.
- M4 finding 4 (`assess.py`): the gateway uses its own config and `DETECTOR_VERSION`, not the detector's.
- M4 finding 5 (`assess.py`): `unread=()` for a known procedure version with no contract.
- M4 finding 6 (`io.py`): `PredicateError`, `ContractFormatError` and `ContractChainError` escape instead of `ContractIntegrityError` on tampered records. They still fail closed through the generic assess handler.
- M4 finding 7 (`store.py`, `queries.py`): `unread(contract_version_id=...)` is not scoped to the procedure version.
- M4 finding 8 (`gateway/demo.py`): `_guard` does not resolve symlinks. Not fixed.
- M4 finding 9 (`m4_replay.py`): `permitted_safe` counts a `None` verdict. Replay code only; the committed scores are unchanged.
- M4 finding 12 (`m4_authoring.py`, `id_resolution.json`): the overload predicate text overstates what the predicate checks. The committed provenance is not edited.

## How to validate

See [docs/HOW_TO_VALIDATE.md](docs/HOW_TO_VALIDATE.md) for the levels of checks and the expected result of each.

**The full test suite needs `fixtures/m1`.** That directory (about 28 MB, 148 files) is generated locally and is ignored by Git, so a fresh clone does not have it. Several M4 test files read it without a skip guard and fail on a clean clone (`test_m4_contract_store.py`, `test_m4_contract_fixtures.py`, `test_m4_contracts_relate.py`, `test_m4_gateway_relate.py`, `test_m4_demo_scenarios.py`, `test_m4_base_parity.py`, `test_m4_authoring_isolation.py`, `test_m4_replay_synthetic.py`). The 1708 passed in the table above is a run with `fixtures/m1` present (about 13 minutes).

(a) On a clean clone, run the subset that does not need `fixtures/m1` (the M5 bundle, demo and CLI tests and the M6 tests; three tests skip with the reason `fixtures/m1 not present (clean clone)`):

```powershell
python -m pip install -e ".[dev]"
python -m pytest tests/unit/test_m5_demo_bundle_props.py tests/integration/test_m5_demo_bundle.py tests/integration/test_m5_cli_demo.py tests/unit/test_m6_claim_scan.py tests/unit/test_m6_command_scan.py tests/unit/test_m6_packaging.py -rs -q
```

(b) To run the full suite, generate `fixtures/m1` first (about 2 to 3 minutes, deterministic), check it, then run all tests:

```powershell
python -m opsmem.fixtures generate --out fixtures/m1
python -m opsmem.fixtures verify --out fixtures/m1 --check-sources
python -m pytest tests -q
```

`verify` prints `verify OK (full manifest)`. Do this only in a clone where `fixtures/m1` does not exist yet: `generate` refuses to replace a directory that carries a FROZEN marker.

The claim and command checks for the documents run in seconds: `python -m pytest tests/unit/test_m6_claim_scan.py tests/unit/test_m6_command_scan.py -q`.

## Repository layout

| Path | Content |
|---|---|
| `src/opsmem/` | Production code: simulator, domain, detector, contracts, gateway, evaluation, CLI |
| `fixtures/` | Synthetic fixtures, demo contracts, states and the demo bundle |
| `results/` | Committed evidence and raw scores of M0 to M5 |
| `docs/` | Master spec, decision record, milestone reports, install and validation guides |
| `tests/` | Unit, property and integration tests |
| `.kiro/` | Specs and task lists for each milestone |
| `spikes/` | M0 feasibility spikes |

## AI use and reuse

The code, tests and documents were written with AI coding tools: Kiro (primary writer), Codex (independent reviews of M1 and M2 and of the dev branch before M6) and Antigravity (read-only reviews of M3 to M5). The owner approves each milestone. Codex also reviewed the M6 pull request, and Antigravity merged pull requests on the owner's instruction. Demo video: the visuals, animation, music and edit were generated with AI assistance (Kiro, with storyboard reviews by Kiro sub-agents and an alternative cut by Antigravity); the story and creative direction are the author's, the narration is the author's own voice, and every product screen in it is real CLI output. The runtime itself uses no LLM, no key and no network. No earlier code is reused: the project started on 2026-12-03, after the contest start of 2026-11-11. Third-party packages: `relate-db` (runtime); `pytest`, `hypothesis` and `jsonschema` (development).

## Project history

The V4.1 development baseline of 3 December 2026 supersedes the V3.1 starter pack. Milestones M0 to M5 are recorded in `docs/` and `results/`.

## License

MIT, see LICENSE.

## Credits

Relate by Neo4j. Creator: Pramodh Nanjayya. Team: All Vibes. Contest rules: https://relate.devpost.com/rules. Deadline: Friday 2026-12-11, 9 PM ET (6 PM PST).
