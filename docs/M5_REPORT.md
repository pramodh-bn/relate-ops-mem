# M5 report: CLI demo

Branch `feature/m5-cli`, start commit `c1ef444`, state at writing: `7e40ec5` plus this report; updated through task 15.3 (sections 1, 14 and 15). Source of every number: files under `results/m5/`, `git log c1ef444..HEAD`, and `.kiro/specs/m5-cli-demo/`. Task 15 (final suite, Antigravity review, review dispositions) is recorded in section 15.

All wording stays inside the ADR-007 narrowed claim: in this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound), at a high review burden. OpsMem is advisory procedure-specific familiarity. It is not safety certification, not authorization and not a production gateway. The evidence is synthetic.

## 1. Status and advisory recommendation

- Tasks 1 to 14 are done (clean-clone check and this report included). Tasks 15.1 (final full suite and clean-clone rerun), 15.2 (Antigravity read-only review) and 15.3 (review dispositions) are done, see section 15. Task 16 (pull request) is pending.
- Advisory recommendation: the evidence in `results/m5/` meets the acceptance items listed here for the demo, the recheck fix, the bundle and the clean clone. The recommendation is to proceed to the Owner's M5 gate review after task 15 completes. The M5 gate and the M6 start belong to the Owner. Nothing in this report grants authorization.
- Frozen_Paths: zero changed lines against `c1ef444` at task 1, checkpoint 2 and task 12 (`results/m5/frozen_check.txt`, `frozen_check_cp2.txt`, `evidence/frozen_check_task12.txt`). `results/m3` and `results/m4` unchanged.

## 2. Environment

From `results/m5/versions.txt` and `preflight.txt`: Python 3.12.10 (`.venv312`), relate-db 1.5.0, Windows-11-10.0.26300-SP0, native Windows (no WSL2), branch `feature/m5-cli` created from `dev` at `cfbdb49`, `PYTHONPATH=src`. No key, network, hardware or LLM is used. Mode is TEST only. Host name is redacted as `<redacted>` in every committed output.

## 3. Commands, exit codes and elapsed times

| Command | Exit | Elapsed (s) | Source |
| --- | --- | --- | --- |
| read-only store probe (`spikes/m5/probe_readonly_store.py`) | result "read-only open works" | not recorded | `probe_readonly_store.txt` |
| rewritten Property 9 on unfixed gateway (pytest) | 1 (expected) | 6.6 | `prop9_before_fix.txt` |
| negative check, old code (`cfbdb49`), pytest | 1 (expected) | 12.3 | `negative_check.txt` |
| negative check, new code, pytest | 0 | 13.3 | `negative_check.txt` |
| negative check, new code, 13 mutations x 100 examples | 0 | 26.3 | `negative_check.txt` |
| `demo_bundle build` | 0 | not recorded | `demo_bundle_build.txt` |
| `demo_bundle build` second run (refusal expected) | 4 | not recorded | `demo_bundle_build.txt` |
| `demo_bundle check` | 0 | not recorded | `demo_bundle_build.txt` |
| full suite, checkpoint 1 | 0 | 730.5 (12:10) | `pytest_checkpoint1.txt` |
| full suite, checkpoint 2 | 0 | 899.8 (14:59.8) | `pytest_checkpoint2.txt` |
| `demo` | 0 | 5.087 | `evidence/demo_text.meta.txt` |
| `demo --json` (run 1, run 2) | 0, 0 | 8.163, 7.098 | `evidence/demo_json_*.meta.txt` |
| `evaluate`, `evaluate --json` | 0, 0 | 1.024, 1.024 | `evidence/evaluate_*.meta.txt` |
| `seed --out <store>` | 0 | 1.035 | `evidence/seed.meta.txt` |
| `check` x7 (see section 7) | 0 each | 1.020 to 1.039 | `evidence/check_*.meta.txt` |
| `inspect --procedure-version t4101-procedure_1-v1 --store <store>` | 0 | 1.029 | `evidence/inspect.meta.txt` |
| `check --bogus` (usage error) | 2 | 1.037 | `evidence/usage_error.meta.txt` |
| `demo` with a catalog file removed (missing prerequisite) | 4 | 1.032 | `evidence/missing_prerequisite.meta.txt` |
| clean clone: `git clone`, `demo`, `demo --json`, `seed`, `check` x7, `inspect` | 0 each | demo 6.104, demo --json 5.062, others about 1.03 | `clean_clone/*.meta.txt` |
| clean clone: pytest, 3 files | 0 | 67.681 | `clean_clone/pytest.meta.txt` |

