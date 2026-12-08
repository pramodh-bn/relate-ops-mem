# Design Document

## Overview

M6 makes the accepted M5 demo reproducible by a stranger and keeps every public sentence inside the ADR-007 narrowed claim. It adds documentation, packaging metadata, a video script for the Owner, a submission text draft, and three test modules. It adds no feature and changes no frozen path (Requirement 1).

Inputs inspected for this design (2026-12-07, branch `feature/m6-release` at `27fd620`):

- `docs/MASTER_SPEC.md` (no M6 section), `docs/ROADMAP.md` (M6 and the submission checklist), `docs/DECISION_RECORD.md` (ADR-001 to ADR-010), `docs/ARCHITECTURE.md`, `AGENTS.md`, `docs/STATUS_REPORT.md`, `docs/HOW_TO_VALIDATE.md`, `docs/M4_REPORT.md`, `docs/M5_REPORT.md`.
- The existing `README.md` (12 lines, starter pack), `pyproject.toml` (pytest table only), `requirements-dev.txt` (four pins), `.gitignore`, `.gitattributes` (LF for `*.py`, `*.json`, `*.md`).
- `src/opsmem/cli/*`: `main(argv=None, stdout=None, stderr=None) -> int`, `build_parser(stdout=None)`, `COMMANDS`, `__main__.py`, and `common.find_root` (walks up from the working directory, then uses `Path(__file__).parents[3]`).
- Committed evidence `results/m5/evidence/` (outputs and `.meta.txt` with exit codes and elapsed times), `results/m5/pytest_final_rerun.txt` (1646 passed in 14 min 55 s), `results/m5/review_agy.md`, `results/m4/review_agy.md`.
- The official rules, https://relate.devpost.com/rules, sections 3 and 4 (video up to 2 minutes, topic `relate`, setup instructions, disclosure of Product capabilities, third-party tools and AI tools, deadline 6:00 PM PST on 2026-12-11).
- `relate-db==1.5.0` metadata: `Requires-Python >=3.9`, no mandatory dependency. `.venv312` has no `setuptools`; `pip install -e .` therefore downloads the build backend into an isolated build environment (PyPI access, free).

### Design decisions

- D1. Editable install from a clone is the supported install; fixtures are not package data. `find_root` already resolves the clone through `parents[3]` for an editable install, so `opsmem demo` works from any directory; a regular wheel would place `opsmem` in `site-packages` where `parents[3]` is not a repository, and `demo` would exit 4 with `repository root not found (demo catalog missing)`. MASTER_SPEC requires no wheel-only demo, so no data is moved. The Install_Guide states this limit and offers `--root`.
- D2. Video: a submission cut of at most 120 seconds (rules and ROADMAP) and an optional extended walkthrough of 3 to 5 minutes marked "not for the Devpost entry" (Owner decision 1, 2026-12-07).
- D3. Familiar harm is shown through `demo --scenario familiar_harm`, because no state file exists for `check` (assumption A3).
- D4. Scanners live inside the test files (no new support module), each as a pure function that the property tests call directly, and the document tests call on the real files. The claim scanner is a thin wrapper over `find_forbidden` and the owner word regex, so the two checks cannot drift apart.
- D5. Documentation code fences carry an info string that tells the Command_Scan what to do: `powershell`, `bash`, `sh` and `console` blocks are command blocks; `text` blocks are output and are skipped; a block preceded by the line `<!-- untested -->` is skipped (Linux and WSL2 commands). A command block line is scanned only when it starts, after an optional `$ ` or `PS> ` prompt and an optional interpreter prefix, with `python -m opsmem`, `opsmem`, or `pip install`. Everything from the first unquoted `|` onward is dropped before parsing, so `... | Select-Object -Last 25` is allowed in the Video_Script.
- D6. The number checks (README against `gate.json` and `scores.json`) and the excerpt check (README output lines found in `results/m5/evidence`) are example tests, not property tests: they check fixed files, not a generated input space.
- D7. `.gitignore` gets `*.egg-info/` and `build/` (an editable install writes `src/opsmem.egg-info`). `.gitignore` is not a frozen path.
- D8. The Clean_Install_Check is a recorded task, not a pytest test: it needs a clone, PyPI access, a fresh virtual environment and several minutes.

