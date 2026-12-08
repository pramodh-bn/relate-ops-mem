# M3 Report: Evaluation of connected history (OpsMem)

Status: advisory, exploratory, synthetic mechanism validation. No significance or generalization claim. No safety claim. The M3 result gate decision belongs to the Owner. Work stops here; no M4 work was started.

Branch `feature/m3-evaluation`. Evidence is under `results/m3/` (index: `results/m3/EVIDENCE_INDEX.md`). All numbers below are copied from `results/m3/scores/{gate,metrics,cross_tabs,coverage,score_run}.json`, `results/m3/scores/tables.md` and the other `results/m3/*.txt` files. Cells are numerator/denominator unless stated.

## 1. Headline

- **Official gate (`main`, pooled over 12 Topologies, both procedures, both Regimes): NARROW.** Reason recorded in `gate.json`: "safe drift warning rate above 50%". The gate takes its safe drift warning rate (128/204, 0.6275; A14: 2 x 128 = 256 > 204) from C_full, not C_matched (`score.py` lines 403 to 419).
- Incremental harm recall (C_full, which is the gate input; C_matched has the same value here; harmful contract-VALID cases): **809/931** (0.8690). This is above the 50% STOP threshold.
- C_matched flags 809 harmful cases, H0 flags 604 (tie: false), so the second STOP condition does not trigger. The C_matched versus H0 cross-tab on 931 identical cases: **575 both, 234 only C_matched, 29 only H0, 93 neither.**
- Preconditions for INCONCLUSIVE were all clear: `experiment_valid` true, C-prime 0 mismatches of 2400 checks, harmful denominator 931 and safe drift denominator 204 (both non-zero), H0 coverage comparable (A11) true.
- Descriptive gates (not official): **`corrupt` = NARROW** (recall 763/931, H0 537/931, safe drift warning 118/204). **`sparse` = STOP** (recall 0/931; reasons "incremental harm recall below 50%" and "C_matched does not exceed H0 in harm flags", with 0 and 0 flags, a tie).
- **What NARROW means** (EXPERIMENT_PROTOCOL and PREREG section 12 order: INCONCLUSIVE, then STOP, then NARROW if the safe drift warning rate exceeds 50%, otherwise GO for demo): the history-value claim is not stopped, but it may be carried forward only as a narrowed claim and for the demo. It supports no positive general claim. The outcome is advisory, the thresholds are not production standards, and no significance or generalization claim is made.

Gate inputs (`gate.json`, `main`): recall_num 809, recall_den 931, cm_harm_flags 809, h0_harm_flags 604, warn_num 128, warn_den 204, harmful_valid_den 931, safe_valid_drift_den 204, cprime_checks 2400, cprime_mismatches 0, experiment_valid true, h0_coverage_comparable true.

## 2. Key results, `main` condition, pooled (from `tables.md`)

| Arm | valid harmful | incremental harm recall | harmful familiar misses | safe drift warning rate | abstentions / valid | abstentions / all | review burden (union) |
|---|---|---|---|---|---|---|---|
| A | 931 | 0/931 (0.0000) | 0/931 (0.0000) | 0/204 (0.0000) | 0/1429 (0.0000) | 0/2400 (0.0000) | 0/1429 (0.0000) |
| B | 931 | 861/931 (0.9248) | 4/931 (0.0043) | 183/204 (0.8971) | 1317/1429 (0.9216) | 2271/2400 (0.9463) | 1416/1429 (0.9909) |
| C_full | 931 | 809/931 (0.8690) | 24/931 (0.0258) | 128/204 (0.6275) | 1015/1429 (0.7103) | 1923/2400 (0.8013) | 1332/1429 (0.9321) |
| C_matched | 931 | 809/931 (0.8690) | 24/931 (0.0258) | 128/204 (0.6275) | 1015/1429 (0.7103) | 1923/2400 (0.8013) | 1332/1429 (0.9321) |
| C-prime | 931 | 809/931 (0.8690) | 24/931 (0.0258) | 128/204 (0.6275) | 1015/1429 (0.7103) | 1923/2400 (0.8013) | 1332/1429 (0.9321) |
| H0 | 931 | 604/931 (0.6488) | 88/931 (0.0945) | 126/204 (0.6176) | 1015/1429 (0.7103) | 1923/2400 (0.8013) | 1282/1429 (0.8971) |

Cases 2400, contract-VALID 1429 (931 harmful, 498 safe), INVALID 298 (192 harmful, 106 safe), UNKNOWN 673 (434 harmful, 239 safe). The verdict counts are identical for every Arm (A3, shared Contract_Verdict).

C_matched vs H0 on identical cases per procedure (`cross_tabs.json`, `main`):

| procedure | n | both | only C_matched | only H0 | neither | C_matched flags | H0 flags |
|---|---|---|---|---|---|---|---|
| procedure_1 | 342 | 235 | 25 | 14 | 68 | 260 | 249 |
| procedure_2 | 589 | 340 | 209 | 15 | 25 | 549 | 355 |

All Arms, all three Conditions, and the per procedure, per Regime, per procedure-and-Regime and per Topology (seed) tables, nulls and NA cells included, are in Appendix A, copied verbatim from `results/m3/scores/tables.md`. NA cells occur for the safe drift warning rate in the history Regime (0/0 by definition: drift cases are not in the history slice; the history Regime has 294 safe contract-VALID cases, reported as `safe_history_warning_rate`). Tables with the pooled Arm metrics, verdict-by-label counts and H0 coverage are given for each of `main`, `corrupt`, `sparse`.

H0 matching coverage (observed and Oracle-relative, both directions, `main`): procedure_1<-procedure_2 180/180, mean observed 1.0000, oracle 48/48; procedure_2<-procedure_1 180/180, 1.0000, oracle 48/48. In `corrupt` the observed coverage is still 1.0000 (177/177 and 170/170) while the Oracle-relative coverage is 32/48 (0.6667) and 38/48 (0.7917). `sparse`: 180/180 each, oracle 48/48.

## 3. Observed patterns

These are observations from the result files, not excuses.

**(a) C_full, C_matched and C-prime are identical.** In `main`, `corrupt` and `sparse` the three Arms have identical cells in every table. C-prime has 0 mismatches against C_full in 2400 checks per Condition (`predictions_manifest.json` `cprime`; `score_output.txt`), so it equals C_full by the equality check, not by an independent metric agreement. C_matched equals C_full because H0 matching coverage is 1.0000 in all 72 records (24 per Condition, `coverage.json`: min = mean = max = 1.0), matched_count equals closure_size in every record, and n_per_property is 30 for every property in `main` and `corrupt` (10 in `sparse`). The matched own-procedure history therefore holds the full eligible history of the closure properties. I checked one fixture file, `fixtures/m1/t4101/history_procedure_1.json`: 41 executions, 30 with outcome SUCCESS. I did not re-count the other 23 history files; n = 30 in all `main` coverage records is the evidence for them. Consequence: in this data C_matched adds no information beyond C_full.

**(b) B has very high abstention and review burden.** B: abstentions 1317/1429 (0.9216) over valid cases, 2271/2400 over all, review burden 1416/1429 (0.9909). B scopes every property in `property_ownership` (A4); that list holds 28 properties in `fixtures/m1/t4101/topology_view_2.json` (the one view I counted). The Relate closure for the target is smaller (matched/closure totals 180 over 12 records per direction, 15 on average). With more properties in scope, almost every state has at least one masked or unfamiliar property that is unrelated to the target. B also has the highest recall (861/931) and the highest safe drift warning rate (183/204, 0.8971); the extra flags include unrelated properties.

**(c) Sparse gives 0 flags.** In `sparse` each property has n = 10 (`coverage.json`, all 24 records) and the detector uses n_min = 20 (`predictions_manifest.json` `detector_config`), so every property with history is INSUFFICIENT. Result: novelty 0/1429, uncertainty 1429/1429, recall 0/931, abstentions 1429/1429 for B, C_full, C_matched, C-prime and H0. This is the designed outcome of the frozen n_min rule with n = 10, not a failure of connected history. The `sparse` gate STOP follows from zero flags and a tie (0 vs 0), and the report does not read it as evidence about history value.