Elapsed times are as recorded by the runs.

## 4. Commits

`git log c1ef444..HEAD --oneline`, all on 2026-12-07:

```
7e40ec5 M5 task 13: clean-clone acceptance check
fe19e6c M5: task status update before task 13
3add976 M5 task 12: evidence runs
14ccc4c M5 task 11: record post-commit bundle test result
fe4e8e9 M5 task 11: checkpoint 2, CLI demo, demo bundle and tests
1df82f1 M5 task 4: checkpoint 1, fail-closed recheck hash recompute and non-finite fixes
```

The report commit for task 14 follows these.

## 5. Files created or changed

From `git diff --name-status c1ef444..HEAD` (excluding `results/m5`): 43 files, 4,618 insertions, 91 deletions.

- Production, new: `src/opsmem/__main__.py`; `src/opsmem/cli/` (`__init__`, `bundle`, `cmd_check`, `cmd_demo`, `cmd_evaluate`, `cmd_inspect`, `cmd_seed`, `common`, `main`); `src/opsmem/evaluation/demo_bundle.py` (evaluation-side build script, not imported by the CLI).
- Production, changed: `src/opsmem/gateway/assess.py` (hash recompute in `simulate_execution`), `src/opsmem/gateway/render.py` (request hash `unavailable` for non-finite values), `src/opsmem/gateway/demo.py` (`request_from_state`, `path_map`), `src/opsmem/contracts/evaluate.py` (non-finite sum gives UNKNOWN/TYPE_MISMATCH; `combine` raises ValueError on a non-member).
- Fixtures, new: `fixtures/m5/demo_bundle/` (7 files, section 10).
- Spike, new: `spikes/m5/probe_readonly_store.py`.
- Tests, new (basenames start with `test_m5_`): unit `test_m5_cli_args`, `test_m5_cli_claims`, `test_m5_cli_common_props`, `test_m5_cli_evaluate_props`, `test_m5_cli_exit_codes`, `test_m5_cli_inspect_props`, `test_m5_cli_isolation`, `test_m5_demo_bundle_props`, `test_m5_prop_nonfinite`; integration `test_m5_cli_claims_output`, `test_m5_cli_demo`, `test_m5_cli_evaluate`, `test_m5_cli_store`, `test_m5_demo_bundle`, `test_m5_recheck_store`.
- Tests, changed: `tests/unit/test_m4_prop_execution.py` (Property 9 rewritten in place).
- Spec: `.kiro/specs/m5-cli-demo/` (design, requirements, tasks, tasks.meta.json).
- Evidence: `results/m5/` (this report's sources).

## 6. Test counts

- Checkpoint 1: 1469 passed, exit 0, 728.47 s (12:08 by pytest; 12:10 wall) (`pytest_checkpoint1.txt`).
- Checkpoint 2: 1611 passed, 1 skipped, exit 0, 897.42 s (14:57 by pytest; 14:59.8 wall) (`pytest_checkpoint2.txt`).
- The skipped test is not identified: the checkpoint 2 run did not use `-rs`. The file adds only that after commit `fe4e8e9`, `tests/unit/test_m5_demo_bundle_props.py` gave 6 passed, 0 skipped with the bundle tracked in git. The git-tracking test therefore is a candidate, but this is not confirmed.
- Clean clone (3 files, no `fixtures/m1`): 21 passed, 3 skipped, all three skips with reason `fixtures/m1 not present (clean clone)` (`tests/integration/test_m5_demo_bundle.py` lines 24, 33, 69).
- Final suite (task 15.1, commit `bc78bc5`, `-q -rs`): 1612 passed, 0 skipped, exit 0, 879.36 s by pytest (0:14:39), 881.3 s wall (`pytest_final.txt`). The `-rs` run lists no skip, so the one skip of checkpoint 2 is gone (1611 + 1 = 1612). The skip reason of checkpoint 2 was never listed, so which test it was is still not confirmed.

## 7. Demo result (13 runs, 9 Scenarios)

`demo` exits 0 and prints `matching runs: 13/13` (`evidence/demo_text.stdout.txt`). `demo --json` run twice gives byte-identical output, SHA-256 `dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852` (`evidence/demo_json_compare.txt`).

| Scenario | Rev | Expected | Actual | Match |
| --- | --- | --- | --- | --- |
| familiar_success | 2 | ELIGIBLE | ELIGIBLE | yes |
| unfamiliar_harm | 1 | ADVISORY_REVIEW | ADVISORY_REVIEW | yes |
| unfamiliar_harm | 2 | REJECT | REJECT | yes |
| safe_unfamiliarity | 2 | ADVISORY_REVIEW | ADVISORY_REVIEW | yes |
| familiar_harm | 1 | ELIGIBLE | ELIGIBLE | yes |
| familiar_harm | 2 | REJECT | REJECT | yes |
| missing_evidence | 2 | REVIEW | REVIEW | yes |
| stale_evidence | 2 | REVIEW | REVIEW | yes |
| new_version | 1 | ADVISORY_REVIEW | ADVISORY_REVIEW | yes |
| sparse_history | 2 | ADVISORY_REVIEW | ADVISORY_REVIEW | yes |
| missing_edge_limitation | 1 | ADVISORY_REVIEW | ADVISORY_REVIEW | yes |
| missing_edge_limitation | 1 | ELIGIBLE | ELIGIBLE | yes |
| missing_edge_limitation | 2 | REJECT | REJECT | yes |

ELIGIBLE in the table is the table label for ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION. A separate normal authorization is still required; familiarity grants none. The `familiar_harm` revision 1 row is the stated limitation: the base contract and the familiarity check both pass a harmful state, and only the refinement (revision 2) rejects it.

Seven `check --json` runs on the seed store gave dispositions equal to the expected ones (`evidence/check_disposition_comparison.csv`), all exit 0.

## 8. The `evaluate` output

From `evidence/evaluate_text.stdout.txt` (exit 0, reads committed results only, creates no file):

```
M3 gate (official condition: main)
Official M3 gate outcome: NARROW.
experiment valid: yes
  incremental harm recall: 809/931
  drift warnings on no-harm states: 128/204
  harm flags, C_matched: 809/931
  harm flags, H0: 604/931
  C-prime mismatches: 0/2400
Descriptive conditions (not official):
  corrupt: NARROW
  sparse: STOP
M4 replay (4 states), replay valid: yes
  revision 1: permitted 2/2, unnecessary blocks 0/2, unnecessary reviews 0/2,
              rejected harmful 0/2, remaining misses 2/2, unflagged misses 0/2
  revision 2: permitted 2/2, unnecessary blocks 0/2, unnecessary reviews 0/2,
              rejected harmful 2/2, remaining misses 0/2, unflagged misses 0/2
```

The output also prints the narrowed claim, the note that the M4 replay covers four states and makes no claim of completeness, and the limitation that the M4 refinement encodes the oracle's own law and tests the mechanism, not the discovery of an unknown failure mode. The M3 gate outcome is NARROW, not a general positive result.

## 9. Property 9 rewrite and its negative check

- `tests/unit/test_m4_prop_execution.py` was rewritten in place. Its fake repository now serves real Stored_Contract_Records built with `ContractRevision.build` and `to_record`. All M4 mutations and assertions stay. Added mutations: `predicate_text`, `predicate_text_rehash`, `reads`, `not_json`, `provenance_keys` (13 mutations in total). The committed test runs 100 examples in total across the mutations (`max_examples=100` in the test settings), not 100 per mutation. The 100 examples per mutation come from the one-off negative check below. For a contract with one predicate, `predicate_text` and `predicate_text_rehash` give the same record, so they are not independent there.
- Against the unfixed gateway (`prop9_before_fix.txt`): exit 1; the property fails with SIMULATED_RAN where FAILED_CLOSED is expected. The deterministic single-world run shows `predicate_text`, `predicate_text_rehash`, `reads`, `not_json` and `provenance_keys` returning SIMULATED_RAN. The tampered `hash` mutation was already FAILED_CLOSED but with only `contract_hash` in the changed fields, not the expected `contract_hash` plus `contract_integrity`.
- Negative check (`negative_check.txt`): sources of `cfbdb49` exported with `git archive` into a temporary directory. Old code: exit 1, Hypothesis found 2 distinct failures. Fixed code: exit 0, 5 passed; per-mutation run exit 0 with 100 examples PASS for each of the 13 mutations.
- The repository's `pythonpath = ["src"]` setting would otherwise load the new code in the old-code run; see D-M5-3.
- Integration: `test_m5_recheck_store.py` tampers a stored contract in a real seed-store copy and shows FAILED_CLOSED.

## 10. Demo_Bundle and clean-clone result

Bundle at `fixtures/m5/demo_bundle/` (`demo_bundle_build.txt`, `clean_clone/bundle_size.txt`), tracked in git, not ignored:

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `bundle_manifest.json` | 1462 | `e08a40e3f64725b7dc92abed297ed9ef32ddf1332de328fc2cfd8816dbfe05ba` |
| `counterexamples/cx03/evaluation.json` | 3727 | `98943acb39f3b04254a80a21d3983f46c25902730d135c3f13fe4f6a7c85f5be` |
| `counterexamples/cx03/history.json` | 87530 | `10bf65337527f274a1c644f054d1fb2af9dc060ed67b3dff59310467c421e41f` |
| `counterexamples/cx07/topology.json` | 3244 | `e2a93f4f6acbd279952a1e9b973374e910a38830fecdec59b50b489ad3f9a2e2` |
| `t4101/history_procedure_1.json` | 149332 | `354bae174a0ac0273bf1a2a5b76f08bf36cae8f32c3e0e108789eb9ba6ecc848` |
| `t4101/history_procedure_1_sparse.json` | 36543 | `5530943cf018751fc3d0238a5a5f2b7d93a756a27b6cbcb08cf73fdf4481f0f2` |
| `t4101/topology_view_2.json` | 3292 | `4f452dac65f85472d8f690df1d64f83d1989fb22bf81aad7d7badb6740239e6c` |

- Committed size: 7 files, 285,130 bytes (the six data files total 283,668 bytes; the manifest adds 1,462). The Bundle_Manifest SHA-256 is `e08a40e3f64725b7dc92abed297ed9ef32ddf1332de328fc2cfd8816dbfe05ba`.
- Private, label and `cx02` files in the bundle: 0. CR bytes in the manifest: 0. A second `build` without `--allow-overwrite` is refused (exit 4).
- Clean clone (`clean_clone/README.md`): `git clone --branch feature/m5-cli` of the local repository (no network) at commit `fe19e6c`, no `fixtures/m1` in the clone, `PYTHONPATH` pointing at the clone's `src`. `demo` exit 0 with 13/13 matching and 9 Scenarios; `demo --json` SHA-256 equal to the repository run; `seed`, 7 x `check` and `inspect` exit 0 with stdout hashes equal to the task 12 runs; 3 pytest files gave 21 passed, 3 skipped (reason `fixtures/m1 not present (clean clone)`). `opsmem` was imported from the clone, not from the main repository. The only commit after `fe19e6c` is the evidence commit `7e40ec5`; the clone check was not repeated on it, since it adds only result files. The check was repeated on `bc78bc5` (section 15.1) and after the review fixes (section 15.3).

## 11. Deferred review findings (not addressed in M5)

Findings 4, 5, 6, 7, 8, 9 and 12 of `results/m4/review_agy.md` are not addressed in M5 (Requirement 10.5; assumption A10). Finding 6 (error types of tampered records in `io.py`) is not changed; the recheck treats any exception from `from_record` as fail-closed. Findings 1, 2, 10 and 11 are fixed in M5 (hash recompute, non-finite rendering, non-finite linear sum, `combine` validation). Findings 3, 13, 14, 15 and 16 were fixed in M4.

## 12. Deviations

| ID | Date | What | Reason | Impact |
| --- | --- | --- | --- | --- |
| D-M5-1 | 2026-12-07 | Not needed. | The read-only open of a store works (`probe_readonly_store.txt`: queries and `assess` work, counts unchanged, a write is rejected). | None. |
| D-M5-2 | 2026-12-07 | The `provenance_keys` expectation in Property 9 changed from `recheck_error` to `contract_integrity`. | `from_record` wraps malformed stored provenance as `ContractIntegrityError`. | None on fail-closed behavior; both give FAILED_CLOSED. |
| D-M5-3 | 2026-12-07 | The negative check needs `-o pythonpath=`. | `pyproject.toml` puts the repository `src` ahead of `PYTHONPATH`; without the option the old-code run silently tests the new code. | The negative check is valid only with the option; recorded in `negative_check.txt`. |
| D-M5-4 | 2026-12-07 | The bundle holds copies of detector-visible `fixtures/m1` files; `fixtures/m4/demo/scenarios.json` is unchanged and keeps its `fixtures/m1/` paths; `gateway/demo.py` gets an optional `path_map` mapping them to the bundle. | Owner decision 1 (ADR-009): demo must run on a clean clone. | M4 behavior is unchanged by default; the CLI always passes the map. |
| D-M5-5 | 2026-12-07 | Seven `check` runs on the seed store, not six as the spec said. | The catalog has seven runs that use `history_procedure_1.json` with `topology_view_2.json` (`EVIDENCE_INDEX.md`). | Evidence covers one more run; all seven match. |
| D-M5-6 | 2026-12-07 | The claim integration test file is `tests/integration/test_m5_cli_claims_output.py`. | Basename clash with the unit test `test_m5_cli_claims.py` (duplicate basenames break pytest collection). | Name only. |
| D-M5-7 | 2026-12-07 | Each command module's `run(args)` takes only the namespace; the design's `ctx` parameter was dropped. | No context object was needed. | Internal signature only. |
| D-M5-8 | 2026-12-07 | Task 3.3 found a crash for huge integers in the per-input finite check; fixed with `_is_finite` (OverflowError counts as not finite). | Found in task 3.3. | Fail-closed behavior extended to huge ints; no change to the M4 parity result. |
| D-M5-9 | 2026-12-07 | Clean-clone harness issues D-M5-13-1 to D-M5-13-4 (see `clean_clone/README.md`): argument splitting by `Start-Process` in the import check (repeated in a second fresh clone), `-p no:cacheprovider` added to the pytest command, a temporary probe test in the clone only, redaction of temp paths and host name. | Harness details. | None on results; no source change or recommit needed. |

Observation (not a defect): the demo state files `unfamiliar_harm` and `missing_edge_limitation` have identical observations and differ only in `fixture_id` and `state_id`. Their `check` outputs for revision 1 are byte-identical (same SHA-256), because `state_id` is not part of the request hash or the rendered output. This follows the M4 design.

## 13. Limitations

- The bundle is a copy. It is verified against `fixtures/m1` only where `fixtures/m1` exists; a clean clone verifies against the Bundle_Manifest only.
- The M4 oracle-law limitation: the refinement encodes the oracle's own law, so the M4 result tests the mechanism and not the discovery of an unknown failure mode. The M4 replay covers four states only.
- The evidence is synthetic. Results are TEST mode only.
- Windows only (native, Python 3.12). WSL2 was not used.
- No console script; the entry is `python -m opsmem` with `PYTHONPATH=src`.
- `check --json` was not verified to contain the sentence that a separate authorization is still required. Only the text output is verified.
- The AST isolation scan cannot see private markers built from string fragments. One known guard in `src/opsmem/cli/common.py` was reviewed.
- `recheck` does not cover history changes (an M4 limitation).
- The disposition never changes an exit code; an advisory disposition is not authorization.
- The two files named in the observation above cannot be told apart by `check` output.

## 14. Wall-clock time against the estimate

From `results/m5/start_time.txt` (2026-12-07T22:59:24.888Z) to the time of writing this report (2026-12-08T00:14Z to about 00:17Z): about 1 h 17 min, against the 4.05 h estimate in `tasks.md`. The two full suites account for 12:10 and 14:59.8 of that. Focused time was not measured separately. The final suite (task 15.1) took 14:41 wall. The total after task 15.2 and 15.3 is not measured separately; the task 15.3 runs are listed in section 15.3.

## 15. Final suite and Antigravity review

### 15.1 Final full suite and clean-clone rerun (done)

- Full suite at commit `bc78bc5` (HEAD after the task-status commit, pushed): `python -m pytest tests -q -rs`, 1612 passed, 0 skipped, exit 0, 879.36 s by pytest (0:14:39), 881.3 s wall; stderr file empty (`results/m5/pytest_final.txt`).
- Frozen_Paths check against `c1ef444` (tracked and untracked): both lists empty (`results/m5/frozen_check_final.txt`).
- Clean-clone rerun on `bc78bc5` (`results/m5/clean_clone_final/`, procedure as in task 13): no `fixtures/m1` in the clone; `demo` exit 0, `matching runs: 13/13`; `demo --json` SHA-256 `dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852` (equal to the expected value); `seed`, 7 x `check` and `inspect` exit 0 with stdout hashes equal to the task 12 runs; 3 pytest files gave 21 passed, 3 skipped (reason `fixtures/m1 not present (clean clone)`); `opsmem` imported from the clone. Bundle unchanged: 7 files, 285,130 bytes, manifest SHA-256 `e08a40e3f64725b7dc92abed297ed9ef32ddf1332de328fc2cfd8816dbfe05ba`. The commit that adds this evidence changes only result, report and `.kiro` files, so the rerun was not repeated on it.
- Deviations: D-M5-15-1 to D-M5-15-3 in `clean_clone_final/README.md` (argument quoting in the import check, `-p no:cacheprovider`, scripted hash comparison). No source change was needed.

### 15.2 Antigravity review (done)

Read-only review with `agy` in plan mode on `a09d624` (`results/m5/review_agy.md`). Verdict REQUEST CHANGES: 0 blockers, 3 major, 9 minor. Items it checked and found clean: no fail-open path in the `simulate_execution` recheck, `check` exit codes, no private or label leakage into the CLI or bundle, claim wording, `evaluate` reads committed results only, Property 9 not weakened, report numbers match `results/m5/`. All 12 findings were verified against the code by the author before disposition.

### 15.3 Review dispositions (done)

- Fixed (findings 1 to 7, 9, 10, 11) in commit `95a285c`; details in the last section of `results/m5/review_agy.md`. Findings 1, 2 and 3 were the major ones: manifest entry names, rooted and drive-relative paths on Windows, and the `private` component check on `--state` and `--store`.
- Exit-code changes: damaged catalog inputs in `demo` now exit 4 instead of 5 (finding 4); `check` store query errors exit 4 (finding 5); a hash mismatch together with a missing bundle file now exits 3 instead of 4 (finding 6; the design gives no precedence, fail-closed was chosen). No existing test changed its expected exit code.
- Deferred, not fixed: finding 8 (`OverflowError` in the linear sum before the finiteness check; the gateway already fails closed to REVIEW with an error; the change is in the M4 contract evaluator) and finding 12 (the two in-process CLI test files do not use subprocesses; subprocess evidence runs cover the behavior). Both need an Owner decision.
- Rerun after the fixes: 34 new tests; full suite `python -m pytest tests -q -rs`, 1646 passed, 0 skipped, exit 0, 894.23 s by pytest (0:14:54), 14:56.7 wall (`results/m5/pytest_final_rerun.txt`; 1612 + 34). Frozen_Paths and `fixtures/m4/demo/scenarios.json`: no changed line against `c1ef444`; the bundle has no change against `HEAD` (`results/m5/frozen_check_rerun.txt`).
- `demo --json` SHA-256 is unchanged: `dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852`.
- Clean-clone smoke on `95a285c` (`results/m5/clean_clone_rerun/`, no `fixtures/m1`): `demo` exit 0 with 13/13, `demo --json` hash as above, `seed`, one `check` (familiar_success r2) and `inspect` exit 0, 3 test files 49 passed and 3 skipped (reason `fixtures/m1 not present (clean clone)`). The first import check failed because `Start-Process` split the `-c` argument (same cause as D-M5-15-1) and was rerun from a script file; `opsmem` was imported from the clone.
