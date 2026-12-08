# M6 Clean_Install_Check (task 10)

Native Windows only. Linux and WSL2 were not run. Host name, temporary paths and the user profile
path are replaced by `<redacted>` in every saved `.txt` file. The temporary clone, venv and store
were deleted after the run (`cleanup.txt`).

## Setup

- Clone of `feature/m6-release` at `9d47f9b` (local path clone, no network), outside the repository.
  `fixtures/m1` is absent in the clone (`step01_clone_head.txt`).
- `py -3.12 -m venv` (Python 3.12.10, pip 25.0.1). `PYTHONPATH` was cleared; `opsmem.__file__` is
  `<redacted>\clone\src\opsmem\__init__.py` (editable install of the clone).
- `run.ps1` runs each command through one blocking `Start-Process` and writes
  `<step>.stdout.txt`, `<step>.stderr.txt`, `<step>.meta.txt` (command, cwd, exit code, elapsed).
  `check_imports.py` holds the import probe (no `-c` quoting). `steps_summary.txt` lists all exit codes.

## Result: all steps pass

| Step | Exit | Key result |
|---|---|---|
| `pip install -e .` | 0 | opsmem 0.1.0 and relate-db 1.5.0 |
| `demo` (clone / other directory) | 0 / 0 | 13/13 matching runs; text SHA-256 identical (`d750947567161b4b643b50cb68f15ff696a2a761ceb57a67fa5aec005af47487`) |
| `demo --json` (both directories) | 0 | SHA-256 `dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852` (matches expected) |
| `opsmem --help`, `opsmem demo`, `opsmem demo --scenario familiar_success` | 0 | console script works |
| `demo --nope` | 2 | `error: unrecognized arguments: --nope` |
| `evaluate` (both directories) | 0 | official M3 gate outcome NARROW |
| `seed --out`, `inspect`, `check` rev 1 / rev 2 | 0 | ADVISORY_REVIEW / REJECT |
| `pip install -e ".[dev]"` | 0 | pytest 9.2.0, hypothesis 6.155.7, jsonschema 4.26.0 and dependencies |
| six test files of Requirement 11.4 | 0 | 60 passed, 3 skipped (`fixtures/m1 not present (clean clone)`, `test_m5_demo_bundle.py` lines 24, 33, 69) |

Files: `pip_freeze_phase1.txt`, `pip_freeze_phase2.txt`, `step02_pip_version.stdout.txt`,
`step02_python_version.stdout.txt`, `native_extensions_phase{1,2}.txt`, `p{1,2}_imports.stdout.txt`,
`application_control.txt`, `demo_hashes.txt`.

Application Control: no native extension was blocked. `.pyd` files: `relate\_native.pyd` (relate-db),
and in phase 2 `rpds\rpds.cp312-win_amd64.pyd`. All imports succeed. See `application_control.txt`.

## Deviations

1. Run 1 recorded blank exit codes: `Process.ExitCode` was empty because the process handle was not
   cached. Fixed in `run.ps1` (`$null = $p.Handle`) and the check was rerun.
2. Run 1 probed the module name `relate_db`; relate-db 1.5.0 installs the module `relate`.
   Fixed in `check_imports.py`. Requirement 11.9 and the design text name `relate_db`; this is a
   wording inaccuracy in the spec, not a package defect. Task 11 and the report should say `relate`.
3. Run 2 redaction was case-sensitive, so one pip log line kept a lower-case temporary path. Fixed in
   `run.ps1` (case-insensitive redaction) and the check was rerun; the saved files are from that final run.
4. The pip freeze files contain `-e git+file:///<repo>@9d47f9b...#egg=opsmem`
   (the clone's origin, which is the local repository path); `<repo>` stands for the local repository path of the Owner's workspace (a local repository path, not a user profile or host name),
   not a temporary path or host name, and was left unredacted.
5. Commit `9d47f9b` (`.kiro` status files) was pushed before the run so the clone matches the pushed
   branch. No repository file needed a fix; no failure was caused by an uncommitted file or a wrong
   instruction in a document.
