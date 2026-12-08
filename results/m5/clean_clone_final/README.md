# M5 task 15.1: clean-clone rerun on the final commit

Commit under test: `bc78bc5a7d9ba4fea35a8a61e1ce59c6e4c54c26` (feature/m5-cli, pushed; the commit that carries the final task status before task 15.1). The commit that adds this evidence changes only `results/`, `docs/` and `.kiro` files. Same procedure, commands and redaction as `results/m5/clean_clone/README.md`: `git clone --branch feature/m5-cli <main-repo> <temp>\clone` (local path, no network), no `fixtures/m1` in the clone (`clone.txt`), `.venv312` Python 3.12.10, `PYTHONPATH=<clone>\src`, working directory the clone, one blocking `Start-Process` per run. Temp paths, the main repository path and the host name are redacted as `<redacted>`. The temp clone and store were deleted afterwards.

| Run | Exit | Result |
| --- | --- | --- |
| `git clone` | 0 | no `fixtures/m1` in the clone |
| `demo` | 0 | `matching runs: 13/13`, stdout SHA-256 equal to task 13 (`demo_text.meta.txt`) |
| `demo --json` | 0 | SHA-256 dbed3364990a9e2b6cd2fa1ecab6739869a917448b993258e82efacb156a3852, equal to the expected value (`demo_json_compare.txt`) |
| `seed --out <redacted>\store` | 0 | stdout hash equal to task 12 |
| `check` x7 | 0 each | stdout hash equal to task 12 for every one (`hash_compare_task12.txt`) |
| `inspect --procedure-version t4101-procedure_1-v1 --store ...` | 0 | stdout hash equal to task 12 |
| pytest (3 files, `-q -rs`) | 0 | 21 passed, 3 skipped, all three with reason `fixtures/m1 not present (clean clone)` (`pytest.stdout.txt`) |
| import location | 0 | `opsmem` imported from `<redacted>\clone\src\opsmem\__init__.py` (`import_check.stdout.txt`) |

Bundle: 7 committed files, 285130 bytes, manifest SHA-256 e08a40e3f64725b7dc92abed297ed9ef32ddf1332de328fc2cfd8816dbfe05ba (`bundle_size.txt`), unchanged from task 13.

## Deviations

1. D-M5-15-1: The first import check inside the main script exited 1 (SyntaxError) because `Start-Process -ArgumentList` splits an unquoted argument at the space. It was repeated with the argument embedded in quotes in a second fresh clone of the same commit (exit 0); the failed output was overwritten.
2. D-M5-15-2: As in task 13, pytest ran with the additional `-p no:cacheprovider`; the `pytest_import_probe` step of task 13 was not repeated (the import check shows the clone path).
3. D-M5-15-3: The `check` and `inspect` hash comparison here is done by a script (`hash_compare_task12.txt`) against `results/m5/evidence/*.meta.txt`; hashes are of the raw stdout bytes before redaction.
