# M4 evidence index

Advisory procedure-specific familiarity, synthetic evidence, not authorization. Report: `docs/M4_REPORT.md`.

| File | Content |
|---|---|
| `results/m4/start_time.txt` | Start timestamp (2026-12-07T14:12:09-05:00) |
| `results/m4/preflight.txt` | Start HEAD, branch, git status |
| `results/m4/frozen_check.txt` | Frozen-path diff against `6e8a5b9` (empty) |
| `results/m4/versions.txt` | Python 3.12.10, relate-db 1.5.0 |
| `results/m4/probe/PROBE_SUMMARY.md`, `probe_results.json`, `probe_stdout.txt` | Cypher probe for contract persistence (55 statements, 0 mismatches) |
| `results/m4/pytest_m2_regression.txt` | M2 closure/unread tests unmodified (18 passed) |
| `results/m4/pytest_checkpoint1.txt` | 1340 passed, exit 0 |
| `results/m4/pytest_checkpoint2.txt` | 1395 passed, exit 0 |
| `results/m4/pytest_checkpoint3.txt` | Full suite, 1462 passed, exit 0 (`pytest_checkpoint3.err.txt` is an empty stderr capture and is not committed) |
| `results/m4/pytest_final.txt` | Final full suite, 1462 passed, exit 0, 573 s (`pytest_final.err.txt` is empty and not committed) |
| `results/m4/final_checks.txt` | Frozen-path, unchanged-file and contract-fixture history checks |
| `results/m4/review_agy.md` | Read-only Antigravity review, findings and dispositions |
| `results/m4/authoring_transcript.txt` | Authoring script output: id resolution, cross-checks, contract hashes |
| `results/m4/contract_commit.txt` | Contract commit `8bedcf5`, timestamp and hashes |
| `results/m4/demo_build_log.txt` | Demo builder: 9 scenarios, 13 runs, 0 adjustments, holdout-pair check |
| `results/m4/replay/predict_stdout.txt`, `predict_stderr.txt`, `predict_exit_code.txt` | Predict phase run |
| `results/m4/replay/predictions.json`, `predictions_manifest.json` | Eight assessments (4 states, r1 and r2), SHA-256 `9205acce...3e57` |
| `results/m4/replay/predictions_commit.txt` | Predictions commit `d8ac803` before any label was read |
| `results/m4/replay/score_stdout.txt`, `score_stderr.txt`, `score_exit_code.txt` | Single score run |
| `results/m4/replay/scores.json`, `scores.md` | Per-state results and raw counts for r1 and r2 |

Related fixtures: `fixtures/m4/contracts/` (r1, r2), `fixtures/m4/provenance/id_resolution.json`, `fixtures/m4/demo/` (scenarios, states). Private build-time labels: `fixtures/m4/private/demo_labels.json`.