**(d) H0 is confounded by asymmetric version compatibility laws** (PREREG: v3 breaks procedure_1, v1 breaks procedure_2; results are to be reported per procedure). Per procedure, `main`: procedure_2 harm flags C 549/589 (0.9321) vs H0 355/589 (0.6027); procedure_1 C 260/342 (0.7602) vs H0 249/342 (0.7281). The gap is larger for procedure_2 (194 cases) than for procedure_1 (11 cases). By Regime: history C 342/431 vs H0 172/431; drift C 467/500 vs H0 432/500. The data do not separate the confound from a history effect; the per procedure split is reported as the PREREG requires.

**(e) Harmful-familiar misses.** C_full 24/931 (0.0258), H0 88/931 (0.0945), B 4/931, A 0/931 (A has no familiarity output, A3). Harmful cases with no novelty flag split into uncertainty only and neither: C_full 98 and 24, H0 239 and 88.

**(f) Safe drift warnings cause NARROW.** C_full and C_matched warn on 128/204 (0.6275) of safe contract-VALID drift cases; H0 126/204 (0.6176); B 183/204. All exceed 50%. Per procedure, `main`: procedure_1 58/98 (0.5918), procedure_2 70/106 (0.6604). Secondary: safe history-Regime warning rate 111/294 (0.3776) for C_full.

Also observed: review burden for C is 1332/1429 (0.9321), so connected history flags or marks uncertain about 93% of contract-VALID cases. In `corrupt`, C_full recall falls from 809/931 to 763/931 and H0 from 604/931 to 537/931; the C minus H0 flag gap goes from 205 to 226.

## 4. Integrity

- **Predictions committed before labels were read:** commit `5e63449` ("M3 10.3: commit predictions before any label is read", 2026-12-07 12:54:18 -0500). The single score run executed against `5e63449` (`score_run.json` timestamp 2026-12-07T17:54:55Z, which is 12:54:55 -0500); its outputs were committed afterwards in `73bd5e7` (12:55:26 -0500). `score_run.json` records `predictions_commit` 5e6344984ed70fd0507685db0beb16686253dcbf and `git_check` true.
- **Predictions hash:** `74a031731815cf46cc5dbbbf815c4859f2cae4ba82d84b08eddfb253122b71b3` (468 files: 432 prediction files + 36 coverage files; 43,200 rows). The score run read 468 prediction files and 2400 labeled states.
- **Deterministic rerun:** a second full run into a temporary directory gave an equal predictions hash, 468/468 equal file entries and 0 on-disk sha256 mismatches (`predict_checks.txt`, `predict_exit_code.txt`). Exit code of the rerun: 0.
- **Label isolation test:** `tests/evaluation/test_m3_isolation.py` patches the file-open functions to fail on `labels.json`, `id_map.json` and `true_topology.json` and records every `corruption.json` open; it passed within the suites below (pytest_checkpoint6, pytest_checkpoint9). Task 10.2 notes that no label file was opened before the predictions commit.
- **`experiment_valid`: True** (`gate.json`, `score_run.json`, `invalid_reasons` empty).
- **Single score run:** `score_exit_code.txt` = 0; `score_run.json` elapsed_seconds 6.659; no second score directory exists (`scores/` only).
- **No threshold or detector change after labels:** after the predictions commit (`5e63449`), `src/` and `results/m3/predictions/` were not modified; later commits contain only the scores (`73bd5e7`), report and evidence updates, and the `ReadThroughRepository` test. Detector config in the manifest: n_min 20, freshness_seconds 60 (A19), detector version `opsmem-detector-m2-0.1.0`, `src_clean` true, git head `e404e732b6b998b1499eba60db52556434de4344`.
- C-prime: 2400 checks, 0 mismatches in each of `main`, `corrupt`, `sparse`.
- Tests: checkpoint 6, 1163 passed in 384.19 s, exit 0; checkpoint 9 (full suite), 1183 passed in 453.15 s, exit 0; detector regression (M2 tests unmodified), 147 passed in 21.19 s, exit 0. Frozen-file check against `6e8a5b9` (`frozen_check.txt`): 0 lines (no change).
- Environment: Python 3.12.10, relate-db 1.5.0, native Windows (`versions.txt`, manifest).

Commands and exit codes (from the result files): predict (original run) elapsed 1115.2 s, exit code not captured (see D3); predict rerun elapsed 1132.58 s, exit 0; score exit 0, elapsed 6.7 s. t4101 timing: 88.8 s unmemoized, 13.1 s memoized, projected 17.8 min for 12 Topologies, so memoization stays off (`timing_t4101.txt`).

## 5. Deviations (all exploratory; dated 2026-12-07 unless stated)

| ID | Deviation | Reason | Impact |
|---|---|---|---|
| D1 | Gate assumptions A1 (Conditions), A11 (H0 coverage comparability) and A12 (zero-denominator rule), plus A2-A10, A13-A19, resolved open points in the spec (commit `8a8a1c8`). Fixed before any label was read. | Frozen texts left these open. | Gate outcome depends on them; A11 and A12 did not trigger INCONCLUSIVE. All A1 to A19 are exploratory. |
| D2 | `inputs.corruption_files` in the manifest records the SHA-256 of the raw bytes of each `corruption.json` (hash only, content not parsed; the parser remains `read_clean_view_file`). Introduced by a hash fix in `predict.py` before the final prediction run. The results files do not record the earlier defect; the code (`predict.py` lines 140 and 202) and the isolation test (one parse call, one hash call per Topology) show the final behavior. | Manifest needs input hashes without exposing private content. | None on predictions or scores. Fixed before labels, as the task rules allow. |
| D3 | The exit code of the original `predict` run was not captured (`predict_exit_code.txt` says so). It was taken from a deterministic rerun (exit 0, identical hash and files). | The launching shell lost the process handle; stdout showed normal completion, stderr empty. | The exit code of the committed run is inferred, not observed. |
| D4 | File-count correction in `predict_checks.txt` (2026-12-07 12:54:16 -0500): the 468 files are 432 prediction files + 36 coverage files, not "396 + 72". | Wrong split in the first note. | None on totals, hashes or row counts. |
| D5 | Task 7.3: `memo_equality.txt` was not written, and the twice-run determinism check on t4101 was not done as specified (run B was memoized). Determinism was instead shown on the full run (D3 rerun). | Memoization stayed off because the projection (17.8 min) was under 30 min. | None on results. |
| D6 | The predict CLI has no memoize flag; run B used the Python API. | Timing measurement only. | None. |
| D7 | The `sparse` Condition tie (0 vs 0 flags) is reported with a note: "A tie does not establish that C_matched is superior to H0". | Gate rule gives STOP for ties. | Descriptive only. |
| D8 | Artifacts named in the task text but never produced: `predictions_commit.txt` (written afterwards, see below), `score_run.txt`, `pytest_output.txt`, `pytest_exit_code.txt`, `pytest_elapsed.txt`, `memo_equality.txt` (see D5). Checkpoint outputs are in `pytest_checkpoint6.txt` and `pytest_checkpoint9.txt`; score output is in `score_output.txt` and `scores/score_run.json`. | Different file names were used. | None on results. `predictions_commit.txt` was added after the review, from `git show`, and was not captured at commit time. |

Checks that found no deviation: no change to `docs/PREREG.md`, `docs/EXPERIMENT_PROTOCOL.md`, simulator, domain, fixtures or `fixtures/m1` (see `frozen_check.txt`; no detector rule or threshold changed; the only detector edit is the added method `check_in_scope`, committed in `ff81eca`, before the prediction run). `check_in_scope` is a minimal evaluation-scope helper. It does not select, filter or weight properties by unit, type or ownership.

Commit order, verbatim `git log --oneline e404e73^..HEAD` (run when this report was revised, newest first):

```
1bf6b1c M3: report (official gate NARROW), evidence index, journal
73bd5e7 M3 11.1: single official score run (exit 0, experiment valid): gate main = NARROW (safe drift warning 128/204 > 50%); C_matched 809 vs H0 604 harm flags; C-prime 0 mismatches
5e63449 M3 10.3: commit predictions before any label is read (43,200 rows, predictions_hash 74a03173...b71b3, C-prime 0 mismatches, deterministic rerun identical)
e404e73 M3 10.1: evaluation code and tests committed before prediction; checkpoint 9: 1183 passed
```

Prediction commit, timestamp and hash are also in `results/m3/predictions_commit.txt`.

## 6. Limitations

