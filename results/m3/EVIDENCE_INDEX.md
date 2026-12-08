# M3 evidence index

Every artifact under `results/m3/` as of the single score run (commit `73bd5e7`). Files named in the task text but not produced in the run (reported as deviation D8 in `docs/M3_REPORT.md`): `score_run.txt`, `pytest_output.txt`, `pytest_exit_code.txt`, `pytest_elapsed.txt`, `memo_equality.txt`.

| Path | Content |
|---|---|
| `results/m3/start_time.txt` | Task 1.1 start time (2026-12-07T16:31:45Z) |
| `results/m3/preflight.txt` | HEAD, branch and git status at start |
| `results/m3/versions.txt` | Python 3.12.10, relate-db 1.5.0 |
| `results/m3/frozen_check.txt` | Diff of frozen paths against `6e8a5b9` (0 lines) |
| `results/m3/pytest_detector_regression.txt` | M2 and detector regression tests, 147 passed |
| `results/m3/pytest_checkpoint6.txt` | Checkpoint 6, 1163 passed, exit 0 |
| `results/m3/pytest_checkpoint9.txt` | Checkpoint 9 full suite, 1183 passed, exit 0 |
| `results/m3/timing_t4101.txt` | Task 7.3 timing on t4101 and memoization decision |
| `results/m3/predict_start.txt` | Start time of the full predict run |
| `results/m3/predict_output.txt` | Raw stdout of the original predict run |
| `results/m3/predict_run.txt` | Predict run record (original and rerun, elapsed times) |
| `results/m3/predict_exit_code.txt` | Exit code from the deterministic rerun (original not captured) |
| `results/m3/predict_checks.txt` | Label-free integrity checks, determinism, file-count correction |
| `results/m3/predictions_manifest.json` | Prediction manifest, predictions_hash 74a03173...b71b3 |
| `results/m3/predictions/` | 468 files: 432 `.jsonl.gz` prediction files and 36 `coverage.json` (12 Topologies x 3 Conditions) |
| `results/m3/stores/` | Work stores of the predict run, git-ignored, not evidence |
| `results/m3/score_output.txt` | Raw stdout of the score run |
| `results/m3/score_exit_code.txt` | Score exit code (0) |
| `results/m3/score_stderr.txt` | Score stderr (empty) |
| `results/m3/scores/gate.json` | Gate outcomes and inputs per Condition |
| `results/m3/scores/metrics.json` | All Metric_Cells (numerator, denominator, value or NA) |
| `results/m3/scores/metrics.csv` | Same metrics, CSV |
| `results/m3/scores/cross_tabs.json` | C_matched vs H0 cross-tabs, side-by-side |
| `results/m3/scores/coverage.json` | H0 coverage per Topology and direction, observed and Oracle-relative |
| `results/m3/scores/score_run.json` | Score run record (predictions commit, elapsed, validity) |
| `results/m3/scores/tables.md` | Rendered tables, copied into `docs/M3_REPORT.md` Appendix A |
| `results/m3/report_check.txt` | Check that report table values equal `metrics.json`, `gate.json`, `cross_tabs.json` |
| `results/m3/predictions_commit.txt` | Predictions commit sha, its commit timestamp and predictions_hash; written after the review from `git show`, not at commit time |
| `results/m3/EVIDENCE_INDEX.md` | This file |