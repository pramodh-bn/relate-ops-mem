# Implementation Plan: M5 CLI Demo and Fail-Closed Fixes

## Overview

Python 3.12.10 in `.venv312`, `relate-db==1.5.0`, native Windows, branch `feature/m5-cli` (created from `dev` at `cfbdb49`, the merge of PR #14). Authorized by ADR-008; the out-of-the-box demo is Owner decision 1 of ADR-009. The plan fixes the gateway and contract defects first (small, test-first), checkpoints, then builds the committed demo bundle, then the CLI on top of the existing gateway: framework, `demo`, `evaluate`, `seed`, `check`, `inspect`, static and claim tests, a second checkpoint, evidence runs, a clean-clone acceptance check, the report, the final full suite, the Antigravity read-only review and the pull request. Work stops after the pull request to `dev`; the M5 gate belongs to the Owner.

Estimated effort: about 4.05 focused hours (per-task estimates in the headings; 3.75 h before the Owner's decision of 2026-12-07 to make the demo run out of the box, which added the bundle task 5 and the clean-clone task 13 and trimmed tasks 1, 2 and 3). Three full-suite runs of about 9 minutes each (tasks 4, 11 and 15.1) can run in the background while the next task is written. Schedule: scope freeze Dec 9, code complete Thursday Dec 10, submission Friday Dec 11 2026 9 PM ET. Test sub-tasks are not marked optional because Requirement 11 makes them mandatory (same decision as M3 and M4).

Rules that apply to every task (AGENTS.md, ADR-007, ADR-008):

- No change to the Frozen_Paths: `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`, `src/opsmem/evaluation/contract.py`, `src/opsmem/detector/rules.py`, `src/opsmem/detector/config.py`, `results/m3`, `results/m4`, `fixtures/m4/contracts`. No threshold change. No holdout scoring, no run of `python -m opsmem.evaluation score` or `m4_replay score`.
- Production code in `src/opsmem/cli` imports nothing from `opsmem.evaluation`, `opsmem.simulator`, `opsmem.fixtures` and references no private path or label name (Requirement 1).
- No UI, no LLM, no network, no real infrastructure, no paid services. Mode is TEST only. Output text stays inside the ADR-007 narrowed claim; no safety, approval, authorization-granting or production wording.
- Report commands, exit codes, files, actual results, limitations and elapsed time. Raw outputs go to `results/m5/`. Run commands from the repository root with `$env:PYTHONPATH="src"`, for example `.venv312\Scripts\python.exe -m pytest tests\unit -q`.
- Commit by specific paths only. Never `git add -A`. Never stage `.review_tmp`. Use separate single commands for `git add`, `git commit` and `git push`. The M4 leftovers (`.kiro/specs/m4-gateway-refinement/tasks.md`, `tasks.meta.json`, `results/m4/pytest_checkpoint3.err.txt`, `results/m4/pytest_final.err.txt`) were committed separately as `91bba14` ("M4: commit final task status and empty stderr captures") and are not part of M5.
- `fixtures/m1`, its `.gitignore` rule and `src/opsmem/{simulator,domain,fixtures}` stay unchanged. The Demo_Bundle contains detector-visible copies only: no private file, no label, `id_map`, `cx_map`, `expectation.json`, and no `cx02` state.
- The host name of the Owner's machine must not appear in any committed file; redact it as `<redacted>`. Before each commit run `git grep -n -i -F -e (hostname)` over the staged paths (the value comes from the `hostname` command at run time and is not written into any file).
- Test files use unique basenames prefixed `test_m5_`, except the rewritten `tests/unit/test_m4_prop_execution.py`.
- A defect found in M3 or M4 evidence is recorded in the report, never fixed by editing results.

## Tasks

- [x] 1. Preflight and scaffolding (about 0.1 h)
  - Record the start time to `results/m5/start_time.txt`; record `git rev-parse HEAD`, branch and `git status --short` to `results/m5/preflight.txt`; confirm branch `feature/m5-cli` and the start commit; record Python and relate-db versions to `results/m5/versions.txt`
  - Save the Frozen_Paths baseline check command and its empty output to `results/m5/frozen_check.txt` (the comparison base is the M5 start commit recorded in the preflight file)
  - Confirm that `fixtures/m1` exists on this machine (needed once, to build the bundle in task 5) and that every `fixtures/m1/` path of the catalog exists; confirm `git check-ignore -v fixtures/m4/x.json` and `fixtures/m5/demo_bundle/x.json` show that neither directory is ignored (the `fixtures/m1/` rule is not touched)
  - Write `spikes/m5/probe_readonly_store.py`: build a store from the four `seed` files (the two `fixtures/m1` sources are read directly here; the bundle copies are byte-identical) in a temporary directory, close it, reopen with `OpsMemRepository(path, read_only=True)`, run `has_procedure_version`, `closure`, `contract_versions`, `unread`, `history_stats`, `counts` and `Gateway.assess` on the `familiar_success` state, and record whether the store path is a file or a directory and whether the read-only open works. Save output to `results/m5/probe_readonly_store.txt`. If a read-only open fails, record the working fallback (writable open, no writes, counts compared) as deviation D-M5-1 and use it in tasks 9.2 and 9.3
  - Create `results/m5/` and `spikes/m5/`
  - _Requirements: 1.7, 1.8, 12.1_

- [x] 2. Fail-closed hash recompute in the simulated-execution recheck (about 0.55 h)
  - [x] 2.1 Rewrite Property 9 with real, hash-consistent contract records (about 0.3 h)
    - Rewrite `tests/unit/test_m4_prop_execution.py` in place: `FakeRepo` keeps its read-only protocol, call recording and the `state()` snapshot; `_record` and `worlds` build records with `ContractRevision.build` (Bool and Linear predicates, closure property ids, fixed `Provenance`) and `opsmem.contracts.io.to_record`; keep the four test functions and their names, all M4 mutations and assertions, and add the mutations of the design table (`predicate_text`, `predicate_text_rehash`, `reads`, `not_json`, `provenance_keys`) with the expected changed-field sets; filter strategies so each mutation changes the record
    - **Property 9: Recheck outcome matches the mutation (M4 Property 9, rewritten)**
    - **Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8**
    - Run it against the unfixed code and save the failing output of the added mutations (expected: they fail because the old recheck returns SIMULATED_RAN) to `results/m5/prop9_before_fix.txt`
    - _Requirements: 9.6, 9.7, 9.8, 11.7_
  - [x] 2.2 Implement the recheck fix and run the negative check (about 0.25 h)
    - In `src/opsmem/gateway/assess.py` add the `from_record(active)` recheck of the design: `ContractIntegrityError` gives `contract_integrity`, any other exception gives `recheck_error`; keep the existing id, stored-hash and closure comparisons and the outer handler; import `ContractIntegrityError` from `opsmem.contracts.types`; update the class docstring
    - Run the rewritten test on the fixed code (must pass, at least 100 examples). Run the negative check described in the design (`git archive cfbdb49 src` into a temporary directory outside the repository, that `src` first on `PYTHONPATH`) and save output to `results/m5/negative_check.txt`; the added mutations must fail on the old code and pass on the new code
    - Run `tests/unit/test_m4_prop_*.py`, `tests/unit/test_m4_render_claims.py` and `tests/integration/test_m4_gateway_relate.py` unmodified
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.8, 1.8_

- [x] 3. Small fail-closed fixes from the M4 review (about 0.3 h)
  - [x] 3.1 Tolerant request hash in rendering and public request parser (about 0.1 h)
    - `src/opsmem/gateway/render.py`: add `_safe_request_hash` returning `unavailable` when `request_hash` raises `ValueError`; use it in `render_text` and `to_dict`
    - `src/opsmem/gateway/demo.py`: rename `_request` to `request_from_state`, keep `_request = request_from_state`, add it to `__all__`
    - _Requirements: 10.1, 5.1_
  - [x] 3.2 Finite-sum guard and `combine` guard (about 0.05 h)
    - `src/opsmem/contracts/evaluate.py`: in `_eval_linear`, a sum that is not finite gives UNKNOWN with reason TYPE_MISMATCH and computed None; `combine` raises ValueError when a value is not a `PredicateState` member
    - _Requirements: 10.2, 10.3_
  - [x] 3.3 Write property tests for non-finite handling (about 0.15 h)
    - `tests/unit/test_m5_prop_nonfinite.py`, one Hypothesis test per property, at least 100 examples
    - **Property 10: Non-finite requests fail closed and render**
    - **Property 11: Non-finite linear sums are UNKNOWN, finite sums are unchanged**
    - **Property 12: `combine` accepts only Predicate_State members**
    - **Validates: Requirements 10.1, 10.2, 10.3, 10.4**
    - Run `tests/evaluation/test_m4_base_parity.py` and `tests/integration/test_m4_demo_scenarios.py` unmodified (Requirement 10.4)
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 11.7_

- [x] 4. Checkpoint 1 - Ensure all tests pass and commit the fixes (about 0.1 h of attention, 9 min background)
  - Run the full suite (`python -m pytest tests -q`) including M1 to M4 tests unmodified except the rewritten Property 9 file; save to `results/m5/pytest_checkpoint1.txt` with exit code and elapsed time; run the frozen check. Commit the changed source and test files by specific paths, then push. Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 11.8, 1.7_

- [x] 5. Self-contained demo bundle (about 0.35 h)
  - [x] 5.1 Write the build script and build the bundle (about 0.15 h)
    - `src/opsmem/evaluation/demo_bundle.py` with `build` and `check` per the design (six names taken from `fixtures/m4/demo/scenarios.json`, only paths under `fixtures/m1/t4101` and `fixtures/m1/counterexamples/cx03|cx07`, refusal of `private` components, refusal to overwrite without `--allow-overwrite`, manifest with name, SHA-256, size and source path, LF, sorted keys, no timestamp or host name)
    - Run `build` once; record command, exit code, file list, sizes and the manifest SHA-256 in `results/m5/demo_bundle_build.txt`; run `check`; confirm that no file from `fixtures/m1/private`, no label file and no `cx02` file is in `fixtures/m5/demo_bundle`; do not touch `fixtures/m1`, `.gitignore` or `src/opsmem/{simulator,domain,fixtures}`
    - _Requirements: 13.1, 13.2, 13.6, 13.10_
  - [x] 5.2 Add the path mapping to the demo runner and the bundle verification (about 0.1 h)
    - `src/opsmem/gateway/demo.py`: optional keyword `path_map` in `_resolve`, `run_scenario` and `run_all` (default `None`, M4 behavior unchanged); `src/opsmem/cli/bundle.py` with `BUNDLE_DIR`, `PATH_MAP`, `load_manifest`, `check_entries` and `verify_bundle` (exit 3 on a mismatch or unlisted file, exit 4 on a missing file or manifest)
    - Run `tests/integration/test_m4_demo_scenarios.py` unchanged (must still pass on `fixtures/m1`)
    - _Requirements: 13.3, 13.4, 2.13, 3.4_
  - [x] 5.3 Write tests for the bundle (about 0.1 h)
    - `tests/unit/test_m5_demo_bundle_props.py` with **Property 13: Bundle verification detects every change** (Hypothesis, at least 100 examples) and the static tests (exactly the six manifest files, no `private` or `cx02` component, no private marker in names or content, files tracked by git when `git` is available)
    - `tests/integration/test_m5_demo_bundle.py`: bundle equals `fixtures/m1` sources and `demo_bundle check` reproduces the manifest (skip with reason `fixtures/m1 not present (clean clone)` when absent); `run_all` through the bundle equals `run_all` on `fixtures/m1` and the recorded M4 expectations (13 runs, 9 Scenarios; the expectation part runs without `fixtures/m1`)
    - **Validates: Requirements 13.2, 13.3, 13.5, 13.7**
    - _Requirements: 13.2, 13.3, 13.5, 13.7, 11.7_
- [x] 6. CLI framework (about 0.3 h)
  - [x] 6.1 Implement the package skeleton, entry point and shared code (about 0.2 h)
    - `src/opsmem/__main__.py`, `src/opsmem/cli/{__init__,main,common}.py` (`bundle.py` already exists from task 5.2) and one module per Subcommand (`cmd_demo`, `cmd_evaluate`, `cmd_check`, `cmd_inspect`, `cmd_seed`) that exposes `add_arguments(sub)` and `run(args) -> tuple[str, int]`; the five modules start with the argument definition and a `run` that raises `InputError("not implemented")` so that `main` is wired end to end and later tasks replace only the body
    - `common.py`: exit codes, error classes, `find_root`, `catalog_paths`, `missing_paths`, `require_files`, `dump_json`, `emit` (UTF-8 bytes with LF), `envelope`, import-time `find_forbidden` check of every fixed template; `main.py`: argparse subclass whose `error` raises `UsageError`, dispatch, exit-code mapping per the design
    - _Requirements: 1.1, 1.5, 1.6, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.8, 2.9, 2.10, 2.11, 8.3_
  - [x] 6.2 Write tests for the framework (about 0.1 h)
    - `tests/unit/test_m5_cli_common_props.py` with **Property 1: Private path guard**, **Property 3: JSON output is deterministic, ASCII and round-trips**, **Property 4: Missing prerequisites are reported exactly** (Hypothesis, at least 100 examples, `tmp_path` factories)
    - `tests/unit/test_m5_cli_exit_codes.py` with **Property 2: Exit code mapping** and example tests for exit codes 0, 2, 3, 4, 5 through `main(argv, stdout, stderr)`; `tests/unit/test_m5_cli_args.py` for argument handling and `--help`
    - **Validates: Requirements 1.5, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.4, 3.7**
    - _Requirements: 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.4, 11.1, 11.7_

- [x] 7. The `demo` subcommand (about 0.25 h)
  - [x] 7.1 Implement `cli/cmd_demo.py` (about 0.15 h)
    - Per the design: root discovery, `verify_bundle`, prerequisite check (after `PATH_MAP`) before any run, `run_all` and `run_scenario` called with `path_map=PATH_MAP`, scenario and revision selection, text blocks with the notice printed once and each run's rendered sections after it, summary table and `matching runs: a/b`, JSON body, exit 3 on any mismatch; statements printed verbatim
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.11, 3.12, 2.10, 2.11_
  - [x] 7.2 Write integration tests for `demo` (about 0.1 h)
    - `tests/integration/test_m5_cli_demo.py` per the Testing Strategy: 13 runs over 9 Scenarios all matching; `demo --json` byte-identical across two processes; selection options; unknown scenario exit 2; layout copy in `tmp_path` without `fixtures/m1` still exits 0; catalog copy with a missing file exits 4 and creates nothing; one changed byte in a bundle copy exits 3 (also for `seed`) with empty standard output; repository files unchanged
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.7, 3.9, 3.10, 3.11, 11.2, 11.3, 11.6_

- [x] 8. The `evaluate` subcommand (about 0.3 h)
  - [x] 8.1 Implement `cli/cmd_evaluate.py` (about 0.15 h)
    - `FIELD_TABLE_M3`, `FIELD_TABLE_M4`, `load_results(root)` with field validation, fixed sentences (official outcome and narrowed claim, four-state note, oracle-law limitation), exit 3 when a validity flag is false, `NA` for a zero denominator; reads only the two Committed_Results files with `json.load`
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.10, 4.11, 8.4_
  - [x] 8.2 Write tests for `evaluate` (about 0.15 h)
    - `tests/unit/test_m5_cli_evaluate_props.py` with **Property 5: Result rows show stored numbers and NA**, **Property 6: Malformed results are rejected without output**, **Property 7: No free text from results reaches the output**
    - `tests/integration/test_m5_cli_evaluate.py`: real committed results (NARROW, `809/931`, `128/204`, C-prime `0/2400`, M4 counts), text and JSON, hashes of all files under `results/` unchanged, no `opsmem.evaluation` module loaded in the process, malformed copy exits 4
    - **Validates: Requirements 4.1, 4.2, 4.5, 4.7, 4.9, 4.10, 8.2**
    - _Requirements: 4.1, 4.2, 4.5, 4.7, 4.9, 4.10, 11.2, 11.4, 11.7_

- [x] 9. The `seed`, `check` and `inspect` subcommands (about 0.6 h)
  - [x] 9.1 Implement `cli/cmd_seed.py` (about 0.15 h)
    - The four files of assumption A7 (two bundle files and the two contract fixtures), `verify_bundle`, prerequisite check, refusal of an existing path, load through the repository, `counts()` output, store closed on every path, no deletion
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.7_
  - [x] 9.2 Implement `cli/cmd_check.py` (about 0.15 h)
    - Read-only store, state file reading with `--index`, procedure version equality check, contract by revision, `Gateway.assess`, counts before and after, no `simulate_execution`, exit 3 on assessment error
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.8_
  - [x] 9.3 Implement `cli/cmd_inspect.py` (about 0.15 h)
    - Closure, reduced history statistics (no value lists), contract versions with `hash_verified` through `from_record`, unread per contract, stable ordering in a pure reducer function
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6_
  - [x] 9.4 Write tests for the store commands (about 0.15 h)
    - `tests/integration/test_m5_cli_store.py` and `tests/integration/test_m5_recheck_store.py` per the Testing Strategy: `seed` determinism and refusals, `check` equal to the `demo` assessment for the six runs, store counts unchanged, `inspect` content and `hash_verified`, tampered stored contract (`hash_verified` false, `check` exit 3, `simulate_execution` FAILED_CLOSED with `contract_integrity`), unknown procedure version exit 4
    - `tests/unit/test_m5_cli_inspect_props.py` with **Property 8: Inspect output is order independent**
    - **Validates: Requirements 5.7, 6.6, 7.2, 7.6, 9.9**
    - _Requirements: 5.5, 5.6, 5.7, 6.3, 6.4, 6.6, 7.2, 7.3, 7.5, 7.6, 7.7, 9.9, 11.2, 11.7_

- [x] 10. Isolation and claim tests (about 0.2 h)
  - [x] 10.1 Extend the static isolation tests to the CLI package (about 0.1 h)
    - `tests/unit/test_m5_cli_isolation.py`: scan `src/opsmem/cli` (and `src/opsmem/__main__.py`) for imports of `opsmem.evaluation`, `opsmem.simulator`, `opsmem.fixtures`, `opsmem.domain` and for the private markers of `test_m4_isolation.py` (copy the marker tuple; leave the M4 file unmodified); negative self-tests for each rule; assert that the real package is clean
    - _Requirements: 1.2, 1.3, 1.4, 11.5_
  - [x] 10.2 Write the claim and wording tests (about 0.1 h)
    - `tests/unit/test_m5_cli_claims.py`: source scan of `src/opsmem/cli` with `find_forbidden` and the owner's word regex; help text of every Subcommand; `tests/integration/test_m5_cli_claims.py`: text and JSON output of all five commands (default catalog, Demo_Store runs) pass the scan and start with the notice; ELIGIBLE outputs contain the separate-authorization sentence
    - _Requirements: 2.10, 8.1, 8.2, 8.3, 8.5, 8.6, 11.2, 11.5_

- [x] 11. Checkpoint 2 - Ensure all tests pass and commit the CLI (about 0.1 h of attention, 9 min background)
  - Run the full suite; save to `results/m5/pytest_checkpoint2.txt` with exit code and elapsed time; run the frozen check. Commit the CLI source and tests by specific paths, then push. Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 11.8, 1.7_

- [x] 12. Evidence runs (about 0.1 h)
  - Run each Subcommand once from a fresh shell with `$env:PYTHONPATH="src"` and save stdout, stderr, exit code and elapsed time under `results/m5/`: `python -m opsmem demo` (text), `demo --json` twice with a byte comparison (`fc /b` or SHA-256 of both), `evaluate` (text and `--json`), `seed --out <temp path outside the repository>`, `check` for the six demo runs against that store, `inspect --procedure-version t4101-procedure_1-v1`, and one usage error and one missing-prerequisite run (on a catalog copy) with their exit codes
  - Run the frozen-path check and `git status --short`; confirm that `results/m3` and `results/m4` are unchanged
  - Write `results/m5/EVIDENCE_INDEX.md`
  - _Requirements: 2.12, 3.9, 3.10, 12.1_

- [x] 13. Clean-clone acceptance check (about 0.15 h)
  - Commit and push the work so far by specific paths, then `git clone --branch feature/m5-cli <local repository path> <temp dir outside the repository>` (local path, no network). Confirm and record that the clone has no `fixtures/m1` directory. With the existing `.venv312` interpreter, `PYTHONPATH=<clone>\src` and the clone as working directory, run `python -m opsmem demo`, `demo --json`, `seed --out <temp>\store`, `check` for the six demo runs, and `inspect --procedure-version t4101-procedure_1-v1`; also run `python -m pytest tests/unit/test_m5_demo_bundle_props.py tests/integration/test_m5_demo_bundle.py tests/integration/test_m5_cli_demo.py -q` in the clone (the sources-equal test must skip with its stated reason)
  - Save commands, exit codes and outputs under `results/m5/clean_clone/` (redact the host name and temporary paths as `<redacted>`); expected result: `demo` exit 0 with 13 matching runs over 9 Scenarios, `seed`, `check` and `inspect` exit 0; report the committed bundle size in bytes (sum of `git cat-file -s` over `git ls-files fixtures/m5/demo_bundle`) and the manifest SHA-256 in `results/m5/clean_clone/bundle_size.txt`
  - If any step fails because a file was not committed or a path was absolute, fix it, recommit and rerun; record each failure as a deviation
  - _Requirements: 12.7, 13.4, 13.9, 3.4_
- [x] 14. Write the M5 report (about 0.25 h)
  - Write `docs/M5_REPORT.md` with the content of Requirement 12.3: status and advisory recommendation; environment; commands, exit codes and elapsed times; commits; files created or changed; test counts; demo result (13 runs, 9 Scenarios); the `evaluate` output; the Property 9 rewrite and its negative check; the Demo_Bundle (files, sizes, committed size, manifest hash) and the clean-clone result; the deferred review findings (4, 5, 6, 7, 8, 9, 12) as not addressed; deviations with date, reason and impact (the bundle copies of detector-visible `fixtures/m1` files, `scenarios.json` unchanged, the `path_map` option in `gateway/demo.py`); limitations (the bundle is a copy verified against `fixtures/m1` only where that directory exists, the oracle-law limitation of M4, synthetic evidence, Windows only, TEST mode only, no console script); wall-clock time against the 4.05 h estimate
  - Add one line to `docs/JOURNAL.md` (the ADR-009 and journal lines for the Owner decisions of 2026-12-07 were already added with this spec update); keep all wording inside the ADR-007 narrowed claim; do not edit PREREG, EXPERIMENT_PROTOCOL, M3 or M4 results
  - _Requirements: 12.3, 12.4, 12.6_

- [x] 15. Final checkpoint and independent review (about 0.3 h of attention, about 25 min waiting)
  - [x] 15.1 Run the final full suite
    - Run the full suite; save to `results/m5/pytest_final.txt` with exit code and elapsed time; run the frozen check; rerun the clean-clone check of task 13 on the final commit into `results/m5/clean_clone_final/`
    - _Requirements: 11.8, 1.7_
  - [x] 15.2 Run the Antigravity read-only review
    - Run `agy -p "<review prompt>" --mode plan --print-timeout 1500s --output-format json` on the `feature/m5-cli` diff against `dev`, with the prompt naming ADR-007, ADR-008, the requirements and the deferred-findings list; save the raw JSON locally (not committed if it contains host names), decode it and write `results/m5/review_agy.md` with findings and dispositions (host names redacted)
    - _Requirements: 12.2_
  - [x] 15.3 Apply review dispositions
    - Fix accepted findings that are small and inside M5 scope; rerun every affected test and, when production code changed, the full suite again into `results/m5/pytest_final_rerun.txt`; record every finding not addressed with a reason in the report; make no change to frozen files
    - _Requirements: 12.2, 12.3_

- [-] 16. Commit, push, open the pull request and stop (about 0.1 h)
  - Commit the report, journal line, evidence and review by specific paths (separate `git add`, `git commit`, `git push` commands); open the pull request `feature/m5-cli` to `dev` with `gh pr create` (body: summary, evidence index, test counts, deferred findings, open questions). Ensure all tests pass, ask the user if questions arise. Stop: the M5 gate and the M6 start belong to the Owner.
  - _Requirements: 12.4, 12.5_

## Notes

- Tests are mandatory in this plan (Requirement 11), so no sub-task carries the optional `*` marker.
- Each property test cites its property number from `design.md`, uses Hypothesis with at least 100 examples and one test per property. Relate-backed behavior is covered by example integration tests (subprocess where stated).
- Task 2.1 deliberately runs the new Property 9 against the unfixed gateway first, so that the added mutations show the fail-open path before it is closed.
- Time budget: the sum of task estimates is about 4.05 h of attention (0.1 + 0.55 + 0.3 + 0.1 + 0.35 + 0.3 + 0.25 + 0.3 + 0.6 + 0.2 + 0.1 + 0.1 + 0.15 + 0.25 + 0.3 + 0.1); background full-suite runs add no attention time. If the schedule slips, cut in this order: JSON `--json` flags are not cut; cut evidence-run extras (task 12 usage-error and missing-prerequisite runs are covered by tests), then trim Property 8 to an example test. Nothing is cut from tasks 2, 3, 5, 8 and 13.
- Requirement 1.7 and 1.8 (frozen paths and detector unchanged) are checked in tasks 1, 4, 11 and 15.
- The `demo` Subcommand and `seed` run on the committed Demo_Bundle and need no `fixtures/m1` (assumption A3, ADR-009). `fixtures/m4/demo/scenarios.json` keeps its `fixtures/m1/` paths; the runner maps them to the bundle. There is no open question to the Owner at this point.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1", "3.1", "3.2"] },
    { "id": 2, "tasks": ["2.2", "3.3"] },
    { "id": 3, "tasks": ["4"] },
    { "id": 4, "tasks": ["5.1"] },
    { "id": 5, "tasks": ["5.2"] },
    { "id": 6, "tasks": ["5.3", "6.1"] },
    { "id": 7, "tasks": ["6.2", "7.1", "8.1", "9.1", "9.2", "9.3"] },
    { "id": 8, "tasks": ["7.2", "8.2", "9.4"] },
    { "id": 9, "tasks": ["10.1", "10.2"] },
    { "id": 10, "tasks": ["11"] },
    { "id": 11, "tasks": ["12"] },
    { "id": 12, "tasks": ["13"] },
    { "id": 13, "tasks": ["14"] },
    { "id": 14, "tasks": ["15.1"] },
    { "id": 15, "tasks": ["15.2"] },
    { "id": 16, "tasks": ["15.3"] },
    { "id": 17, "tasks": ["16"] }
  ]
}
```