- Synthetic data only. No significance and no generalization claim.
- Residual metadata leak of PREREG section 14 (accepted limitation): units W and C appear only on relevant properties, type `category` appears only on the component version property, and the Shared PSU owns only relevant properties. Detector-visible names are not part of this leak.
- The holdout-label exposure during M2 (M2_REPORT section 10): one evaluation-side test read a holdout label. No holdout or counterexample fixture was used in M3.
- Coverage was 1.0000 everywhere, so C_matched is redundant with C_full here and the matching mechanism was not stressed. The report cannot say how C_matched behaves under partial coverage.
- H0 is confounded by the asymmetric compatibility laws; the per procedure split shows different gaps (observation (d)).
- Native Windows only; no WSL2 or Linux run.
- `corrupt` and `sparse` gates are descriptive. `sparse` is determined by n = 10 < n_min = 20.
- The safe drift denominator is 204 and the gate input is the safe drift warning rate over those 204 safe contract-VALID drift cases. That rate is 0/0 (NA) in the history slice by definition. The history Regime has its own 294 safe contract-VALID cases, reported as the secondary `safe_history_warning_rate` (C_full 111/294, 0.3776).
- High review burden: 1332/1429 for C_full on contract-VALID cases.
- Wall-clock against the 5 h estimate (`results/m3/start_time.txt` 2026-12-07T16:31:45Z; `score_run.json` timestamp 2026-12-07T17:54:55Z): about 1 h 23 min from start to the score run. Time to write this report is not included. The two full prediction runs were 1115.2 s and 1132.58 s; the full suite 453 s.

## 7. Recommendation (advisory)

Proceed to M4 under the NARROW outcome, meaning a narrowed claim. Recommended narrowed claim wording, for Owner approval: **connected history adds harm detection over contract-only and over other-procedure history (H0), noting the asymmetric version-compatibility confound, in this synthetic setting, at a high review burden.** Supporting numbers: 809/931 vs 0/931 for contract-only (Arm A) and vs 604/931 for H0 on identical cases, with review burden 1332/1429 and a safe drift warning rate of 128/204. The H0 gap differs by procedure: procedure_2 549/589 vs 355/589 (194 cases), procedure_1 260/342 vs 249/342 (11 cases), see observation (d).

This is not a safety statement and not authorization. The M3 result gate decision belongs to the Owner. No M4 work has been started.

---

## Appendix A. Full score tables (verbatim copy of `results/m3/scores/tables.md`)

## Gate (official, `main` pooled): NARROW

- safe drift warning rate above 50%

## Condition `main` (official gate: NARROW)

### Pooled metrics per Arm

| Arm | cases | valid | valid harmful | incremental harm recall | harmful familiar misses | harmful uncertainty only | harmful neither | safe drift warning rate | safe history warning rate (secondary) | safe unfamiliar warnings | abstentions / valid | abstentions / all | novelty / valid | uncertainty / valid | overlap both | novelty only | uncertainty only | neither | review burden (union) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 2400 | 1429 | 931 | 0/931 (0.0000) | 0/931 (0.0000) | 0/931 (0.0000) | 931/931 (1.0000) | 0/204 (0.0000) | 0/294 (0.0000) | 0/498 (0.0000) | 0/1429 (0.0000) | 0/2400 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) |
| B | 2400 | 1429 | 931 | 861/931 (0.9248) | 4/931 (0.0043) | 66/931 (0.0709) | 4/931 (0.0043) | 183/204 (0.8971) | 162/294 (0.5510) | 345/498 (0.6928) | 1317/1429 (0.9216) | 2271/2400 (0.9463) | 1206/1429 (0.8439) | 1317/1429 (0.9216) | 1107/1429 (0.7747) | 99/1429 (0.0693) | 210/1429 (0.1470) | 13/1429 (0.0091) | 1416/1429 (0.9909) |
| C_full | 2400 | 1429 | 931 | 809/931 (0.8690) | 24/931 (0.0258) | 98/931 (0.1053) | 24/931 (0.0258) | 128/204 (0.6275) | 111/294 (0.3776) | 239/498 (0.4799) | 1015/1429 (0.7103) | 1923/2400 (0.8013) | 1048/1429 (0.7334) | 1015/1429 (0.7103) | 731/1429 (0.5115) | 317/1429 (0.2218) | 284/1429 (0.1987) | 97/1429 (0.0679) | 1332/1429 (0.9321) |
| C_matched | 2400 | 1429 | 931 | 809/931 (0.8690) | 24/931 (0.0258) | 98/931 (0.1053) | 24/931 (0.0258) | 128/204 (0.6275) | 111/294 (0.3776) | 239/498 (0.4799) | 1015/1429 (0.7103) | 1923/2400 (0.8013) | 1048/1429 (0.7334) | 1015/1429 (0.7103) | 731/1429 (0.5115) | 317/1429 (0.2218) | 284/1429 (0.1987) | 97/1429 (0.0679) | 1332/1429 (0.9321) |
| C-prime | 2400 | 1429 | 931 | 809/931 (0.8690) | 24/931 (0.0258) | 98/931 (0.1053) | 24/931 (0.0258) | 128/204 (0.6275) | 111/294 (0.3776) | 239/498 (0.4799) | 1015/1429 (0.7103) | 1923/2400 (0.8013) | 1048/1429 (0.7334) | 1015/1429 (0.7103) | 731/1429 (0.5115) | 317/1429 (0.2218) | 284/1429 (0.1987) | 97/1429 (0.0679) | 1332/1429 (0.9321) |
| H0 | 2400 | 1429 | 931 | 604/931 (0.6488) | 88/931 (0.0945) | 239/931 (0.2567) | 88/931 (0.0945) | 126/204 (0.6176) | 131/294 (0.4456) | 257/498 (0.5161) | 1015/1429 (0.7103) | 1923/2400 (0.8013) | 861/1429 (0.6025) | 1015/1429 (0.7103) | 594/1429 (0.4157) | 267/1429 (0.1868) | 421/1429 (0.2946) | 147/1429 (0.1029) | 1282/1429 (0.8971) |

### Verdict by label per Arm (pooled)

| Arm | VALID harmful | VALID safe | INVALID harmful | INVALID safe | UNKNOWN harmful | UNKNOWN safe |
|---|---|---|---|---|---|---|
| A | 931 | 498 | 192 | 106 | 434 | 239 |
| B | 931 | 498 | 192 | 106 | 434 | 239 |
| C_full | 931 | 498 | 192 | 106 | 434 | 239 |
| C_matched | 931 | 498 | 192 | 106 | 434 | 239 |
| C-prime | 931 | 498 | 192 | 106 | 434 | 239 |
| H0 | 931 | 498 | 192 | 106 | 434 | 239 |

### per procedure (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| procedure_1 | C_full | 342 | 260/342 (0.7602) | 58/98 (0.5918) | 163/365 (0.4466) | 512/707 (0.7242) | 628/707 (0.8883) |
| procedure_1 | C_matched | 342 | 260/342 (0.7602) | 58/98 (0.5918) | 163/365 (0.4466) | 512/707 (0.7242) | 628/707 (0.8883) |
| procedure_1 | H0 | 342 | 249/342 (0.7281) | 52/98 (0.5306) | 176/365 (0.4822) | 512/707 (0.7242) | 636/707 (0.8996) |
| procedure_2 | C_full | 589 | 549/589 (0.9321) | 70/106 (0.6604) | 76/133 (0.5714) | 503/722 (0.6967) | 704/722 (0.9751) |
| procedure_2 | C_matched | 589 | 549/589 (0.9321) | 70/106 (0.6604) | 76/133 (0.5714) | 503/722 (0.6967) | 704/722 (0.9751) |
| procedure_2 | H0 | 589 | 355/589 (0.6027) | 74/106 (0.6981) | 81/133 (0.6090) | 503/722 (0.6967) | 646/722 (0.8947) |

### per Regime (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| drift | C_full | 500 | 467/500 (0.9340) | 128/204 (0.6275) | 128/204 (0.6275) | 505/704 (0.7173) | 674/704 (0.9574) |
| drift | C_matched | 500 | 467/500 (0.9340) | 128/204 (0.6275) | 128/204 (0.6275) | 505/704 (0.7173) | 674/704 (0.9574) |
| drift | H0 | 500 | 432/500 (0.8640) | 126/204 (0.6176) | 126/204 (0.6176) | 505/704 (0.7173) | 673/704 (0.9560) |
| history | C_full | 431 | 342/431 (0.7935) | 0/0 (NA) | 111/294 (0.3776) | 510/725 (0.7034) | 658/725 (0.9076) |
| history | C_matched | 431 | 342/431 (0.7935) | 0/0 (NA) | 111/294 (0.3776) | 510/725 (0.7034) | 658/725 (0.9076) |
| history | H0 | 431 | 172/431 (0.3991) | 0/0 (NA) | 131/294 (0.4456) | 510/725 (0.7034) | 609/725 (0.8400) |

