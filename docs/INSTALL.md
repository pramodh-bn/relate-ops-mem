# Install guide

This guide installs OpsMem from a clone and runs the demo. OpsMem is advisory procedure-specific familiarity computed from connected history in a Relate graph. It is not safety certification and not authorization. The evaluation behind it is synthetic.

## What you need

- Python 3.12. Tested: 3.12.10 on native Windows 11. No other Python version and no other operating system was tested.
- Git and a clone of the repository.
- Access to PyPI while `pip install` runs. After the install, nothing needs the network.
- No key, no account, no hardware, no LLM and no paid service. The runtime dependency is one package, `relate-db==1.5.0`.

The system default `python` on the development machine was Python 3.15.1. It is outside the supported range (`requires-python = ">=3.12,<3.13"`) and is unsupported. On Windows, select Python 3.12 with the launcher: `py -3.12`.

## Windows (PowerShell), tested

1. Clone the repository and enter it.

```powershell
git clone https://github.com/pramodh-bn/relate-ops-mem.git
cd relate-ops-mem
```

2. Create a virtual environment with Python 3.12 and check the version.

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe --version
```

The second line prints `Python 3.12.x`. If it prints anything else, stop and see the troubleshooting table.

3. Activate the environment. If your execution policy blocks the activation script, skip it and call `.\.venv312\Scripts\python.exe` directly in every command below.

```powershell
.\.venv312\Scripts\Activate.ps1
```

4. Install OpsMem (editable) with its runtime dependency.

```powershell
python -m pip install -e .
```

5. Run the demo. It runs 13 runs over 9 scenarios from the committed demo data and exits with code 0 when every run matches its expected result. It takes about 5 seconds.

```powershell
python -m opsmem demo
```

6. The installation also provides the `opsmem` console script. It is the same program.

```powershell
opsmem demo --scenario familiar_success
```

7. To run tests, install the `dev` extra first.

```powershell
python -m pip install -e ".[dev]"
```

**The full suite needs `fixtures/m1`.** That directory (about 28 MB, 148 files) is generated locally and ignored by Git, so a fresh clone does not have it. Several M4 test files read it without a skip guard and fail on a clean clone (44 failed and 39 errors in the recorded run, `results/m6/clean_install_final/p2_pytest_m4_unguarded.stdout.txt`): `test_m4_contract_store.py`, `test_m4_contract_fixtures.py`, `test_m4_contracts_relate.py`, `test_m4_gateway_relate.py`, `test_m4_demo_scenarios.py`, `test_m4_base_parity.py`, `test_m4_authoring_isolation.py` and `test_m4_replay_synthetic.py`. Three M5 bundle tests skip with a stated reason; the files above fail instead of skipping.

(a) Clean-clone subset, without `fixtures/m1` (the M5 bundle, demo and CLI tests and the M6 tests; about 1 to 2 minutes; three tests skip with the reason `fixtures/m1 not present (clean clone)`):

```powershell
python -m pytest tests/unit/test_m5_demo_bundle_props.py tests/integration/test_m5_demo_bundle.py tests/integration/test_m5_cli_demo.py tests/unit/test_m6_claim_scan.py tests/unit/test_m6_command_scan.py tests/unit/test_m6_packaging.py -rs -q
```

(b) Full suite (about 13 minutes). Generate `fixtures/m1` first. Generation is deterministic and takes about 2 to 3 minutes. Run it only where `fixtures/m1` does not exist yet, because `generate` refuses to replace a directory that carries a FROZEN marker.

```powershell
python -m opsmem.fixtures generate --out fixtures/m1
python -m opsmem.fixtures verify --out fixtures/m1 --check-sources
python -m pytest tests -q
```

`verify` prints `verify OK (full manifest)`.
`pip install -r requirements-dev.txt` installs the same pinned packages as the runtime dependency plus the test tools, but it does not install OpsMem itself. Use it together with the editable install:

```powershell
python -m pip install -r requirements-dev.txt
```

### Other commands

The five subcommands are `seed`, `inspect`, `check`, `evaluate` and `demo`. Each takes `--help`.

```powershell
python -m opsmem --help
python -m opsmem evaluate
python -m opsmem seed --out <new-store-dir>
```

## Linux and WSL2, untested

No run on Linux or WSL2 is recorded for this project (ADR-002 defers it). The commands below are the same steps with POSIX syntax. Treat them as untested.

<!-- untested -->
```bash
git clone https://github.com/pramodh-bn/relate-ops-mem.git
cd relate-ops-mem
python3.12 -m venv .venv312
source .venv312/bin/activate
python -m pip install -e .
python -m opsmem demo
```

<!-- untested -->
```bash
python -m pip install -e ".[dev]"
python -m pytest tests -q
```

## Pins

| Package | Pin | Where |
|---|---|---|
| relate-db | 1.5.0 | runtime dependency, `pyproject.toml` |
| pytest | 9.2.0 | `dev` extra, `requirements-dev.txt` |
| hypothesis | 6.155.7 | `dev` extra, `requirements-dev.txt` |
| jsonschema | 4.26.0 | `dev` extra, `requirements-dev.txt` |

`jsonschema` is imported by the fixture tooling (`opsmem.fixtures`), not by the CLI.

Hypothesis is pinned to 6.155.7 because that is the newest release shipped as a pure-Python wheel. On the development machine, Windows Application Control blocked the native extension (`.pyd`) shipped in release 6.170.28, so the import failed. The pin avoids a native extension for Hypothesis. See `docs/M1_REPORT.md`, deviation D1.

## Install decision: editable install from a clone

The supported install is editable, from a clone. The demo data lives in the repository (`fixtures/m4` and `fixtures/m5/demo_bundle`), not inside the Python package. The commands find it as follows:

- `opsmem` looks for the demo catalog upward from the current directory, then from the location of the package. With an editable install, the package location is inside your clone, so the commands work from any directory.
- `--root <clone-dir>` names the clone explicitly. `seed`, `demo` and `evaluate` accept it. Use it if the automatic search fails.
- A regular (non-editable) wheel installs only the Python package. It does not contain the demo data, so `demo` would stop with exit code 4. A wheel-only install is not supported, and nothing is published to PyPI.

```powershell
python -m opsmem demo --root <clone-dir>
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | The command ran to completion. Any advisory disposition still gives 0. |
| 2 | Usage error (missing or unknown argument). |
| 3 | Integrity failure (for example, the demo bundle does not match its manifest, or a demo run differs from its expected result). |
| 4 | Input or prerequisite error (for example, a missing file, a store directory that exists, or a repository root that is not found). |
| 5 | Unexpected internal error. |

