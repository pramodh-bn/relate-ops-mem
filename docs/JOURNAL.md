# Journal

## Session entry: M1 simulator and fixtures, paused for machine restart

Spec: `.kiro/specs/m1-simulator-fixtures`. Branch: `feature/m1-simulator-fixtures`. Last commit: `7abfa7b`. Nothing from this session is committed.
Python: use `.venv312\Scripts\python.exe`. The default `python` on PATH is 3.15.1 and is wrong.

### Completed this session
- 9.1 Fixture_Manifest (`manifest.py`) audited. `SOURCE_MODULES_HASHED` made explicit.
- 9.2 generate/verify CLI (`cli.py`, `__main__.py`) finished. It covers the temp-directory swap, schema and hash checks, `FROZEN` marker refusal, `--allow-overwrite-frozen`, and `--demo`.
- 9.3 `tests/unit/test_detector_isolation.py` and `tests/unit/test_leakage.py` (30 tests).
- 9.4 `tests/integration/test_pipeline.py` (11 tests, about 6.5 minutes, two full generations).
- Task 10 checkpoint passed: 686 passed, exit 0.
- Parent task 9 is complete.

### In progress: task 11.0 (draft `docs/PREREG.md`, status DRAFT)
The Owner approved a pre-step: neutralise detector-visible names that reveal corruption. A sub-agent run for 11.0 was cancelled mid-flight, and the working tree holds its partial results. Observed state on disk, not re-verified by a fresh run:
- `topology_corrupted.json` / `-topology-corrupted` no longer appear anywhere in `src`, `tests` or `docs`.
- `corruption.py` now has `VIEW_FILES`, `VIEW_FIXTURE_SUFFIXES` and `view_assignment()`. Detector-visible names are `topology_view_1.json` / `topology_view_2.json`, with fixture_id suffixes `-topology-view-1` / `-topology-view-2`. The clean variant's slot is set by Topology seed parity (even: view 1, odd: view 2). The assignment is recorded only in the private corruption spec (`clean_view_file`, `corrupted_view_file`).
- `design.md` was updated for the new names. The corruption and manifest schemas were edited.
- `docs/PREREG.md` was edited (+235 lines). It is unknown whether it is complete.
- `results_full_tmp.txt` in the repo root is a stray test log ("690 passed in 3802 s"). It looks like the sub-agent's full-suite run after the rename. Delete it or keep it out of commits.

### To do on resume
1. Run `git status` and `git diff` to review the partial work. Check `test_leakage.py` for the new check that no detector-visible name or fixture_id contains "corrupt".
2. Review `docs/PREREG.md` against Requirement 9 (items listed in task 11.0). It must stay DRAFT with the freeze checklist unchecked. Redo the missing items. Take values from the code and report any spec/code mismatches. Do not touch `docs/EXPERIMENT_PROTOCOL.md`.
3. Run the full suite. Expect about 690 tests passing; it takes 5 to 60 minutes depending on machine load.
4. Mark 11.0 complete, then run 11.1 (full generation into `fixtures/m1`, `verify`, pytest, raw outputs to `results/m1/`) and 11.2 (export the manifest, demo fixture, regeneration check).
5. Ask the Owner before committing. Generate the final fixtures from a committed, clean tree so the manifest's `input_tree_dirty` is false. After 11.0, do not change `PREREG.md`, `EXPERIMENT_PROTOCOL.md`, sources or schemas before 11.1 completes.
6. Then do task 12: `PREREG` hash check, review checklist and bundle, `docs/M1_REPORT.md`, and stop for the Owner.

### Notes
- Task statuses are in `tasks.md` and `tasks.meta.json`. 11.0 is marked in_progress, and 1 to 10 are complete.
- Optional task 9.5 (extra Hypothesis properties) is not done.
- The `verify` command reports unrelated files in a target directory as `extra`.
- Approvals: `~/.kiro/settings/permissions.yaml` now exists. The earlier sub-agent cancellations were probably unanswered approval prompts.

## Session entry: task 11.0 resumed

- Rename verified. `corruption.py` (`VIEW_FILES`, `VIEW_FIXTURE_SUFFIXES`, `view_assignment`), `cli.py`, `test_leakage.py` and `design.md` all use `topology_view_1/2.json`. No `topology_corrupted` / `topology-corrupted` remains in `src`, `tests`, `docs` or `.kiro`. `test_leakage.py::test_detector_visible_names_and_fixture_ids_do_not_reveal_corruption` already checks that no detector-visible name or fixture_id contains "corrupt".
- `docs/PREREG.md` reviewed against the Requirement 9 items in task 11.0. Values match the code (stream offsets, mask rate 0.10, corruption rounding, H0 n > 0 coverage). Two items added to Known deviations: the counterexamples still use the key `topology.json`, and the H0 coverage definition changed. Status stays DRAFT, the checklist is unchecked, and the Codex review is stated as not performed.
- Deleted `results_full_tmp.txt`. It was a pytest -q log ending "690 passed in 3802.55s (1:03:22)".
- Full suite (`results/m1/pytest_task11_0.txt`): 690 collected, 646 passed, 44 errors, EXIT_CODE=1. Every error is a fixture-setup `PermissionError: [WinError 5]` when pytest creates its `tmp_path` base directory under the Kiro OS sandbox. No test failed on an assertion. The errors are in test_pipeline (11), test_canonical_json (12), test_detector_isolation (5), test_import_isolation (1) and test_leakage (15). Integration tests therefore did not run. The suite has to be rerun outside the sandbox before 11.0 can be marked complete.
- Leftover: `.tmp_pytest/` in the repo root, created by a workaround attempt. The sandbox denied deleting it. It is not tracked by git, but delete it by hand.

