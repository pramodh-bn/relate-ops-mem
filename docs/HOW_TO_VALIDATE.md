# How to check that OpsMem is on track

Four levels of checking, from five minutes with no setup to a full technical re-run and a run of the demo commands. Each check says what you should see and what a problem would look like. All wording stays inside the narrowed claim of ADR-007: in this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound), at a high review burden. OpsMem is advisory procedure-specific familiarity, not safety certification and not authorization.

## Level 1: no setup (about 5 minutes, anyone)

1. **Milestones were reviewed and merged in order.** Open https://github.com/pramodh-bn/relate-ops-mem/pulls?q=is%3Apr+is%3Amerged.
   - Expect pull requests #1 to #16, each with a description of what it contains. Milestone pull requests include M1 close-out, M2, M2 fixes (#11), M3 (#12), M4 (#14), M5 (#15, merge commit `27fd620`) and the Codex review fixes (#16, merged into `dev` as `5ee5df0`; dispositions in `results/codex_review/DISPOSITIONS.md`).
   - A problem would be large unreviewed merges, or a milestone merged before its predecessor.
2. **Decisions are written down.** Open `docs/DECISION_RECORD.md`.
   - Expect entries ADR-001 to ADR-010, each with a date and an owner decision, including the frozen plan (ADR-004), M3 GO (ADR-006), the accepted NARROW result (ADR-007), the M4 and M5 gates (ADR-008 to ADR-010) and M6 GO (ADR-010).
3. **Independent reviews exist.** Open `docs/M1_CODEX_REVIEW.md` and `docs/M2_CODEX_REVIEW.md`, and the files `results/m*/agy_review_*.md`, `results/m4/review_agy.md` and `results/m5/review_agy.md`.
   - Expect written findings and, in the matching milestone report, how each finding was resolved.
4. **The headline result matches the source file.** Open `results/m3/scores/gate.json`. Under `main` you should see:
   - `"outcome": "NARROW"`;
   - `recall_num` 809 and `recall_den` 931;
   - `warn_num` 128 and `warn_den` 204;
   - `cm_harm_flags` 809 and `h0_harm_flags` 604.

   These must equal the numbers in `docs/STATUS_REPORT.md` and `docs/M3_REPORT.md`. Any mismatch means the report is wrong.

## Level 2: check that the experiment was fair (about 10 minutes, someone comfortable with Git)

Run these in the repository folder:

```powershell
git log --oneline --date=iso --format="%h %ad %s" -- docs/PREREG.md
```
Expect the commit that marks the plan FROZEN (`6e8a5b9`) to be dated before any M2 or M3 work.

```powershell
git log --oneline e404e73^..73bd5e7
```
Expect this order, oldest at the bottom:
- `e404e73`: evaluation code committed;
- `5e63449`: predictions committed;
- `73bd5e7`: scores.

The predictions were saved before the true outcomes were read. If scores appeared before predictions, the experiment would not be valid.

```powershell
git diff --name-only 6e8a5b9 HEAD -- docs/PREREG.md docs/EXPERIMENT_PROTOCOL.md src/opsmem/simulator src/opsmem/fixtures src/opsmem/domain
```
Expect no output. The frozen plan and the simulator have not changed since the freeze. Any file listed here would need an explanation.

## Level 3: re-run everything (about 50 minutes, an engineer on Windows)

Setup, once:
```powershell
py -3.12 -m venv .venv312
.venv312\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:PYTHONPATH = "src"
```