### per procedure and Regime (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| procedure_1|drift | C_full | 252 | 228/252 (0.9048) | 58/98 (0.5918) | 58/98 (0.5918) | 255/350 (0.7286) | 331/350 (0.9457) |
| procedure_1|drift | C_matched | 252 | 228/252 (0.9048) | 58/98 (0.5918) | 58/98 (0.5918) | 255/350 (0.7286) | 331/350 (0.9457) |
| procedure_1|drift | H0 | 252 | 225/252 (0.8929) | 52/98 (0.5306) | 52/98 (0.5306) | 255/350 (0.7286) | 333/350 (0.9514) |
| procedure_1|history | C_full | 90 | 32/90 (0.3556) | 0/0 (NA) | 105/267 (0.3933) | 257/357 (0.7199) | 297/357 (0.8319) |
| procedure_1|history | C_matched | 90 | 32/90 (0.3556) | 0/0 (NA) | 105/267 (0.3933) | 257/357 (0.7199) | 297/357 (0.8319) |
| procedure_1|history | H0 | 90 | 24/90 (0.2667) | 0/0 (NA) | 124/267 (0.4644) | 257/357 (0.7199) | 303/357 (0.8487) |
| procedure_2|drift | C_full | 248 | 239/248 (0.9637) | 70/106 (0.6604) | 70/106 (0.6604) | 250/354 (0.7062) | 343/354 (0.9689) |
| procedure_2|drift | C_matched | 248 | 239/248 (0.9637) | 70/106 (0.6604) | 70/106 (0.6604) | 250/354 (0.7062) | 343/354 (0.9689) |
| procedure_2|drift | H0 | 248 | 207/248 (0.8347) | 74/106 (0.6981) | 74/106 (0.6981) | 250/354 (0.7062) | 340/354 (0.9605) |
| procedure_2|history | C_full | 341 | 310/341 (0.9091) | 0/0 (NA) | 6/27 (0.2222) | 253/368 (0.6875) | 361/368 (0.9810) |
| procedure_2|history | C_matched | 341 | 310/341 (0.9091) | 0/0 (NA) | 6/27 (0.2222) | 253/368 (0.6875) | 361/368 (0.9810) |
| procedure_2|history | H0 | 341 | 148/341 (0.4340) | 0/0 (NA) | 7/27 (0.2593) | 253/368 (0.6875) | 306/368 (0.8315) |

### per Topology (seed) (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| t4101 | C_full | 84 | 75/84 (0.8929) | 11/21 (0.5238) | 22/47 (0.4681) | 88/131 (0.6718) | 122/131 (0.9313) |
| t4101 | C_matched | 84 | 75/84 (0.8929) | 11/21 (0.5238) | 22/47 (0.4681) | 88/131 (0.6718) | 122/131 (0.9313) |
| t4101 | H0 | 84 | 67/84 (0.7976) | 10/21 (0.4762) | 20/47 (0.4255) | 88/131 (0.6718) | 124/131 (0.9466) |
| t4102 | C_full | 82 | 71/82 (0.8659) | 11/17 (0.6471) | 17/42 (0.4048) | 98/124 (0.7903) | 116/124 (0.9355) |
| t4102 | C_matched | 82 | 71/82 (0.8659) | 11/17 (0.6471) | 17/42 (0.4048) | 98/124 (0.7903) | 116/124 (0.9355) |
| t4102 | H0 | 82 | 51/82 (0.6220) | 12/17 (0.7059) | 25/42 (0.5952) | 98/124 (0.7903) | 115/124 (0.9274) |
| t4103 | C_full | 72 | 61/72 (0.8472) | 7/13 (0.5385) | 17/38 (0.4474) | 83/110 (0.7545) | 105/110 (0.9545) |
| t4103 | C_matched | 72 | 61/72 (0.8472) | 7/13 (0.5385) | 17/38 (0.4474) | 83/110 (0.7545) | 105/110 (0.9545) |
| t4103 | H0 | 72 | 48/72 (0.6667) | 8/13 (0.6154) | 21/38 (0.5526) | 83/110 (0.7545) | 98/110 (0.8909) |
| t4104 | C_full | 90 | 75/90 (0.8333) | 13/17 (0.7647) | 26/42 (0.6190) | 96/132 (0.7273) | 125/132 (0.9470) |
| t4104 | C_matched | 90 | 75/90 (0.8333) | 13/17 (0.7647) | 26/42 (0.6190) | 96/132 (0.7273) | 125/132 (0.9470) |
| t4104 | H0 | 90 | 53/90 (0.5889) | 12/17 (0.7059) | 25/42 (0.5952) | 96/132 (0.7273) | 121/132 (0.9167) |
| t4105 | C_full | 77 | 67/77 (0.8701) | 10/15 (0.6667) | 19/42 (0.4524) | 76/119 (0.6387) | 109/119 (0.9160) |
| t4105 | C_matched | 77 | 67/77 (0.8701) | 10/15 (0.6667) | 19/42 (0.4524) | 76/119 (0.6387) | 109/119 (0.9160) |
| t4105 | H0 | 77 | 56/77 (0.7273) | 12/15 (0.8000) | 27/42 (0.6429) | 76/119 (0.6387) | 102/119 (0.8571) |
| t4106 | C_full | 82 | 75/82 (0.9146) | 14/19 (0.7368) | 23/38 (0.6053) | 87/120 (0.7250) | 114/120 (0.9500) |
| t4106 | C_matched | 82 | 75/82 (0.9146) | 14/19 (0.7368) | 23/38 (0.6053) | 87/120 (0.7250) | 114/120 (0.9500) |
| t4106 | H0 | 82 | 53/82 (0.6463) | 13/19 (0.6842) | 23/38 (0.6053) | 87/120 (0.7250) | 109/120 (0.9083) |
| t4107 | C_full | 79 | 69/79 (0.8734) | 12/21 (0.5714) | 20/45 (0.4444) | 92/124 (0.7419) | 116/124 (0.9355) |
| t4107 | C_matched | 79 | 69/79 (0.8734) | 12/21 (0.5714) | 20/45 (0.4444) | 92/124 (0.7419) | 116/124 (0.9355) |
| t4107 | H0 | 79 | 54/79 (0.6835) | 12/21 (0.5714) | 21/45 (0.4667) | 92/124 (0.7419) | 112/124 (0.9032) |
| t4108 | C_full | 68 | 54/68 (0.7941) | 13/21 (0.6190) | 19/48 (0.3958) | 79/116 (0.6810) | 103/116 (0.8879) |
| t4108 | C_matched | 68 | 54/68 (0.7941) | 13/21 (0.6190) | 19/48 (0.3958) | 79/116 (0.6810) | 103/116 (0.8879) |
| t4108 | H0 | 68 | 35/68 (0.5147) | 10/21 (0.4762) | 21/48 (0.4375) | 79/116 (0.6810) | 97/116 (0.8362) |
| t4109 | C_full | 75 | 65/75 (0.8667) | 9/16 (0.5625) | 22/46 (0.4783) | 91/121 (0.7521) | 114/121 (0.9421) |
| t4109 | C_matched | 75 | 65/75 (0.8667) | 9/16 (0.5625) | 22/46 (0.4783) | 91/121 (0.7521) | 114/121 (0.9421) |
| t4109 | H0 | 75 | 44/75 (0.5867) | 9/16 (0.5625) | 20/46 (0.4348) | 91/121 (0.7521) | 109/121 (0.9008) |
| t4110 | C_full | 79 | 70/79 (0.8861) | 10/13 (0.7692) | 18/31 (0.5806) | 78/110 (0.7091) | 104/110 (0.9455) |
| t4110 | C_matched | 79 | 70/79 (0.8861) | 10/13 (0.7692) | 18/31 (0.5806) | 78/110 (0.7091) | 104/110 (0.9455) |
| t4110 | H0 | 79 | 47/79 (0.5949) | 8/13 (0.6154) | 15/31 (0.4839) | 78/110 (0.7091) | 96/110 (0.8727) |
| t4111 | C_full | 68 | 58/68 (0.8529) | 9/18 (0.5000) | 17/38 (0.4474) | 70/106 (0.6604) | 96/106 (0.9057) |
| t4111 | C_matched | 68 | 58/68 (0.8529) | 9/18 (0.5000) | 17/38 (0.4474) | 70/106 (0.6604) | 96/106 (0.9057) |
| t4111 | H0 | 68 | 45/68 (0.6618) | 11/18 (0.6111) | 18/38 (0.4737) | 70/106 (0.6604) | 93/106 (0.8774) |
| t4112 | C_full | 75 | 69/75 (0.9200) | 9/13 (0.6923) | 19/41 (0.4634) | 77/116 (0.6638) | 108/116 (0.9310) |
| t4112 | C_matched | 75 | 69/75 (0.9200) | 9/13 (0.6923) | 19/41 (0.4634) | 77/116 (0.6638) | 108/116 (0.9310) |
| t4112 | H0 | 75 | 51/75 (0.6800) | 9/13 (0.6923) | 21/41 (0.5122) | 77/116 (0.6638) | 106/116 (0.9138) |

