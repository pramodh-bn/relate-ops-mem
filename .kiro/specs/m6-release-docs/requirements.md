# Requirements Document

## Introduction

Milestone M6 of OpsMem turns the accepted M5 demo into a submission-ready repository: a README, a clean install guide, minimal packaging, an updated validation guide, a video script and preparation checklist, a submission text draft, and tests that keep every public document inside the narrowed claim. It is authorized by ADR-010 (M5 gate accepted, PR #15 merged as `27fd620`, M6 GO). M6 adds no feature. The only production-tree changes are packaging metadata in `pyproject.toml` and, only if strictly needed for the console script, a minimal entry-point fix in `src/opsmem/cli/main.py`.

The deliverables are `README.md` (replacing the 12-line starter-pack README), `docs/INSTALL.md`, `docs/HOW_TO_VALIDATE.md` (update), `docs/VIDEO_SCRIPT.md`, `docs/SUBMISSION.md`, a `[project]` table and build backend in `pyproject.toml`, two test files (claim scan, command scan), a packaging test, a clean-install acceptance run recorded under `results/m6/`, and `docs/M6_REPORT.md`. The video is recorded by the Owner, not by the agent. The Devpost submission, the repository topic and any PR from `dev` into `main` belong to the Owner. The Owner chose the MIT license on 2026-12-07 (assumption A9); M6 adds the `LICENSE` file.

All public text stays within the narrowed claim of ADR-007: in this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound), at a high review burden. OpsMem is advisory procedure-specific familiarity. It is not safety certification, not authorization, and not a production gateway.

