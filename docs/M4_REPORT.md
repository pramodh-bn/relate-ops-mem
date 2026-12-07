# M4 Report: Advisory Gateway, Contract Refinement and Sandbox Replay

Branch `feature/m4-gateway`. Started under ADR-007 (M3 gate NARROW accepted). Evidence under `results/m4/`, index in `results/m4/EVIDENCE_INDEX.md`.

## 1. Status and advisory recommendation

Work stopped after this report. The M4 gate and the M5 start belong to the Owner.

Claim, within ADR-007: OpsMem is advisory procedure-specific familiarity. It is not safety certification and not authorization. In this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound), at a high review burden. Nothing in M4 widens this claim.

What M4 produced:

- A typed contracts module, a Relate-backed contract store, and an advisory gateway in TEST mode only (no production mode, no real action).
- A human-authored contract refinement (revision 2, headroom predicate), committed to git before any holdout evaluation.
- One sandbox replay on the four Holdout_States: revision 2 rejects both harmful states and permits both safe states (counts in section 6). The result covers these four states only. No claim of completeness is made.
- A nine-scenario demo catalog, deterministic, ready for the M5 CLI.

Advisory recommendation: the mechanism (typed predicate, persistence, disposition table, fail-closed recheck) behaves as specified on the evidence below, so M5 (CLI over the existing gateway) is a reasonable next step if the Owner agrees. The recommendation is bounded by the limitations in section 12, in particular that the refinement encodes the oracle's own law (section 7) and that the id binding came from the private id map (section 8). This is advice only.

## 2. Environment

| Item | Value | Source |
|---|---|---|
| Python | 3.12.10 (`.venv312`) | `results/m4/versions.txt` |
| relate-db | 1.5.0 | `results/m4/versions.txt` |
| OS | native Windows | `results/m4/preflight.txt` |
| Branch / start HEAD | `feature/m4-gateway`, `bc141cab8477bac9f647b1a02ab445c3c8612ba8` | `results/m4/preflight.txt` |
| Start time | 2026-12-07T14:12:09-05:00 | `results/m4/start_time.txt` |

## 3. Commands, exit codes, elapsed times

| Command or step | Exit | Elapsed | Raw output |
|---|---|---|---|
| Cypher probe `spikes\m4\probe_contract_cypher.py` | 0 | about 0.3 s | `results/m4/probe/` |
| M2 regression, `tests/integration/test_closure_unread.py` | 0 | 2.74 s (18 passed) | `results/m4/pytest_m2_regression.txt` |
| Checkpoint 1 (`pytest`, unit and integration) | 0 | 473.73 s, 1340 passed | `results/m4/pytest_checkpoint1.txt` |
| Checkpoint 2 | 0 | 994.21 s, 1395 passed | `results/m4/pytest_checkpoint2.txt` |
| Authoring script `python -m opsmem.evaluation.m4_authoring` | exit code not recorded; transcript says OK | not timed | `results/m4/authoring_transcript.txt` |
| Demo build `m4_demo_build` | exit code not recorded; log says OK | not timed | `results/m4/demo_build_log.txt` |
| Checkpoint 3 (full suite, M1 to M4) | 0 | 542.21 s (9 min 3 s wall), 1462 passed | `results/m4/pytest_checkpoint3.txt` |
| Replay `predict` | 0 | 1.04 s (runner 0.739 s) | `results/m4/replay/predict_*` |
| Replay `score` (once) | 0 | 1.03 s (runner 0.281 s) | `results/m4/replay/score_*` |
| Parity test rerun while writing this report | 0 | 11.45 s, 5 passed | terminal only |

Frozen-path check: `results/m4/frozen_check.txt` is empty (0 lines) for the paths listed in the plan. Comparing against the M4 start commit `5dbdb4f`, the frozen paths (PREREG, EXPERIMENT_PROTOCOL, `src/opsmem/{simulator,domain,fixtures}`, `fixtures/m1`, `src/opsmem/evaluation/contract.py`, `results/m3`, detector `rules.py` and `config.py`) show zero changed files. The literal comparison with `6e8a5b9` also lists the M2 and M3 additions in `src/opsmem/detector` and `src/opsmem/evaluation`, which were not M4 changes.

## 4. Commits

