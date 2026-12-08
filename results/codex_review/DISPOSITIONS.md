# Codex review dispositions

Review: `results/codex_review/codex_review.md` (tree 27fd620, verdict REQUEST CHANGES). Fixes are on branch `fix/codex-review`, based on origin/dev 27fd620 (verified). The owner merges. All wording stays inside the ADR-007 narrowed claim: advisory, synthetic, not authorization.

Environment: Python 3.12.10 (`.venv312`), `PYTHONPATH=src`, cwd the worktree; `opsmem.__file__` resolved to the worktree `src`. For the full suite, `fixtures\m1` was a directory junction to the main repo's gitignored fixtures (read-only use, removed afterwards with `rmdir`; the target is intact and nothing under `fixtures/m1` is staged).

## F1 (major): fix. `simulate_execution` trusted the supplied disposition

Verification: confirmed by reading `assess.py` at 27fd620. The method checked the authorization, the disposition field and the snapshot, then rechecked store state only. A hand-built ELIGIBLE assessment with `contract=None`, `detector=None` and a matching snapshot returned SIMULATED_RAN (this is the shape the old Property 9 helper built).

Change: `src/opsmem/gateway/assess.py` (lines ~205-240). After the existing refusals and the existing state recheck (fields `contract_version_id`, `contract_hash`, `contract_integrity`, `closure_fingerprint`, `procedure_version_id`, `recheck_error`, reported in the same order), the method calls `self.assess(assessment.request, contract_version_id=snap.contract_version_id)`. It proceeds only if the fresh assessment has no error, disposition ELIGIBLE, the same snapshot id, and equals the supplied assessment (`Assessment` is a frozen dataclass, so `==` compares every field). Outcomes, all FAILED_CLOSED:
- fresh assessment raised or carries an error: `recheck_error`;
- any difference: new changed field `assessment_mismatch`.

Because the recheck runs first, existing mutation tests keep their changed-field sets. `assess` only reads; `counts()` and the fake repository state are unchanged (asserted in tests). Decision: a fabricated or altered assessment gives FAILED_CLOSED, not REFUSED, because the shape passes the pre-checks and fails the recomputation.

Tests:
- Changed `tests/unit/test_m4_prop_execution.py`. The helper had encoded the defect (hand-built ELIGIBLE). It now obtains ELIGIBLE assessments from a real `Gateway.assess` with a stub detector returning FAMILIAR; worlds now use predicates that the request satisfies (p1 = 1.0 W, b1 = True), so contract evaluation is VALID. All 13 mutation names and expected changed-field sets are unchanged; `max_examples=100` kept. The stub no longer raises (the real recheck now calls the detector).
- Added to that file: `fabricated` case, `altered` cases (REVIEW made ELIGIBLE, contract result replaced, contract dropped, detector result replaced, unread added) and a detector-error case (`recheck_error`). None may reach SIMULATED_RAN.
- Added `tests/integration/test_codexfix_simulate.py` (real seeded Relate store): fabricated and altered do not run; an unaltered real assessment still runs and writes nothing.
- `tests/integration/test_m4_gateway_relate.py` and `test_m5_recheck_store.py` pass unmodified.

## F2 (major): fix. `evaluate` accepted inconsistent results

Verification: confirmed. Only types were checked. The defined gate values are INCONCLUSIVE, STOP, NARROW, GO (`evaluation/gate.py` OUTCOMES; read only). The review's example outcome PASS is not a gate value.

Change: `src/opsmem/cli/cmd_evaluate.py` (`M3_OUTCOMES` line 61, `_check_consistent` line 205, called from `load_results` line 231). After all type checks pass (so malformed input still gives exit 4), it raises `IntegrityFailure` (exit 3) when the official outcome is not NARROW, any M3 outcome is outside the four values, or any numerator exceeds its denominator (M3 input pairs and M4 cells). The gate set is copied into the CLI because the CLI may not import `opsmem.evaluation`.
- Error table decision: values that are well formed but inconsistent give exit 3; missing or mistyped fields stay exit 4.
- Output behavior: on an inconsistency, standard output is empty and the exit code is 3, because the values cannot be trusted. Requirement 2.5 says an inconsistent results file should "still print the result"; this fix withholds the output instead. The requirement text was not edited; this is for the owner to confirm.
- The committed results pass the new checks (`evaluate` exits 0).

