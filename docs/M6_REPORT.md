# M6 report: release documents, packaging and video script

OpsMem is advisory procedure-specific familiarity computed from connected history in a Relate graph. It is not safety certification and not authorization. The evaluation behind it is synthetic. The claim that stands is the narrowed claim of ADR-007; nothing in M6 widens it.

## 1. Status and recommendation

Status at this report (task 12.1 of 13): packaging, the two scanners, README, install guide, validation guide, video script, submission text, checkpoint 1, the clean-install acceptance run and the final full suite are done and committed on `feature/m6-release`. Still to do: the Antigravity read-only review and its dispositions (12.2, 12.3), and the pull request into `dev` (13). Those results are not in this version of the report and will be added to `results/m6/` and the pull request body.

Advisory recommendation: the evidence so far supports accepting M6 once the review and the pull request (tasks 12.2 to 13) are complete. The clean install worked on a fresh clone and a fresh Python 3.12.10 environment with exit codes as expected, 13 of 13 demo runs matched, and no Frozen_Path changed. This is advisory. The M6 gate belongs to the Owner.

## 2. Environment

- Native Windows 11 (`Windows-11-10.0.26300-SP0`), PowerShell 5.1. Linux and WSL2 were not run.
- Python 3.12.10 in `.venv312` (`results/m6/versions.txt`); `py -3.12` for the clean install. The system default `python` is 3.15.1 and is unsupported.
- `relate-db==1.5.0`, `pytest==9.2.0`, `hypothesis==6.155.7`, `jsonschema==4.26.0`; pip 25.0.1 in the fresh environments.
- Branch `feature/m6-release`, created from `dev` at `27fd620` (merge of PR #15). Authorization: ADR-010. Windows Application Control was active.
- Mode: TEST only. No key, account, network at run time, hardware, LLM or paid service.

## 3. Commands, exit codes and elapsed times

| Step | Command (summary) | Exit | Elapsed | Raw file |
|---|---|---|---|---|
| Preflight, versions, frozen baseline | `git`, `py -0p`, `gh repo view` | 0 | short | `results/m6/preflight.txt`, `versions.txt`, `frozen_check.txt` |
| Packaging check (task 2.1) | `py -3.12 -m venv`, `pip install -e . --no-deps` then `pip install relate-db==1.5.0`, `opsmem --help`, `python -m opsmem evaluate` from another directory, `opsmem demo --nope` | venv 0; run 1 `--help` and `evaluate` 1 (relate-db missing, see deviation 6); run 2 all 0, usage error 2 | venv about 70 s; each command about 1 s or less | `results/m6/packaging_check.txt` |
| Submission-cut demo commands (task 7.1) | `seed`, `inspect`, `check` r1 and r2, `demo --scenario safe_unfamiliarity`, `demo --scenario familiar_harm`, `evaluate` | 0 for all seven | 2.13, 2.08, 1.05, 1.04, 2.09, 4.30, 1.08 s | `results/m6/video_commands.txt` |
| Checkpoint 1 full suite (task 9) | `python -m pytest tests -q` | 0 | 770.45 s by pytest (0:12:50); 00:12:52 wall | `results/m6/pytest_checkpoint1.txt` |
| Frozen check at checkpoint 1 | `git diff --name-only 27fd620 HEAD -- <frozen paths>` | 0, empty output | short | `results/m6/frozen_check_cp1.txt` |
| Clean install (task 10) | 25 steps, see section 7 | 24 steps 0, one expected 2 | `pip install -e .` 13.02 s; demo 3.98 to 4.50 s; `pip install -e ".[dev]"` 22.21 s; pytest 75.37 s | `results/m6/clean_install/steps_summary.txt` |
| M6 scan and packaging tests, rerun for this task | `python -m pytest tests/unit/test_m6_*.py -q` | 0 | 6.10 s | this report, section 6 |

## 4. Commits

`git log --oneline 27fd620..HEAD` at the start of task 11:

```text
34e9816 M6 task 10: clean-install acceptance run
9d47f9b M6 task 10: start (kiro status)
368fa96 M6 task 9: checkpoint 1, release documents, packaging and scans
0dbe23d Merge remote-tracking branch 'origin/dev' into feature/m6-release
5ee5df0 Merge pull request #16 from pramodh-bn/fix/codex-review
1f820be Codex review follow-up: Req 2.5 narrow exception, exit-5 prints type only
ab61cd4 Codex review fixes: simulate_execution re-assess, evaluate consistency, seed error text, dynamic-import guard
ba7cd2a M6 task 1: preflight, MIT license, owner answers
97ce72f M6 spec: requirements, design, tasks; ADR-010 (M5 gate, deferred findings, M6 GO) and journal line
```

The task 11 commit ("M6 task 11: install record and M6 report") follows and is listed in the pull request.

## 5. Files created or changed

Compared with `27fd620` (`git diff --name-status 27fd620 HEAD`, excluding `.kiro` and the clean-install evidence):

- Created: `LICENSE` (MIT), `docs/INSTALL.md`, `docs/SUBMISSION.md`, `docs/VIDEO_SCRIPT.md`, `tests/unit/test_m6_packaging.py`, `tests/unit/test_m6_claim_scan.py`, `tests/unit/test_m6_command_scan.py`, the `results/m6/` evidence files, and (from the Codex review, PR #16) `results/codex_review/` and three `tests/*/test_codexfix_*.py` files.
- Changed: `README.md`, `docs/HOW_TO_VALIDATE.md`, `docs/JOURNAL.md`, `docs/DECISION_RECORD.md` (ADR-010), `pyproject.toml` (packaging tables), `.gitignore` (`*.egg-info/`, `build/`).
- Production code: only through PR #16 (Codex review, section 9): `src/opsmem/cli/cmd_evaluate.py`, `cmd_seed.py`, `main.py`, `src/opsmem/gateway/assess.py`. M6 itself changed no file under `src/`.
- Task 11 changes: `docs/INSTALL.md` (Recorded clean install section, test count in the troubleshooting table), `docs/HOW_TO_VALIDATE.md` and `README.md` (test count 1665 to 1704, now citing `results/m6/pytest_checkpoint1.txt`), `docs/M6_REPORT.md`, `docs/JOURNAL.md`, and the M6 spec files (relate wording, below).
- Not edited: `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `docs/M4_REPORT.md`, `docs/M5_REPORT.md`, any file under `results/m3`, `results/m4`, `results/m5`, `fixtures/m1`, `fixtures/m4/contracts`, `fixtures/m5/demo_bundle`, `src/opsmem/{simulator,domain,fixtures}`. The frozen check at checkpoint 1 is empty.

## 6. Test counts

| Suite | Result | Source |
|---|---|---|
| Packaging tests (`test_m6_packaging.py`) | 7 passed | rerun in this task |
| M6 claim scan tests (`test_m6_claim_scan.py`) | 20 passed | rerun in this task |
| M6 command scan tests (`test_m6_command_scan.py`) | 12 passed | rerun in this task |
| The three M6 files together | 39 passed in 6.10 s, exit 0 | rerun in this task |
| Checkpoint 1 full suite | 1704 passed, 0 skipped, exit 0, 770.45 s | `results/m6/pytest_checkpoint1.txt` |
| Clean clone, six test files | 60 passed, 3 skipped (`fixtures/m1 not present (clean clone)`), exit 0 | `results/m6/clean_install/p2_pytest.stdout.txt` |

Breakdown of 1704: 1665 in the Codex review rerun (`results/codex_review/pytest_full_rerun.txt`, commit `1f820be`) plus 39 M6 tests. Final full suite (task 12.1, `results/m6/pytest_final.txt`): 1704 passed, 0 failed, 0 skipped (`-rs` listed no skip), exit code 0, elapsed 13 min 7 s (pytest reports 785.40 s), run at commit `d996d91` (the code is identical to `e3897bf`; `d996d91` only adds the task status files). The count equals checkpoint 1, so the README and HOW_TO_VALIDATE citations stay unchanged. Frozen-path check (`results/m6/frozen_check_final.txt`): 0 changed files against `27fd620`, tracked and untracked.

## 7. Clean_Install_Check result

Evidence: `results/m6/clean_install/` and its `README.md`. Run on 2026-12-08, native Windows, clone of `feature/m6-release` at `9d47f9b` outside the repository without `fixtures/m1`, fresh `py -3.12` environment (Python 3.12.10, pip 25.0.1).

- Phase 1, `pip install -e .`: exit 0 (opsmem 0.1.0, relate-db 1.5.0).
- `python -m opsmem demo` from the clone and from another directory: exit 0 and 0, 13 of 13 runs matching over 9 scenarios, text output byte-identical (SHA-256 `d750947567161b4b643b50cb68f15ff696a2a761ceb57a67fa5aec005af47487`).
- `python -m opsmem demo --json` from both directories: exit 0, SHA-256 `dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852`, equal to the M5 value.
- Console script `opsmem --help`, `opsmem demo`, `opsmem demo --scenario familiar_success`: exit 0.
- Usage error `demo --nope`: exit 2.
- `evaluate` from both directories: exit 0, gate outcome NARROW. `seed`, `inspect`, `check` r1 (ADVISORY_REVIEW) and r2 (REJECT): exit 0.
- Phase 2, `pip install -e ".[dev]"`: exit 0. Six test files: 60 passed, 3 skipped, exit 0.
- Application Control: no block. Native extensions loaded: `relate\_native.pyd` (relate-db) in phase 1, and `rpds\rpds.cp312-win_amd64.pyd` (rpds-py) in phase 2. Hypothesis 6.155.7 has no `.pyd`. No `.dll` was installed. All eight imports worked (`relate`, `pytest`, `hypothesis`, `jsonschema`, `attrs`, `referencing`, `rpds`, `opsmem`). The earlier block of Hypothesis 6.170.28 (`docs/M1_REPORT.md`, D1) was not retested.
- Linux and WSL2 were not run.

## 8. Decisions

- Packaging decision D1: editable install from a clone is the supported install. The demo data (`fixtures/m4`, `fixtures/m5/demo_bundle`) stays in the repository and is not package data. `find_root` walks up from the working directory and then from the package location, so an editable install works from any directory; `--root` is the fallback. A wheel-only install is documented as unsupported (`demo` would exit 4). Nothing is published to PyPI. `requires-python = ">=3.12,<3.13"`, license MIT.
- Video length: the Devpost cut is 118 seconds with 218 narration words (limits 120 seconds, 260 words), scenes contiguous, tested in `test_m6_claim_scan.py`. The extended walkthrough of 3 to 5 minutes is in `docs/VIDEO_SCRIPT.md` and is marked "not for the Devpost entry". Both follow the Owner answer of ADR-010 item 4.
- `familiar_harm` command: no state file exists for it, so the script shows the stated limitation with `python -m opsmem demo --scenario familiar_harm` (revision 1 ELIGIBLE, revision 2 REJECT), not with `check`. `check` is shown on `unfamiliar_harm.json` for revisions 1 and 2.
- Codex review between M5 and M6: PR #16 (merged into `dev` as `5ee5df0`), verdict REQUEST CHANGES on tree `27fd620`, dispositions in `results/codex_review/DISPOSITIONS.md`. F1 (major, `simulate_execution` trusted the supplied disposition): fixed by re-running `assess` and comparing. F2 (major, `evaluate` accepted inconsistent results): fixed, exit 3 with empty standard output. F3 (minor, timestamps): no code change, requirement clarified. F4 (minor, seed error text echoed paths): fixed. F5 (minor, dynamic-import guard): fixed. Owner decisions of 2026-12-08: Requirement 2.5 narrowed so that an inconsistent results file prints nothing to standard output and exits 3; Requirement 2.6 and the exit-5 handler follow the "type only" change in commit `1f820be`. The full suite after the review: 1665 passed.

## 9. Deviations

1. Task 10, harness 1 (2026-12-08): the first clean-install run recorded blank exit codes because `Process.ExitCode` was empty. Fixed in `run.ps1` (`$null = $p.Handle`) and the whole check was rerun. Impact: none on the saved files, which come from the final run.
2. Task 10, harness 2 (2026-12-08): the first run probed the module `relate_db`; relate-db 1.5.0 installs the module `relate`. Fixed in `check_imports.py` and rerun. Impact: a wording error in the spec, corrected in deviation 8.
3. Task 10, harness 3 (2026-12-08): the redaction was case-sensitive and left one lower-case temporary path in a pip log line. Fixed in `run.ps1`, rerun. Impact: none on the final files. The `pip freeze` files keep the origin of the clone (`file:///` path of the Owner's workspace); it is neither a temporary path nor a host name and was left unredacted.
4. Task 8 (2026-12-07): the submission word count is written to `results/m6/submission_wordcount.txt` (99 words, limit 120) instead of `video_commands.txt`, which task 8 named. Impact: none. The file is evidence for this report; `docs/SUBMISSION.md` does not cite it.
5. Task 7.1: `check` needs `--procedure-version t4101-procedure_1-v1`, which the design command table does not list. The script and `video_commands.txt` carry it.
6. Task 2.1 (2026-12-07): the packaging check with `pip install -e . --no-deps` installed opsmem only, so `opsmem --help` and `python -m opsmem evaluate` failed with exit 1 (`ModuleNotFoundError: No module named 'relate'`), because the CLI imports the store at load time and the runtime dependency was missing. This is not an entry-point defect. `pip install relate-db==1.5.0` was added in the same environment and the checks were rerun (exit 0). Recorded in `results/m6/packaging_check.txt` (run 1 and run 2). No change to `src/opsmem/cli/main.py` was needed (assumption A16 holds).
7. Official rules page: `https://relate.devpost.com/rules` returned HTTP 403 when fetched on 2026-12-08. The contest period and the 6:00 PM PST end time were confirmed in a search snippet. The topic and video rules (sections 3 and 4) were not re-verified live; they come from the rule check recorded in ADR-010 and are noted in `docs/SUBMISSION.md`. The Owner should read the rules page once (section 11).
8. Spec wording (2026-12-08): Requirement 11.9, `design.md` and `tasks.md` named the module `relate_db`; relate-db 1.5.0 installs `relate`. Corrected in all three files, with a dated clarification in Requirement 11.9 and in the design. The spec files passed the format validator (no issues).
9. Test count citation: README and HOW_TO_VALIDATE cited 1665 (commit `1f820be`). Both now cite 1704 from `results/m6/pytest_checkpoint1.txt`, the latest committed full run. The run covers the tree committed as `368fa96`.

## 10. Limitations

- Evaluation data is synthetic. No real infrastructure, no real incident and no significance claim. NARROW is the official M3 outcome; the 128 of 204 warnings on no-harm states are a high review burden.
- The M4 refinement encodes the oracle's own law (ADR-007).
- `familiar_harm` is a stated limitation: revision 1 returns ELIGIBLE and revision 2 returns REJECT.
- Tested on native Windows 11 with Python 3.12.10 only. Other Python versions are excluded by `requires-python`. Linux and WSL2 instructions are untested and marked so.
- Install is editable and from a clone only. A wheel-only install does not contain the demo data. Nothing is on PyPI.
- TEST mode only. The advisory disposition is not authorization; separate normal authorization remains required.
- Deferred findings per ADR-010 item 2, listed in the README limitations: M5 findings 8 and 12; M4 findings 4, 5, 6, 7, 9 and 12; and M4 finding 8 (`demo.py` `_guard` does not resolve symlinks), which the Owner confirmed as a documented limitation on 2026-12-07 (ADR-010 item 4.5). No code change for any of them in M6.
- The Application Control result is for one machine and one policy. The earlier block of Hypothesis 6.170.28 was not reproduced.
- The three M6 scan tests check wording, commands and numbers against the committed files; they do not prove that a reader understands the documents.
- The rules page could not be fetched (deviation 7).
- Tasks 12.2, 12.3 and 13 (independent review, dispositions, pull request) are not yet done; this report is a snapshot before them.

## 11. Open Owner actions

1. Add the GitHub topic `relate` (`gh repo edit --add-topic relate`). Not done by the agent.
2. Read the official rules page once (`https://relate.devpost.com/rules`) because the agent could not fetch it (deviation 7), and confirm topic, video length and AI disclosure.
3. Record the video from `docs/VIDEO_SCRIPT.md`: the submission cut of at most 120 seconds. The extended walkthrough is optional and not for the Devpost entry.
4. Create the Devpost entry from `docs/SUBMISSION.md` before Friday 2026-12-11, 9 PM ET (6 PM PST).
5. Decide the M6 gate after the pull request `feature/m6-release` into `dev` is open (task 13).
6. Open and decide the pull request from `dev` into `main`. The agent does not open it.

## 12. Wall-clock time against the estimate

Start: 2026-12-07 22:12:01 -05:00 (`results/m6/start_time.txt`). At the end of task 11 (about 2026-12-08 00:35) about 2 h 23 min had passed, including two background full-suite waits (checkpoint 1 about 13 min) and the clean-install run, against the 3.0 h estimate (2.95 h of attention). The final full suite took about 13 minutes. Tasks 12.2 to 13 remain: a review wait of about 10 minutes and the pull request. The final time will be given in the pull request body.