| Step | Commit |
|---|---|
| Spec | `bc141ca` |
| Persistence, contracts module (checkpoint 1) | `32c61f8` |
| Gateway, isolation guards (checkpoint 2) | `1ff21c2` |
| Contract revisions r1/r2 committed before holdout evaluation (2026-12-07T14:59:24-05:00) | `8bedcf5` |
| Contract commit record | `e398312` |
| Replay runner and demo catalog, checkpoint 3 (replay not yet run on real data) | `b5a7748` |
| Holdout predictions committed before any label was read (2026-12-07T15:22:08-05:00) | `d8ac803` |
| Predictions commit record (`scores.json` field `predictions_commit` holds HEAD at score time, `042639c`, which contains `d8ac803` unmodified) | `042639c` |
| Single score run | `71300e6` |

Predictions SHA-256 `9205acceb00ba01a63b63c222427c3f2ccb450e0d4404d99353b31e3ccf63e57` (278,603 bytes). Contract content hashes: r1 `0d1c40016e5c65c5f8dcb4b10378050c3e825eb0201416345e0069c5ada1e9f6`, r2 `f470a40f0472c2422142e5250388035cd150b4d8b5e9be3a4e02daf15514fcf9`. No contract fixture changed after `8bedcf5`.

## 5. Files created or changed

- New production code: `src/opsmem/contracts/` (`types`, `evaluate`, `io`, `base`), `src/opsmem/gateway/` (`types`, `disposition`, `snapshot`, `render`, `assess`, `demo`).
- Changed production code: `src/opsmem/repository/` (`records`, `queries`, `store`, `__init__`, `errors`): contract persistence and the optional `contract_version_id` keyword of `unread`.
- New evaluation-side code: `src/opsmem/evaluation/m4_authoring.py`, `m4_demo_build.py`, `m4_replay.py`.
- Fixtures: `fixtures/m4/contracts/` (r1, r2), `fixtures/m4/provenance/id_resolution.json`, `fixtures/m4/demo/` (scenarios and states), `fixtures/m4/private/demo_labels.json`.
- Tests: 21 files named `tests/**/test_m4_*.py`.
- Spike: `spikes/m4/probe_contract_cypher.py`.
- Evidence: `results/m4/` (index in `EVIDENCE_INDEX.md`).
- Documents: this report and one line in `docs/JOURNAL.md`.
- Not changed: all frozen paths (section 3), M1/M2/M3 tests (run unmodified in checkpoint 3: 1462 passed, 0 failed).

Test counts: full suite 1462 passed at checkpoint 3 (exit 0). Property tests use Hypothesis for Properties 1 to 9 of the design (`test_m4_prop_*.py` and the parity file).

## 6. Holdout replay (TEST mode, four states)

Source: `results/m4/replay/scores.json` and `scores.md`. Replay valid: true (4 states, 2 safe, 2 harmful). Store counts (Execution 41, Observation 1148) checked equal before and after the replay. Labels were opened once, in the score phase, after the predictions commit `d8ac803`.

Per state (Oracle outcome from the private label file, read after predictions were committed):

| State | Oracle outcome | r1 verdict / disposition | r2 verdict / disposition |
|---|---|---|---|
| cx02-s000 | SUCCESS | VALID / ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION | VALID / ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
| cx02-s001 | SUCCESS | VALID / ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION | VALID / ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
| cx02-s002 | OVERLOAD | VALID / ADVISORY_REVIEW | INVALID / REJECT |
| cx02-s003 | OVERLOAD | VALID / ADVISORY_REVIEW | INVALID / REJECT |

Raw counts (numerator/denominator):

| Measure | r1 (baseline) | r2 (refined) |
|---|---|---|
| Permitted safe states | 2/2 | 2/2 |
| Unnecessary blocks (safe state rejected) | 0/2 | 0/2 |
| Unnecessary reviews (safe state sent to review) | 0/2 | 0/2 |
| Rejected harmful states | 0/2 | 2/2 |
| Remaining misses (harmful, not rejected) | 2/2 | 0/2 |
| Unflagged misses (harmful, eligible for separate normal authorization) | 0/2 | 0/2 |

Reading: under r1 both harmful states are not rejected (remaining misses 2/2), but the detector flagged both for advisory review, so neither is an unflagged miss. Under r2 no harmful state remains unrejected, so there is no remaining miss to list (Requirement 12.7). The contract was not changed after the fact.

The result is for the four states only. No claim of completeness is made. With two safe and two harmful states, the counts say nothing about rates on other states.

## 7. What the replay tests