## Troubleshooting

| Symptom | Cause | Remedy |
|---|---|---|
| `pip install` reports that the package requires a different Python, or `.venv312\Scripts\python.exe --version` is not 3.12 | The virtual environment was created with another Python. `requires-python` is `>=3.12,<3.13`. | Delete the environment folder and create it again with `py -3.12 -m venv .venv312`. Install Python 3.12 if `py -3.12` is not found. |
| `python --version` prints 3.15 (or any version other than 3.12) | The system default `python` is not 3.12, and the environment is not activated. | Activate the environment (`.\.venv312\Scripts\Activate.ps1`) or call `.\.venv312\Scripts\python.exe` directly. |
| An import fails with a message that Windows Application Control or a code-integrity policy blocked a `.pyd` or `.dll` file | The policy on the machine blocks a native extension. This blocked Hypothesis 6.170.28 on the development machine. | Install the pinned versions only (`python -m pip install -e ".[dev]"` or `-r requirements-dev.txt`), which use the pure-Python Hypothesis 6.155.7. Do not upgrade the pins. `relate-db` ships a native extension, so the runtime itself needs the policy to allow it. |
| `error: repository root not found (demo catalog missing)` (exit 4) | The commands could not find the clone: the install is not editable, or the clone was moved or deleted. | Run `python -m pip install -e .` again from the clone, or pass `--root <clone-dir>`. |
| `error: the following arguments are required: ...` (exit 2) | A required option is missing, for example `--store` or `--out`. | Add the named options. `python -m opsmem <command> --help` lists them. |
| `error: output path already exists; nothing was changed` (exit 4) | The `--out` directory of `seed` already exists. `seed` never writes into an existing path. | Choose a path that does not exist, or remove the old store directory. |
| `error: demo bundle does not match its manifest: ...` (exit 3) | A committed demo file was edited, or line endings were converted by Git on checkout. | Restore the files (`git checkout -- fixtures`) and keep the repository's `.gitattributes`. A listed missing file gives exit 4 instead. |
| The test suite seems to hang | The full suite takes about 13 minutes (1708 tests in the latest recorded run, `results/m6/pytest_final_rerun.txt`, commit 186cb73). | Wait, or run the clean-clone subset from step 7. |
| Many M4 tests fail with a missing-file error for `fixtures/m1/...` | `fixtures/m1` is not in the clone (it is generated locally and ignored by Git). | Generate it (step 7, part b) or run the clean-clone subset (step 7, part a). |
| `ModuleNotFoundError: No module named 'relate'` | OpsMem was installed without its dependency (for example with `--no-deps`). | Run `python -m pip install -e .` without `--no-deps`. |