Tests: changed `tests/unit/test_m5_cli_evaluate_props.py` generators (they encoded the defect): official outcome fixed at NARROW, descriptive outcomes drawn from the four gate values, numerator drawn at most the denominator. Added tests: non-NARROW main outcome (GO, STOP, INCONCLUSIVE), PASS with `experiment_valid` true or false, undefined descriptive outcome, M3 and M4 numerator above denominator, and the explicit `recall_num=999, recall_den=1` case. Each asserts exit 3, empty stdout, `error:` on stderr. `tests/integration/test_m5_cli_evaluate.py` passes unmodified.

## F3 (minor): no code change; requirement clarified

Verification: the timestamps come from the fixtures. `grep` for `datetime.now`, `time.time`, `utcnow` and `today()` in `src/opsmem/cli` and `src/opsmem/gateway` found nothing. `demo --json` run twice gave byte-identical output (SHA-256 below), and the ISO times in it are the synthetic fixture times (for example 2026-01-03T18:38:00+00:00).

Change: `.kiro/specs/m5-cli-demo/requirements.md`, Requirement 2, criterion 9: a clarification dated 2026-12-08 (from the Codex review): no runtime-generated timestamp; synthetic evidence times from fixtures are shown.

## F4 (minor): fix. Seed error text

Verification: confirmed. `cmd_seed.py` embedded `{exc}` in the message, and the text of an OS error names the path.

Change: `src/opsmem/cli/cmd_seed.py:84` now prints the exception type name and the fixed message only.

Other `cmd_*` and `cli` modules, reviewed for `{exc}` patterns: `cmd_check`, `cmd_inspect`, `cmd_evaluate`, `bundle.py` and `common.py` use fixed messages or `type(exc).__name__` only (no change). `cmd_demo.py:92` prints `str(exc)` only for `DemoError`, a controlled error class (non-Demo errors print the type name); no change. `main.py:83` (the exit 5 last-resort handler) prints `{type}: {exc}`. I did not change it: Requirement 2.6 specifies "exception type and message" and `tests/unit/test_m5_cli_exit_codes.py::test_exit_5_unexpected_exception` asserts that text. Open for the owner: narrow the requirement and test if exit 5 should also hide the message.

Tests: new `tests/unit/test_codexfix_seed_error.py` (seed under a regular file: path not echoed, exit 4; a raised OSError whose text names a path: only the type name appears). Both tests fail on the 27fd620 code (checked) and pass now.

## F5 (minor): fix. Dynamic-import guard

Change: `tests/unit/test_m5_cli_isolation.py` `scan_files` now also flags (a) any string constant that is or starts with a forbidden module name (`opsmem.evaluation`, `.simulator`, `.fixtures`, `.domain` and submodules), and (b) calls to `import_module` or `__import__` whose first argument is not a literal (cannot be checked). Negative self-tests cover `importlib.import_module`, a bare `import_module`, `__import__`, an aliased importlib, a bare constant, a computed name and string concatenation; a dynamic import of an allowed module stays clean. The real CLI package is clean. `shortcut:` a name built from pieces is caught only through the computed-argument rule.

Optional part, done: new `tests/unit/test_codexfix_gateway_isolation.py` runs the same scanner (loaded by path; the M4 test is not modified) over `src/opsmem/gateway` and `src/opsmem/contracts`; both are clean.

## Results

- Affected files first, then the full suite: `1663 passed` (was 1646; +17), 0 skipped, 0 failed, exit 0, elapsed 00:12:40.85, stderr empty. Raw output: `results/codex_review/pytest_full.txt`.
- `python -m opsmem demo --json` twice: exit 0, identical, SHA-256 `dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852` (unchanged).
- `python -m opsmem evaluate`: exit 0 on the committed results.
- Frozen check: `git diff --name-only 27fd620 -- <frozen paths>` is empty (docs/PREREG.md, docs/EXPERIMENT_PROTOCOL.md, src/opsmem/{simulator,domain,fixtures}, fixtures/m1, evaluation/contract.py, detector/rules.py and config.py, results/m3, m4, m5, fixtures/m4/contracts, fixtures/m5/demo_bundle, fixtures/m4/demo/scenarios.json, docs/M4_REPORT.md, docs/M5_REPORT.md).
- The main working tree (`feature/m6-release`) was not touched.

