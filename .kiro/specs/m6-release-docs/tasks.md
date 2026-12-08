# Implementation Plan: M6 Release Documents, Packaging and Video Script

## Overview

Python 3.12.10 in `.venv312`, `relate-db==1.5.0`, native Windows, branch `feature/m6-release` (created from `dev` at `27fd620`, the merge of PR #15). Authorized by ADR-010. The plan adds packaging first (small, verified at once), then the two scanners with their property tests, then the documents in the order README, install guide, validation guide, video script, submission text, then a checkpoint that runs every document scan and the full suite, then the recorded clean-install acceptance run, the report, the final suite, the Antigravity read-only review and the pull request to `dev`. Work stops after the pull request; the M6 gate, the video, the Devpost entry, the topic `relate` and any PR from `dev` into `main` belong to the Owner.

Estimated effort: about 3.0 focused hours (2.95 h, per-task estimates in the headings), against 5 h in `docs/ROADMAP.md`. The two full-suite runs (tasks 9 and 12.1, about 15 minutes each) run in the background while the next task is written. Schedule: code complete Thursday 2026-12-10, submission Friday 2026-12-11 9 PM ET (6 PM PST). Test sub-tasks are not marked optional because Requirement 10 makes them mandatory (same decision as M3, M4 and M5).

Rules that apply to every task (AGENTS.md, ADR-007, ADR-010):

- No change to the Frozen_Paths: `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`, `src/opsmem/evaluation/contract.py`, `src/opsmem/detector/rules.py`, `src/opsmem/detector/config.py`, `results/m3`, `results/m4`, `results/m5`, `fixtures/m4/contracts`, `fixtures/m5/demo_bundle`. `docs/M4_REPORT.md` and `docs/M5_REPORT.md` are not edited. No threshold change. No holdout scoring, no run of `python -m opsmem.evaluation score` or `m4_replay score`.
- Production-tree changes are limited to `pyproject.toml` and, only if the Packaging_Test proves it necessary, `src/opsmem/cli/main.py` (Requirement 1.2). `.gitignore` gets two lines (design D7).
- No new feature, no UI, no LLM, no paid service, no real infrastructure, no PyPI publishing. Network use is limited to pip downloads from PyPI during the Clean_Install_Check and the packaging check (free, allowed).
- All public wording stays inside the ADR-007 narrowed claim. The Public_Docs never contain the Forbidden_Wording, even in negation (assumption A13). Use "advisory", "no-harm states", "separate normal authorization".
- Report commands, exit codes, files, actual results, limitations and elapsed time. Raw outputs go to `results/m6/`. Run commands from the repository root with `$env:PYTHONPATH="src"` unless the task says otherwise, for example `.venv312\Scripts\python.exe -m pytest tests\unit -q`.
- Commit by specific paths only. Never `git add -A`. Never stage `.review_tmp`. Use separate single commands for `git add`, `git commit` and `git push`. Before each commit run `git grep -n -i -F -e (hostname)` over the staged paths; the value comes from the `hostname` command at run time and is never written into a file.
- Test files have unique basenames prefixed `test_m6_`.
- A defect found in M3, M4 or M5 evidence is recorded in the report, never fixed by editing results.

## Tasks

- [x] 1. Preflight and scaffolding (about 0.1 h)
  - Record the start time to `results/m6/start_time.txt`; record `git rev-parse HEAD`, branch, `git status --short` and `git log --oneline -3` to `results/m6/preflight.txt`; confirm branch `feature/m6-release` and the start commit `27fd620`
  - Record Python (`.venv312`), relate-db and platform versions to `results/m6/versions.txt`; run `py -0p` and record the installed interpreters (the default `python` is 3.15.1 and is not used)
  - Write the Frozen_Paths baseline check (`git diff --name-only 27fd620 HEAD -- <frozen paths>`) and its empty output to `results/m6/frozen_check.txt`
  - Read the key names of `results/m3/scores/gate.json` (`main.outcome`, `recall_num`, `recall_den`, `warn_num`, `warn_den`, `cm_harm_flags`, `h0_harm_flags`) and the replay fields of `results/m4/replay/scores.json`; write the exact key paths into `results/m6/preflight.txt` for task 3.1
  - Confirm `src/opsmem/__init__.py` exists, list non-Python files under `src/opsmem` (only `fixtures/schemas/*.json`), and confirm with `git grep` which modules import `jsonschema` (only `opsmem.fixtures`); record both in `results/m6/preflight.txt`
  - Record the Owner decisions of 2026-12-07 (second round) in ADR-010 and add the `LICENSE` file (standard MIT text, "Copyright (c) 2026 Pramodh Nanjayya"); the license field of `pyproject.toml` and the README license line are done in tasks 2.1 and 4
  - Run `gh repo view --json licenseInfo,repositoryTopics` and record the result (expected: no license, no topic; the Owner chose MIT on 2026-12-07 and the `LICENSE` file is added in this task); create `results/m6/`
  - _Requirements: 1.1, 1.3, 1.4_

- [x] 2. Packaging
  - [x] 2.1 Add the packaging tables and verify an editable install (about 0.15 h)
    - Edit `pyproject.toml` per the design (build system `setuptools>=77`, `[project]` with `license = "MIT"`, `license-files = ["LICENSE"]` and `requires-python = ">=3.12,<3.13"`, `dev` extra, script, setuptools tables); keep `[tool.pytest.ini_options]` byte-identical; add `*.egg-info/` and `build/` to `.gitignore`
    - Verify in a throwaway virtual environment outside the repository (`py -3.12 -m venv <tmp>\v`, `pip install -e . --no-deps`, `opsmem --help` exit 0, `python -m opsmem evaluate` exit 0 from a different directory); save the commands, exit codes and output to `results/m6/packaging_check.txt` (temporary paths redacted); delete the throwaway directory; confirm `git status` shows no `*.egg-info` and no `build`
    - If `main` fails as an entry point, apply the minimal fix in `src/opsmem/cli/main.py` and record it as a deviation (assumption A16)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.10, 2.12, 1.2_
  - [x] 2.2 Write the Packaging_Test (about 0.15 h)
    - `tests/unit/test_m6_packaging.py` with the seven example tests of the design (`test_project_table`, `test_pins_equal_requirements_dev`, `test_pytest_table_unchanged`, `test_entry_point_resolves`, `test_usage_error_exit_code`, `test_fixtures_not_package_data`, `test_license_file_and_field`), using `tomllib` and no network
    - Run it, and run `tests/unit/test_m5_*.py` and `tests/integration/test_m5_cli_demo.py` unmodified to confirm the packaging change does not break them
    - _Requirements: 2.7, 2.8, 2.9, 2.11, 2.12, 10.1, 10.5_

- [x] 3. Scanners and their tests
  - [x] 3.1 Claim scanner, property tests and document tests (about 0.15 h)
    - `tests/unit/test_m6_claim_scan.py`: `scan_text`, `scan_privacy`, the owner word regex and phrase tuple built from split strings as in `tests/unit/test_m4_render_claims.py`; the example tests of the design (`test_public_docs_exist`, `test_no_forbidden_wording`, `test_narrowed_claim_verbatim`, `test_required_phrases`, `test_license_referenced`, `test_privacy` with `hostname` read at run time, `test_results_numbers`, `test_evidence_excerpts_verbatim`); a negative self-test that a text with a forbidden phrase is reported; the document tests fail until the documents exist (expected, recorded in task 9)
    - **Property 1: Claim scan is deterministic and line-ending independent**
    - **Property 2: Claim scan detects every forbidden phrase and word**
    - **Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7, 8.8**
    - Run the scanner-only tests (`-k "property or self"`) and confirm they pass; each property test uses Hypothesis with at least 100 examples
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7, 8.8, 8.9, 10.2_
  - [x] 3.2 Command scanner, property tests and document tests (about 0.2 h)
    - `tests/unit/test_m6_command_scan.py`: `extract_commands`, `validate_command` and `OPTION_TABLE` built from `build_parser()` (never hand-written); fence conventions of design D5; pip line validation against `pyproject.toml`; document tests `test_commands_exist_in_cli` (README, INSTALL, HOW_TO_VALIDATE, VIDEO_SCRIPT) and `test_readme_and_script_have_commands`; a negative self-test with an unknown subcommand and an unknown option
    - **Property 3: Command extraction ignores prefix, prompt, line endings and trailing pipes**
    - **Property 4: Command validation agrees with the parser**
    - **Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8**
    - Run the scanner-only tests and confirm they pass; each property test uses Hypothesis with at least 100 examples
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7, 9.8, 10.2_

- [x] 4. Write the README (about 0.4 h)
  - Replace `README.md` with the outline of the design: advisory and not-certification statement, the narrowed claim verbatim, quick start (six commands or fewer, expected 13 runs over 9 scenarios, exit 0), the five commands with command line and an excerpt copied from `results/m5/evidence/` (each excerpt in a `text` fence, partial excerpts marked `<!-- excerpt: partial -->`), why Relate and storage, results summary with raw counts, limitations (ADR-010 item 2 list, M4 finding 8, the structural limitations of Requirement 3.8), how to validate, repository layout, AI-use and reuse disclosure, license line ("License: MIT, see LICENSE"; no pending-license wording), AI-use disclosure naming exactly Kiro, Codex and Antigravity, credits and the rules link with the 9 PM ET deadline
  - Preserve the material of assumption A8; do not name Claude or DeepSeek (assumption A10)
  - Run the README cases of the claim scan and command scan (`-k README`) and fix wording until they pass
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10, 3.11, 3.12, 3.13, 3.14, 3.15, 8.2, 8.3, 8.7, 8.8, 9.2, 9.7_

- [x] 5. Write the install guide (about 0.2 h)
  - Write `docs/INSTALL.md` per the design outline and Requirement 4: supported and tested versions, Windows PowerShell commands, Linux and WSL2 commands under `<!-- untested -->`, pins and the Hypothesis reason, decision D1 with `--root`, exit codes, the troubleshooting table (eight entries of Requirement 4.6), no-key statement; leave a heading "Recorded clean install" with the text "filled after the Clean_Install_Check" for task 11
  - Run the INSTALL cases of the claim scan and command scan and fix wording until they pass
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 8.2, 9.2, 9.8_

- [x] 6. Update the validation guide (about 0.15 h)
  - Edit `docs/HOW_TO_VALIDATE.md`: ADR range 001 to 010, pull requests up to #15, a new level for the M5 commands (`demo`, `evaluate`, `seed`, `inspect`, `check` with expected exit code and result), the test count and run time from `results/m5/pytest_final_rerun.txt` (1646 passed, 14 min 55 s; replaced in task 11 if a later run exists), keep every statement that is still true
  - Run the HOW_TO_VALIDATE case of the command scan
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

- [x] 7. Video script
  - [x] 7.1 Measure the demo commands (about 0.05 h)
    - From a seeded store in a temporary directory outside the repository, run the commands of the submission cut (`seed`, `inspect`, `check` with `unfamiliar_harm.json` for revisions 1 and 2, `demo --scenario safe_unfamiliarity`, `demo --scenario familiar_harm`, `evaluate`), record exit codes, elapsed times and output line counts to `results/m6/video_commands.txt` (temporary paths and host name redacted), and choose the `Select-Object -First N` or `-Last N` filters that show the relevant sections on one screen
    - _Requirements: 6.3, 6.9_
  - [x] 7.2 Write the script (about 0.15 h)
    - Write `docs/VIDEO_SCRIPT.md`: the Owner records and edits; the submission cut table of at most 120 seconds with start and end second, command, on-screen content and narration per scene (design table, at most 260 narration words); the familiar-harm limitation scene; the optional extended walkthrough of 3 to 5 minutes marked "not for the Devpost entry"; the pre-recording checklist of Requirement 6.6; screenshot suggestions
    - Run the VIDEO_SCRIPT cases of the claim scan and command scan
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 6.8, 6.9_
  - [x] 7.3 Test the timeline (about 0.05 h)
    - Add an example test to `tests/unit/test_m6_claim_scan.py`: parse the scene table of the submission cut, assert that scenes are contiguous (each start equals the previous end), the last end is at most 120, and the narration word count of the cut is at most 260
    - _Requirements: 6.1, 6.2_

- [x] 8. Write the submission text (about 0.15 h)
  - Write `docs/SUBMISSION.md` per Requirement 7: title, description of at most 120 words (word count checked by hand and by a one-line command recorded in `results/m6/video_commands.txt`), long description, links, Relate capabilities, third-party tools, AI tools (assumption A10), reuse statement, narrowed claim and short limitations, the Owner action checklist with the rule source of each item (topic `relate`, video of at most 2 minutes, 9 PM ET deadline; no license decision, the license is MIT in `LICENSE`); no statement of demand, adoption, real-system validity or prizes
  - Run the SUBMISSION cases of the claim scan
  - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 8.2_

- [-] 9. Checkpoint 1 - Ensure all tests pass and commit the documents (about 0.1 h of attention, 15 min background)
  - Run the three M6 test files and fix any failure; run the full suite (`python -m pytest tests -q`) in the background; save to `results/m6/pytest_checkpoint1.txt` with exit code and elapsed time; run the frozen check into `results/m6/frozen_check_cp1.txt`
  - Commit by specific paths (`README.md`, `docs/INSTALL.md`, `docs/HOW_TO_VALIDATE.md`, `docs/VIDEO_SCRIPT.md`, `docs/SUBMISSION.md`, `pyproject.toml`, `.gitignore`, the three test files, `results/m6/*.txt`) after the hostname grep, then push (separate commands). Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 10.3, 10.4, 1.1, 1.6_

- [ ] 10. Clean-install acceptance run (about 0.25 h)
  - Follow the Clean_Install_Check procedure of the design on the pushed branch: local clone outside the repository, no `fixtures/m1` in the clone, fresh `py -3.12` virtual environment, phase 1 (`pip install -e .`, demo in the clone and from another directory, `demo --json`, the `opsmem` console script, a usage error, `evaluate`, `seed`, `inspect`, `check`) and phase 2 (`pip install -e ".[dev]"`, the six test files of Requirement 11.4)
  - Save `run.ps1`, every command output, exit code and elapsed time, both `pip freeze` files, `pip --version` and `python --version` under `results/m6/clean_install/` with the host name and temporary paths redacted; the expected result is demo exit 0 with 13 matching runs over 9 scenarios, usage error exit 2, byte-identical demo text from two working directories, and the tests passing
  - If a step fails because of a missing file or a wrong instruction, fix it, recommit, push and rerun the whole check; record each failure as a deviation
  - Application Control check (Owner decision 6): in the fresh venv confirm that `pip install -e .` and `pip install -e ".[dev]"` install only wheels that Windows Application Control allows, import every dependency (`relate_db`, `pytest`, `hypothesis`, `jsonschema`, `attrs`, `referencing`, `rpds`, `opsmem`), list the `.pyd` and `.dll` files in `site-packages`, and record whether any native extension was blocked (the Hypothesis pin 6.155.7 exists because the native `.pyd` of 6.170.28 was blocked); save `results/m6/clean_install/application_control.txt` and carry the result into the report
  - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7, 11.8, 11.9, 2.9_

- [ ] 11. Record the install result and write the report (about 0.25 h)
  - Fill the "Recorded clean install" section of `docs/INSTALL.md` with the versions from the `pip freeze` file, the exit codes, the Application Control result and the date; update the test count in `docs/HOW_TO_VALIDATE.md` if the checkpoint count differs
  - Write `docs/M6_REPORT.md` with the content of Requirement 12.1 (status and advisory recommendation; environment; commands, exit codes and elapsed times; commits; files created or changed; test counts; Clean_Install_Check result; packaging decision D1; the video-length decision and the `familiar_harm` command decision; deviations; limitations; the open Owner actions: topic `relate`, video recording, Devpost entry, PR from `dev` into `main`; wall-clock time against the 3.0 h estimate)
  - Add one line to `docs/JOURNAL.md` for the report; keep all wording inside the ADR-007 narrowed claim; do not edit PREREG, EXPERIMENT_PROTOCOL, M3, M4 or M5 files or results
  - _Requirements: 4.9, 5.3, 12.1, 12.4, 12.6_

- [ ] 12. Final checkpoint and independent review
  - [ ] 12.1 Run the final full suite (about 0.05 h of attention, 15 min background)
    - Run the full suite; save to `results/m6/pytest_final.txt` with exit code and elapsed time (expected: 1646 plus the new M6 tests, no failure, skips with reasons); run the frozen check into `results/m6/frozen_check_final.txt`
    - _Requirements: 10.3, 10.4, 1.1_
  - [ ] 12.2 Run the Antigravity read-only review (about 0.1 h of attention, 10 min waiting)
    - Run `agy -p "<review prompt>" --mode plan --print-timeout 1500s --output-format json` on the `feature/m6-release` diff against `dev`; the prompt names ADR-007, ADR-010, the requirements, the frozen paths, the deferred-findings list and the official rules, asks for claim drift, wrong commands, wrong numbers, install-guide gaps and packaging defects, and states that the reviewer may read files only and must not run any shell command
    - Keep the raw JSON locally under `.review_tmp/` (not committed); write `results/m6/review_agy.md` with conversation id, verdict, findings and proposed dispositions (host name redacted)
    - _Requirements: 12.2, 12.3_
  - [ ] 12.3 Apply review dispositions (about 0.15 h)
    - Fix accepted findings that are small and inside M6 scope; rerun every affected test and, when a document, `pyproject.toml` or production code changed, the full suite again into `results/m6/pytest_final_rerun.txt`; rerun the Clean_Install_Check into `results/m6/clean_install_final/` if `pyproject.toml` or an install instruction changed; record every finding not addressed with a reason in the report and in `results/m6/review_agy.md`; no change to frozen files
    - _Requirements: 12.2, 12.3_

- [ ] 13. Commit, push, open the pull request and stop (about 0.05 h)
  - Commit the report, journal line, evidence and review by specific paths (separate `git add`, `git commit`, `git push` commands); open the pull request `feature/m6-release` to `dev` with `gh pr create` (body: summary, evidence index, test counts, deferred findings, open Owner actions and questions); do NOT open a pull request from `dev` into `main`. Ensure all tests pass, ask the user if questions arise. Stop: the M6 gate, the video, the submission and the `dev` into `main` decision belong to the Owner.
  - _Requirements: 12.5, 12.6, 12.7_

## Notes

- Tests are mandatory in this plan (Requirement 10), so no sub-task carries the optional `*` marker.
- Each property test cites its property number from `design.md`, uses Hypothesis with at least 100 examples and one test per property. Packaging, numbers, excerpts and install are example tests or a recorded run (design D6, D8).
- The document tests of tasks 3.1 and 3.2 are written before the documents and fail until the documents exist; the scanner-only tests pass at once. Tasks 4 to 8 turn the document tests green one document at a time.
- Time budget: the sum of task estimates is 2.95 h of attention (0.1 + 0.3 + 0.35 + 0.4 + 0.2 + 0.15 + 0.25 + 0.15 + 0.1 + 0.25 + 0.25 + 0.3 + 0.05); background full-suite runs add no attention time. If the schedule slips, cut in this order: the extended walkthrough of the video script, the screenshot suggestions, then the Linux and WSL2 command blocks (they are untested anyway). Nothing is cut from tasks 2, 3, 4, 5, 9 and 10.
- Decisions that the Owner may overturn: video length (Q1), the topic `relate` (Owner action). The license (MIT), the AI tools named (Kiro, Codex and Antigravity), the listing of M4 finding 8, the `requires-python` range (3.12 only) and the video length were decided by the Owner on 2026-12-07 (ADR-010, "Owner answers").
- Requirement 1.1 (frozen paths unchanged) is checked in tasks 1, 9 and 12.1.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1", "3.1", "3.2"] },
    { "id": 2, "tasks": ["2.2", "4", "5", "6", "7.1", "8"] },
    { "id": 3, "tasks": ["7.2"] },
    { "id": 4, "tasks": ["7.3"] },
    { "id": 5, "tasks": ["9"] },
    { "id": 6, "tasks": ["10"] },
    { "id": 7, "tasks": ["11"] },
    { "id": 8, "tasks": ["12.1"] },
    { "id": 9, "tasks": ["12.2"] },
    { "id": 10, "tasks": ["12.3"] },
    { "id": 11, "tasks": ["13"] }
  ]
}
```