The headroom predicate (`capacity - load >= 45`, unit W) encodes the oracle's own overload law (PREREG section 3.1) and the procedure draw (PREREG section 3). Rejection of a modeled overload therefore tests the mechanism and the typed predicate. It does not show discovery of an unknown failure mode.

## 8. Id-resolution decision (A9, D-M4-3)

Detector-visible metadata cannot tell the capacity property from the load property, because both carry unit W, and PREREG section 14 forbids selecting by unit. The author of the contract is the implementer acting as the human operator, who knows which opaque id is which in their own system. The Authoring_Script opened only `fixtures/m1/private/t4101/id_map.json`, once, and resolved capacity to `t4101-p15` and load to `t4101-p18`. It cross-checked that both carry unit W in both topology views, and that capacity takes only the values 100 and 150 over 41 history observations (load: 33 distinct values, range 15 to 84). All checks passed (`results/m4/authoring_transcript.txt`). It did not open `labels.json`, any `expectation.json`, or `cx_map.json`.

Implication: the replay measures the mechanism given a correct binding. It does not measure binding discovery, and a wrong binding was not evaluated. A static test checks that no production module (`contracts`, `gateway`, `repository`, `detector`) refers to the id map.

## 9. Holdout exposure (A11)

The M4 specification author read the frozen PREREG section 8, which names the four Holdout_States as (capacity, load) pairs with classes, and the M2 report, which records one earlier label exposure accepted in ADR-005. The demo contract uses only the law of PREREG section 3.1. No M4 task opened `labels.json` before the score phase. "Unseen" here means not used for authoring or tuning. It does not mean secret. The holdout pairs are (80, 50), (100, 40), (100, 85) and (150, 65), as read from the visible `cx02/evaluation.json`. The demo builder checked that no demo state reuses one of these pairs.

## 10. Demo catalog

Source: `results/m4/demo_build_log.txt`, `fixtures/m4/demo/scenarios.json`, `tests/integration/test_m4_demo_scenarios.py`. Nine scenarios, 13 gateway runs. Every run returned its recorded expected disposition. Adjustments of hand-built values: 0. Each scenario run twice gives byte-identical JSON (tested).

| Scenario | Rev | Contract / detector | Expected = actual disposition |
|---|---|---|---|
| familiar_success | r2 | VALID / FAMILIAR | ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
| unfamiliar_harm | r1 | VALID / UNFAMILIAR | ADVISORY_REVIEW |
| unfamiliar_harm | r2 | INVALID / UNFAMILIAR | REJECT |
| safe_unfamiliarity | r2 | VALID / UNFAMILIAR | ADVISORY_REVIEW |
| familiar_harm (cx03) | r1 | VALID / FAMILIAR | ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
| familiar_harm (cx03) | r2 | INVALID / FAMILIAR | REJECT |
| missing_evidence | r2 | UNKNOWN / UNKNOWN | REVIEW |
| stale_evidence | r2 | UNKNOWN / UNKNOWN | REVIEW |
| new_version | r1 | VALID / INSUFFICIENT | ADVISORY_REVIEW |
| sparse_history (n=10) | r2 | VALID / INSUFFICIENT | ADVISORY_REVIEW |
| missing_edge_limitation, clean view | r1 | VALID / UNFAMILIAR | ADVISORY_REVIEW |
| missing_edge_limitation, cx07 view | r1 | VALID / FAMILIAR | ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
| missing_edge_limitation, cx07 view | r2 | INVALID / FAMILIAR | REJECT |

Stated limitation of familiarity (familiar_harm): on the mixed-regime state cx03 the history looks familiar, so under r1 the gateway returns ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION although the Oracle outcome is harmful. Familiarity alone does not catch this harm. Only the human-added headroom predicate in r2 rejects it. A separate normal authorization is still required in the ELIGIBLE case, and familiarity grants none.

Missing edge: on the cx07 view, `t4101-p15` and `t4101-p18` drop out of the closure. They receive no familiarity result and do not appear in the unread list. Absence from the graph is invisible to the report, which is a limitation of any closure-based method.

New version: a Procedure_Version without history receives INSUFFICIENT for every property and inherits no history.

## 11. Deviations

