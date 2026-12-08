# M5 task 13: clean-clone acceptance check

Commit under test: `fe19e6c5962ffa0bcbea2c365cdc649ab312b9f4` (feature/m5-cli, pushed; the only change after task 12 is the `.kiro` task-status commit). Clone made with `git clone --branch feature/m5-cli <main-repo> <temp>\clone` (local path, no network). The clone has no `fixtures/m1` directory (`clone.txt`). Interpreter: `.venv312` Python 3.12.10, `PYTHONPATH=<clone>\src`, working directory the clone. One blocking `Start-Process` per run. Temp paths and the host name are redacted as `<redacted>`; the main repository path appears nowhere in the outputs. The temp clone and store were deleted afterwards.

| Run | Exit | Result |
| --- | --- | --- |
| `git clone` | 0 | no `fixtures/m1` in the clone |
| `demo` | 0 | 13/13 runs match, 9 Scenarios (`demo_text.stdout.txt`) |
| `demo --json` | 0 | SHA-256 dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852, equal to the repo run (`demo_json_compare.txt`) |
| `seed --out <redacted>\store` | 0 | same stdout hash as task 12 |
| `check` x7 (familiar_success r2, unfamiliar_harm r1 and r2, safe_unfamiliarity r2, missing_evidence r2, stale_evidence r2, missing_edge_limitation r1) | 0 each | stdout SHA-256 equal to the task 12 run for every one of the seven (`*.meta.txt` here against `results/m5/evidence/`) |
| `inspect --procedure-version t4101-procedure_1-v1 --store ...` | 0 | same stdout hash as task 12 |
| pytest (3 files, `-q -rs`) | 0 | 21 passed, 3 skipped, all three with reason `fixtures/m1 not present (clean clone)` (`pytest.stdout.txt`) |

Seven `check` runs, not six: the task text says six, `results/m5/EVIDENCE_INDEX.md` explains why seven runs use the seed store.

Import location: `import_check.stdout.txt` shows `opsmem` is imported from `<redacted>\clone\src\opsmem\__init__.py`. Inside a pytest session, a temporary probe test in the clone (`pytest_import_probe.stdout.txt`, deleted from the clone after the run) printed the same clone path, so pytest's `pythonpath = ["src"]` resolves to the clone and not the main repository.

Bundle size and manifest hash: `bundle_size.txt` (7 committed files, 285130 bytes, manifest SHA-256 e08a40e3f64725b7dc92abed297ed9ef32ddf1332de328fc2cfd8816dbfe05ba).

## Deviations

No step failed because of an uncommitted file or an absolute path; no source change or recommit was needed. Harness deviations:

1. D-M5-13-1: The first `python -c "import opsmem; print(opsmem.__file__)"` run failed (exit 1, SyntaxError) because `Start-Process -ArgumentList` split the argument at the space. Raw failure is not kept. The check was repeated as `-c "import opsmem;print(opsmem.__file__)"` in a second fresh clone of the same commit (exit 0). The first pass left an incorrect `import_check` file set that was overwritten.
2. D-M5-13-2: The pytest command line used `-p no:cacheprovider` in addition to the task's arguments so the run does not write `.pytest_cache` in the clone; `pytest.meta.txt` shows the task's command without that flag.
3. D-M5-13-3: The import-in-pytest probe needed a temporary file `tests/_probe_import_m5cc.py` in the clone only. It was removed before the clone was deleted.
4. D-M5-13-4: Redaction replaces temp paths and host name by `<redacted>`; `stdout_sha256_raw` in each meta file is the hash of the bytes before redaction (equal to the task 12 hashes where the output has no path).