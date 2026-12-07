# Implementation Plan: M5 CLI Demo and Fail-Closed Fixes

## Overview

Python 3.12.10 in `.venv312`, `relate-db==1.5.0`, native Windows, branch `feature/m5-cli` (created from `dev` at `cfbdb49`, the merge of PR #14). Authorized by ADR-008. The plan fixes the gateway and contract defects first (small, test-first), checkpoints, then builds the CLI on top of the existing gateway: framework, `demo`, `evaluate`, `seed`, `check`, `inspect`, static and claim tests, a second checkpoint, evidence runs, the report, the final full suite, the Antigravity read-only review and the pull request. Work stops after the pull request to `dev`; the M5 gate belongs to the Owner.

Estimated effort: about 3.75 focused hours (per-task estimates in the headings). Three full-suite runs of about 9 minutes each (tasks 4, 10 and 13.1) can run in the background while the next task is written. Schedule: scope freeze Dec 9, code complete Thursday Dec 10, submission Friday Dec 11 2026 9 PM ET. Test sub-tasks are not marked optional because Requirement 11 makes them mandatory (same decision as M3 and M4).

Rules that apply to every task (AGENTS.md, ADR-007, ADR-008):

- No change to the Frozen_Paths: `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`, `src/opsmem/evaluation/contract.py`, `src/opsmem/detector/rules.py`, `src/opsmem/detector/config.py`, `results/m3`, `results/m4`, `fixtures/m4/contracts`. No threshold change. No holdout scoring, no run of `python -m opsmem.evaluation score` or `m4_replay score`.
- Production code in `src/opsmem/cli` imports nothing from `opsmem.evaluation`, `opsmem.simulator`, `opsmem.fixtures` and references no private path or label name (Requirement 1).
- No UI, no LLM, no network, no real infrastructure, no paid services. Mode is TEST only. Output text stays inside the ADR-007 narrowed claim; no safety, approval, authorization-granting or production wording.
- Report commands, exit codes, files, actual results, limitations and elapsed time. Raw outputs go to `results/m5/`. Run commands from the repository root with `$env:PYTHONPATH="src"`, for example `.venv312\Scripts\python.exe -m pytest tests\unit -q`.
- Commit by specific paths only. Never `git add -A`. Never stage `.review_tmp`. Use separate single commands for `git add`, `git commit` and `git push`. The unrelated working-tree changes to `.kiro/specs/m4-gateway-refinement/tasks.md`, `tasks.meta.json` and the untracked `results/m4/pytest_*.err.txt` files are not part of M5 and stay unstaged.
- Test files use unique basenames prefixed `test_m5_`, except the rewritten `tests/unit/test_m4_prop_execution.py`.
- A defect found in M3 or M4 evidence is recorded in the report, never fixed by editing results.

## Tasks

- [ ] 1. Preflight and scaffolding (about 0.15 h)
  - Record the start time to `results/m5/start_time.txt`; record `git rev-parse HEAD`, branch and `git status --short` to `results/m5/preflight.txt`; confirm branch `feature/m5-cli` and the start commit; record Python and relate-db versions to `results/m5/versions.txt`
  - Save the Frozen_Paths baseline check command and its empty output to `results/m5/frozen_check.txt` (the comparison base is the M5 start commit recorded in the preflight file)
  - Confirm that `fixtures/m1` exists and that every path from the catalog and the four `seed` files exists (`fixtures/m1` is git-ignored); confirm `git check-ignore -v fixtures/m4/x.json` shows `fixtures/m4` is not ignored
  - Write `spikes/m5/probe_readonly_store.py`: build a store from the four `seed` files in a temporary directory, close it, reopen with `OpsMemRepository(path, read_only=True)`, run `has_procedure_version`, `closure`, `contract_versions`, `unread`, `history_stats`, `counts` and `Gateway.assess` on the `familiar_success` state, and record whether the store path is a file or a directory and whether the read-only open works. Save output to `results/m5/probe_readonly_store.txt`. If a read-only open fails, record the working fallback (writable open, no writes, counts compared) as deviation D-M5-1 and use it in tasks 8.2 and 8.3
  - Create `results/m5/` and `spikes/m5/`
  - _Requirements: 1.7, 1.8, 12.1_

- [ ] 2. Fail-closed hash recompute in the simulated-execution recheck (about 0.6 h)
  - [ ] 2.1 Rewrite Property 9 with real, hash-consistent contract records (about 0.3 h)
    - Rewrite `tests/unit/test_m4_prop_execution.py` in place: `FakeRepo` keeps its read-only protocol, call recording and the `state()` snapshot; `_record` and `worlds` build records with `ContractRevision.build` (Bool and Linear predicates, closure property ids, fixed `Provenance`) and `opsmem.contracts.io.to_record`; keep the four test functions and their names, all M4 mutations and assertions, and add the mutations of the design table (`predicate_text`, `predicate_text_rehash`, `reads`, `not_json`, `provenance_keys`) with the expected changed-field sets; filter strategies so each mutation changes the record
    - **Property 9: Recheck outcome matches the mutation (M4 Property 9, rewritten)**
    - **Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8**
    - Run it against the unfixed code and save the failing output of the added mutations (expected: they fail because the old recheck returns SIMULATED_RAN) to `results/m5/prop9_before_fix.txt`
    - _Requirements: 9.6, 9.7, 9.8, 11.7_
  - [ ] 2.2 Implement the recheck fix and run the negative check (about 0.3 h)
    - In `src/opsmem/gateway/assess.py` add the `from_record(active)` recheck of the design: `ContractIntegrityError` gives `contract_integrity`, any other exception gives `recheck_error`; keep the existing id, stored-hash and closure comparisons and the outer handler; import `ContractIntegrityError` from `opsmem.contracts.types`; update the class docstring
    - Run the rewritten test on the fixed code (must pass, at least 100 examples). Run the negative check described in the design (`git archive cfbdb49 src` into a temporary directory outside the repository, that `src` first on `PYTHONPATH`) and save output to `results/m5/negative_check.txt`; the added mutations must fail on the old code and pass on the new code
    - Run `tests/unit/test_m4_prop_*.py`, `tests/unit/test_m4_render_claims.py` and `tests/integration/test_m4_gateway_relate.py` unmodified
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.8, 1.8_

- [ ] 3. Small fail-closed fixes from the M4 review (about 0.35 h)
  - [ ] 3.1 Tolerant request hash in rendering and public request parser (about 0.1 h)
    - `src/opsmem/gateway/render.py`: add `_safe_request_hash` returning `unavailable` when `request_hash` raises `ValueError`; use it in `render_text` and `to_dict`
    - `src/opsmem/gateway/demo.py`: rename `_request` to `request_from_state`, keep `_request = request_from_state`, add it to `__all__`
    - _Requirements: 10.1, 5.1_
  - [ ] 3.2 Finite-sum guard and `combine` guard (about 0.1 h)
    - `src/opsmem/contracts/evaluate.py`: in `_eval_linear`, a sum that is not finite gives UNKNOWN with reason TYPE_MISMATCH and computed None; `combine` raises ValueError when a value is not a `PredicateState` member
    - _Requirements: 10.2, 10.3_
  - [ ] 3.3 Write property tests for non-finite handling (about 0.15 h)
    - `tests/unit/test_m5_prop_nonfinite.py`, one Hypothesis test per property, at least 100 examples
    - **Property 10: Non-finite requests fail closed and render**
    - **Property 11: Non-finite linear sums are UNKNOWN, finite sums are unchanged**
    - **Property 12: `combine` accepts only Predicate_State members**
    - **Validates: Requirements 10.1, 10.2, 10.3, 10.4**
    - Run `tests/evaluation/test_m4_base_parity.py` and `tests/integration/test_m4_demo_scenarios.py` unmodified (Requirement 10.4)
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 11.7_

- [ ] 4. Checkpoint 1 - Ensure all tests pass and commit the fixes (about 0.1 h of attention, 9 min background)
  - Run the full suite (`python -m pytest tests -q`) including M1 to M4 tests unmodified except the rewritten Property 9 file; save to `results/m5/pytest_checkpoint1.txt` with exit code and elapsed time; run the frozen check. Commit the changed source and test files by specific paths, then push. Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 11.8, 1.7_

- [ ] 5. CLI framework (about 0.3 h)
  - [ ] 5.1 Implement the package skeleton, entry point and shared code (about 0.2 h)
    - `src/opsmem/__main__.py`, `src/opsmem/cli/{__init__,main,common}.py` and one module per Subcommand (`cmd_demo`, `cmd_evaluate`, `cmd_check`, `cmd_inspect`, `cmd_seed`) that exposes `add_arguments(sub)` and `run(args) -> tuple[str, int]`; the five modules start with the argument definition and a `run` that raises `InputError("not implemented")` so that `main` is wired end to end and later tasks replace only the body
    - `common.py`: exit codes, error classes, `find_root`, `catalog_paths`, `missing_paths`, `require_files`, `dump_json`, `emit` (UTF-8 bytes with LF), `envelope`, import-time `find_forbidden` check of every fixed template; `main.py`: argparse subclass whose `error` raises `UsageError`, dispatch, exit-code mapping per the design
    - _Requirements: 1.1, 1.5, 1.6, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.8, 2.9, 2.10, 2.11, 8.3_
  - [ ] 5.2 Write tests for the framework (about 0.1 h)
    - `tests/unit/test_m5_cli_common_props.py` with **Property 1: Private path guard**, **Property 3: JSON output is deterministic, ASCII and round-trips**, **Property 4: Missing prerequisites are reported exactly** (Hypothesis, at least 100 examples, `tmp_path` factories)
    - `tests/unit/test_m5_cli_exit_codes.py` with **Property 2: Exit code mapping** and example tests for exit codes 0, 2, 3, 4, 5 through `main(argv, stdout, stderr)`; `tests/unit/test_m5_cli_args.py` for argument handling and `--help`
    - **Validates: Requirements 1.5, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.4, 3.7**
    - _Requirements: 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.4, 11.1, 11.7_

- [ ] 6. The `demo` subcommand (about 0.25 h)
  - [ ] 6.1 Implement `cli/cmd_demo.py` (about 0.15 h)
    - Per the design: root discovery, prerequisite check before any run, scenario and revision selection, text blocks with the notice printed once and each run's rendered sections after it, summary table and `matching runs: a/b`, JSON body, exit 3 on any mismatch; statements printed verbatim
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.11, 3.12, 2.10, 2.11_
  - [ ] 6.2 Write integration tests for `demo` (about 0.1 h)
    - `tests/integration/test_m5_cli_demo.py` per the Testing Strategy: 13 runs over 9 Scenarios all matching; `demo --json` byte-identical across two processes; selection options; unknown scenario exit 2; catalog copy with a missing file exits 4 and creates nothing; repository files unchanged
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.7, 3.9, 3.10, 3.11, 11.2, 11.3, 11.6_

- [ ] 7. The `evaluate` subcommand (about 0.3 h)
  - [ ] 7.1 Implement `cli/cmd_evaluate.py` (about 0.15 h)
    - `FIELD_TABLE_M3`, `FIELD_TABLE_M4`, `load_results(root)` with field validation, fixed sentences (official outcome and narrowed claim, four-state note, oracle-law limitation), exit 3 when a validity flag is false, `NA` for a zero denominator; reads only the two Committed_Results files with `json.load`
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.10, 4.11, 8.4_
  - [ ] 7.2 Write tests for `evaluate` (about 0.15 h)
    - `tests/unit/test_m5_cli_evaluate_props.py` with **Property 5: Result rows show stored numbers and NA**, **Property 6: Malformed results are rejected without output**, **Property 7: No free text from results reaches the output**
    - `tests/integration/test_m5_cli_evaluate.py`: real committed results (NARROW, `809/931`, `128/204`, C-prime `0/2400`, M4 counts), text and JSON, hashes of all files under `results/` unchanged, no `opsmem.evaluation` module loaded in the process, malformed copy exits 4
    - **Validates: Requirements 4.1, 4.2, 4.5, 4.7, 4.9, 4.10, 8.2**
    - _Requirements: 4.1, 4.2, 4.5, 4.7, 4.9, 4.10, 11.2, 11.4, 11.7_

- [ ] 8. The `seed`, `check` and `inspect` subcommands (about 0.6 h)
  - [ ] 8.1 Implement `cli/cmd_seed.py` (about 0.15 h)
    - The four files of assumption A7, prerequisite check, refusal of an existing path, load through the repository, `counts()` output, store closed on every path, no deletion
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.7_
  - [ ] 8.2 Implement `cli/cmd_check.py` (about 0.15 h)
    - Read-only store, state file reading with `--index`, procedure version equality check, contract by revision, `Gateway.assess`, counts before and after, no `simulate_execution`, exit 3 on assessment error
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.8_
  - [ ] 8.3 Implement `cli/cmd_inspect.py` (about 0.15 h)
    - Closure, reduced history statistics (no value lists), contract versions with `hash_verified` through `from_record`, unread per contract, stable ordering in a pure reducer function
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6_
  - [ ] 8.4 Write tests for the store commands (about 0.15 h)
    - `tests/integration/test_m5_cli_store.py` and `tests/integration/test_m5_recheck_store.py` per the Testing Strategy: `seed` determinism and refusals, `check` equal to the `demo` assessment for the six runs, store counts unchanged, `inspect` content and `hash_verified`, tampered stored contract (`hash_verified` false, `check` exit 3, `simulate_execution` FAILED_CLOSED with `contract_integrity`), unknown procedure version exit 4
    - `tests/unit/test_m5_cli_inspect_props.py` with **Property 8: Inspect output is order independent**
    - **Validates: Requirements 5.7, 6.6, 7.2, 7.6, 9.9**
    - _Requirements: 5.5, 5.6, 5.7, 6.3, 6.4, 6.6, 7.2, 7.3, 7.5, 7.6, 7.7, 9.9, 11.2, 11.7_

- [ ] 9. Isolation and claim tests (about 0.2 h)
  - [ ] 9.1 Extend the static isolation tests to the CLI package (about 0.1 h)
    - `tests/unit/test_m5_cli_isolation.py`: scan `src/opsmem/cli` (and `src/opsmem/__main__.py`) for imports of `opsmem.evaluation`, `opsmem.simulator`, `opsmem.fixtures`, `opsmem.domain` and for the private markers of `test_m4_isolation.py` (copy the marker tuple; leave the M4 file unmodified); negative self-tests for each rule; assert that the real package is clean
    - _Requirements: 1.2, 1.3, 1.4, 11.5_
  - [ ] 9.2 Write the claim and wording tests (about 0.1 h)
    - `tests/unit/test_m5_cli_claims.py`: source scan of `src/opsmem/cli` with `find_forbidden` and the owner's word regex; help text of every Subcommand; `tests/integration/test_m5_cli_claims.py`: text and JSON output of all five commands (default catalog, Demo_Store runs) pass the scan and start with the notice; ELIGIBLE outputs contain the separate-authorization sentence
    - _Requirements: 2.10, 8.1, 8.2, 8.3, 8.5, 8.6, 11.2, 11.5_

- [ ] 10. Checkpoint 2 - Ensure all tests pass and commit the CLI (about 0.1 h of attention, 9 min background)
  - Run the full suite; save to `results/m5/pytest_checkpoint2.txt` with exit code and elapsed time; run the frozen check. Commit the CLI source and tests by specific paths, then push. Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 11.8, 1.7_

- [ ] 11. Evidence runs (about 0.15 h)
  - Run each Subcommand once from a fresh shell with `$env:PYTHONPATH="src"` and save stdout, stderr, exit code and elapsed time under `results/m5/`: `python -m opsmem demo` (text), `demo --json` twice with a byte comparison (`fc /b` or SHA-256 of both), `evaluate` (text and `--json`), `seed --out <temp path outside the repository>`, `check` for the six demo runs against that store, `inspect --procedure-version t4101-procedure_1-v1`, and one usage error and one missing-prerequisite run (on a catalog copy) with their exit codes
  - Run the frozen-path check and `git status --short`; confirm that `results/m3` and `results/m4` are unchanged
  - Write `results/m5/EVIDENCE_INDEX.md`
  - _Requirements: 2.12, 3.9, 3.10, 12.1_

- [ ] 12. Write the M5 report (about 0.25 h)
  - Write `docs/M5_REPORT.md` with the content of Requirement 12.3: status and advisory recommendation; environment; commands, exit codes and elapsed times; commits; files created or changed; test counts; demo result (13 runs, 9 Scenarios); the `evaluate` output; the Property 9 rewrite and its negative check; the deferred review findings (4, 5, 6, 7, 8, 9, 12) as not addressed; deviations with date, reason and impact; limitations (the `fixtures/m1` prerequisite and `python -m opsmem.fixtures generate`, the oracle-law limitation of M4, synthetic evidence, Windows only, TEST mode only, no console script); wall-clock time against the 3.75 h estimate
  - Add one line to `docs/JOURNAL.md`; keep all wording inside the ADR-007 narrowed claim; do not edit PREREG, EXPERIMENT_PROTOCOL, M3 or M4 results
  - _Requirements: 12.3, 12.4, 12.6_

- [ ] 13. Final checkpoint and independent review (about 0.3 h of attention, about 25 min waiting)
  - [ ] 13.1 Run the final full suite
    - Run the full suite; save to `results/m5/pytest_final.txt` with exit code and elapsed time; run the frozen check
    - _Requirements: 11.8, 1.7_
  - [ ] 13.2 Run the Antigravity read-only review
    - Run `agy -p "<review prompt>" --mode plan --print-timeout 1500s --output-format json` on the `feature/m5-cli` diff against `dev`, with the prompt naming ADR-007, ADR-008, the requirements and the deferred-findings list; save the raw JSON locally (not committed if it contains host names), decode it and write `results/m5/review_agy.md` with findings and dispositions (host names redacted)
    - _Requirements: 12.2_
  - [ ] 13.3 Apply review dispositions
    - Fix accepted findings that are small and inside M5 scope; rerun every affected test and, when production code changed, the full suite again into `results/m5/pytest_final_rerun.txt`; record every finding not addressed with a reason in the report; make no change to frozen files
    - _Requirements: 12.2, 12.3_

- [ ] 14. Commit, push, open the pull request and stop (about 0.1 h)
  - Commit the report, journal line, evidence and review by specific paths (separate `git add`, `git commit`, `git push` commands); open the pull request `feature/m5-cli` to `dev` with `gh pr create` (body: summary, evidence index, test counts, deferred findings, open questions). Ensure all tests pass, ask the user if questions arise. Stop: the M5 gate and the M6 start belong to the Owner.
  - _Requirements: 12.4, 12.5_

## Notes

- Tests are mandatory in this plan (Requirement 11), so no sub-task carries the optional `*` marker.
- Each property test cites its property number from `design.md`, uses Hypothesis with at least 100 examples and one test per property. Relate-backed behavior is covered by example integration tests (subprocess where stated).
- Task 2.1 deliberately runs the new Property 9 against the unfixed gateway first, so that the added mutations show the fail-open path before it is closed.
- Time budget: the sum of task estimates is about 3.75 h of attention; background full-suite runs add no attention time. If the schedule slips, cut in this order: JSON `--json` flags are not cut; cut evidence-run extras (task 11 usage-error and missing-prerequisite runs are covered by tests), then trim Property 8 to an example test. Nothing is cut from tasks 2, 3 and 7.
- Requirement 1.7 and 1.8 (frozen paths and detector unchanged) are checked in tasks 1, 4, 10 and 13.
- The `demo` Subcommand needs `fixtures/m1` (assumption A3). Making a clean clone self-contained is M6 and is an open question for the Owner.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1", "3.1", "3.2"] },
    { "id": 2, "tasks": ["2.2", "3.3"] },
    { "id": 3, "tasks": ["4"] },
    { "id": 4, "tasks": ["5.1"] },
    { "id": 5, "tasks": ["5.2", "6.1", "7.1", "8.1", "8.2", "8.3"] },
    { "id": 6, "tasks": ["6.2", "7.2", "8.4"] },
    { "id": 7, "tasks": ["9.1", "9.2"] },
    { "id": 8, "tasks": ["10"] },
    { "id": 9, "tasks": ["11"] },
    { "id": 10, "tasks": ["12"] },
    { "id": 11, "tasks": ["13.1"] },
    { "id": 12, "tasks": ["13.2"] },
    { "id": 13, "tasks": ["13.3"] },
    { "id": 14, "tasks": ["14"] }
  ]
}
```