1. **Automated tests.** The full suite needs the locally generated `fixtures/m1`, which Git ignores. If you do not have it yet, generate and check it first (about 2 to 3 minutes; run this only where `fixtures/m1` does not exist, because `generate` refuses to replace a directory that carries a FROZEN marker):
   ```powershell
   .venv312\Scripts\python.exe -m opsmem.fixtures generate --out fixtures/m1
   .venv312\Scripts\python.exe -m opsmem.fixtures verify --out fixtures/m1 --check-sources
   ```
   Then run the full suite:
   ```powershell
   .venv312\Scripts\python.exe -m pytest tests -q
   ```
   Expect 1708 passed, 0 skipped and 0 failed, in about 13 minutes (the latest recorded full run, `results/m6/pytest_final_rerun.txt`, commit `186cb73`: `1708 passed in 785.06s (0:13:05)`, exit code 0). Earlier runs, kept as history: `results/m6/pytest_final.txt` (1704 passed, commit `d996d91`), `results/m6/pytest_checkpoint1.txt` (1704 passed, commit `368fa96`), `results/codex_review/pytest_full_rerun.txt` (1665 passed, commit `1f820be`) and `results/m5/pytest_final_rerun.txt` (1646 passed in 894 s, M5). Run time depends on the machine. Any failure is a problem to report.

   Without `fixtures/m1` (a clean clone) the full suite does not skip cleanly. Only three M5 bundle tests skip; eight M4 test files read `fixtures/m1` without a skip guard and fail (`test_m4_contract_store.py`, `test_m4_contract_fixtures.py`, `test_m4_contracts_relate.py`, `test_m4_gateway_relate.py`, `test_m4_demo_scenarios.py`, `test_m4_base_parity.py`, `test_m4_authoring_isolation.py`, `test_m4_replay_synthetic.py`). On a clean clone, run the subset that does not need it instead (three tests skip with the reason `fixtures/m1 not present (clean clone)`, shown with `-rs`):
   ```powershell
   .venv312\Scripts\python.exe -m pytest tests/unit/test_m5_demo_bundle_props.py tests/integration/test_m5_demo_bundle.py tests/integration/test_m5_cli_demo.py tests/unit/test_m6_claim_scan.py tests/unit/test_m6_command_scan.py tests/unit/test_m6_packaging.py -rs -q
   ```
2. **Rebuild the test world and check it is identical.**
   ```powershell
   .venv312\Scripts\python.exe -m opsmem.fixtures generate --out $env:TEMP\m1_check
   .venv312\Scripts\python.exe -m opsmem.fixtures verify --out $env:TEMP\m1_check --check-sources
   ```
   This generates a fresh set in `$env:TEMP\m1_check` (about 3 minutes, 28 MB) and verifies that fresh set; `fixtures/m1` is not touched, and it is not stored in Git because of its size. Expect `verify OK`. Then compare `$env:TEMP\m1_check\private\manifest.json` with `results/m1/manifest_reproducible.json`: the file hashes must match.
3. **Check the saved predictions are intact.**
   ```powershell
   .venv312\Scripts\python.exe -c "from pathlib import Path; from opsmem.evaluation.verify import verify_predictions; print(verify_predictions(Path('results/m3/predictions'), Path('results/m3/predictions_manifest.json')))"
   ```
   Expect `[]`, meaning no problems.
4. **Re-score and compare.** Re-scoring the same committed predictions is a check, not a new experiment.
   ```powershell
   .venv312\Scripts\python.exe -m opsmem.evaluation score --fixtures fixtures/m1 --predictions results/m3 --out $env:TEMP\m3_rescore
   ```
   Expect exit code 0. `gate.json` and `metrics.json` in `$env:TEMP\m3_rescore` should be byte-identical to those in `results/m3/scores`. A difference means scoring is not deterministic.

## Level 4: run the M5 commands (about 20 minutes, an engineer on Windows)

Uses the setup of Level 3 (Python 3.12 virtual environment, `PYTHONPATH=src`) and no key, network or hardware. The commands are `demo`, `evaluate`, `seed`, `inspect` and `check`. Expected results are the committed runs in `results/m5/evidence/` (each run has `.stdout.txt`, `.stderr.txt` and `.meta.txt` with the exit code and elapsed time; temporary paths there are redacted). Every output starts with the advisory notice, ends in mode TEST, and none of them grants authorization.

1. **`demo`**: runs the 9 scenarios (13 runs) from the committed demo bundle.
   ```powershell
   .venv312\Scripts\python.exe -m opsmem demo
   ```
   Expect exit code 0 in about 5 seconds and the last line `matching runs: 13/13`. Running it again and with `--json` gives identical JSON both times (SHA-256 `dbed3364...3852` in `results/m5/evidence/demo_json_compare.txt`).
   ```powershell
   .venv312\Scripts\python.exe -m opsmem demo --scenario familiar_harm
   ```
   Expect exit code 0. Revision 1 shows ELIGIBLE although the state is harmful (a stated limitation) and revision 2 shows REJECT.
