# M5 Antigravity read-only review (task 15.2)

- Branch `feature/m5-cli` vs `dev`, head `a09d624`.
- Tool: `agy -p ... --mode plan --print-timeout 1500s --output-format json`, headless, file reads only.
- Conversation id: `e179001f-31b6-430d-901b-a3858d670fc1` (status SUCCESS, no denied actions, about 7 minutes).
- An earlier attempt (conversation `5b239998-639b-4161-afb1-cf1395bb5fdb`) produced no output: agy tried a shell command, which headless mode denied. The prompt was then changed to forbid commands. `--dangerously-skip-permissions` was not used.
- Raw JSON, decoded review and brief are kept locally in `.review_tmp/` (gitignored, not committed).
- Reviewer verdict: **REQUEST CHANGES** (0 blockers, 3 major, 9 minor).
- Nothing was fixed in task 15.2. Task 15.3 applied the dispositions below (final dispositions in the last section).

## Reviewer checks reported clean

- `simulate_execution` recheck in `src/opsmem/gateway/assess.py`: no fail-open path found.
- `check` exit codes: 0 only when `assessment.error is None`, otherwise 3.
- Private or label leakage into `src/opsmem/cli` or the bundle: none found.
- Claim wording in CLI output and `docs/M5_REPORT.md`: within the ADR-007 narrowed claim.
- `evaluate`: reads committed results only and cannot re-run scoring.
- `tests/unit/test_m4_prop_execution.py`: not weakened against the M4 version (all original mutations and assertions preserved, 5 mutations added).
- Report numbers (test counts, hashes, sizes, 13/13 rows): match `results/m5/`.

## Findings

| # | Sev (agy) | Location | Finding | My verification | Proposed disposition |
|---|---|---|---|---|---|
| 1 | major | `src/opsmem/cli/bundle.py:30-47, 85-87` | Manifest `name` entries are not checked for `..`, rooted paths or a `private` component before `base / name` is read. | Real. `load_manifest` checks only that `name` is a string, and `read_bytes` joins it to `base` unguarded. Reachability is low because the manifest is committed, but Req 13.4 asks for resolution only inside the bundle. A `read_bytes` `OSError` is also uncaught (exit 5 instead of 4). | Fix in 15.3: call `check_relative(name)` on each entry in `load_manifest` (InputError, exit 4) and catch `OSError` in `read_bytes`. Add one test. |
| 2 | major | `src/opsmem/gateway/demo.py:54-68` | `_resolve` and `path_map` accept rooted (`/x`, `\x`) and drive-relative (`C:x`) paths on Windows. | Real. I ran `Path('/foo').is_absolute()` and `Path('C:foo').is_absolute()` in `.venv312`; both returned False, so the checks at lines 56 and 64 miss them. Catalog and map are committed constants, so exploitability is low. | Fix in 15.3: reject a path with a drive or root (`PureWindowsPath(...).drive`, `.root`, or a leading `/`) as `common.check_relative` already does. Keep M4 behavior otherwise. |
| 3 | major | `src/opsmem/cli/cmd_check.py:40-64`, `cmd_inspect.py:210-218` | `--state` and `--store` paths skip the `private` component refusal. | Real. `_read_state` and `_open_store` use `Path(path)` directly. Req 1.5 reads "no file whose path has a component named `private`", so the gap is literal. | Fix in 15.3: apply the same component check (case-insensitive) to `--state` and `--store` and raise InputError (exit 4). Add one test. |
| 4 | minor | `src/opsmem/cli/cmd_demo.py:87-106` | `load_catalog`, `run_all` and `run_scenario` errors (`DemoError`, `OSError`, `ValueError`) are not mapped to exit 4. | Real as read. Nothing in `run` wraps them, so they reach `main` as exit 5. Only reachable with a damaged catalog. | Fix in 15.3 if it stays small (wrap in InputError); otherwise defer. |
| 5 | minor | `cmd_check.py:76-87`, `cmd_inspect.py:212-218` | Inconsistent store error mapping. `check` does not catch `RepositoryError` from `counts` or the queries. `inspect` uses `exists()` instead of `is_dir()` and catches only `RepositoryError` when opening. | Real as read. `check` wraps the open in `except Exception`, but the queries at lines 77-80 are unwrapped. Corrupt or non-store directories can give exit 5 instead of 4. | Fix in 15.3 together with finding 4: align both commands (`is_dir`, catch `RepositoryError` around queries). |
| 6 | minor | `bundle.py:91-94` | A missing file (exit 4) masks a simultaneous hash mismatch (exit 3). | Real. `if missing` is raised before `if bad`. Tamper plus delete reports exit 4. | Fix in 15.3: raise IntegrityFailure first when `bad` is non-empty (one-line reorder). Fail-closed direction, so exit 3 is the safer report. |
| 7 | minor | `gateway/demo.py:60-67` | An empty or `.` `path_map` prefix matches every path. | Real. `Path('').parts` is `()` (checked), so the slice matches all paths. The only map is the committed constant. | Fix in 15.3: reject an empty or `.` prefix with DemoError. |
| 8 | minor | `contracts/evaluate.py:176` | `int * coef + float` can raise OverflowError before the finiteness check. | Real as an edge case. `2*10**308 + 1.5` raises OverflowError (I ran it). `Gateway.assess` already fails closed to REVIEW with an error, so it is not fail-open. Touches the contract evaluator, which M4 tests cover. | Defer with reason: fail-closed already, edge case needs a value near the float limit, and the change is in the contract evaluator. If the Owner wants it, a guard converting OverflowError to UNKNOWN/TYPE_MISMATCH is small. |
| 9 | minor | `cmd_check.py:1` | Stale stub docstring ("body is added by a later task"). | Real. Line 1 reads exactly that. | Fix in 15.3 (docstring only). |
| 10 | minor | `docs/M5_REPORT.md:131`, `tests/unit/test_m4_prop_execution.py:41-45` | The report says "each at least 100 examples" but `SETTINGS` has `max_examples=100` across all 13 mutations. `predicate_text` and `predicate_text_rehash` coincide for 1-predicate contracts. | Real for the wording. The 100 per mutation came from the one-off run in `results/m5/negative_check.txt`, not from the committed test. The identical-mutation remark was not checked in depth. | Fix in 15.3: reword the report to say 100 examples in total in the committed test and 100 per mutation in the one-off negative check. Do not change the test settings in 15.3 (no test weakening, and raising them is optional). |
| 11 | minor | `docs/M5_REPORT.md:3, 35, 65, 153`, `results/m5/EVIDENCE_INDEX.md` | Wrong section references (`section 8` should be 7, `section 9` should be 10) and stale state text from before 15.1 (`7e40ec5`, "clone check was not repeated"). | Real. The `check x7` content sits in section 7 (line 102), the bundle in section 10 (line 137). Line 3 and line 153 predate the `clean_clone_final/` rerun on `bc78bc5`. I did not verify the `EVIDENCE_INDEX.md` omission. | Fix in 15.3: correct the references and update the state text, and add `pytest_final.txt` and `clean_clone_final/` to the index if absent. These are documentation edits only. |
| 12 | minor | `tests/integration/test_m5_cli_store.py:33-36`, `test_m5_cli_claims_output.py:32-35` | These tests call `main(...)` in-process; Req 11.2 asks for subprocess tests. | Real. Both files call `main(list(argv), ...)`. `test_m5_cli_demo.py` uses subprocesses, and the evidence and clean-clone runs are separate processes. | Defer with reason: the behavior is covered by subprocess evidence runs, and Req 11.2 is already partly met. Adding subprocess variants is a new test, not a fix. The Owner can decide. |