## Recorded clean install

Date: 2026-12-08. Native Windows 11 only. Linux and WSL2 were not run. Raw files: `results/m6/clean_install_final/` (summary: `results/m6/clean_install_final/README.md`). This is a rerun made after the install instructions changed (the `fixtures/m1` statement and the clean-clone subset command). The first run, kept as history, is in `results/m6/clean_install/` (commit `9d47f9b`, 60 passed and 3 skipped in the same six files before the command-scan tests were strengthened).

Method: a local clone of branch `feature/m6-release` at commit `186cb73`, outside the repository and without `fixtures/m1`, and a new virtual environment made with `py -3.12` (Python 3.12.10, pip 25.0.1).

| Step | Exit code | Result |
|---|---|---|
| `pip install -e .` | 0 | opsmem 0.1.0 (editable) and relate-db 1.5.0 |
| `python -m opsmem demo`, from the clone and from another directory | 0 and 0 | 13 of 13 runs match over 9 scenarios; the text output is byte-identical (SHA-256 `d750947567161b4b643b50cb68f15ff696a2a761ceb57a67fa5aec005af47487`) |
| `python -m opsmem demo --json`, both directories | 0 and 0 | SHA-256 `dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852` |
| `opsmem --help`, `opsmem demo`, `opsmem demo --scenario familiar_success` | 0 | the console script works |
| `python -m opsmem demo --nope` | 2 | usage error |
| `python -m opsmem evaluate`, both directories | 0 | gate outcome NARROW |
| `seed`, `inspect`, `check` (revision 1 and 2) | 0 | ADVISORY_REVIEW and REJECT |
| `pip install -e ".[dev]"` | 0 | pytest 9.2.0, hypothesis 6.155.7, jsonschema 4.26.0 and their dependencies |
| the clean-clone subset command of step 7 (a), exactly as written there | 0 | 64 passed, 3 skipped (reason `fixtures/m1 not present (clean clone)`), 63.77 s in the recorded run |
| eight M4 test files that read `fixtures/m1` without a skip guard | 1 (expected) | 15 passed, 44 failed, 39 errors, all `FileNotFoundError` for `fixtures/m1/...` |

Installed versions (`pip freeze` after phase 2, `results/m6/clean_install_final/pip_freeze_phase2.txt`; identical package list in the first run): attrs 26.1.0, colorama 0.4.6, hypothesis 6.155.7, iniconfig 2.3.1, jsonschema 4.26.0, jsonschema-specifications 2025.9.1, opsmem 0.1.0 (editable), packaging 26.4, pluggy 1.7.0, Pygments 2.21.0, pytest 9.2.0, referencing 0.37.0, relate-db 1.5.0, rpds-py 2026.9.1, sortedcontainers 2.4.0, typing_extensions 4.16.0. Phase 1 (`results/m6/clean_install_final/pip_freeze_phase1.txt`) holds opsmem and relate-db 1.5.0 only.

Application Control: no block. Windows Application Control was active, and no pip error, import error or blocked-file message occurred. Two native extensions were installed and loaded: `relate\_native.pyd` (relate-db, phase 1) and `rpds\rpds.cp312-win_amd64.pyd` (rpds-py, phase 2). Hypothesis 6.155.7 contains no `.pyd`. No `.dll` file was installed. Every dependency imported without error: `relate` (the module installed by relate-db 1.5.0), `pytest`, `hypothesis`, `jsonschema`, `attrs`, `referencing`, `rpds` and `opsmem`. The block of the native extension in Hypothesis 6.170.28 was seen earlier (`docs/M1_REPORT.md`, deviation D1) and was not retested. Details of the first run: `results/m6/clean_install/application_control.txt`; the rerun lists the same two native extensions in `results/m6/clean_install_final/native_extensions_phase1.txt` and `native_extensions_phase2.txt` and imported every dependency (`p2_imports.stdout.txt`).