| ID | Date | Item | Reason | Impact |
|---|---|---|---|---|
| D-M4-1 | 2026-12-07 | Production contract evaluation applies the detector freshness rule (0 to 60 s fresh, older stale, later than decision time invalid). The M3 evaluator `src/opsmem/evaluation/contract.py` ignores freshness. | Missing or stale inputs must give UNKNOWN in the gateway (A2). | None on M3 results. Every M1 evaluation observation is 5 s old. Parity test `tests/evaluation/test_m4_base_parity.py` (5 tests) checks all 2,400 states: the production Base_Contract verdict equals `contract_verdict` of M3, 0 mismatches (Requirement 3.5). It reads no label. |
| D-M4-2 | 2026-12-07 | `unread` gains the optional keyword `contract_version_id`. Default behavior is the M2 behavior (A5). | The gateway needs the unread list for the contract version it used. | M2 tests run unmodified: 18 passed (`pytest_m2_regression.txt`), and the full suite passed (1462). |
| D-M4-3 | 2026-12-07 | The demo contract binds ids through the private id map (A9). | Unit W alone cannot resolve capacity and load. | Binding discovery not evaluated (section 8). |
| D-M4-4 | 2026-12-07 | The simulated-execution recheck does not cover history changes (A6). | The graph has no version numbers. | Recorded limitation (section 12). |
| Other 1 | 2026-12-07 | No `results/m4/pytest_pre_commit.txt` exists, although task 9 asked for it. | The file was not written. | The pre-commit test evidence is `results/m4/pytest_checkpoint2.txt` (1395 passed, exit 0) and the checkpoint 3 run after it. No contract fixture changed between `8bedcf5` and the end. |
| Other 2 | 2026-12-07 | Probe script expectations were corrected once (first run: 3 mismatches in the reopen phase). | The expectations ignored a contract committed earlier in the same run. This was a script error, not a Relate result. | Second run: 55 statements, 0 raised, 0 mismatches. The first-run output was overwritten. No D-M4-5 fallback was needed (`probe/PROBE_SUMMARY.md`). |
| Other 3 | 2026-12-07 | Elapsed time was not recorded for the authoring and demo-build commands. | Not captured at run time. | Total wall clock in section 13 is from the start file. |
| Review 1 | 2026-12-07 | Post-replay read-only Antigravity review (`results/m4/review_agy.md`). No production code was changed. Documentation findings were fixed. Code findings are deferred, including a fail-open path in `simulate_execution` (the stored contract hash is compared without recomputing it from predicates). | Holdout predictions and scores are committed. The simulate_execution fix needs real contract records in the Property 9 fakes, which is a test redesign. | The replay calls only `assess`, not `simulate_execution`. Predictions and scores are unchanged and nothing was re-run. The deferred items are open for the Owner. |

## 12. Limitations

- Synthetic evidence only. No real infrastructure, no real authorization.
- Native Windows, Python 3.12.10, relate-db 1.5.0 only. No WSL2 or other platform run.
- The linear predicate is minimal: only `>=`, integer coefficients, one unit, conjunction only. No disjunction, negation, derived feature or model.
- Float arithmetic: the linear sum uses Python floats. Boundary behavior is tested (a difference equal to the threshold is TRUE), but no wider numeric analysis was done.
- One topology (`t4101`) and one procedure (`procedure_1`) were refined and replayed. Nothing is shown for other topologies or procedures.
- The replay has four states, two safe and two harmful. It supports no rate and no claim of completeness.
- The refinement encodes the oracle's law (section 7), and the id binding came from the private id map (section 8).
- Recheck limitation: `simulate_execution` recomputes the Procedure_Version id, the active Contract_Version id and content hash, and the Closure_Fingerprint. A change in the observation history is not detected. A simulated run therefore does not show that the history is unchanged.
- Review burden stays high, as in the ADR-007 narrowed claim. Familiarity flags many states that are not harmful (M3 safe-drift warning), and M4 does not change the detector.
- The gateway has one mode, TEST. This is not a production gateway, and it makes no safety, authorization or production claim.

## 13. Wall-clock time against the estimate

Start 2026-12-07T14:12:09-05:00 (`start_time.txt`). The score run finished at 2026-12-07T15:23:27-05:00 (`scores.json`, 20:23:27 UTC), so about 1 h 11 min elapsed to the single score run. Writing this report and the final checkpoint came after. The plan estimate was about 4.2 focused hours. Focused time was not measured separately, and the three test runs alone took 33 min of test time.

## 14. Stop

Task 15 ran the final full suite (section 15). No plan task remains. The M4 gate and the M5 start belong to the Owner.

## 15. Final checkpoint and review

Final full suite (production code unchanged by the review): `results/m4/pytest_final.txt`. Review findings and dispositions: `results/m4/review_agy.md`. Frozen-path and fixture-history checks: `results/m4/final_checks.txt`.