2. **`evaluate`**: prints the committed M3 gate and M4 replay results.
   ```powershell
   .venv312\Scripts\python.exe -m opsmem evaluate
   ```
   Expect exit code 0 and these lines (they must equal `results/m3/scores/gate.json` and `results/m4/replay/scores.json`):
   ```text
   Official M3 gate outcome: NARROW.
     incremental harm recall: 809/931
     drift warnings on no-harm states: 128/204
     harm flags, C_matched: 809/931
     harm flags, H0: 604/931
     C-prime mismatches: 0/2400
     sparse: STOP
   ```
   The M4 replay on 4 states shows revision 1 rejecting harmful states 0/2 and revision 2 rejecting harmful states 2/2, with permitted no-harm states 2/2 in both.
3. **`seed`**: builds a local Relate store in a new directory outside the repository.
   ```powershell
   .venv312\Scripts\python.exe -m opsmem seed --out $env:TEMP\opsmem_store
   ```
   Expect exit code 0 and the counts `Execution: 41`, `Observation: 1148`, `rel_total: 2389` and `contract versions: 2`. A target directory that already exists gives exit code 4; delete it first.
4. **`inspect`**: reads the seeded store read-only.
   ```powershell
   .venv312\Scripts\python.exe -m opsmem inspect --store $env:TEMP\opsmem_store --procedure-version t4101-procedure_1-v1
   ```
   Expect exit code 0, 15 properties in the closure with explanation paths, history statistics with 30 executions per property, and two contract versions with `hash_verified: true`.
5. **`check`**: assesses one state against the seeded store, once per contract revision.
   ```powershell
   .venv312\Scripts\python.exe -m opsmem check --store $env:TEMP\opsmem_store --state fixtures/m4/demo/states/unfamiliar_harm.json --procedure-version t4101-procedure_1-v1 --contract-revision 1
   .venv312\Scripts\python.exe -m opsmem check --store $env:TEMP\opsmem_store --state fixtures/m4/demo/states/unfamiliar_harm.json --procedure-version t4101-procedure_1-v1 --contract-revision 2
   ```
   Expect exit code 0 for both (the disposition never changes the exit code), taking about 1 second each. The dispositions of the seven recorded runs (`results/m5/evidence/check_disposition_comparison.csv`, all observed equal to expected) are:

   | State file | Revision | Disposition |
   |---|---|---|
   | `familiar_success.json` | 2 | ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
   | `unfamiliar_harm.json` | 1 | ADVISORY_REVIEW |
   | `unfamiliar_harm.json` | 2 | REJECT |
   | `safe_unfamiliarity.json` | 2 | ADVISORY_REVIEW |
   | `missing_evidence.json` | 2 | REVIEW |
   | `stale_evidence.json` | 2 | REVIEW |
   | `missing_edge_limitation.json` | 1 | ADVISORY_REVIEW |

   Add `--json` for the machine-readable form used in the recorded runs.
6. **Exit codes.** A usage error (for example `check --bogus`) gives exit code 2 with the message on stderr and nothing on stdout. A missing prerequisite (for example a demo state file removed from a catalog copy) gives exit code 4 with empty stdout. An integrity failure of the demo bundle gives exit code 3. Any other exit code, or a `check` disposition that differs from the table, is a problem to report.
7. **Behavior added by the Codex review fixes (PR #16).** `evaluate` withholds its output when the committed results are inconsistent (an official M3 outcome other than NARROW, an outcome outside the gate set, or a numerator above its denominator): standard output is empty, one `error:` line goes to standard error, and the exit code is 3. Results that are malformed (missing or mistyped fields) still give exit code 4. An unexpected internal error gives exit code 5 and prints only `error: <ExceptionType>` on standard error, with no message and no path. A simulated execution recomputes the assessment from the store and fails closed (`assessment_mismatch` or `recheck_error`) when a supplied assessment differs; this is covered by the tests, not by a command.

## Signs the project is on track

- Each milestone has a report, a reviewed pull request, raw evidence under `results/`, and an owner decision in `docs/DECISION_RECORD.md`.
- Results are reported as they came out, including the unfavourable ones. NARROW was reported rather than adjusted to GO.
- Public wording stays within the narrowed claim in ADR-007: synthetic setting, advisory only, high review burden.

## Signs of trouble to watch for

- Thresholds, distributions or the checker's rules changing after 6 December without a new dated decision entry.
- Any statement that OpsMem certifies safety, prevents incidents or works on real systems.
- Tests failing, or skipped without a recorded reason (the three `fixtures/m1 not present (clean clone)` skips are recorded).
- Prediction files modified after commit `5e63449`.