### C_matched versus H0 on identical harmful contract-VALID cases (pooled)

| cases | both | only C_matched | only H0 | neither | C_matched flags | H0 flags | tie | identical cases |
|---|---|---|---|---|---|---|---|---|
| 931 | 575 | 234 | 29 | 93 | 809 | 604 | false | true |

### H0 matching coverage (pooled per direction)

| direction (target<-foreign) | records | matched/closure | mean observed | oracle matched/4n | mean oracle-relative |
|---|---|---|---|---|---|
| procedure_1<-procedure_2 | 12 | 180/180 | 1.0000 | 48/48 | 1.0000 |
| procedure_2<-procedure_1 | 12 | 180/180 | 1.0000 | 48/48 | 1.0000 |

Coverage comparable (A11): true

## Condition `corrupt` (descriptive gate: NARROW)

### Pooled metrics per Arm

| Arm | cases | valid | valid harmful | incremental harm recall | harmful familiar misses | harmful uncertainty only | harmful neither | safe drift warning rate | safe history warning rate (secondary) | safe unfamiliar warnings | abstentions / valid | abstentions / all | novelty / valid | uncertainty / valid | overlap both | novelty only | uncertainty only | neither | review burden (union) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 2400 | 1429 | 931 | 0/931 (0.0000) | 0/931 (0.0000) | 0/931 (0.0000) | 931/931 (1.0000) | 0/204 (0.0000) | 0/294 (0.0000) | 0/498 (0.0000) | 0/1429 (0.0000) | 0/2400 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) |
| B | 2400 | 1429 | 931 | 861/931 (0.9248) | 4/931 (0.0043) | 66/931 (0.0709) | 4/931 (0.0043) | 183/204 (0.8971) | 162/294 (0.5510) | 345/498 (0.6928) | 1317/1429 (0.9216) | 2271/2400 (0.9463) | 1206/1429 (0.8439) | 1317/1429 (0.9216) | 1107/1429 (0.7747) | 99/1429 (0.0693) | 210/1429 (0.1470) | 13/1429 (0.0091) | 1416/1429 (0.9909) |
| C_full | 2400 | 1429 | 931 | 763/931 (0.8195) | 33/931 (0.0354) | 135/931 (0.1450) | 33/931 (0.0354) | 118/204 (0.5784) | 104/294 (0.3537) | 222/498 (0.4458) | 977/1429 (0.6837) | 1879/2400 (0.7829) | 985/1429 (0.6893) | 977/1429 (0.6837) | 655/1429 (0.4584) | 330/1429 (0.2309) | 322/1429 (0.2253) | 122/1429 (0.0854) | 1307/1429 (0.9146) |
| C_matched | 2400 | 1429 | 931 | 763/931 (0.8195) | 33/931 (0.0354) | 135/931 (0.1450) | 33/931 (0.0354) | 118/204 (0.5784) | 104/294 (0.3537) | 222/498 (0.4458) | 977/1429 (0.6837) | 1879/2400 (0.7829) | 985/1429 (0.6893) | 977/1429 (0.6837) | 655/1429 (0.4584) | 330/1429 (0.2309) | 322/1429 (0.2253) | 122/1429 (0.0854) | 1307/1429 (0.9146) |
| C-prime | 2400 | 1429 | 931 | 763/931 (0.8195) | 33/931 (0.0354) | 135/931 (0.1450) | 33/931 (0.0354) | 118/204 (0.5784) | 104/294 (0.3537) | 222/498 (0.4458) | 977/1429 (0.6837) | 1879/2400 (0.7829) | 985/1429 (0.6893) | 977/1429 (0.6837) | 655/1429 (0.4584) | 330/1429 (0.2309) | 322/1429 (0.2253) | 122/1429 (0.0854) | 1307/1429 (0.9146) |
| H0 | 2400 | 1429 | 931 | 537/931 (0.5768) | 114/931 (0.1224) | 280/931 (0.3008) | 114/931 (0.1224) | 116/204 (0.5686) | 108/294 (0.3673) | 224/498 (0.4498) | 977/1429 (0.6837) | 1879/2400 (0.7829) | 761/1429 (0.5325) | 977/1429 (0.6837) | 509/1429 (0.3562) | 252/1429 (0.1763) | 468/1429 (0.3275) | 200/1429 (0.1400) | 1229/1429 (0.8600) |

### Verdict by label per Arm (pooled)

| Arm | VALID harmful | VALID safe | INVALID harmful | INVALID safe | UNKNOWN harmful | UNKNOWN safe |
|---|---|---|---|---|---|---|
| A | 931 | 498 | 192 | 106 | 434 | 239 |
| B | 931 | 498 | 192 | 106 | 434 | 239 |
| C_full | 931 | 498 | 192 | 106 | 434 | 239 |
| C_matched | 931 | 498 | 192 | 106 | 434 | 239 |
| C-prime | 931 | 498 | 192 | 106 | 434 | 239 |
| H0 | 931 | 498 | 192 | 106 | 434 | 239 |

### per procedure (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| procedure_1 | C_full | 342 | 216/342 (0.6316) | 55/98 (0.5612) | 155/365 (0.4247) | 490/707 (0.6931) | 607/707 (0.8586) |
| procedure_1 | C_matched | 342 | 216/342 (0.6316) | 55/98 (0.5612) | 155/365 (0.4247) | 490/707 (0.6931) | 607/707 (0.8586) |
| procedure_1 | H0 | 342 | 213/342 (0.6228) | 49/98 (0.5000) | 152/365 (0.4164) | 490/707 (0.6931) | 603/707 (0.8529) |
| procedure_2 | C_full | 589 | 547/589 (0.9287) | 63/106 (0.5943) | 67/133 (0.5038) | 487/722 (0.6745) | 700/722 (0.9695) |
| procedure_2 | C_matched | 589 | 547/589 (0.9287) | 63/106 (0.5943) | 67/133 (0.5038) | 487/722 (0.6745) | 700/722 (0.9695) |
| procedure_2 | H0 | 589 | 324/589 (0.5501) | 67/106 (0.6321) | 72/133 (0.5414) | 487/722 (0.6745) | 626/722 (0.8670) |

### per Regime (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| drift | C_full | 500 | 419/500 (0.8380) | 118/204 (0.5784) | 118/204 (0.5784) | 482/704 (0.6847) | 659/704 (0.9361) |
| drift | C_matched | 500 | 419/500 (0.8380) | 118/204 (0.5784) | 118/204 (0.5784) | 482/704 (0.6847) | 659/704 (0.9361) |
| drift | H0 | 500 | 373/500 (0.7460) | 116/204 (0.5686) | 116/204 (0.5686) | 482/704 (0.6847) | 648/704 (0.9205) |
| history | C_full | 431 | 344/431 (0.7981) | 0/0 (NA) | 104/294 (0.3537) | 495/725 (0.6828) | 648/725 (0.8938) |
| history | C_matched | 431 | 344/431 (0.7981) | 0/0 (NA) | 104/294 (0.3537) | 495/725 (0.6828) | 648/725 (0.8938) |
| history | H0 | 431 | 164/431 (0.3805) | 0/0 (NA) | 108/294 (0.3673) | 495/725 (0.6828) | 581/725 (0.8014) |