## Session entry: task 11.1 blocked (generation refused)

- HEAD 2648de3. `python -m opsmem.fixtures generate --out fixtures/m1` exited 2: "REFUSED: target fixtures/m1 is not empty and holds no fixture manifest". The target holds only an empty, git-ignored `fixtures/m1/private/` directory.
- The sandbox denied `Remove-Item` on that directory (Access is denied). I did not work around it. Verify, pytest and the manifest checks were not run. Raw output: `results/m1/generate_output_blocked_attempt.txt` (renamed so the real 11.1 run cannot overwrite it).
- Owner action: delete the empty `fixtures/m1` directory in a native terminal, then rerun 11.1. Consider whether `generate` should accept a target that contains only empty directories (a code change, not made here).
## Session entry: task 11.1 results (sandbox off)
- Branch feature/m1-simulator-fixtures, input commit c35cbcd0db90b4c4d14a4596ecbde5c03e6ff8af, `input_tree_dirty` false. Generate (135 files, 29,443,920 bytes, 405 s wall; manifest runtime 223.2 s) and verify exit 0: `results/m1/generate_output.txt`, `generate_head.txt`, `verify_output.txt`.
- Manifest: 12 topologies (4101 to 4112), 30 successes per procedure per topology, no shortfall flags. Evaluation states 200 per topology, 2400 total. Attempts per topology: procedure_1 34 to 44, procedure_2 272 to 458. The manifest records failure counts per procedure but not by outcome.
- Corruption achieved: removal rate 0.25 to 0.40, addition rate 0.0 to 0.20 (topologies 4107, 4108, 4112 had zero additions).
- Full suite `python -m pytest tests/ -q`: 690 passed, 0 failed, 0 errors, 765.05 s (0:12:45). Raw output: `results/m1/pytest_output.txt`. The exit code file records 0 as inferred, because the process handle was not kept; the output shows no failures or errors.
- `fixtures/m1/` is git-ignored (.gitignore line 5). The manifest hashes only src simulator/fixtures dirs, schemas, docs/PREREG.md and docs/EXPERIMENT_PROTOCOL.md, so the uncommitted DECISION_RECORD.md and tasks edits do not affect it.
- Nothing committed or pushed.

## 2026-12-06 M1 task 11.2: manifest export, demo fixture, regeneration check
Exported reproducible manifest to results/m1/manifest_reproducible.json. Generated and verified fixtures/m1_demo (8 files, 1 topology, no private/; exit 0 both). Full regeneration into a temp directory matched fixtures/m1 on all reproducible fields and all 134 file hashes except input_commit (c35cbcd vs f771131, identical src tree). fixtures/m1 is git-ignored; fixtures/m1_demo and results/m1 are not. Nothing committed.