## Architecture

```mermaid
flowchart LR
    subgraph Docs
        R[README.md] --- I[docs/INSTALL.md]
        V[docs/VIDEO_SCRIPT.md] --- S[docs/SUBMISSION.md]
        H[docs/HOW_TO_VALIDATE.md]
    end
    subgraph Evidence[Committed evidence, read only]
        E5[results/m5/evidence]
        G3[results/m3/scores/gate.json]
        S4[results/m4/replay/scores.json]
        ADR[docs/DECISION_RECORD.md ADR-007]
    end
    subgraph Tests
        CS[test_m6_claim_scan.py]
        CM[test_m6_command_scan.py]
        PK[test_m6_packaging.py]
    end
    P[pyproject.toml] --> PK
    CLI[opsmem.cli.main.build_parser] --> CM
    FB[opsmem.gateway.render.find_forbidden] --> CS
    Docs --> CS
    Docs --> CM
    E5 --> CS
    G3 --> CS
    S4 --> CS
    ADR --> CS
    P --> CI[Clean_Install_Check results/m6/clean_install]
    Docs --> CI
```

### File layout

New or changed (all other paths unchanged):

| Path | Change |
|---|---|
| `LICENSE` | new (standard MIT text, Owner decision 2) |
| `README.md` | replaced (assumption A8) |
| `docs/INSTALL.md`, `docs/VIDEO_SCRIPT.md`, `docs/SUBMISSION.md`, `docs/M6_REPORT.md` | new |
| `docs/HOW_TO_VALIDATE.md` | updated (stale statements only) |
| `docs/DECISION_RECORD.md`, `docs/JOURNAL.md` | ADR-010 (with the owner answers of 2026-12-07) and journal lines (done with this spec) and one report line |
| `pyproject.toml` | `[build-system]`, `[project]`, scripts, setuptools tables added; pytest table unchanged |
| `.gitignore` | two lines (D7) |
| `src/opsmem/cli/main.py` | only if the Packaging_Test shows it is needed (not expected, A16) |
| `tests/unit/test_m6_packaging.py`, `test_m6_claim_scan.py`, `test_m6_command_scan.py` | new |
| `results/m6/` | evidence: preflight, versions, frozen check, test runs, `clean_install/`, `review_agy.md` |
| `.kiro/specs/m6-release-docs/` | this spec |

## Components and Interfaces

### Packaging (`pyproject.toml`)

```toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "opsmem"
version = "0.1.0"
description = "Advisory procedure-specific familiarity from connected history in a Relate graph (synthetic evaluation)."
readme = "README.md"
requires-python = ">=3.12,<3.13"
license = "MIT"
license-files = ["LICENSE"]
dependencies = ["relate-db==1.5.0"]

[project.optional-dependencies]
dev = ["pytest==9.2.0", "hypothesis==6.155.7", "jsonschema==4.26.0"]

[project.scripts]
opsmem = "opsmem.cli.main:main"

[tool.setuptools.packages.find]
where = ["src"]
include = ["opsmem*"]

[tool.setuptools.package-data]
"opsmem.fixtures" = ["schemas/*.json"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

The pytest table is kept byte-for-byte. `opsmem.cli.main:main` returns an `int`; the generated console script runs `sys.exit(main())`. `argv=None` makes `argparse` read `sys.argv[1:]`. The stdout and stderr parameters default to the process streams. No change to `main.py` is expected. The license is the SPDX string `license = "MIT"` with `license-files = ["LICENSE"]` (PEP 639, Owner decision 2); it needs `setuptools>=77`, which the isolated build environment downloads (the `.venv312` has no setuptools; the system Python 3.12 has 84.2.1). The `LICENSE` file at the repository root holds the standard MIT text with "Copyright (c) 2026 Pramodh Nanjayya".

### Packaging_Test (`tests/unit/test_m6_packaging.py`)

Example tests (the data is one fixed file; seven tests):

- `test_project_table`: parse `pyproject.toml` with `tomllib`; assert name, version, `requires-python`, dependencies, extra `dev`, script target, build backend, package finder settings and package data (Requirement 2.1 to 2.6).
- `test_pins_equal_requirements_dev`: parse `requirements-dev.txt`; the set of pins equals `dependencies` plus the `dev` extra (2.7).
- `test_pytest_table_unchanged`: `pythonpath == ["src"]`, `testpaths == ["tests"]` (2.5).
- `test_entry_point_resolves`: import `opsmem.cli.main`, `getattr(main_module, "main")` is callable; call `main(["--help"], stdout=buf)`; assert result 0 and the notice text in `buf` (2.8).
- `test_usage_error_exit_code`: `main(["demo", "--nope"], stderr=buf)` returns 2 and `buf` holds one `error:` line (2.9, in process; the subprocess variant runs in the Clean_Install_Check).
- `test_fixtures_not_package_data`: no `fixtures` path appears in the package-data table (2.6).
- `test_license_file_and_field`: `LICENSE` exists, its first line is `MIT License`, it holds the line `Copyright (c) 2026 Pramodh Nanjayya`, and `pyproject.toml` has `license = "MIT"` and `license-files = ["LICENSE"]` (2.12).

### Claim scanner (`tests/unit/test_m6_claim_scan.py`)

```python
WORDS = re.compile(...)   # same split-string construction as tests/unit/test_m4_render_claims.py
PHRASES = (...)           # same tuple
def scan_text(text: str) -> list[str]:
    """Violations for one document: find_forbidden hits, owner-word hits, phrase hits. Sorted, unique. CRLF is normalized to LF first."""
def scan_privacy(text: str, host: str) -> list[str]:
    """Host name (case-insensitive, only when host is non-empty), Windows profile path, key or token patterns."""