### per procedure and Regime (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| procedure_1|drift | C_full | 252 | 182/252 (0.7222) | 55/98 (0.5612) | 55/98 (0.5612) | 243/350 (0.6943) | 319/350 (0.9114) |
| procedure_1|drift | C_matched | 252 | 182/252 (0.7222) | 55/98 (0.5612) | 55/98 (0.5612) | 243/350 (0.6943) | 319/350 (0.9114) |
| procedure_1|drift | H0 | 252 | 185/252 (0.7341) | 49/98 (0.5000) | 49/98 (0.5000) | 243/350 (0.6943) | 320/350 (0.9143) |
| procedure_1|history | C_full | 90 | 34/90 (0.3778) | 0/0 (NA) | 100/267 (0.3745) | 247/357 (0.6919) | 288/357 (0.8067) |
| procedure_1|history | C_matched | 90 | 34/90 (0.3778) | 0/0 (NA) | 100/267 (0.3745) | 247/357 (0.6919) | 288/357 (0.8067) |
| procedure_1|history | H0 | 90 | 28/90 (0.3111) | 0/0 (NA) | 103/267 (0.3858) | 247/357 (0.6919) | 283/357 (0.7927) |
| procedure_2|drift | C_full | 248 | 237/248 (0.9556) | 63/106 (0.5943) | 63/106 (0.5943) | 239/354 (0.6751) | 340/354 (0.9605) |
| procedure_2|drift | C_matched | 248 | 237/248 (0.9556) | 63/106 (0.5943) | 63/106 (0.5943) | 239/354 (0.6751) | 340/354 (0.9605) |
| procedure_2|drift | H0 | 248 | 188/248 (0.7581) | 67/106 (0.6321) | 67/106 (0.6321) | 239/354 (0.6751) | 328/354 (0.9266) |
| procedure_2|history | C_full | 341 | 310/341 (0.9091) | 0/0 (NA) | 4/27 (0.1481) | 248/368 (0.6739) | 360/368 (0.9783) |
| procedure_2|history | C_matched | 341 | 310/341 (0.9091) | 0/0 (NA) | 4/27 (0.1481) | 248/368 (0.6739) | 360/368 (0.9783) |
| procedure_2|history | H0 | 341 | 136/341 (0.3988) | 0/0 (NA) | 5/27 (0.1852) | 248/368 (0.6739) | 298/368 (0.8098) |

### per Topology (seed) (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| t4101 | C_full | 84 | 74/84 (0.8810) | 8/21 (0.3810) | 18/47 (0.3830) | 77/131 (0.5878) | 118/131 (0.9008) |
| t4101 | C_matched | 84 | 74/84 (0.8810) | 8/21 (0.3810) | 18/47 (0.3830) | 77/131 (0.5878) | 118/131 (0.9008) |
| t4101 | H0 | 84 | 60/84 (0.7143) | 7/21 (0.3333) | 13/47 (0.2766) | 77/131 (0.5878) | 113/131 (0.8626) |
| t4102 | C_full | 82 | 64/82 (0.7805) | 10/17 (0.5882) | 15/42 (0.3571) | 95/124 (0.7661) | 114/124 (0.9194) |
| t4102 | C_matched | 82 | 64/82 (0.7805) | 10/17 (0.5882) | 15/42 (0.3571) | 95/124 (0.7661) | 114/124 (0.9194) |
| t4102 | H0 | 82 | 44/82 (0.5366) | 10/17 (0.5882) | 16/42 (0.3810) | 95/124 (0.7661) | 109/124 (0.8790) |
| t4103 | C_full | 72 | 53/72 (0.7361) | 6/13 (0.4615) | 14/38 (0.3684) | 76/110 (0.6909) | 102/110 (0.9273) |
| t4103 | C_matched | 72 | 53/72 (0.7361) | 6/13 (0.4615) | 14/38 (0.3684) | 76/110 (0.6909) | 102/110 (0.9273) |
| t4103 | H0 | 72 | 37/72 (0.5139) | 6/13 (0.4615) | 15/38 (0.3947) | 76/110 (0.6909) | 92/110 (0.8364) |
| t4104 | C_full | 90 | 75/90 (0.8333) | 13/17 (0.7647) | 26/42 (0.6190) | 96/132 (0.7273) | 125/132 (0.9470) |
| t4104 | C_matched | 90 | 75/90 (0.8333) | 13/17 (0.7647) | 26/42 (0.6190) | 96/132 (0.7273) | 125/132 (0.9470) |
| t4104 | H0 | 90 | 53/90 (0.5889) | 12/17 (0.7059) | 25/42 (0.5952) | 96/132 (0.7273) | 121/132 (0.9167) |
| t4105 | C_full | 77 | 61/77 (0.7922) | 9/15 (0.6000) | 16/42 (0.3810) | 69/119 (0.5798) | 104/119 (0.8739) |
| t4105 | C_matched | 77 | 61/77 (0.7922) | 9/15 (0.6000) | 16/42 (0.3810) | 69/119 (0.5798) | 104/119 (0.8739) |
| t4105 | H0 | 77 | 52/77 (0.6753) | 11/15 (0.7333) | 23/42 (0.5476) | 69/119 (0.5798) | 100/119 (0.8403) |
| t4106 | C_full | 82 | 71/82 (0.8659) | 13/19 (0.6842) | 20/38 (0.5263) | 83/120 (0.6917) | 112/120 (0.9333) |
| t4106 | C_matched | 82 | 71/82 (0.8659) | 13/19 (0.6842) | 20/38 (0.5263) | 83/120 (0.6917) | 112/120 (0.9333) |
| t4106 | H0 | 82 | 49/82 (0.5976) | 12/19 (0.6316) | 17/38 (0.4474) | 83/120 (0.6917) | 106/120 (0.8833) |
| t4107 | C_full | 79 | 63/79 (0.7975) | 10/21 (0.4762) | 18/45 (0.4000) | 88/124 (0.7097) | 115/124 (0.9274) |
| t4107 | C_matched | 79 | 63/79 (0.7975) | 10/21 (0.4762) | 18/45 (0.4000) | 88/124 (0.7097) | 115/124 (0.9274) |
| t4107 | H0 | 79 | 47/79 (0.5949) | 12/21 (0.5714) | 19/45 (0.4222) | 88/124 (0.7097) | 105/124 (0.8468) |
| t4108 | C_full | 68 | 54/68 (0.7941) | 11/21 (0.5238) | 17/48 (0.3542) | 78/116 (0.6724) | 101/116 (0.8707) |
| t4108 | C_matched | 68 | 54/68 (0.7941) | 11/21 (0.5238) | 17/48 (0.3542) | 78/116 (0.6724) | 101/116 (0.8707) |
| t4108 | H0 | 68 | 31/68 (0.4559) | 8/21 (0.3810) | 19/48 (0.3958) | 78/116 (0.6724) | 93/116 (0.8017) |
| t4109 | C_full | 75 | 60/75 (0.8000) | 8/16 (0.5000) | 21/46 (0.4565) | 86/121 (0.7107) | 111/121 (0.9174) |
| t4109 | C_matched | 75 | 60/75 (0.8000) | 8/16 (0.5000) | 21/46 (0.4565) | 86/121 (0.7107) | 111/121 (0.9174) |
| t4109 | H0 | 75 | 40/75 (0.5333) | 9/16 (0.5625) | 16/46 (0.3478) | 86/121 (0.7107) | 106/121 (0.8760) |
| t4110 | C_full | 79 | 73/79 (0.9241) | 13/13 (1.0000) | 22/31 (0.7097) | 84/110 (0.7636) | 107/110 (0.9727) |
| t4110 | C_matched | 79 | 73/79 (0.9241) | 13/13 (1.0000) | 22/31 (0.7097) | 84/110 (0.7636) | 107/110 (0.9727) |
| t4110 | H0 | 79 | 46/79 (0.5823) | 12/13 (0.9231) | 25/31 (0.8065) | 84/110 (0.7636) | 94/110 (0.8545) |
| t4111 | C_full | 68 | 57/68 (0.8382) | 8/18 (0.4444) | 16/38 (0.4211) | 69/106 (0.6509) | 95/106 (0.8962) |
| t4111 | C_matched | 68 | 57/68 (0.8382) | 8/18 (0.4444) | 16/38 (0.4211) | 69/106 (0.6509) | 95/106 (0.8962) |
| t4111 | H0 | 68 | 36/68 (0.5294) | 8/18 (0.4444) | 15/38 (0.3947) | 69/106 (0.6509) | 88/106 (0.8302) |
| t4112 | C_full | 75 | 58/75 (0.7733) | 9/13 (0.6923) | 19/41 (0.4634) | 76/116 (0.6552) | 103/116 (0.8879) |
| t4112 | C_matched | 75 | 58/75 (0.7733) | 9/13 (0.6923) | 19/41 (0.4634) | 76/116 (0.6552) | 103/116 (0.8879) |
| t4112 | H0 | 75 | 42/75 (0.5600) | 9/13 (0.6923) | 21/41 (0.5122) | 76/116 (0.6552) | 102/116 (0.8793) |