## Summary of proposed 15.3 work

- Fix: findings 1, 2, 3 (major), 4, 5, 6, 7, 9, 10, 11. Each touches only `src/opsmem/cli`, `src/opsmem/gateway/demo.py`, tests added for the major ones, and M5 docs. None touches frozen paths, M3 or M4 results, or contract fixtures.
- Defer: finding 8 (contract evaluator, already fail-closed) and finding 12 (subprocess variants).
- Reject: none.
- Caveat for 15.3: finding 2 edits `gateway/demo.py`, which M4 tests cover. The change must keep M4 test results unchanged.

## Final dispositions (task 15.3)

Fix commit: `95a285c` (pushed to `feature/m5-cli`). Tests for findings 1 to 7 are in `tests/unit/test_m5_review_fixes.py` (34 tests, new file; no existing test was changed).

| # | Final disposition | What changed |
|---|---|---|
| 1 | Fixed in `95a285c` | `load_manifest` runs `check_relative` on every entry name (InputError, exit 4). `verify_bundle` maps an `OSError` on read to InputError (exit 4). |
| 2 | Fixed in `95a285c` | `gateway/demo.py` `_not_relative` checks Windows and POSIX readings: drive, root, absolute and `..`. Applied to catalog paths and `path_map` targets. M4 tests unchanged and passing. |
| 3 | Fixed in `95a285c` | New `common.check_user_path`: refuses an empty path and any `private` component (case-insensitive, either separator). Absolute user paths stay allowed, because requirement A5 only bars absolute paths in output and the store tests use temp directories outside the repository. Applied to `check --state`, `check --store` and `inspect --store`. |
| 4 | Fixed in `95a285c` | `cmd_demo.run` wraps catalog and runner work: `DemoError`, `OSError` and `ValueError` give InputError (exit 4). The message holds the `DemoError` text or only the exception type name, so no OS path is printed. `UsageError` (exit 2) and the exit 3 failures pass through. |
| 5 | Fixed in `95a285c` | `check` catches `RepositoryError` around the queries (exit 4). `check` and `inspect` both use `is_dir()`. |
| 6 | Fixed in `95a285c` | `verify_bundle` raises the hash mismatch or unlisted-file failure (exit 3) before the missing-file error (exit 4). The design text says only that a missing file gives exit 4 and a hash difference gives exit 3 and gives no precedence, so the fail-closed order was chosen. |
| 7 | Fixed in `95a285c` | An empty or `.` `path_map` prefix raises `DemoError` (a `ValueError`). All prefixes are checked before matching. |
| 8 | Deferred | Reason as proposed: `Gateway.assess` already fails closed (REVIEW with an error), the case needs a value near the float limit, and the change is in the M4 contract evaluator. |
| 9 | Fixed in `95a285c` | `cmd_check.py` docstring. |
| 10 | Fixed in `95a285c` | `docs/M5_REPORT.md` section 9: 100 examples in total in the committed test, 100 per mutation only in the one-off negative check; one-predicate note added. Test settings unchanged. |
| 11 | Fixed in `95a285c` and the following evidence commit | Section references corrected (7 and 10), stale state and clone text updated, `EVIDENCE_INDEX.md` lists `pytest_final_rerun.txt`, `frozen_check_rerun.txt` and `clean_clone_rerun/`. |
| 12 | Deferred | Reason as proposed: the behavior is covered by subprocess evidence runs and `test_m5_cli_demo.py`; subprocess variants of the two in-process files would be new tests. Owner decision. |