Official rules checked on 2026-12-07 (https://relate.devpost.com/rules, sections 3 and 4): the video is up to 2 minutes; the public repository must carry the GitHub topic `relate`; setup instructions must let a judge install and run the project; the submission must state the Product capabilities, third-party tools and AI tools used; the contest ends 6:00 PM PST on Friday, December 11, 2026 (9 PM ET); a license is encouraged, not required; documentation and reproducibility carry 15 of 100 judging points.

Out of scope: any new CLI feature, UI, LLM, cloud service or paid service; publishing to PyPI; any wheel-only demo; any change to the Frozen_Paths; any re-run of M3 or M4 scoring; recording or editing the video; the Devpost entry; adding the GitHub topic; opening a PR from `dev` into `main`. Work stops after `docs/M6_REPORT.md`, the Antigravity review and the PR `feature/m6-release` to `dev`; the M6 gate belongs to the Owner.

### Assumptions (open points resolved in favor of the frozen documents)

- A1. Scope source. `docs/MASTER_SPEC.md` has no M6 or submission section; its "Acceptance" section requires reproduction with no keys and no hardware and publication of results with nulls and raw denominators. `docs/ROADMAP.md` defines M6 as "clean install, docs, two-minute video" and carries the reviewer-reported submission checklist (public repo topic relate; persistent store; README with setup, storage, why Relate, AI and reuse disclosures; no secrets; no-key demo; video of up to 2 minutes). The official rules (cited in the Introduction) confirm these points. Nothing beyond these is added.
- A2. Video length. The task text asked for a 3 to 5 minute script. `docs/ROADMAP.md` and the official rules limit the submitted video to 2 minutes, so the frozen documents win: `docs/VIDEO_SCRIPT.md` contains a submission cut of at most 120 seconds with timed scenes, plus an optional extended walkthrough of 3 to 5 minutes that is marked "not for the Devpost entry". The ROADMAP demo timing (problem, graph and history warning, sandbox and refinement, safe unfamiliar and familiar harmful limitations, results and reproducibility) is the skeleton of the submission cut. Owner decision 1 (2026-12-07, second round, resolves Q1): a 2-minute Devpost cut plus an optional 3 to 5 minute extended walkthrough marked "not for the Devpost entry".
- A3. Familiar harm demonstration. There is no state file for `familiar_harm` under `fixtures/m4/demo/states/`; the scenario runs on the committed bundle files of counterexample `cx03` and is available through `demo --scenario familiar_harm`, which shows revision 1 (ELIGIBLE, the stated limitation) and revision 2 (REJECT). The `check` command on the seeded store covers only the `t4101-procedure_1-v1` states. The script therefore shows the limitation with `python -m opsmem demo --scenario familiar_harm` (optionally with `--revision 1` and `--revision 2`), not with `check`. `check` is shown on `unfamiliar_harm.json` with revision 1 and revision 2.
- A4. Install story. The supported install is a clone of the repository followed by `pip install -e .` (or `pip install -r requirements-dev.txt`) in a Python 3.12 virtual environment. `opsmem.cli.common.find_root` finds the demo catalog by walking up from the working directory and then from the package location (`parents[3]`), so the editable install works from any directory and `--root` is the fallback. The fixtures (`fixtures/m4`, `fixtures/m5/demo_bundle`) are not moved into package data, because `docs/MASTER_SPEC.md` does not require a wheel-only demo. A wheel-only install is documented as unsupported for the demo. Recorded in the design as decision D1.
- A5. Python range. Only Python 3.12.10 on native Windows 11 was tested (ADR-002, `results/m5/versions.txt`). `requires-python` is `>=3.12,<3.13`. The default system Python on the development machine is 3.15.1, which is untested and unsupported; the Windows launcher `py -3.12` is used. relate-db 1.5.0 declares `Requires-Python >=3.9`, so other versions might work, but the project claims none. Owner decision 6 (2026-12-07, resolves Q6): Python 3.12 only, `requires-python = ">=3.12,<3.13"`. The Clean_Install_Check also verifies that `pip install -e .` works in a fresh virtual environment on Windows without Application Control problems (Requirement 11.9).
- A6. Platforms. Native Windows is tested. Linux and WSL2 commands are written in `docs/INSTALL.md` and marked "untested" unless a run of the same commands is recorded. No Linux or WSL2 run is planned in M6 (ADR-002 defers Linux reproducibility).
- A7. Pins. `relate-db==1.5.0`, `pytest==9.2.0`, `hypothesis==6.155.7`, `jsonschema==4.26.0` (from `requirements-dev.txt`). Hypothesis 6.155.7 is the newest release with a pure-Python wheel; Windows Application Control blocked the native extension of 6.170.28 (`docs/M1_REPORT.md`, deviation D1, owner approved). `jsonschema` is imported by `opsmem.fixtures` (generation and verification tooling), not by the CLI. The `dev` extra holds pytest, hypothesis and jsonschema. `requirements-dev.txt` stays unchanged.
- A8. README replacement. The existing `README.md` (12 lines, starter pack V4.1 of 3 December 2026) was read before this spec. Its "Start here" steps (extract the pack, run M0, paste `docs/KIRO_START.md`) are obsolete because M0 to M5 are done. Material preserved in the new README: the project name and tagline, the owner and team line, the link to the official rules and the deadline note (restated as 9 PM ET, which equals 6 PM PST). The original text stays in git history. `docs/KIRO_START.md` is not changed.
- A9. License and topic. Before M6 the repository had no `LICENSE` file and no GitHub topic (`gh repo view --json licenseInfo,repositoryTopics` on 2026-12-07 returned null for both, recorded in `results/m6/preflight.txt`). Owner decision 2 (resolves Q2): the license is MIT; M6 adds a standard MIT `LICENSE` at the repository root, "Copyright (c) 2026 Pramodh Nanjayya", and the README references it. The packaging uses the SPDX form `license = "MIT"` with `license-files = ["LICENSE"]` and `setuptools>=77` in the build requirements (PEP 639, supported from setuptools 77; the build runs in an isolated environment that downloads a current setuptools). Owner decision 3 (resolves Q3): the GitHub topic `relate` is added by the Owner; it stays an Owner action in the checklist and the report.
- A10. AI-use and reuse disclosure. The README and `docs/SUBMISSION.md` state that the code was written with AI coding tools. Tools named in the repository documents are Kiro (primary writer), Codex (independent M1 and M2 reviews) and Antigravity (read-only reviews of M3 to M5). `docs/ROADMAP.md` also mentions Claude and DeepSeek as planned roles; no repository evidence shows their use, so they are not named. Owner decision 4 (resolves Q4): the disclosure names exactly Kiro, Codex and Antigravity. The runtime uses no LLM, no key and no network. Reuse: no earlier code is reused (AGENTS.md forbids reuse of the unverified triage code); the project started on 2026-12-03, after the contest start of 2026-11-11.
- A11. Evidence for excerpts. Every command output excerpt in the README is copied verbatim from committed files under `results/m5/evidence/` (host and temporary paths are already redacted there). Every number in the README results summary equals the committed source: `results/m3/scores/gate.json`, `results/m4/replay/scores.json`, `results/m5/pytest_final_rerun.txt` (1646 passed).
- A12. Test names and style. New test files have unique basenames prefixed `test_m6_` and live under `tests/unit/` or `tests/integration/`. The claim scan reuses `opsmem.gateway.render.find_forbidden` and the owner word regex of `tests/unit/test_m4_render_claims.py` (copied into the new test with the same word list built from split strings, so the test source itself passes the scan). Existing tests are not modified.
- A13. Forbidden wording in documents. The scanned documents may not contain the forbidden words and phrases even in negation (for example, the words for the opposite of "unsafe" or for "was approved"). Documents use "advisory", "no-harm states", "separate normal authorization" and "not safety certification". Historical ADR text is not scanned.
- A14. Host name. The host name of the Owner's machine is read from the `hostname` command at run time by every check and is never written to a committed file.
- A15. Clean-install check. It runs after the M6 files are committed and pushed: a `git clone --branch feature/m6-release <local repository path>` into a temporary directory outside the repository, a fresh virtual environment created with `py -3.12`, and `pip` access to PyPI (free, allowed). It has two phases: (1) `pip install -e .` only, then `python -m opsmem demo` and the `opsmem` console script, which prove the runtime needs only `relate-db`; (2) `pip install -e ".[dev]"`, then the M5 bundle, demo and claim tests. `pip freeze` and all exit codes are saved under `results/m6/`.
- A16. Entry point. `main(argv=None, stdout=None, stderr=None) -> int` returns the exit code; the setuptools console-script wrapper passes the return value to `sys.exit`. No change to `src/opsmem/cli/main.py` is expected; if the packaging test shows otherwise, the fix is limited to that file and recorded as a deviation.
- A17. Schedule and estimate. The M6 plan is about 3.0 focused hours in `tasks.md`, against 5 hours in `docs/ROADMAP.md`. Code complete Thursday 2026-12-10, submission Friday 2026-12-11 9 PM ET. The Owner needs about 1 hour for recording, the topic, the license decision and the Devpost form; that time is not part of the 3.0 hours.
- A18. Frozen paths. `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`, `src/opsmem/evaluation/contract.py`, `src/opsmem/detector/rules.py`, `src/opsmem/detector/config.py`, `results/m3`, `results/m4`, `results/m5`, `fixtures/m4/contracts` and `fixtures/m5/demo_bundle` stay byte-unchanged. `docs/M5_REPORT.md` and `docs/M4_REPORT.md` are not edited.
- A19. Deferred limitations. The README limitations list the findings of ADR-010 item 2 with one line each. M4 finding 8 (symlinks in `demo.py` `_guard`) is also listed, because it is still open and omitting it would understate the limitations. Owner decision 5 (resolves Q5): it is listed as a documented limitation and `src/opsmem/gateway/demo.py` is not edited.
- A20. Screenshots. The rules allow screenshots "if useful". The agent produces none; the checklist suggests two, taken by the Owner.

## Glossary

- **README**: `README.md` at the repository root.
- **Install_Guide**: `docs/INSTALL.md`.
- **Validation_Guide**: `docs/HOW_TO_VALIDATE.md`.
- **Video_Script**: `docs/VIDEO_SCRIPT.md`.
- **Submission_Text**: `docs/SUBMISSION.md`.
- **Public_Docs**: the four files `README.md`, `docs/INSTALL.md`, `docs/VIDEO_SCRIPT.md` and `docs/SUBMISSION.md`.
- **Packaging**: the `[project]`, build-system and setuptools tables in `pyproject.toml`.
- **Console_Script**: the `opsmem` command created from `opsmem.cli.main:main`.
- **CLI**: `python -m opsmem` and the Console_Script, with subcommands `seed`, `inspect`, `check`, `evaluate`, `demo`.
- **Claim_Scan**: the test `tests/unit/test_m6_claim_scan.py`.
- **Command_Scan**: the test `tests/unit/test_m6_command_scan.py`.
- **Packaging_Test**: the test `tests/unit/test_m6_packaging.py`.
- **Forbidden_Wording**: the phrases and words returned by `opsmem.gateway.render.find_forbidden` and matched by the owner word regex of `tests/unit/test_m4_render_claims.py`.
- **Narrowed_Claim**: the ADR-007 claim as quoted verbatim in the README.
- **Clean_Install_Check**: the acceptance run of assumption A15, recorded under `results/m6/clean_install/`.
- **Frozen_Paths**: the paths of assumption A18.
- **M6_Report**: `docs/M6_REPORT.md`.
- **Host_Name**: the output of the `hostname` command on the Owner's machine.
- **Evidence_Excerpt**: a block of CLI output in a Public_Doc that is copied verbatim from a file under `results/m5/evidence/`.

## Requirements

### Requirement 1: Scope, isolation and frozen paths

**User Story:** As the Owner, I want M6 to add documentation and packaging only, so that no accepted result or frozen file changes before submission.

#### Acceptance Criteria

1. WHEN the M6 change set is compared with the commit at the start of M6, THE Frozen_Paths SHALL show zero changed lines.
2. THE M6 change set SHALL limit production-tree changes to `pyproject.toml` and, only if the Packaging_Test proves it necessary, `src/opsmem/cli/main.py`.
3. THE M6 change set SHALL leave the detector rule set, thresholds and all result files unmodified.
4. THE M6 documents SHALL contain no host name of the Owner's machine, no key, no token and no absolute path of the Owner's machine.
5. IF a defect is found in M3, M4 or M5 evidence, THEN THE M6_Report SHALL record the defect and THE M6 change set SHALL leave the evidence file unedited.
6. THE M6 change set SHALL stage files by specific path and SHALL leave `.review_tmp` unstaged.

### Requirement 2: Packaging

**User Story:** As a judge, I want `pip install -e .` and an `opsmem` command to work from a clone, so that I can run the demo without reading the source.

#### Acceptance Criteria

1. THE Packaging SHALL define a PEP 621 `[project]` table with name `opsmem`, version `0.1.0`, a description, `requires-python` `>=3.12,<3.13`, the license `license = "MIT"` with `license-files = ["LICENSE"]`, and the dependency `relate-db==1.5.0`.
2. THE Packaging SHALL define the optional dependency group `dev` with `pytest==9.2.0`, `hypothesis==6.155.7` and `jsonschema==4.26.0`, equal to the versions in `requirements-dev.txt`.
3. THE Packaging SHALL define the Console_Script `opsmem = opsmem.cli.main:main`.
4. THE Packaging SHALL declare the setuptools build backend with the `src` layout, finding the packages `opsmem*` under `src`, and the JSON schema files of `opsmem.fixtures` as package data.
5. THE Packaging SHALL keep the `[tool.pytest.ini_options]` table unchanged, with `pythonpath = ["src"]` and `testpaths = ["tests"]`.
6. THE Packaging SHALL leave the fixtures directories outside the package data (decision D1, assumption A4).
7. WHEN the Packaging_Test parses `pyproject.toml`, THE Packaging_Test SHALL confirm every field of criteria 1 to 5, and the pinned versions of `requirements-dev.txt` SHALL equal the pins in `dependencies` and in the `dev` extra.
8. WHEN the Packaging_Test resolves the Console_Script target, THE Packaging_Test SHALL confirm that `opsmem.cli.main:main` is callable and that `main(["--help"])` returns 0 with the notice text on the given stdout.
9. WHEN the CLI is called through the Console_Script wrapper with arguments that are a usage error, THE CLI SHALL return exit code 2 (checked in the Clean_Install_Check).
10. THE Packaging SHALL leave publishing to PyPI out of the M6 change set.
11. WHEN the full existing test suite runs after the packaging change, THE suite SHALL pass with the same count as the M5 final run (1646 passed) plus the new M6 tests.
12. THE repository root SHALL contain a `LICENSE` file with the standard MIT License text verbatim and the line "Copyright (c) 2026 Pramodh Nanjayya", and the Packaging_Test SHALL confirm that the file exists, that its first line is "MIT License", that it contains that copyright line, and that `pyproject.toml` declares `license = "MIT"` and `license-files = ["LICENSE"]`.

### Requirement 3: README

**User Story:** As a judge, I want a README that explains what OpsMem is, how to run it and what it does not claim, so that I can evaluate it in a few minutes.

#### Acceptance Criteria

1. THE README SHALL state in its first section that OpsMem is advisory procedure-specific familiarity computed from connected history in a Relate graph, that it is not safety certification, that it is not authorization, and that the evaluation is synthetic.
2. THE README SHALL quote the Narrowed_Claim of ADR-007 verbatim, as found in `docs/DECISION_RECORD.md`, and SHALL state that all other text stays inside it.
3. THE README SHALL contain a quick start of at most six commands that goes from clone to `python -m opsmem demo`, and SHALL state the expected result of the demo (13 runs over 9 scenarios, all matching, exit code 0).
4. THE README SHALL describe the five commands `seed`, `inspect`, `check`, `evaluate` and `demo` with the exact command line and one Evidence_Excerpt each, taken verbatim from `results/m5/evidence/`.
5. THE README SHALL contain a results summary with the raw counts: M3 gate NARROW; incremental harm recall 809/931; drift warnings on no-harm states 128/204; harm flags 809 (C_matched) against 604 (H0) of 931; C-prime mismatches 0/2400; sparse condition STOP; M4 replay on 4 states with revision 1 rejecting harmful 0/2 and revision 2 rejecting harmful 2/2 with permitted no-harm states 2/2.
6. THE README SHALL explain why Relate is used: closure traversal over dependencies, history aggregation per exact procedure version, persistent local store, evidence paths.
7. THE README SHALL describe storage: a local Relate store written by `seed`, one process as owner, read-only open by `check` and `inspect`, and no cloud service.
8. THE README SHALL contain a limitations section that lists every item of ADR-010 item 2 (and M4 finding 8) with one line each, and the statements: synthetic evaluation only, high review burden, tested on native Windows with Python 3.12.10 only, TEST mode only, no significance claim, the M4 refinement encodes the oracle's own law, `familiar_harm` is a stated limitation.
9. THE README SHALL contain an AI-use and reuse disclosure (assumption A10) and a statement that the runtime needs no key, no network, no hardware and no LLM.
10. THE README SHALL contain a repository layout section naming `src/opsmem/`, `fixtures/`, `results/`, `docs/`, `tests/`, `.kiro/` and `spikes/`.
11. THE README SHALL contain a "How to validate" section that points to the Validation_Guide and to the commands that run the test suite.
12. THE README SHALL contain credits: Relate by Neo4j; creator Pramodh Nanjayya; team All Vibes; the Devpost rules link and the deadline of 9 PM ET on 2026-12-11.
13. THE README SHALL contain a license line that states the license is MIT and references the `LICENSE` file (assumption A9).
14. THE README SHALL keep the material preserved by assumption A8 and SHALL contain no obsolete "Start here" step from the starter pack.
15. FOR ALL numbers in the README results summary, THE number SHALL equal the value in the committed source file named in assumption A11 (checked by a test).

### Requirement 4: Install guide

**User Story:** As a judge on a clean machine, I want exact install steps and an honest statement of what was tested, so that I can reproduce the demo without guessing.

#### Acceptance Criteria

1. THE Install_Guide SHALL state the supported Python (3.12, tested 3.12.10), that the system default Python on the development machine was 3.15.1 and is unsupported, and that no other version was tested.
2. THE Install_Guide SHALL give Windows PowerShell commands for: clone, `py -3.12 -m venv .venv312`, activation or direct interpreter calls, `pip install -e .`, `python -m opsmem demo`, the `opsmem` Console_Script, and `pip install -e ".[dev]"` with the test command.
3. THE Install_Guide SHALL give Linux and WSL2 commands and mark each block "untested".
4. THE Install_Guide SHALL list the pins and explain the Hypothesis 6.155.7 pure-Python pin and its Windows Application Control reason.
5. THE Install_Guide SHALL state the install decision D1: editable install from a clone is supported, a wheel-only install does not contain the demo data, and `--root` selects a clone from another directory.
6. THE Install_Guide SHALL contain a troubleshooting table with at least these entries, each with symptom, cause and remedy: wrong Python version; `python` resolving to Python 3.15; Application Control blocking a native extension; `error: repository root not found (demo catalog missing)`; `error: the following arguments are required`; target store directory already exists (exit 4); demo bundle mismatch (exit 3); long test run time (about 15 minutes for the full suite).
7. THE Install_Guide SHALL state the exit codes 0, 2, 3, 4 and 5 of the CLI.
8. THE Install_Guide SHALL state that no key, network access (after pip), hardware or LLM is needed, and that pip needs access to PyPI during install only.
9. THE Install_Guide SHALL include the recorded versions of the Clean_Install_Check (`pip freeze` file name and the exit codes) after task 10 completes.

### Requirement 5: Validation guide update

**User Story:** As a reviewer, I want the validation guide to cover M4 and M5, so that I can re-run the demo and check the evidence without a stale instruction.

#### Acceptance Criteria

1. THE Validation_Guide SHALL list ADR-001 to ADR-010 and the merged pull requests up to #15.
2. THE Validation_Guide SHALL add a level with the M5 commands (`demo`, `evaluate`, `seed`, `inspect`, `check`) and the expected exit code and result of each.
3. THE Validation_Guide SHALL replace the stated test count "about 1,184" with the current full-suite count from `results/m5/pytest_final_rerun.txt` or, if a later run exists, from `results/m6/`, and the stated run time.
4. THE Validation_Guide SHALL keep all existing Level 1 to Level 3 checks that remain true and SHALL change only statements that are stale.
5. WHEN the Validation_Guide shows a command, THE command SHALL pass the Command_Scan.

### Requirement 6: Video script

**User Story:** As the Owner, I want a timed script with exact commands and claim-safe narration, so that I can record a video within the rule limit without improvising claims.

#### Acceptance Criteria

1. THE Video_Script SHALL contain a submission cut with timed scenes whose total length is at most 120 seconds, following the ROADMAP skeleton (problem, graph and history warning, sandbox and human refinement, no-harm unfamiliarity and the familiar-harm limitation, results and reproducibility).
2. THE Video_Script SHALL give, per scene, the start and end second, the exact command to run, what appears on the screen, and the narration text.
3. THE Video_Script SHALL include these commands: `python -m opsmem demo`, `python -m opsmem evaluate`, `python -m opsmem inspect` on a seeded store, `python -m opsmem check` with `unfamiliar_harm.json` for contract revision 1 and 2, and `python -m opsmem demo --scenario familiar_harm`.
4. THE Video_Script SHALL show the familiar-harm limitation honestly: revision 1 gives ELIGIBLE although the state is harmful, and only revision 2 rejects it.
5. THE Video_Script SHALL contain an optional extended walkthrough of 3 to 5 minutes that is marked "not for the Devpost entry".
6. THE Video_Script SHALL contain a pre-recording checklist: Python 3.12 virtual environment active, clean working directory, `seed` target directory removed, terminal font size, no host name or user path visible in the prompt, a dry run with a stopwatch, the narration read against the Narrowed_Claim, audio and third-party material permission, the video visible without login, and its length of at most 2 minutes.
7. THE Video_Script SHALL state that the Owner films, edits and uploads the video (the rules require the video to be the entrant's own work).
8. WHEN the Video_Script shows a command, THE command SHALL pass the Command_Scan, and WHEN the Video_Script contains narration, THE narration SHALL pass the Claim_Scan.
9. THE timed scenes SHALL be consistent with measured command times from `results/m5/evidence` (the `demo` run took about 5 s; `check` about 1 s), so that the Owner can cut or speed up waiting time.

### Requirement 7: Submission text

**User Story:** As the Owner, I want a factual draft for the Devpost fields, so that the entry matches the rules and the claim.

#### Acceptance Criteria

1. THE Submission_Text SHALL contain: a project title, a short description (at most 120 words), a long description of what it does and why it is useful, the repository link, the setup summary with a link to the Install_Guide, the demo description, and a statement of the Relate capabilities, third-party tools and AI tools used.
2. THE Submission_Text SHALL state what the Relate usage is (embedded `relate-db==1.5.0`, persistent local store, Cypher traversals and aggregation) and SHALL state that no LLM or paid service is used at run time.
3. THE Submission_Text SHALL contain the Narrowed_Claim, the limitations of README criterion 3.8 in short form, and the AI-use disclosure.
4. THE Submission_Text SHALL contain a checklist of the Owner actions with the rule source: topic `relate` set and public (rules section 3), video of at most 2 minutes (section 4), submission before 9 PM ET on 2026-12-11; the license line states MIT and the `LICENSE` file, and the checklist does not list a license decision.
5. THE Submission_Text SHALL contain no statement of demand, adoption, real-system validity, revenue or prize expectations.

### Requirement 8: Claim discipline tests

**User Story:** As the Owner, I want an automatic scan of every public document, so that no document drifts beyond the Narrowed_Claim.

#### Acceptance Criteria

1. WHEN the Claim_Scan runs, THE Claim_Scan SHALL read `README.md`, `docs/INSTALL.md`, `docs/VIDEO_SCRIPT.md` and `docs/SUBMISSION.md` and SHALL fail if any file is missing.
2. WHEN the Claim_Scan reads a Public_Doc, THE Claim_Scan SHALL assert that `opsmem.gateway.render.find_forbidden` returns an empty list and that the owner word regex of `tests/unit/test_m4_render_claims.py` finds no match.
3. WHEN the Claim_Scan reads the README, THE Claim_Scan SHALL assert that the Narrowed_Claim of ADR-007 appears verbatim, and the phrases "advisory", "not safety certification", "not authorization", "synthetic" and "high review burden" appear.
4. WHEN the Claim_Scan reads the Public_Docs, THE Claim_Scan SHALL assert that none of them contains the Host_Name read from `hostname` at run time, a Windows user-profile path, or a string that matches a key or token pattern.
5. WHEN the Claim_Scan is given a text that contains a forbidden phrase, THE Claim_Scan scanner function SHALL report a violation (negative self-test).
6. FOR ALL text blocks that the scanner receives, THE scanner SHALL return the same list for the same text (determinism) and SHALL ignore line-ending differences between LF and CRLF.
7. WHEN the Claim_Scan reads the README results summary, THE Claim_Scan SHALL assert that each raw count of Requirement 3.5 equals the value in `results/m3/scores/gate.json` or `results/m4/replay/scores.json`.
8. WHEN the Claim_Scan reads the Evidence_Excerpts of the README, THE Claim_Scan SHALL assert that each excerpt line appears verbatim in a file under `results/m5/evidence/`.
9. WHEN the Claim_Scan reads the README, THE Claim_Scan SHALL assert that it references `LICENSE` and the word MIT, and that it contains no wording that says the license is pending or undecided.

### Requirement 9: Command validity tests

**User Story:** As a judge, I want every command shown in the documents to exist, so that I never type a command that fails because it was mistyped.

#### Acceptance Criteria

1. WHEN the Command_Scan runs, THE Command_Scan SHALL extract every fenced code-block line of `README.md`, `docs/INSTALL.md`, `docs/HOW_TO_VALIDATE.md` and `docs/VIDEO_SCRIPT.md` that starts, after an optional interpreter path or `$ ` prompt, with `python -m opsmem` or `opsmem` followed by a subcommand.
2. WHEN the Command_Scan extracts a command line, THE Command_Scan SHALL assert that the subcommand is one of the subcommands of `opsmem.cli.main.build_parser` and that every option of the line is an option of that subparser.
3. WHEN the Command_Scan extracts a command line, THE Command_Scan SHALL parse it with `build_parser().parse_args`, with placeholders such as `<dir>` replaced by a fixed value, and SHALL assert that parsing raises no usage error.
4. WHEN a line is shown in a block that is marked as output or as untested, THE Command_Scan SHALL skip the line.
5. WHEN the Command_Scan is given a line with an unknown subcommand or option, THE Command_Scan SHALL report a failure (negative self-test).
6. FOR ALL command lines extracted, THE extraction SHALL be independent of CRLF or LF line endings and of the interpreter prefix (`python`, `.venv312\Scripts\python.exe`, `py -3.12`).
7. WHEN the Command_Scan finds no command line in the README or in the Video_Script, THE Command_Scan SHALL fail.
8. WHEN the Command_Scan extracts `pip install` lines, THE Command_Scan SHALL assert that each names `-e .`, `-e ".[dev]"` or `-r requirements-dev.txt` and that the referenced extra exists in `pyproject.toml`.

### Requirement 10: Tests and checkpoints

**User Story:** As the Owner, I want the new tests to be mandatory and the full suite to stay green, so that the release does not hide a regression.

#### Acceptance Criteria

1. THE M6 change set SHALL include the Packaging_Test, the Claim_Scan and the Command_Scan, with file basenames starting `test_m6_`.
2. THE property tests (scanner determinism, command extraction independence from line endings and prefix) SHALL use Hypothesis with at least 100 examples and one test per property.
3. WHEN a checkpoint task runs, THE checkpoint SHALL run the full suite with `python -m pytest tests -q`, save the output, the exit code and the elapsed time under `results/m6/`, and report the count.
4. WHEN the final full suite runs, THE suite SHALL pass with no failure, and any skipped test SHALL carry an explicit reason (the tests that need `fixtures/m1` skip on a clean clone).
5. THE tests SHALL need no network, no key, no hardware and no `fixtures/m1`, except where an existing test already skips without `fixtures/m1`.

### Requirement 11: Clean-install acceptance

**User Story:** As the Owner, I want proof that a stranger can install and run the demo from a clone, so that the install guide is true.

#### Acceptance Criteria

1. WHEN the Clean_Install_Check runs, THE check SHALL clone the committed branch into a temporary directory outside the repository, create a fresh virtual environment with `py -3.12`, and confirm that the clone has no `fixtures/m1` directory.
2. WHEN phase 1 runs, THE check SHALL run `pip install -e .` and SHALL then run `python -m opsmem demo`, `python -m opsmem demo --json`, the `opsmem` Console_Script (`opsmem demo --scenario familiar_success`), a usage error call, and `python -m opsmem evaluate`, from the clone and from a different working directory, and SHALL record each exit code.
3. WHEN phase 1 completes, THE `demo` result SHALL be exit code 0 with 13 matching runs over 9 scenarios, THE usage error call SHALL be exit code 2, and THE two working-directory runs SHALL give byte-identical text output.
4. WHEN phase 2 runs, THE check SHALL run `pip install -e ".[dev]"` and the tests `tests/unit/test_m5_demo_bundle_props.py`, `tests/integration/test_m5_demo_bundle.py`, `tests/integration/test_m5_cli_demo.py`, `tests/unit/test_m6_claim_scan.py`, `tests/unit/test_m6_command_scan.py` and `tests/unit/test_m6_packaging.py`, and SHALL record the counts, skips and exit code.
5. THE check SHALL run `pip freeze` after each phase and SHALL save both outputs and `pip --version` and `python --version` under `results/m6/clean_install/`.
6. THE check SHALL run `hostname` at run time and SHALL redact its value and temporary directory paths as `<redacted>` in every saved file before the commit.
7. IF a step fails because a file was not committed or an instruction in a document was wrong, THEN THE M6 change set SHALL fix the file, recommit and rerun, and THE M6_Report SHALL record each failure as a deviation.
8. THE check SHALL run on native Windows only; THE M6_Report SHALL state that Linux and WSL2 were not run.
9. WHEN the check creates the fresh virtual environment and installs, THE check SHALL verify that `pip install -e .` and `pip install -e ".[dev]"` succeed on Windows with Application Control active, SHALL record whether any native extension (`.pyd` or `.dll`) was blocked (a pip error, an import error or an event of the Application Control policy), SHALL confirm that every installed distribution in `pip freeze` was installed from a wheel that imports without error (`python -c` import of `relate`, `pytest`, `hypothesis`, `jsonschema`, `attrs`, `referencing`, `rpds` and `opsmem`; clarification 2026-12-08: the distribution `relate-db` 1.5.0 installs the module `relate`, not `relate_db`), and SHALL record that the Hypothesis pin 6.155.7 (pure-Python wheel) exists because the native extension of 6.170.28 was blocked.

### Requirement 12: Evidence, review, report and stop

**User Story:** As the Owner, I want a report with raw evidence and an independent review, so that I can take the M6 gate decision.

#### Acceptance Criteria

1. THE M6_Report SHALL contain: status and advisory recommendation; environment; commands, exit codes and elapsed times; commits; files created or changed; test counts; the Clean_Install_Check result; the packaging decision D1; deviations with date, reason and impact; limitations; open Owner actions (topic `relate`, video, Devpost, PR from `dev` into `main`); wall-clock time against the 3.0 hour estimate.
2. WHEN the Antigravity review runs, THE review SHALL use `agy -p "<prompt>" --mode plan --print-timeout 1500s --output-format json`, and THE prompt SHALL state that the reviewer may read files only and SHALL NOT run any shell command.
3. WHEN the review finishes, THE M6_Report and `results/m6/review_agy.md` SHALL record every finding with a disposition (fixed, deferred with reason, or rejected with reason).
4. THE M6 change set SHALL add one line to `docs/JOURNAL.md` for the report, in the format of the existing lines.
5. WHEN the report and review dispositions are committed, THE agent SHALL open the pull request `feature/m6-release` to `dev` and SHALL NOT open a pull request from `dev` into `main`.
6. THE M6_Report SHALL name the PR from `dev` into `main` as the Owner's next step.
7. WHEN the pull request is open, THE agent SHALL stop; THE M6 gate belongs to the Owner.