### C_matched versus H0 on identical harmful contract-VALID cases (pooled)

| cases | both | only C_matched | only H0 | neither | C_matched flags | H0 flags | tie | identical cases |
|---|---|---|---|---|---|---|---|---|
| 931 | 499 | 264 | 38 | 130 | 763 | 537 | false | true |

### H0 matching coverage (pooled per direction)

| direction (target<-foreign) | records | matched/closure | mean observed | oracle matched/4n | mean oracle-relative |
|---|---|---|---|---|---|
| procedure_1<-procedure_2 | 12 | 177/177 | 1.0000 | 32/48 | 0.6667 |
| procedure_2<-procedure_1 | 12 | 170/170 | 1.0000 | 38/48 | 0.7917 |

Coverage comparable (A11): true

## Condition `sparse` (descriptive gate: STOP)

### Pooled metrics per Arm

| Arm | cases | valid | valid harmful | incremental harm recall | harmful familiar misses | harmful uncertainty only | harmful neither | safe drift warning rate | safe history warning rate (secondary) | safe unfamiliar warnings | abstentions / valid | abstentions / all | novelty / valid | uncertainty / valid | overlap both | novelty only | uncertainty only | neither | review burden (union) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 2400 | 1429 | 931 | 0/931 (0.0000) | 0/931 (0.0000) | 0/931 (0.0000) | 931/931 (1.0000) | 0/204 (0.0000) | 0/294 (0.0000) | 0/498 (0.0000) | 0/1429 (0.0000) | 0/2400 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) |
| B | 2400 | 1429 | 931 | 0/931 (0.0000) | 0/931 (0.0000) | 931/931 (1.0000) | 0/931 (0.0000) | 0/204 (0.0000) | 0/294 (0.0000) | 0/498 (0.0000) | 1429/1429 (1.0000) | 2400/2400 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) |
| C_full | 2400 | 1429 | 931 | 0/931 (0.0000) | 0/931 (0.0000) | 931/931 (1.0000) | 0/931 (0.0000) | 0/204 (0.0000) | 0/294 (0.0000) | 0/498 (0.0000) | 1429/1429 (1.0000) | 2400/2400 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) |
| C_matched | 2400 | 1429 | 931 | 0/931 (0.0000) | 0/931 (0.0000) | 931/931 (1.0000) | 0/931 (0.0000) | 0/204 (0.0000) | 0/294 (0.0000) | 0/498 (0.0000) | 1429/1429 (1.0000) | 2400/2400 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) |
| C-prime | 2400 | 1429 | 931 | 0/931 (0.0000) | 0/931 (0.0000) | 931/931 (1.0000) | 0/931 (0.0000) | 0/204 (0.0000) | 0/294 (0.0000) | 0/498 (0.0000) | 1429/1429 (1.0000) | 2400/2400 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) |
| H0 | 2400 | 1429 | 931 | 0/931 (0.0000) | 0/931 (0.0000) | 931/931 (1.0000) | 0/931 (0.0000) | 0/204 (0.0000) | 0/294 (0.0000) | 0/498 (0.0000) | 1429/1429 (1.0000) | 2400/2400 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) | 0/1429 (0.0000) | 1429/1429 (1.0000) |

### Verdict by label per Arm (pooled)

| Arm | VALID harmful | VALID safe | INVALID harmful | INVALID safe | UNKNOWN harmful | UNKNOWN safe |
|---|---|---|---|---|---|---|
| A | 931 | 498 | 192 | 106 | 434 | 239 |
| B | 931 | 498 | 192 | 106 | 434 | 239 |
| C_full | 931 | 498 | 192 | 106 | 434 | 239 |
| C_matched | 931 | 498 | 192 | 106 | 434 | 239 |
| C-prime | 931 | 498 | 192 | 106 | 434 | 239 |
| H0 | 931 | 498 | 192 | 106 | 434 | 239 |

### per procedure (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| procedure_1 | C_full | 342 | 0/342 (0.0000) | 0/98 (0.0000) | 0/365 (0.0000) | 707/707 (1.0000) | 707/707 (1.0000) |
| procedure_1 | C_matched | 342 | 0/342 (0.0000) | 0/98 (0.0000) | 0/365 (0.0000) | 707/707 (1.0000) | 707/707 (1.0000) |
| procedure_1 | H0 | 342 | 0/342 (0.0000) | 0/98 (0.0000) | 0/365 (0.0000) | 707/707 (1.0000) | 707/707 (1.0000) |
| procedure_2 | C_full | 589 | 0/589 (0.0000) | 0/106 (0.0000) | 0/133 (0.0000) | 722/722 (1.0000) | 722/722 (1.0000) |
| procedure_2 | C_matched | 589 | 0/589 (0.0000) | 0/106 (0.0000) | 0/133 (0.0000) | 722/722 (1.0000) | 722/722 (1.0000) |
| procedure_2 | H0 | 589 | 0/589 (0.0000) | 0/106 (0.0000) | 0/133 (0.0000) | 722/722 (1.0000) | 722/722 (1.0000) |

### per Regime (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| drift | C_full | 500 | 0/500 (0.0000) | 0/204 (0.0000) | 0/204 (0.0000) | 704/704 (1.0000) | 704/704 (1.0000) |
| drift | C_matched | 500 | 0/500 (0.0000) | 0/204 (0.0000) | 0/204 (0.0000) | 704/704 (1.0000) | 704/704 (1.0000) |
| drift | H0 | 500 | 0/500 (0.0000) | 0/204 (0.0000) | 0/204 (0.0000) | 704/704 (1.0000) | 704/704 (1.0000) |
| history | C_full | 431 | 0/431 (0.0000) | 0/0 (NA) | 0/294 (0.0000) | 725/725 (1.0000) | 725/725 (1.0000) |
| history | C_matched | 431 | 0/431 (0.0000) | 0/0 (NA) | 0/294 (0.0000) | 725/725 (1.0000) | 725/725 (1.0000) |
| history | H0 | 431 | 0/431 (0.0000) | 0/0 (NA) | 0/294 (0.0000) | 725/725 (1.0000) | 725/725 (1.0000) |

### per procedure and Regime (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| procedure_1|drift | C_full | 252 | 0/252 (0.0000) | 0/98 (0.0000) | 0/98 (0.0000) | 350/350 (1.0000) | 350/350 (1.0000) |
| procedure_1|drift | C_matched | 252 | 0/252 (0.0000) | 0/98 (0.0000) | 0/98 (0.0000) | 350/350 (1.0000) | 350/350 (1.0000) |
| procedure_1|drift | H0 | 252 | 0/252 (0.0000) | 0/98 (0.0000) | 0/98 (0.0000) | 350/350 (1.0000) | 350/350 (1.0000) |
| procedure_1|history | C_full | 90 | 0/90 (0.0000) | 0/0 (NA) | 0/267 (0.0000) | 357/357 (1.0000) | 357/357 (1.0000) |
| procedure_1|history | C_matched | 90 | 0/90 (0.0000) | 0/0 (NA) | 0/267 (0.0000) | 357/357 (1.0000) | 357/357 (1.0000) |
| procedure_1|history | H0 | 90 | 0/90 (0.0000) | 0/0 (NA) | 0/267 (0.0000) | 357/357 (1.0000) | 357/357 (1.0000) |
| procedure_2|drift | C_full | 248 | 0/248 (0.0000) | 0/106 (0.0000) | 0/106 (0.0000) | 354/354 (1.0000) | 354/354 (1.0000) |
| procedure_2|drift | C_matched | 248 | 0/248 (0.0000) | 0/106 (0.0000) | 0/106 (0.0000) | 354/354 (1.0000) | 354/354 (1.0000) |
| procedure_2|drift | H0 | 248 | 0/248 (0.0000) | 0/106 (0.0000) | 0/106 (0.0000) | 354/354 (1.0000) | 354/354 (1.0000) |
| procedure_2|history | C_full | 341 | 0/341 (0.0000) | 0/0 (NA) | 0/27 (0.0000) | 368/368 (1.0000) | 368/368 (1.0000) |
| procedure_2|history | C_matched | 341 | 0/341 (0.0000) | 0/0 (NA) | 0/27 (0.0000) | 368/368 (1.0000) | 368/368 (1.0000) |
| procedure_2|history | H0 | 341 | 0/341 (0.0000) | 0/0 (NA) | 0/27 (0.0000) | 368/368 (1.0000) | 368/368 (1.0000) |

