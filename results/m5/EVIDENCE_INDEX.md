# M5 evidence index

Raw outputs under `results/m5/`. Temporary paths and the host name are redacted as `<redacted>`. Every evidence run (task 12) has `<name>.stdout.txt`, `<name>.stderr.txt` and `<name>.meta.txt` (command, exit code, elapsed seconds, SHA-256 and size of the raw stdout bytes) under `results/m5/evidence/`. Runs used `PYTHONPATH=src`, `.venv312` Python 3.12.10, one blocking `Start-Process` per run. The stdout files have temp paths redacted, so the SHA-256 in each meta file is of the raw bytes before redaction.

## Earlier outputs (tasks 1 to 11, one level up)

- `start_time.txt`: UTC start time of M5 (2026-12-07).
- `preflight.txt`: start commit c1ef444, branch, `git status --short` before work, and the finding on the `fixtures/m1_demo` deletions.
- `versions.txt`: Python 3.12.10, relate-db 1.5.0, platform.
- `frozen_check.txt`: Frozen_Paths check at task 1 against base c1ef444; empty diff.
- `frozen_check_cp2.txt`: same check at checkpoint 2; empty diff.
- `probe_readonly_store.txt`: a store built from the four seed files reopens read-only, queries and `assess` work, counts unchanged, a write on the read-only handle is rejected (no deviation D-M5-1 needed).
- `prop9_before_fix.txt`: rewritten Property 9 run against the unfixed gateway; the added mutations fail (SIMULATED_RAN where a failed-closed result is expected).
- `negative_check.txt`: rewritten Property 9 on the old code (cfbdb49) versus the fixed code; the added mutations fail on old code and pass on new code (one-off per-mutation run: 100 examples each; the committed test runs 100 examples in total).
- `pytest_checkpoint1.txt`: full suite at checkpoint 1, 1469 passed, exit 0, 12 min 10 s.
- `pytest_checkpoint2.txt`: full suite at checkpoint 2, exit 0, 14 min 59 s, plus the post-commit bundle test result.
- `demo_bundle_build.txt`: `demo_bundle build` command, the six bundle files with sizes and SHA-256, manifest SHA-256 e08a40e3..., no CR bytes, files not ignored by git.

## Final checks (task 15.1)
- `pytest_final.txt`: full suite on `bc78bc5` with `-q -rs`, 1612 passed, 0 skipped, `EXIT_CODE: 0`, `ELAPSED: 00:14:41` (881.3 s).
- `frozen_check_final.txt`: Frozen_Paths check against c1ef444, tracked and untracked; both lists empty.
- `clean_clone_final/`: clean-clone rerun on `bc78bc5` (same commands and redaction as `clean_clone/`): `demo` 13/13, `demo --json` hash dbed3364...3852, `seed`, 7 x `check`, `inspect` exit 0 with hashes equal to task 12, 3 pytest files 21 passed and 3 skipped (reason `fixtures/m1 not present (clean clone)`), `bundle_size.txt`, `hash_compare_task12.txt`, `README.md` with deviations.

## Review fixes (task 15.3)
- `review_agy.md`: Antigravity read-only review (task 15.2) with the final disposition of each finding.
- `pytest_final_rerun.txt`: full suite after the review fixes, `-q -rs`, 1646 passed, 0 skipped, `EXIT_CODE: 0`, `ELAPSED: 00:14:56` .
- `frozen_check_rerun.txt`: Frozen_Paths check against c1ef444; empty lists.
- `clean_clone_rerun/`: clean-clone smoke on `95a285c` (`demo`, `demo --json` hash dbed3364...3852, `seed`, one `check`, `inspect`, 3 test files 49 passed and 3 skipped), `README.md` with the import-check rerun note.

## Evidence runs (task 12, `evidence/`)

- `demo_text.*`: `demo` text, exit 0, 13 of 13 runs match.
- `demo_json_1.*`, `demo_json_2.*`: `demo --json` twice, exit 0 each.
- `demo_json_compare.txt`: SHA-256 of both JSON outputs (dbed3364...3852) and `byte_identical: True`.
- `evaluate_text.*`, `evaluate_json.*`: `evaluate` text and `--json`, exit 0.
- `seed.*`: `seed --out <redacted>\store` (temp path outside the repository), exit 0, counts printed. The store was deleted afterwards.
- `check_<scenario>_r<N>.*`: seven `check --json` runs against that store (familiar_success r2, unfamiliar_harm r1 and r2, safe_unfamiliarity r2, missing_evidence r2, stale_evidence r2, missing_edge_limitation r1), all exit 0. The spec text said six; `fixtures/m4/demo/scenarios.json` gives seven runs that use `history_procedure_1.json` with `topology_view_2.json` (the seed store): unfamiliar_harm has two revisions and missing_edge_limitation has its first run on `topology_view_2` (its other two runs use the cx07 topology, and familiar_harm, new_version and sparse_history use other histories). Discrepancy recorded here.
- `check_disposition_comparison.csv`: observed versus expected disposition for the seven runs; all match. Note: `check_unfamiliar_harm_r1` and `check_missing_edge_limitation_r1` have byte-identical output (same SHA-256), so the two state files yield the same first state although the files differ.
- `inspect.*`: `inspect --procedure-version t4101-procedure_1-v1 --store <store>`, exit 0.
- `usage_error.*`: `check --bogus`, exit 2, stdout empty, argparse message on stderr.
- `missing_prerequisite.*`: `demo` on a catalog copy in a temp dir with `fixtures/m4/demo/states/familiar_success.json` removed, exit 4, stdout empty. The copy was deleted afterwards.
- `frozen_check_task12.txt`: Frozen_Paths diff against c1ef444 is empty, no untracked files in them, `results/m3` and `results/m4` unchanged, and `git status --short` before the evidence commit.