- M1 task 12.1: PREREG confirmed DRAFT (checklist 0/7 checked); prereg_hash, protocol_hash and 25 source hashes match current files in both manifests; evidence in results/m1/prereg_hash_check.txt.
## 2026-12-06 M1 task 12.2: Created docs/M1_REVIEW_CHECKLIST.md and results/m1/review_bundle/ (25 files with SHA-256, Codex prompt) for the independent read-only review; review status NOT PERFORMED, no findings written, nothing committed.
## 2026-12-06 M1 task 12.3: Wrote docs/M1_REPORT.md from results/m1 evidence (CONDITIONAL GO for M2; Codex review NOT PERFORMED, PREREG still DRAFT, wall-clock span about 60 h vs four-hour timebox, focused time not measured); nothing committed.
## 2026-12-07 M2 task 11.3: Wrote docs/M2_REPORT.md from results/m2 evidence (931 passed, 0 failed, 0 skipped; C-prime 24/24; all counterexample expectations met incl. mixed_regime FAMILIAR on 15/15 with Oracle OVERLOAD; holdout statuses recorded not tuned, holdout label read in evaluation-side test flagged for owner; deviations D1-D5 exploratory; advisory GO, M3 gate is the owner's; about 1 h 11 min wall-clock vs 5 h estimate); no src, tests or frozen docs changed; nothing committed or pushed.
## 2026-12-07 M3 tasks 12.1 and 12.2: Wrote docs/M3_REPORT.md and results/m3/EVIDENCE_INDEX.md from results/m3 evidence (official gate main = NARROW, safe drift warning 128/204 > 50%; recall 809/931; C_matched 809 vs H0 604 harm flags, cross-tab 575/234/29/93; corrupt NARROW, sparse STOP; C-prime 0/2400 mismatches; predictions 5e63449 before the single score run; deviations D1-D7 and limitations exploratory; advisory proceed to M4 with narrowed claim, M3 result gate is the owner's; about 1 h 23 min wall-clock to score run vs 5 h estimate); no src, tests, predictions or scores changed; nothing committed or pushed.
## 2026-12-07 M4 task 14: Wrote docs/M4_REPORT.md and results/m4/EVIDENCE_INDEX.md from results/m4 evidence (1462 passed, exit 0; Base_Contract parity 0 mismatches on 2400 states; contracts r1/r2 committed 8bedcf5 and predictions d8ac803 before the single score run; holdout replay on 4 states: r1 rejected harmful 0/2, remaining misses 2/2, unflagged misses 0/2; r2 rejected harmful 2/2, permitted safe 2/2, unnecessary blocks 0/2; 9 demo scenarios / 13 runs matched; familiar_harm ELIGIBLE under r1 stated as limitation; predicate encodes oracle law, id binding via private id map; deviations D-M4-1 to D-M4-4 plus 3 minor; advisory proceed to M5, M4 gate is the owner's; about 1 h 11 min wall-clock to score run vs 4.2 h estimate); no src, tests, fixtures or frozen files changed.
## 2026-12-07 M5 start: Recorded ADR-008 (owner: M4 gate accepted, PR #14 merged as cfbdb49; Antigravity finding on simulate_execution hash recheck to be fixed in M5 with rewritten Property 9 fakes; M5 authorized). Created branch feature/m5-cli from dev and wrote the M5 spec under .kiro/specs/m5-cli-demo/ (requirements, design, tasks); no code written; nothing run.
## 2026-12-07 M5 spec update: Recorded ADR-009 (owner: demo runs out of the box on a clean clone via a committed hash-verified detector-visible bundle fixtures/m5/demo_bundle, 6 files / 283,668 bytes copied from fixtures/m1, no private or cx02 data, fixtures/m1 and .gitignore unchanged; "no-harm states" wording and contract_integrity name approved); committed M4 leftovers as 91bba14; updated .kiro/specs/m5-cli-demo (requirements 13, tasks 5 and 13 added, estimate 4.05 h); no code written, nothing run.
## 2026-12-08 M5 task 14: Wrote docs/M5_REPORT.md from results/m5 evidence (checkpoint 2: 1611 passed, 1 skipped, exit 0; demo 13/13 runs over 9 Scenarios matched, demo --json byte-identical across runs; evaluate prints M3 gate NARROW, recall 809/931, M4 replay r2 rejected harmful 2/2; Property 9 rewritten, 5 added mutations fail on cfbdb49 and pass on the fix; Demo_Bundle 7 files / 285,130 bytes, manifest e08a40e3...05ba; clean clone demo 13/13 exit 0, 21 passed 3 skipped; M4 review findings 4, 5, 6, 7, 8, 9, 12 not addressed; deviations D-M5-1 to D-M5-9; advisory recommendation, M5 gate is the owner's; about 1 h 17 min wall-clock vs 4.05 h estimate); final suite and Antigravity review pending task 15; no frozen file changed.
## 2026-12-07 M6 start: Recorded ADR-010 (owner: M5 gate accepted, PR #15 merged as 27fd620 and verified with gh; M5 findings 8 and 12 and M4 findings 4, 5, 6, 7, 9, 12 stay deferred as documented limitations, M4 finding 8 also still open; M6 GO for README, install guide, packaging, video script within the ADR-007 claim); fast-forwarded dev to 27fd620, created branch feature/m6-release and wrote the M6 spec under .kiro/specs/m6-release-docs/ (requirements, design, tasks, about 3 h); no code written; nothing run; official rules checked: video up to 2 minutes, topic relate required, AI use disclosure required.
## 2026-12-07 M6 task 1: Preflight on feature/m6-release at 97ce72f (frozen paths vs 27fd620 unchanged, versions and py -0p recorded under results/m6; gh repo view shows no license and no topic); recorded the owner answers in ADR-010 item 4 (video 2 min plus optional extended cut, MIT license with LICENSE file, topic relate by owner, AI disclosure Kiro/Codex/Antigravity, M4 finding 8 listed as limitation, Python 3.12 only, stash dropped); added LICENSE; updated the M6 spec (license field, Application Control check in the clean install); no production code changed.
## 2026-12-08 M6 task 11: Recorded the clean install in docs/INSTALL.md (2026-12-08, Python 3.12.10, demo 13/13 exit 0, demo --json hash dbed3364...3852, usage error exit 2, 60 passed 3 skipped; Application Control: no block, relate native .pyd and rpds .pyd loaded, hypothesis 6.155.7 has no .pyd) and the test count 1704 (results/m6/pytest_checkpoint1.txt) in README and HOW_TO_VALIDATE; corrected the module name relate (not relate_db) in the M6 spec; wrote docs/M6_REPORT.md (status, evidence, deviations, limitations, open Owner actions); final suite, Antigravity review and PR pending tasks 12 and 13; no frozen file changed.