```

Document tests (example tests over the real files): `test_public_docs_exist`; `test_no_forbidden_wording` (parametrized over the four Public_Docs); `test_narrowed_claim_verbatim` (the claim is extracted from `docs/DECISION_RECORD.md` by locating the sentence that starts `Narrowed claim (as proposed in docs/M3_REPORT.md, owner accepted): ` in ADR-007 and taking the text up to the next period followed by a newline; the README must contain it); `test_required_phrases`; `test_license_referenced` (the README mentions `LICENSE` and MIT and has no pending-license wording, 8.9); `test_privacy` (host from `subprocess.run(["hostname"])` at run time); `test_results_numbers` (Requirement 8.7: parse `gate.json` and `scores.json`, build the expected strings `809/931`, `128/204`, `604`, `0/2400`, `2/2`, and assert each appears in the README results section); `test_evidence_excerpts_verbatim` (every line of every README fenced block with info string `text` is found, after trailing-space stripping, in the concatenation of `results/m5/evidence/*.stdout.txt`; blocks marked `<!-- excerpt: partial -->` are compared line by line, so excerpts may skip lines but not alter them).

### Command scanner (`tests/unit/test_m6_command_scan.py`)

```python
def extract_commands(markdown: str) -> list[str]:
    """Command lines from command blocks (D5). CRLF-safe, prefix-stripped, pipe-trimmed, prompt-stripped. Skips text blocks and blocks after '<!-- untested -->'."""
def validate_command(line: str) -> list[str]:
    """Problems for one 'opsmem ...' or 'pip install ...' line: unknown subcommand, unknown option, usage error from build_parser().parse_args after placeholder substitution, unknown pip target or extra."""
OPTION_TABLE: dict[str, set[str]]  # built from build_parser()'s subparsers (argparse _actions), never hand-written
```

Placeholder substitution maps `<dir>`-style tokens to a fixed value and `$env:TEMP\...`-style paths to a fixed value; parsing never opens a file because `parse_args` does not run the command. `pip install` lines must name `-e .`, `-e ".[dev]"` or `-r requirements-dev.txt`; the extra name must be a key of `[project.optional-dependencies]`.

Document tests: `test_commands_exist_in_cli` (parametrized over README, INSTALL, HOW_TO_VALIDATE, VIDEO_SCRIPT), `test_readme_and_script_have_commands` (Requirement 9.7), and the five command names of the README quick start appear (`demo`, `evaluate`, `seed`, `inspect`, `check`).

### Document outlines

**README.md** (order fixed): title and tagline; what it is (advisory, not certification, not authorization, synthetic); the narrowed claim verbatim; quick start (six commands or fewer); the five commands, each with the command line and an excerpt from `results/m5/evidence` (`evaluate_text.stdout.txt` head and tail lines, `seed.stdout.txt`, a `demo_text.stdout.txt` summary table, `inspect.stdout.txt` lines, a `check` line set); why Relate and how storage works; results summary table with raw counts; limitations (ADR-010 list, M4 finding 8 as a documented limitation, the structural limitations); how to validate; repository layout; AI-use and reuse disclosure (names exactly Kiro, Codex and Antigravity); license line ("License: MIT, see LICENSE"); credits and rules link. A short "Project history" note keeps the V4.1 baseline statement and the "supersedes V3.1 starter pack" fact.

**docs/INSTALL.md**: supported versions and what was tested; Windows commands; Linux and WSL2 commands (marked untested with `<!-- untested -->`); pins and the Hypothesis reason; install decision D1; running the demo, tests and console script; exit codes; troubleshooting table (Requirement 4.6); recorded versions of the Clean_Install_Check (filled after task 11).

**docs/VIDEO_SCRIPT.md**: roles (the Owner records); submission cut table; narration; extended walkthrough; pre-recording checklist; screenshot suggestions.

Submission cut (target 118 s, margin 2 s; narration at about 2.3 words per second, at most 260 words in total). The tail filters (`Select-Object -First/-Last N`) are measured in task 8 against the real output and written into the table.

| Scene | Seconds | On screen and command | Narration idea (final text in the file) |
|---|---|---|---|
| 1 Problem | 0 to 20 | title card or README top; no command | A passing checklist does not show that today's conditions resemble past successful runs of this procedure version. OpsMem is an advisory second look from connected history in Relate. |
| 2 Graph and history warning | 20 to 55 | `python -m opsmem seed --out <dir>` (done before recording, output shown), `python -m opsmem inspect --store <dir> --procedure-version t4101-procedure_1-v1 \| Select-Object -First N`, then `python -m opsmem check ... --state fixtures/m4/demo/states/unfamiliar_harm.json --contract-revision 1 \| Select-Object -Last N` | Closure from the Relate graph, evidence paths, history counts; revision 1 is ADVISORY_REVIEW because properties are unfamiliar; the contract alone would pass. |
| 3 Sandbox and human refinement | 55 to 85 | `python -m opsmem check ... --contract-revision 2 \| Select-Object -Last N` | The human-authored revision 2 in TEST mode rejects the same state; replay on four held-out states: rejected harmful 2/2, no-harm states permitted 2/2; limitation: the refinement encodes the oracle's own law. |
| 4 No-harm unfamiliarity and familiar harm | 85 to 105 | `python -m opsmem demo --scenario safe_unfamiliarity`, then `python -m opsmem demo --scenario familiar_harm \| Select-Object -Last N` | Unfamiliar but harmless state still gets a review warning: the cost of the narrowed claim. Familiar-harm: revision 1 gives ELIGIBLE although the state is harmful; only revision 2 rejects. Familiarity is not safety certification. |
| 5 Results and reproducibility | 105 to 120 | `python -m opsmem evaluate \| Select-Object -First N`, then the README quick start | 809 of 931 harmful states flagged against 604 for other-procedure history; 128 of 204 no-harm drift states warned; synthetic, advisory, high review burden; no key, no hardware: `python -m opsmem demo`. |

Timing note (A: measured in `results/m5/evidence/*.meta.txt`): `demo` about 5.1 s, each `check` about 1.0 s, `seed` about 1.0 s. The scenes allow 3 s of waiting per command; the Owner may speed up the recording.

**docs/SUBMISSION.md**: title; 120-word description; long description; links (repository, rules); Relate capabilities used; third-party tools (relate-db, pytest, hypothesis, jsonschema, setuptools); AI tools used (names exactly Kiro, Codex and Antigravity, A10); license line (MIT, `LICENSE`); reuse statement; claim and limitations; Owner action checklist with rule sources (topic `relate`, video of at most 2 minutes, Devpost entry before the deadline, PR from `dev` into `main`; no license decision).

### Clean_Install_Check procedure

Run after the M6 files are committed and pushed (A15). Commands run from a PowerShell session with the repository root as the starting directory; the temporary directory is created with `New-TemporaryFile` logic outside the repository and removed afterwards.

1. `git clone --branch feature/m6-release <repo path> <tmp>\clone`; assert `Test-Path <tmp>\clone\fixtures\m1` is false.
2. `py -3.12 -m venv <tmp>\venv`; `<tmp>\venv\Scripts\python.exe -m pip --version`; `... -m pip install -e <tmp>\clone` (exit code, elapsed time, log); `... -m pip freeze > pip_freeze_phase1.txt`.
3. Phase 1 runs (working directory the clone, then a different directory such as the temporary directory): `python -m opsmem demo` (twice, outputs compared by SHA-256), `python -m opsmem demo --json`, `<tmp>\venv\Scripts\opsmem.exe demo --scenario familiar_success`, `python -m opsmem demo --nope` (expect exit 2), `python -m opsmem evaluate`, `python -m opsmem seed --out <tmp>\store`, `inspect`, `check`.
4. Phase 2: `pip install -e "<tmp>\clone[dev]"`, `pip freeze > pip_freeze_phase2.txt`, then the pytest command of Requirement 11.4 with `PYTHONPATH` unset (the package comes from the editable install).
5. Application Control check (Requirement 11.9, Owner decision 6; clarification 2026-12-08: relate-db 1.5.0 installs the module `relate`, not `relate_db`): after each `pip install`, run `python -c "import relate, pytest, hypothesis, jsonschema, attrs, referencing, rpds, opsmem"` (phase 2 only for the dev distributions), list every `.pyd` and `.dll` under the venv `Lib\site-packages` with `Get-ChildItem -Recurse -Include *.pyd,*.dll`, record whether any install or import failed with a block message, record whether any distribution was built from source or any native extension was loaded, and record the installed Hypothesis version (6.155.7, pure Python; 6.170.28 was blocked). The result (blocked: yes or no, with the file names) goes to `results/m6/clean_install/application_control.txt` and into the M6_Report.
6. Save every command, exit code, elapsed time and output under `results/m6/clean_install/`, with the host name and temporary paths replaced by `<redacted>`; save `run.ps1` with the exact commands.

## Data Models

### Command-block conventions (D5)

| Block | Scanned by Command_Scan | Scanned by Claim_Scan |
|---|---|---|
| fenced `powershell`, `bash`, `sh`, `console` | yes (lines that start an OpsMem or pip command) | yes (all text) |
| fenced `text` | no (output) | yes; README excerpts compared with `results/m5/evidence` |
| any block after the line `<!-- untested -->` | no | yes |

### Results summary values (Requirement 3.5, checked against files)

| Value | Source field |
|---|---|
| NARROW | `results/m3/scores/gate.json`, `main.outcome` |
| 809/931 | `main.recall_num`, `main.recall_den` |
| 128/204 | `main.warn_num`, `main.warn_den` |
| 809 and 604 of 931 | `main.cm_harm_flags`, `main.h0_harm_flags` |
| 0/2400 | C-prime mismatches as printed in `results/m5/evidence/evaluate_text.stdout.txt` |
| sparse STOP | `evaluate_text.stdout.txt` descriptive conditions |
| M4 revisions 1 and 2 | `results/m4/replay/scores.json` and `evaluate_text.stdout.txt` |
| 1646 passed | `results/m5/pytest_final_rerun.txt` (replaced by the M6 count when the final run exists) |

The exact key names inside `gate.json` and `scores.json` are read in task 1 and written into the test; HOW_TO_VALIDATE already documents `main.recall_num` and its siblings.

### Exit codes (from `src/opsmem/cli/main.py`)

0 completed; 2 usage error; 3 integrity failure; 4 input or prerequisite error; 5 unexpected internal error. The advisory disposition never changes an exit code.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Only the two scanners are pure functions with a generated input space. Property tests apply to them; the document, number, packaging and install checks are example tests and a recorded acceptance run (design decision D6, D8).

### Property 1: Claim scan is deterministic and line-ending independent

*For any* text, `scan_text(text)` returns the same sorted list on repeated calls, and `scan_text(text)` equals `scan_text(text with every LF replaced by CRLF)`.

**Validates: Requirements 8.6**

### Property 2: Claim scan detects every forbidden phrase and word

*For any* benign text (letters, digits, spaces and newlines that contain no forbidden wording), *any* forbidden phrase or word from the Forbidden_Wording list, and *any* insertion position, `scan_text` of the text with the phrase inserted is non-empty, and `scan_text` of the benign text is empty.

**Validates: Requirements 8.2, 8.5**

### Property 3: Command extraction ignores prefix, prompt, line endings and trailing pipes

*For any* valid OpsMem command line (a subcommand and a subset of its options with generated values), *any* interpreter prefix from {`python`, `.venv312\Scripts\python.exe`, `py -3.12`, none for the `opsmem` form}, *any* prompt from {none, `$ `, `PS> `}, *any* line ending from {LF, CRLF}, and *any* optional pipe suffix, `extract_commands` of a command block that holds the line returns the same normalized command, and lines in `text` blocks or after `<!-- untested -->` are never returned.

**Validates: Requirements 9.1, 9.4, 9.6**

### Property 4: Command validation agrees with the parser

*For any* subcommand of `build_parser()` and *any* subset of that subcommand's options with values of the right kind, `validate_command` returns no problem; *for any* such command with one added option name that is not an option of the subcommand, or with an unknown subcommand name, `validate_command` returns at least one problem.

**Validates: Requirements 9.2, 9.3, 9.5**

## Error Handling

- A missing Public_Doc fails `test_public_docs_exist` with the file name; the other document tests skip nothing silently.
- `hostname` failing to run makes `test_privacy` fail with the reason, not pass.
- An excerpt line that is not found in `results/m5/evidence` fails with the line and the README line number.
- A Clean_Install_Check step that fails is not retried silently: the failing command, exit code and output are saved, the cause is fixed in a commit, and the full check is rerun. Each failure becomes a deviation in the M6_Report.
- If `pip install -e .` fails for a missing `setuptools` or network problem, the log is saved and the Install_Guide troubleshooting table gets the entry; the failure is not hidden.
- If the console script test shows `main` does not work as an entry point, the fix is limited to `src/opsmem/cli/main.py` and recorded as a deviation (A16).

## Testing Strategy

- Property tests (Hypothesis 6.155.7, at least 100 examples each, one test per property, tagged `Feature: m6-release-docs, Property N: <title>`): Properties 1 to 4 on the scanner functions. The generators build command lines from the real parser option table, so a new CLI option is covered without editing the test.
- Example tests: packaging (seven tests), document scans (Public_Docs exist, forbidden wording, narrowed claim verbatim, required phrases, privacy, numbers, excerpts), command scan over the four documents, README and script command presence.
- Regression: the full suite (`python -m pytest tests -q`, about 15 minutes) at checkpoint 1 and at the final run; the M5 count 1646 must not drop.
- Acceptance: the Clean_Install_Check (D8, Requirement 11), recorded under `results/m6/clean_install/`.
- Independent review: Antigravity, read-only, file reads only; the prompt forbids shell commands (an earlier headless run was blocked when the reviewer tried a command, `results/m5/review_agy.md`).
- Property-based testing is not used for packaging, the README numbers, the install run or the video script: those inputs are fixed files or recorded runs.