## Owner decisions 2026-12-08
Both open points from F2 and F4 were decided by the owner. Changes are in the follow-up commit named in the PR #16 description.
### Requirement 2.5: narrow exception (Codex review F2)
- `.kiro/specs/m5-cli-demo/requirements.md:82-83`. Requirement 2.5 now reads: an assessment error or a demo disposition mismatch still prints the result and exits 3. An inconsistent Committed_Results file (official M3 outcome not NARROW, an outcome outside the gate set, a numerator above its denominator) makes `evaluate` print nothing to standard output, one line to standard error, and exit 3. The amendment is marked "owner decision 2026-12-08, Codex review F2".
- The stored validity flags (`experiment_valid` false, replay `valid` false) are not inconsistency under the amendment, and the text says so. They keep the M5 behavior: print the result, exit 3. Covered by `tests/integration/test_m5_cli_evaluate.py::test_invalid_experiment_exits_3`. The owner's exception covers the F2 consistency failures only.
- `.kiro/specs/m5-cli-demo/design.md:380` adds an error-table row for the inconsistent-results case (empty standard output, exit 3); the row for the validity flags (output printed, exit 3) stays.
- No code change: `src/opsmem/cli/cmd_evaluate.py` `_check_consistent` (line 205) runs inside `load_results` before any output exists. Tests that assert exit 3 with empty stdout (text and `--json`) for each F2 case: `tests/unit/test_m5_cli_evaluate_props.py` (`test_non_official_main_outcome_exits_3`, `test_pass_outcome_exits_3_whatever_experiment_valid`, `test_undefined_descriptive_outcome_exits_3`, `test_m3_numerator_above_denominator_exits_3`, `test_m4_numerator_above_denominator_exits_3`, `test_recall_num_999_den_1_exits_3`). The cases that still print are covered by `tests/unit/test_m5_cli_exit_codes.py` (`test_property_2_check_exit_code_follows_error_not_disposition`, `test_exit_3_demo_mismatch_still_prints_result`).
### Requirement 2.6: exit 5 prints the exception type only
- `src/opsmem/cli/main.py:83` now emits `error: <Type>` with no message. Requirement 2.6 (`requirements.md:84-85`) and the design error table (`design.md:384`) are amended, marked "owner decision 2026-12-08". This closes the open point in the F4 section above.
- Tests: `tests/unit/test_m5_cli_exit_codes.py::test_exit_5_unexpected_exception` now expects `error: RuntimeError\n` and no `kaboom`. New `test_exit_5_message_with_path_is_not_printed` (2 parametrized cases: a Windows-style path and a POSIX path in the message): stdout empty, stderr is `error: RuntimeError`, no path text, no `secret`, no `someone`.
- Other assertions of the old format: a grep for `kaboom` and `error: RuntimeError` found only that test. `results/m5` holds no evidence of the old exit-5 format, so no historical note is needed and `results/m5` is untouched.
### Rerun results
- Affected files (exit_codes, evaluate_props, integration evaluate, args, claims, isolation, all `test_codexfix_*`): 91 passed, exit 0.
- Full suite: `1665 passed` (was 1663; +2), 0 skipped, 0 failed, exit 0, elapsed 00:11:29. Raw output: `results/codex_review/pytest_full_rerun.txt` (the earlier `pytest_full.txt` still documents ab61cd4). `fixtures\m1` was a junction during the run and was removed with `rmdir`.
- `python -m opsmem demo --json` twice (bytes taken from the process, not a shell redirect): exit 0, SHA-256 `dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852` both times. `python -m opsmem evaluate`: exit 0.
- Frozen check against 27fd620 (same path list as above): empty.