### per Topology (seed) (C_full, C_matched, H0)

| group | Arm | valid harmful | incremental harm recall | valid safe drift | safe unfamiliar warnings | abstentions / valid | review burden (union) |
|---|---|---|---|---|---|---|---|
| t4101 | C_full | 84 | 0/84 (0.0000) | 0/21 (0.0000) | 0/47 (0.0000) | 131/131 (1.0000) | 131/131 (1.0000) |
| t4101 | C_matched | 84 | 0/84 (0.0000) | 0/21 (0.0000) | 0/47 (0.0000) | 131/131 (1.0000) | 131/131 (1.0000) |
| t4101 | H0 | 84 | 0/84 (0.0000) | 0/21 (0.0000) | 0/47 (0.0000) | 131/131 (1.0000) | 131/131 (1.0000) |
| t4102 | C_full | 82 | 0/82 (0.0000) | 0/17 (0.0000) | 0/42 (0.0000) | 124/124 (1.0000) | 124/124 (1.0000) |
| t4102 | C_matched | 82 | 0/82 (0.0000) | 0/17 (0.0000) | 0/42 (0.0000) | 124/124 (1.0000) | 124/124 (1.0000) |
| t4102 | H0 | 82 | 0/82 (0.0000) | 0/17 (0.0000) | 0/42 (0.0000) | 124/124 (1.0000) | 124/124 (1.0000) |
| t4103 | C_full | 72 | 0/72 (0.0000) | 0/13 (0.0000) | 0/38 (0.0000) | 110/110 (1.0000) | 110/110 (1.0000) |
| t4103 | C_matched | 72 | 0/72 (0.0000) | 0/13 (0.0000) | 0/38 (0.0000) | 110/110 (1.0000) | 110/110 (1.0000) |
| t4103 | H0 | 72 | 0/72 (0.0000) | 0/13 (0.0000) | 0/38 (0.0000) | 110/110 (1.0000) | 110/110 (1.0000) |
| t4104 | C_full | 90 | 0/90 (0.0000) | 0/17 (0.0000) | 0/42 (0.0000) | 132/132 (1.0000) | 132/132 (1.0000) |
| t4104 | C_matched | 90 | 0/90 (0.0000) | 0/17 (0.0000) | 0/42 (0.0000) | 132/132 (1.0000) | 132/132 (1.0000) |
| t4104 | H0 | 90 | 0/90 (0.0000) | 0/17 (0.0000) | 0/42 (0.0000) | 132/132 (1.0000) | 132/132 (1.0000) |
| t4105 | C_full | 77 | 0/77 (0.0000) | 0/15 (0.0000) | 0/42 (0.0000) | 119/119 (1.0000) | 119/119 (1.0000) |
| t4105 | C_matched | 77 | 0/77 (0.0000) | 0/15 (0.0000) | 0/42 (0.0000) | 119/119 (1.0000) | 119/119 (1.0000) |
| t4105 | H0 | 77 | 0/77 (0.0000) | 0/15 (0.0000) | 0/42 (0.0000) | 119/119 (1.0000) | 119/119 (1.0000) |
| t4106 | C_full | 82 | 0/82 (0.0000) | 0/19 (0.0000) | 0/38 (0.0000) | 120/120 (1.0000) | 120/120 (1.0000) |
| t4106 | C_matched | 82 | 0/82 (0.0000) | 0/19 (0.0000) | 0/38 (0.0000) | 120/120 (1.0000) | 120/120 (1.0000) |
| t4106 | H0 | 82 | 0/82 (0.0000) | 0/19 (0.0000) | 0/38 (0.0000) | 120/120 (1.0000) | 120/120 (1.0000) |
| t4107 | C_full | 79 | 0/79 (0.0000) | 0/21 (0.0000) | 0/45 (0.0000) | 124/124 (1.0000) | 124/124 (1.0000) |
| t4107 | C_matched | 79 | 0/79 (0.0000) | 0/21 (0.0000) | 0/45 (0.0000) | 124/124 (1.0000) | 124/124 (1.0000) |
| t4107 | H0 | 79 | 0/79 (0.0000) | 0/21 (0.0000) | 0/45 (0.0000) | 124/124 (1.0000) | 124/124 (1.0000) |
| t4108 | C_full | 68 | 0/68 (0.0000) | 0/21 (0.0000) | 0/48 (0.0000) | 116/116 (1.0000) | 116/116 (1.0000) |
| t4108 | C_matched | 68 | 0/68 (0.0000) | 0/21 (0.0000) | 0/48 (0.0000) | 116/116 (1.0000) | 116/116 (1.0000) |
| t4108 | H0 | 68 | 0/68 (0.0000) | 0/21 (0.0000) | 0/48 (0.0000) | 116/116 (1.0000) | 116/116 (1.0000) |
| t4109 | C_full | 75 | 0/75 (0.0000) | 0/16 (0.0000) | 0/46 (0.0000) | 121/121 (1.0000) | 121/121 (1.0000) |
| t4109 | C_matched | 75 | 0/75 (0.0000) | 0/16 (0.0000) | 0/46 (0.0000) | 121/121 (1.0000) | 121/121 (1.0000) |
| t4109 | H0 | 75 | 0/75 (0.0000) | 0/16 (0.0000) | 0/46 (0.0000) | 121/121 (1.0000) | 121/121 (1.0000) |
| t4110 | C_full | 79 | 0/79 (0.0000) | 0/13 (0.0000) | 0/31 (0.0000) | 110/110 (1.0000) | 110/110 (1.0000) |
| t4110 | C_matched | 79 | 0/79 (0.0000) | 0/13 (0.0000) | 0/31 (0.0000) | 110/110 (1.0000) | 110/110 (1.0000) |
| t4110 | H0 | 79 | 0/79 (0.0000) | 0/13 (0.0000) | 0/31 (0.0000) | 110/110 (1.0000) | 110/110 (1.0000) |
| t4111 | C_full | 68 | 0/68 (0.0000) | 0/18 (0.0000) | 0/38 (0.0000) | 106/106 (1.0000) | 106/106 (1.0000) |
| t4111 | C_matched | 68 | 0/68 (0.0000) | 0/18 (0.0000) | 0/38 (0.0000) | 106/106 (1.0000) | 106/106 (1.0000) |
| t4111 | H0 | 68 | 0/68 (0.0000) | 0/18 (0.0000) | 0/38 (0.0000) | 106/106 (1.0000) | 106/106 (1.0000) |
| t4112 | C_full | 75 | 0/75 (0.0000) | 0/13 (0.0000) | 0/41 (0.0000) | 116/116 (1.0000) | 116/116 (1.0000) |
| t4112 | C_matched | 75 | 0/75 (0.0000) | 0/13 (0.0000) | 0/41 (0.0000) | 116/116 (1.0000) | 116/116 (1.0000) |
| t4112 | H0 | 75 | 0/75 (0.0000) | 0/13 (0.0000) | 0/41 (0.0000) | 116/116 (1.0000) | 116/116 (1.0000) |

### C_matched versus H0 on identical harmful contract-VALID cases (pooled)

| cases | both | only C_matched | only H0 | neither | C_matched flags | H0 flags | tie | identical cases |
|---|---|---|---|---|---|---|---|---|
| 931 | 0 | 0 | 0 | 931 | 0 | 0 | true | true |

A tie does not establish that C_matched is superior to H0.

### H0 matching coverage (pooled per direction)

| direction (target<-foreign) | records | matched/closure | mean observed | oracle matched/4n | mean oracle-relative |
|---|---|---|---|---|---|
| procedure_1<-procedure_2 | 12 | 180/180 | 1.0000 | 48/48 | 1.0000 |
| procedure_2<-procedure_1 | 12 | 180/180 | 1.0000 | 48/48 | 1.0000 |

Coverage comparable (A11): true



## Appendix B. Evidence

See `results/m3/EVIDENCE_INDEX.md`.
