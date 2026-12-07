# How to check that OpsMem is on track

Three levels of checking, from five minutes with no setup to a full technical re-run. Each check says what you should see and what a problem would look like.

## Level 1: no setup (about 5 minutes, anyone)

1. **Milestones were reviewed and merged in order.** Open https://github.com/pramodh-bn/relate-ops-mem/pulls?q=is%3Apr+is%3Amerged.
   - Expect one pull request per milestone (M1 close-out, M2, M2 fixes, M3), each with a description of what it contains.
   - A problem would be large unreviewed merges, or a milestone merged before its predecessor.
2. **Decisions are written down.** Open `docs/DECISION_RECORD.md`.
   - Expect entries ADR-001 to ADR-007, each with a date and "owner approved", including the frozen plan (ADR-004), M3 GO (ADR-006) and the accepted NARROW result (ADR-007).
3. **Independent reviews exist.** Open `docs/M1_CODEX_REVIEW.md` and `docs/M2_CODEX_REVIEW.md`, and the files `results/m*/agy_review_*.md`.
   - Expect written findings and, in the matching milestone report, how each finding was resolved.
4. **The headline result matches the source file.** Open `results/m3/scores/gate.json`. Under `main` you should see:
   - `"outcome": "NARROW"`;
   - `recall_num` 809 and `recall_den` 931;
   - `warn_num` 128 and `warn_den` 204;
   - `cm_harm_flags` 809 and `h0_harm_flags` 604.

   These must equal the numbers in `docs/STATUS_REPORT.md` and `docs/M3_REPORT.md`. Any mismatch means the report is wrong.

## Level 2: check that the experiment was fair (about 10 minutes, someone comfortable with Git)

Run these in the repository folder:

```
git log --oneline --date=iso --format="%h %ad %s" -- docs/PREREG.md
```
Expect the commit that marks the plan FROZEN (`6e8a5b9`) to be dated before any M2 or M3 work.

```
git log --oneline e404e73^..73bd5e7
```
Expect this order, oldest at the bottom:
- `e404e73`: evaluation code committed;
- `5e63449`: predictions committed;
- `73bd5e7`: scores.

The predictions were saved before the true outcomes were read. If scores appeared before predictions, the experiment would not be valid.

```
git diff --name-only 6e8a5b9 HEAD -- docs/PREREG.md docs/EXPERIMENT_PROTOCOL.md src/opsmem/simulator src/opsmem/fixtures src/opsmem/domain
```
Expect no output. The frozen plan and the simulator have not changed since the freeze. Any file listed here would need an explanation.

## Level 3: re-run everything (about 45 minutes, an engineer on Windows)

Setup, once:
```
py -3.12 -m venv .venv312
.venv312\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:PYTHONPATH = "src"
```

1. **Automated tests.**
   ```
   .venv312\Scripts\python.exe -m pytest tests -q
   ```
   Expect about 1,184 passed and 0 failed, in about 8 to 10 minutes. Any failure is a problem to report.
2. **Rebuild the test world and check it is identical.**
   ```
   .venv312\Scripts\python.exe -m opsmem.fixtures generate --out $env:TEMP\m1_check
   .venv312\Scripts\python.exe -m opsmem.fixtures verify --out fixtures/m1 --check-sources
   ```
   This assumes `fixtures/m1` was generated locally; it is not stored in Git because of its size. Expect `verify OK`. Then compare `$env:TEMP\m1_check\private\manifest.json` with `results/m1/manifest_reproducible.json`: the file hashes must match.
3. **Check the saved predictions are intact.**
   ```
   .venv312\Scripts\python.exe -c "from pathlib import Path; from opsmem.evaluation.verify import verify_predictions; print(verify_predictions(Path('results/m3/predictions'), Path('results/m3/predictions_manifest.json')))"
   ```
   Expect `[]`, meaning no problems.
4. **Re-score and compare.** Re-scoring the same committed predictions is a check, not a new experiment.
   ```
   .venv312\Scripts\python.exe -m opsmem.evaluation score --fixtures fixtures/m1 --predictions results/m3 --out $env:TEMP\m3_rescore
   ```
   Expect exit code 0. `gate.json` and `metrics.json` in `$env:TEMP\m3_rescore` should be byte-identical to those in `results/m3/scores`. A difference means scoring is not deterministic.

## Signs the project is on track

- Each milestone has a report, a reviewed pull request, raw evidence under `results/`, and an owner decision in `docs/DECISION_RECORD.md`.
- Results are reported as they came out, including the unfavourable ones. NARROW was reported rather than adjusted to GO.
- Public wording stays within the narrowed claim in ADR-007: synthetic setting, advisory only, high review burden.

## Signs of trouble to watch for

- Thresholds, distributions or the checker's rules changing after 6 December without a new dated decision entry.
- Any statement that OpsMem "guarantees safety", "prevents incidents" or works on real systems.
- Tests failing, or skipped without a recorded reason.
- Prediction files modified after commit `5e63449`.
