# M6 Clean_Install_Check rerun (task 12.3)

Native Windows only. Linux and WSL2 were not run. Rerun after the install instructions changed
(`docs/INSTALL.md` step 7: the `fixtures/m1` statement and the clean-clone subset command). The first run
is kept as history in `results/m6/clean_install/`.

## Setup

- Same procedure as `results/m6/clean_install/run.ps1` (copy in this directory), with three changes: the
  test step runs the clean-clone subset command exactly as documented in `docs/INSTALL.md` step 7 (a)
  (`-rs -q`), an extra step runs the eight M4 test files that read `fixtures/m1` without a skip guard,
  and the redaction also covers the doubled-backslash form of a path (as printed in Python reprs) and
  replaces the local repository path with `<repo>`.
- Clone of `feature/m6-release` at `186cb734be707139eec2edcc3a48d37315884b75` (the pushed fix commit;
  `step01_clone_head.txt`), local path clone, outside the repository. `fixtures/m1` is absent in the clone.
- `py -3.12 -m venv` (Python 3.12.10, pip 25.0.1). `PYTHONPATH` cleared; `opsmem` is imported from the
  clone's editable install. Host name, temporary paths and the user profile path are `<redacted>`; the local
  repository path is `<repo>`. Redaction is case-insensitive. The temporary clone, venv and store were deleted
  (`cleanup.txt`).
- One blocking `Start-Process` per command; `<step>.stdout.txt`, `.stderr.txt` and `.meta.txt` (command, cwd,
  exit code, elapsed). `steps_summary.txt` lists all exit codes.

## Result

| Step | Exit | Key result |
|---|---|---|
| `pip install -e .` | 0 | opsmem 0.1.0 and relate-db 1.5.0 |
| `demo` (clone / other directory) | 0 / 0 | text SHA-256 identical (`d750947567161b4b643b50cb68f15ff696a2a761ceb57a67fa5aec005af47487`) |
| `demo --json` (both directories) | 0 | SHA-256 `dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852` (matches expected) |
| `opsmem --help`, `opsmem demo`, `opsmem demo --scenario familiar_success` | 0 | console script works |
| `demo --nope` | 2 | usage error |
| `evaluate` (both directories) | 0 | gate outcome NARROW |
| `seed`, `inspect`, `check` rev 1 / rev 2 | 0 | ADVISORY_REVIEW / REJECT |
| `pip install -e ".[dev]"` | 0 | pytest 9.2.0, hypothesis 6.155.7, jsonschema 4.26.0 and dependencies |
| clean-clone subset command (`p2_pytest`) | 0 | 64 passed, 3 skipped (`fixtures/m1 not present (clean clone)`, `test_m5_demo_bundle.py` lines 24, 33, 69), 63.77 s |
| eight M4 files without a skip guard (`p2_pytest_m4_unguarded`, `--continue-on-collection-errors`) | 1 (expected) | 15 passed, 44 failed, 39 errors, all missing `fixtures/m1/t4101/...` (19, 2, 16, 4, 25, 1, 5 and 11 failures and errors in `test_m4_contract_store`, `_contract_fixtures`, `_demo_scenarios`, `_authoring_isolation`, `_replay_synthetic`, `_base_parity`, `_contracts_relate`, `_gateway_relate`) |

The first run's six files gave 60 passed and 3 skipped; the four extra passes are the new non-vacuous
command-scan tests. The `pip freeze` package list equals the first run's.

## Deviations

1. The first attempt of this rerun stopped the M4 step at one collection error and left a user-profile path
   in doubled-backslash form in `p2_pytest_m4_unguarded.stdout.txt`. The harness was fixed (`--continue-on-collection-errors`,
   doubled-backslash redaction) and the whole check was rerun; the saved files are from that final run. A scan of
   the saved files for the host name, the user profile path and the repository path found none.
2. The pip freeze files contain `-e git+file:///<repo>@186cb73...#egg=opsmem` (the local repository path is
   shown as `<repo>`).
