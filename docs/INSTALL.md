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

7. To run the test suite, install the `dev` extra and run pytest. The full suite takes about 15 minutes.

```powershell
python -m pip install -e ".[dev]"
python -m pytest tests -q
```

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
| The test suite seems to hang | The full suite takes about 12 minutes (1665 tests in the latest recorded run, `results/codex_review/pytest_full_rerun.txt`). | Wait, or run a subset, for example `python -m pytest tests/unit -q`. |
| `ModuleNotFoundError: No module named 'relate'` | OpsMem was installed without its dependency (for example with `--no-deps`). | Run `python -m pip install -e .` without `--no-deps`. |

## Recorded clean install

filled after the Clean_Install_Check
