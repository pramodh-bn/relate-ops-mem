# M1 Report: Simulator and Fixtures

Spec: `.kiro/specs/m1-simulator-fixtures`. Branch: `feature/m1-naming-leaks`; numeric evidence is from the PREREG freezing commit `6e8a5b9` (`6e8a5b9d1bba220b9031f8fa1df8fef0faa17173`), which includes the Codex fix commit `f72f02f` and the naming-leak fix `0e48838`. The original M1 work is on `feature/m1-simulator-fixtures`, merged in PR #4. Built from repository evidence in `results/m1/`, `docs/JOURNAL.md`, `docs/DECISION_RECORD.md`, `docs/PREREG.md` and `git log`. Nothing in this report is estimated unless it says so.

## 1. Status and recommendation

- **Implementation status:** complete and verified at the freezing commit `6e8a5b9`. Fixtures generated (148 files, 27,836,997 bytes; 147 hashed), `verify` exit 0, full suite 712 passed (exit code 0, recorded from the process handle), regeneration identical (19/19 reproducible keys, digest match, all 147 file hashes match).
- **Status (owner decisions, ADR-004, 2026-12-06):** PREREG frozen (`docs/PREREG.md`, freeze checklist 7 of 7; the freezing commit id is in `results/m1/freezing_commit.txt`). Codex review accepted by the owner. Naming leaks fixed in `0e48838` and reviewed by Antigravity (`results/m1/agy_review_naming_leaks.md`: MERGE-READY, 4 minor fixes applied); Codex did not re-review the id projection. Residual metadata leak accepted as a documented limitation (section 9). M1 -> M2: **GO**, decided by the owner.
- **Numeric evidence tables (sections 1.1, 4 to 7, 12) were refreshed from the freezing commit `6e8a5b9`.** The previous `a5eef67` evidence is kept in `results/m1/superseded_pre_freeze/` (including the previous `M1_REPORT.md`) and the `c35cbcd` evidence in `results/m1/superseded_pre_codex_fixes/`.
- **Independent review:** performed by Codex (2026-12-06, commit `b32b41d`). Two findings, both fixed (section 7.1). Owner accepted the review (ADR-004). Codex did not re-check the fixes or the id projection.
- **Merge to `main`:** not delegated to agents; owner-controlled.
- **Timebox:** the four-hour timebox was far exceeded in wall-clock terms (section 3).

## 1.1 Superseded pre-Codex-fix values

The current values are from the freezing commit `6e8a5b9`. The earlier values, from `c35cbcd` (committed in `4972dbc`) and from the hash refresh at `a5eef67`, are kept only as history. Raw files are in `results/m1/superseded_pre_codex_fixes/` and `results/m1/superseded_pre_freeze/`.

| Item | Superseded (`c35cbcd`, pre-Codex-fix) | Superseded (`a5eef67`, pre-freeze) | Current (`6e8a5b9`, freezing commit) |
|---|---|---|---|
| Generate | 135 files, 29,443,920 bytes, 404.969 s (406.0 s wall), exit 0 | 135 files, 29,535,631 bytes, 98.875 s (99.216 s wall), exit 0 | 148 files, 27,836,997 bytes, 95.391 s (95.729 s wall), exit 0 |
| Full suite | 690 passed, 765.05 s, exit inferred | 691 passed, 325.63 s, `EXIT_CODE=0` | 712 passed, 348.24 s (0:05:48), exit 0 (`pytest_exit_code.txt`) |
| `input_commit` | `c35cbcd` | `a5eef67` | `6e8a5b9d...` (`input_tree_dirty` false) |
| `prereg_hash` | `9dd99ae3...` | `6e3a2396...` (PREREG DRAFT) | `42a74a72...` (PREREG FROZEN) |
| Regeneration | one key differed (`input_commit`) | identical at `f72f02f` (0 differing keys) | identical at `6e8a5b9`: 19 keys, 0 differing, digest `4ad6b850...`, 147 file hashes match |

Compared with the `a5eef67` manifest (134 hashed files; now 147): the sampling content is unchanged (attempt, success, failure counts, corruption statistics, evaluation state counts, stream seeds and shortfall flags are identical). All 12 `t*/evaluation.json`, 24 `history_procedure_*.json`, 24 `history_procedure_*_sparse.json` and 24 `topology_view_*.json` hashes changed because of the id projection. `private/t*/labels.json`, `true_topology.json` and `corruption.json` (36 files) are byte-identical. The counterexample set was renamed to `cx01` to `cx07` (13 detector-visible and private files added including `private/counterexamples/cx_map.json`, 7 old visible counterexample files removed) and 12 `private/t*/id_map.json` files were added. The detector-visible fixtures are not comparable by hash with earlier runs. See `results/m1/fixture_hash_comparison.txt`.

## 2. Environment

| Item | Value | Source |
|---|---|---|
| Python | 3.12.10 (`.venv312`; the PATH default `python` is 3.15.1 and was not used) | `env.txt`, JOURNAL |
| relate-db | 1.5.0 | `env.txt` |
| pytest | 9.2.0 | `env.txt` |
| hypothesis | **6.155.7** (see below) | `env.txt` |
| jsonschema | 4.26.0 | `env.txt` |
| OS | Windows (native), per ADR-002 | DECISION_RECORD |

Hypothesis re-pin (2026-12-03): Windows Application Control blocked the native extension of hypothesis 6.170.28 (`hypothesis\_native.cp312-win_amd64.pyd`). `import hypothesis` failed and pytest exited 1. The newest release with a pure-Python wheel is 6.155.7 (6.156.0 has no matching distribution; 6.156.1 and later ship `cp312-win_amd64` wheels). Owner approved. After the change: no `.pyd` or `.so` under `site-packages\hypothesis`, and `pip check` reported no broken requirements. `pip install -r requirements-dev.txt` exit 0 (`pip_install.txt`).

M0 baseline: `d850a81` (accepted, gates G1-G8 PASS). Git status before M1 is in `git_status_before.txt` (branch `main`; M0 edits to `01-feasibility/tasks.md` and `FEASIBILITY_REPORT.md` unstaged; `spikes/`, `results/`, `.gitignore` and the M1 spec untracked).

## 3. Timeline and elapsed time against the four-hour timebox

- **Recorded start:** 2026-12-03T22:20:53-05:00 (`start_time.txt`).
- **Last commit before the original report:** `b32b41d`, 2026-12-06T10:22:13-05:00. That is about 60 hours of wall-clock time after the recorded start (2 days 12 h 1 min).
- **Result: the wall-clock span far exceeded the four-hour timebox.** The span includes owner-action pauses, a machine restart and sandbox problems, so it is not working time.
- **Focused working time: not measured.** No evidence supports an estimate, so none is given.

Sessions, from git commit times and the journal:

| Date (2026) | Commits | Activity |
|---|---|---|
| 12-03 | `b3d49ce` 22:23, `b3ff4f1` 22:55 | Environment decisions (ADR-002), M1 spec, scaffolding, domain primitives, Hypothesis pin |
| 12-04 | `fd84de3` (merge of PR #1) 00:16, `1831d79` 19:37, `7abfa7b` 19:54 | Simulator core; fixture generation, schemas, tests; checkpoint 8 |
| 12-05 | `2648de3` 16:27, `d8da9cc` 16:41, `c35cbcd` 19:41 | Manifest, CLI, leakage and integration tests, topology view rename, draft PREREG; blocked 11.1 attempt; PR #4 review fixes. Work paused for a machine restart and for owner actions (native-terminal suite run, deleting an empty directory). |
| 12-06 | `f771131` 10:16, `b32b41d` 10:22 | Final generation and full suite (11.1), manifest export, demo, regeneration check (11.2). Tasks 12.1 and 12.2 (task 12 deliverables committed in `4972dbc`). After PR #4 merged (`256a80d`), `f778cd4` added the Codex review and `f72f02f` fixed its findings. |

Run durations recorded for the freezing commit `6e8a5b9`: generate 95.729 s (`generate_output.txt`), full pytest 348.24 s (`pytest_output.txt`), demo generation 3.874 s (`demo_output.txt`), regeneration 97.157 s (`regeneration_check.txt`). Superseded (`a5eef67`): 99.216 s, 325.63 s, 9.083 s and 98.29 s. Superseded (`c35cbcd`): 406.0 s, 765.05 s, 20.6 s and 183.6 s.

## 4. Commands and exit codes

| Command | Exit | Result | Evidence |
|---|---|---|---|
| `pip install -r requirements-dev.txt` | 0 | pins installed | `pip_install.txt`, `env.txt` |
| `pytest` (checkpoint 5) | 0 (`EXIT_CODE=0` in file) | 292 passed in 1.98s | `pytest_checkpoint5.txt` |
| `pytest` (checkpoint 8) | 0 (`EXIT_CODE=0` in file) | 645 passed in 60.97s (0:01:00) | `pytest_checkpoint8.txt` |
| `pytest tests/` (task 11.0, in agent sandbox) | 1 | 646 passed, 44 errors, 83.78 s | `pytest_task11_0.txt` |
| `python -m opsmem.fixtures generate --out fixtures/m1` (HEAD `2648de3`) | **2** | REFUSED: target held an empty ignored `private/` directory; sandbox denied cleanup | `generate_output_blocked_attempt.txt` |
| `python -m opsmem.fixtures generate --out fixtures/m1` (HEAD `c35cbcd`, superseded) | 0 | 135 files, 29,443,920 bytes, 404.969 s reported, 406.0 s wall | `superseded_pre_codex_fixes/generate_output.txt` |
| `python -m opsmem.fixtures generate --out fixtures/m1` (HEAD `a5eef67`, superseded) | 0 | 135 files, 29,535,631 bytes, 98.875 s reported, 99.216 s wall | `superseded_pre_freeze/generate_output.txt` |
| `python -m opsmem.fixtures generate --out fixtures/m1` (HEAD `6e8a5b9`, freezing commit) | 0 | 148 files, 27,836,997 bytes, 95.391 s reported, 95.729 s wall | `generate_output.txt`, `generate_head.txt` |
| `python -m opsmem.fixtures verify --out fixtures/m1` | 0 | `verify OK (full manifest)` | `verify_output.txt` |
| `pytest` (post-Codex fixes, `a5eef67`, superseded) | 0 (`EXIT_CODE=0` in file) | 691 passed in 325.63 s (0:05:25) | `pytest_codex_fixes.txt` |
| `python -m pytest tests/ -q` (HEAD `c35cbcd`, superseded) | 0, inferred | 690 passed in 765.05 s (0:12:45) | `superseded_pre_freeze/pytest_output.txt` |
| `python -m pytest tests/ -q` (HEAD `6e8a5b9`, freezing commit) | **0** (process handle) | **712 passed** in 348.24 s (0:05:48) | `pytest_output.txt`, `pytest_exit_code.txt` |
| `python -m opsmem.fixtures generate --demo --out fixtures/m1_demo` | 0 | 8 files, 2,013,631 bytes, 3.641 s reported, 3.874 s wall; all 8 files differ from the demo committed at `6e8a5b9` (the committed demo predates the id projection) | `demo_output.txt` |
| `python -m opsmem.fixtures verify --out fixtures/m1_demo` | 0 | `verify OK (demo manifest)` | `demo_output.txt` |
| Regeneration into a temp directory, compared with `fixtures/m1` (HEAD `6e8a5b9`) | 0 (generation) | 148 files, 27,836,997 bytes, 96.907 s; IDENTICAL, 19/19 reproducible keys, digest match, 147 file hashes match; see section 6 | `regeneration_check.txt` |
| PREREG hash check (HEAD `6e8a5b9`) | n/a (script) | PREREG FROZEN, checklist 7 of 7; prereg, protocol and 27 source hashes match in both manifests; `projection.py` is among the source hashes | `prereg_hash_check.txt` |
| History byte-identity check, seeds 4101 to 4112 | n/a | IDENTICAL for all 12 seeds | `history_byte_identity.txt` |

The earlier 690-passed run had an inferred exit code. The 712-passed run at the freezing commit records exit code 0 from the process handle, so that limitation does not apply to the final suite.

## 5. Files created

Source (`src/opsmem/`; the manifest hashes 27 source files):

- `domain/__init__.py`
- `simulator/`: `clock.py`, `oracle.py`, `topology.py`, `binding.py`
- `fixtures/`: `streams.py`, `canonical_json.py`, `io.py`, `corruption.py`, `masking.py`, `projection.py`, `counterexamples.py`, `h0.py`, `generator.py`, `manifest.py`, `cli.py`, `__main__.py`
- `fixtures/schemas/`: `corruption`, `detector_topology`, `evaluation`, `history`, `id_map`, `label`, `manifest`, `true_topology` (`.schema.json`; 8 schemas)

Tests (`tests/`):

- `unit/`: `test_binding`, `test_canonical_json`, `test_corruption`, `test_counterexamples`, `test_detector_isolation`, `test_evaluation`, `test_h0`, `test_history`, `test_import_isolation`, `test_leakage`, `test_oracle`, `test_streams`, `test_topology`
- `properties/`: `test_evaluation_properties`, `test_oracle_properties`, `test_schema_properties`
- `integration/`: `test_pipeline`

Documents and evidence:

- `docs/PREREG.md` (FROZEN), `docs/M1_REVIEW_CHECKLIST.md`, `docs/M1_REPORT.md`, `docs/JOURNAL.md` entries, `docs/DECISION_RECORD.md` ADR-002, ADR-003 and ADR-004
- `results/m1/*` (including `review_bundle/`, 28 files: 27 hashed (23 source/schema files, `docs/PREREG.md`, `docs/M1_REVIEW_CHECKLIST.md`, `docs/JOURNAL.md`, `tests/unit/test_import_isolation.py`) plus README)
- `fixtures/m1_demo/` (committed demo, 8 files, detector-visible only)
- `fixtures/m1/` (148 files, git-ignored; full set including `private/`)
- `docs/EXPERIMENT_PROTOCOL.md`, `spikes/m0` and `results/m0` were not modified by M1.

## 6. Generation results

Manifest: `results/m1/manifest_reproducible.json` (`input_commit` `6e8a5b9d...`; `input_tree_dirty` false; the sampling statistics below are identical to the `a5eef67` run). 12 topologies (4101 to 4112), each with 200 evaluation states (2,400 total), and 30 successful Executions per procedure per topology (360 per procedure). All `shortfall_flags` are false. Seeds were not resampled.

### Attempts, successes and failures per topology and procedure

| Topology | P1 attempts | P1 succ | P1 fail | P2 attempts | P2 succ | P2 fail |
|---|---|---|---|---|---|---|
| 4101 | 41 | 30 | 11 | 291 | 30 | 261 |
| 4102 | 38 | 30 | 8 | 362 | 30 | 332 |
| 4103 | 34 | 30 | 4 | 366 | 30 | 336 |
| 4104 | 36 | 30 | 6 | 337 | 30 | 307 |
| 4105 | 44 | 30 | 14 | 309 | 30 | 279 |
| 4106 | 37 | 30 | 7 | 357 | 30 | 327 |
| 4107 | 40 | 30 | 10 | 348 | 30 | 318 |
| 4108 | 42 | 30 | 12 | 296 | 30 | 266 |
| 4109 | 39 | 30 | 9 | 458 | 30 | 428 |
| 4110 | 42 | 30 | 12 | 397 | 30 | 367 |
| 4111 | 41 | 30 | 11 | 272 | 30 | 242 |
| 4112 | 38 | 30 | 8 | 444 | 30 | 414 |
| **Total** | **472** | **360** | **112** | **4,237** | **360** | **3,877** |

Overall success rate (sums computed from the manifest): procedure_1 360/472 = 76.3%, procedure_2 360/4,237 = 8.5%. The manifest records failure counts per procedure but not by outcome category.

### Selection bias

Only the first 30 successes per procedure are retained as the success set, so the retained states are not a sample of all attempts. Procedure_2's low success rate comes from the retained version-compatibility law (procedure_2 is incompatible with v1; the v1 incompatibility is the main driver, per owner decision 3 in ADR-002). Because procedure_2 successes are filtered from many more attempts, its retained history is more strongly selected than procedure_1's. The per-topology table above is the evidence. The distribution difference between retained successes and all attempts was not computed in M1; the generator recorded counts only.

### Corruption: achieved vs nominal rates (nominal 30% removal, 10% addition)

Rule: `n_remove = (3E + 5) // 10`, `n_add = (E + 5) // 10` (E = true edge count).

| Topology | E | removed | removal rate | added | addition rate |
|---|---|---|---|---|---|
| 4101 | 5 | 2 | 0.400 | 1 | 0.200 |
| 4102 | 6 | 2 | 0.333 | 1 | 0.167 |
| 4103 | 5 | 2 | 0.400 | 1 | 0.200 |
| 4104 | 7 | 2 | 0.286 | 1 | 0.143 |
| 4105 | 5 | 2 | 0.400 | 1 | 0.200 |
| 4106 | 7 | 2 | 0.286 | 1 | 0.143 |
| 4107 | 4 | 1 | 0.250 | **0** | 0.000 |
| 4108 | 4 | 1 | 0.250 | **0** | 0.000 |
| 4109 | 5 | 2 | 0.400 | 1 | 0.200 |
| 4110 | 7 | 2 | 0.286 | 1 | 0.143 |
| 4111 | 8 | 2 | 0.250 | 1 | 0.125 |
| 4112 | 4 | 1 | 0.250 | **0** | 0.000 |

Achieved removal rates range from 0.25 to 0.40 and addition rates from 0.0 to 0.20. Topologies 4107, 4108 and 4112 have zero added edges because `(4 + 5) // 10 = 0` at E = 4.

### Masking

The configured mask probability is 0.10 per observation (one `random() < 0.10` draw per observation, continuous stream per Topology). The observed mask rate is **not recorded** in the manifest or in any result file, so none is reported.

### Regeneration check (`regeneration_check.txt`)

Check at the freezing commit `6e8a5b9`: 19 reproducible keys compared, none differ; `reproducible_digest` matches (`4ad6b850...`). Regeneration produced 148 files; all 147 hashed files match the manifest with 0 mismatches and no extra files. Result line: `RESULT: IDENTICAL`. Superseded: `f72f02f` (18 keys, `bcf09d4b...`) and the original `c35cbcd` check (one differing key, `input_commit`, `DIFFERENCES FOUND`).

## 7. Test history

| Point | Collected | Result | Exit | Evidence |
|---|---|---|---|---|
| Checkpoint 5 | 292 | 292 passed in 1.98s | 0 | `pytest_checkpoint5.txt` |
| Checkpoint 8 | 645 | 645 passed in 60.97s | 0 | `pytest_checkpoint8.txt` |
| Task 10 checkpoint | 686 | 686 passed (JOURNAL) | 0 | JOURNAL |
| Task 11.0 run, agent sandbox | 690 | 646 passed, 44 errors, 83.78 s | 1 | `pytest_task11_0.txt` |
| Owner run 2026-12-05, native terminal | not confirmed | "100% passed" | not captured | `pytest_owner_run_11_0.txt` |
| Task 11.1 run (superseded) | 690 | 690 passed, 765.05 s | 0 (inferred) | `pytest_output.txt` |
| Post-Codex-fix run (`a5eef67`, superseded) | 691 | 691 passed, 325.63 s | 0 (`EXIT_CODE=0`) | `pytest_codex_fixes.txt` |
| Freezing commit `6e8a5b9`, final run | 712 | **712 passed**, 348.24 s | **0** (process handle) | `pytest_output.txt`, `pytest_exit_code.txt` |

The 44 errors in the 11.0 run were environmental. Every one is a fixture-setup `PermissionError: [WinError 5]` raised when pytest created its `tmp_path` base directory under the Kiro OS sandbox. No test failed on an assertion. Distribution: test_pipeline 11, test_canonical_json 12, test_detector_isolation 5, test_import_isolation 1, test_leakage 15. The owner reran the suite outside the sandbox and reported a pass. The agent has no raw output of that run and the owner did not confirm a test count.

The journal also notes an earlier stray log, `results_full_tmp.txt`, ending `690 passed in 3802.55s (1:03:22)` (deleted; not in the evidence set).

**Test changes (Requirement 8.18):** four. (1) The H0 coverage rule on 2026-12-04 updated tests in `tests/unit/test_h0.py` (section 8, item D2). (2) On 2026-12-06 `test_mixed_regime_in_range_but_harmful` became the stricter `test_mixed_regime_in_successful_envelope_but_harmful`, and a `HistoryLabelError` test was added to `tests/unit/test_history.py` (D3; collected 690 -> 691). (3) The schema count assertion in `tests/unit/test_canonical_json.py` (`test_schema_files_present`) changed from 7 to 8 for `id_map.schema.json` (D4). (4) The naming-leak work (D4, ADR-004) added 8 test functions to `tests/unit/test_leakage.py` and 1 to `tests/integration/test_pipeline.py`, and adjusted expectations in `tests/unit/test_counterexamples.py` for the neutral ids. Collected count 691 -> 712, net +21 (parametrized cases make this exceed the 9 new functions; `results/m1/deviations.txt`). No test was skipped, deleted or weakened.

### 7.1 Independent review by Codex

Reviewer: Codex. Date: 2026-12-06. Commit reviewed: `b32b41d`. Findings and verdict are in `docs/M1_CODEX_REVIEW.md`: two findings, verdict "findings that must be fixed". All other checklist slots are `yes`. The review was a source review of `results/m1/review_bundle/` only; the reviewer did not open fixtures or run tests or the generator.

| # | Finding | Fix (commit `f72f02f`) |
|---|---|---|
| 1 | The mixed-regime fixture had two successes and was checked against the sampling range (15 to 90 W), not the successful-history envelope, so it could not establish familiar harm under the PREREG rule (at least 20 distinct successes per property). | The fixture now has 24 successful executions (two regimes). The query lies inside the successful envelope with n >= 20, and the Oracle gives OVERLOAD. The test asserts all of this. The FAMILIAR verdict is an expectation only, to be verified against the real detector in M2. |
| 2 | `generate_history` did not wrap history label errors with the seed and attempt, so the checklist claim of a seed-naming diagnostic was unsupported for history. | `HistoryLabelError` added (topology seed, procedure role, attempt index). History output is byte-identical for all 12 seeds (`results/m1/history_byte_identity.txt`). |

B7: the reviewer found no detector-driven selection in the code, but states that the claim that no distribution was ever tuned to detector behavior is **not independently verifiable** historically from the snapshot.

Status: **Owner accepted the review (ADR-004). Codex has not verified the fixes or the id projection** (it reviewed `b32b41d`; the fixes are in `f72f02f`). The mixed-regime change is recorded in `results/m1/deviations.txt` (2026-12-06, "owner requested") and PREREG section 17, item 7.

## 8. Deviations

Approval column: "Owner" means recorded Owner approval; "orchestrator" means approved by the orchestrating agent, not by the Owner personally; "recorded by instruction" means the requirements text states the Owner instruction.

### 8.1 From `results/m1/deviations.txt`

| ID | Date | Reason | Impact | Approval |
|---|---|---|---|---|
| D1 | 2026-12-03 | Application Control blocked Hypothesis 6.170.28 native extension | Hypothesis 6.155.7 (pure Python) used | Owner approved |
| D2 | 2026-12-04 | Task 7.11 H0 coverage counted shared properties with `n_per_property == 0`, overstating comparable coverage | coverage = shared properties with n > 0 / target observed closure size; new field `matched_properties`; `shared_properties` unchanged; `tests/unit/test_h0.py` updated (definition change, not a weakened test) | Orchestrator approved. **Not recorded as Owner-approved.** |
| D3 | 2026-12-06 | Codex review finding 1: the old `mixed_regime` fixture had 2 successes and checked the sampling range, not the successful-history envelope | `mixed_regime` rebuilt with 24 successful two-regime executions; test renamed to `test_mixed_regime_in_successful_envelope_but_harmful` and strengthened; `generate_history` raises `HistoryLabelError` (topology seed, procedure role, attempt index); sampling and history output unchanged. Regeneration completed at `f72f02f`; manifest refreshed at `a5eef67` | Owner requested |
| D4 | 2026-12-06 | ADR-004 item 4: detector-visible property ids carried role-like suffixes and counterexample ids and paths carried category words | Naming projection: opaque `<topology_id>-pNN` property ids (sha256 order) and neutral `cx01`-`cx07` counterexample ids and paths when detector-visible files are written; new private `id_map.json` / `cx_map.json`; schema count 7 -> 8; manifest gains `naming_projection`. Labels, true topologies and corruption specs byte-identical (`naming_leak_identity.txt`). Suite 712 passed (`pytest_naming_leaks.txt`). Regenerated at freezing commit `6e8a5b9`, evidence in `bad25f1`. | owner approved (ADR-004) |

### 8.2 Requirements "Deviations From the Previous Version" (`requirements.md`)

Requirement 10.8 requires listing items that affect the protocol, PREREG or approved design. All 11 are listed. None is applied to `docs/PREREG.md` or `docs/EXPERIMENT_PROTOCOL.md` by the requirements revision itself (PREREG was drafted later in task 11.0). Dates for these are not recorded in the requirements text; they predate the 2026-12-03 spec commit `b3d49ce` or are part of that revision, so the date column shows the evidence available.

| # | Change | Affects | Approval status in evidence |
|---|---|---|---|
| 1 | History stream seed = topology_seed + 4000 (was shared with topology stream) | design | Part of the Owner-reviewed requirements revision; `design.md` still describes the older reuse and needs a separate update |
| 2 | Req 2.11/4.20 claim separate seeded generators, not "independent" streams; 2.14 forbids a statistical-independence claim | requirements, PREREG wording | same |
| 3 | Masking: one continuous stream per Topology (Req 5.4) | design signature `mask_observations(..., seed)` | same; design needs an update |
| 4 | Corruption selection via `random.Random.sample` (Req 5.9) | PREREG wording | same |
| 5 | Detector-visible topology has no `relevant` flags or closures; `corruption_spec_id` removed from detector-visible evaluation (Req 6.2, 6.12, 6.13) | design data models | same; design needs an update |
| 6 | Fixture_Manifest is a Private_Fixture, moved out of the detector-visible directory | design layout | same |
| 7 | Arm C split into C_full (primary) and C_matched (H0 comparator) | EXPERIMENT_PROTOCOL; gate thresholds unchanged | Owner approved; recorded in `docs/DECISION_RECORD.md` ADR-002 ("Protocol refinement approved by owner: Arm C reported as C_full (primary) and C_matched (comparator for H0)"). |
| 8 | H0 matching returns matched histories and excludes conflicting observations (Req 9.4) | design `match_h0_history` | Owner decision 6 and 12 in ADR-002 cover H0 matching and conflicts; design needs an update |
| 9 | Unknown-Procedure_Version fixtures are detector-visible records only; Simulator still rejects the version | design | same revision |
| 10 | Hypothesis and a JSON Schema validator added as pinned dev dependencies | dependencies | Hypothesis pin Owner approved (D1); jsonschema 4.26.0 pinned |
| 11 | Codex replaces "Codex or Claude Code" as the Independent_Reviewer | process | recorded by instruction |

### 8.3 PREREG "Known deviations between spec text and implementation" (section 17)

| # | Deviation | Impact | Approval |
|---|---|---|---|
| P1 | `streams.py` docstring still calls some consumers "placeholders"; code is implemented | documentation only | none needed; PREREG transcribes the code |
| P2 | `h0.py` returns `coverage = None` for an empty closure; design says NaN | gate is INCONCLUSIVE either way | not separately approved; noted for the review |
| P3 | Label path: design says `private/<topology>/labels_<procedure>.json`; generator writes one `labels.json` per Topology | file layout | not separately approved |
| P4 | Unrelated properties all float-typed, `randint(15, 90)`; Req 4.3 allowed numeric or categorical | narrower than the spec | not separately approved |
| P5 | Detector-visible names `topology_view_1.json` / `topology_view_2.json`; single-topology counterexamples (`missing_edge`, `empty_closure`) keep `topology.json` | naming | see 8.4 |
| P6 | H0 coverage counts only shared properties with n > 0 | same as D2 | orchestrator approved (2026-12-04) |
| P7 | `mixed_regime` counterexample rebuilt and `HistoryLabelError` added after the Codex review (2026-12-06; PREREG section 17 item 7) | fixture content of `mixed_regime` only; history output byte-identical (`history_byte_identity.txt`) | owner requested |
| P8 | Naming projection (PREREG section 17 item 8): detector-visible property ids opaque, counterexamples use neutral `cx` ids (same change as D4) | detector-visible fixture files and manifest change; private labels, true topologies and corruption specs byte-identical | owner approved (ADR-004) |
| P9 | Accepted metadata limitation (PREREG section 17 item 9): units, type and ownership still differ between relevant and unrelated properties (section 9) | detector must not select, filter or weight by unit, type or ownership | owner approved (ADR-004) |

### 8.4 Other changes made during M1

| Date | Change | Reason | Impact | Approval |
|---|---|---|---|---|
| 2026-12-04 to 12-05 | Neutral topology view rename: `topology_corrupted.json` / `-topology-corrupted` became `topology_view_1/2.json` / `-topology-view-1/2`; clean slot set by Topology seed parity (even: view 1, odd: view 2), recorded only in the private corruption spec | detector-visible names must not reveal corruption | schemas, `corruption.py`, `cli.py`, `test_leakage.py`, `design.md` updated; new leakage test checks no detector-visible name or fixture_id contains "corrupt" | Described in the journal as an "Owner approved pre-step" |
| 2026-12-04 to 12-05 | Label-schema regime move (regime recorded in the label schema, per commit history) | detector-visible evaluation must not carry regime | `label.schema.json` / `evaluation.schema.json` changed | **No explicit approval record found in the evidence read.** Confirm with the Owner |
| 2026-12-06 | Full fixtures `fixtures/m1/` are git-ignored; an 8-file detector-visible demo `fixtures/m1_demo/` is committed | 29 MB generated set with private labels should not be in git | reviewers regenerate from source; hashes in the manifest | Task 11.2 design; not separately recorded as a deviation by the Owner |
| 2026-12-05 | PR #4 review fixes (wrong NOTE in blocked-attempt log, stale path in JOURNAL) | correctness of records | raw lines left unchanged and a CORRECTION appended | ADR-003 delegation |
| 2026-12-05 | ADR-003: Owner delegated routine approvals (agent runs 11.1, 11.2, 12.x; commits to the feature branch; Antigravity reviews PRs; agy may merge into `dev` after a clean review and passing suite) | finish M1 without per-step owner action | merges into `main`, PREREG freeze, Codex review acceptance and the M2 go/no-go are NOT delegated | Owner approved |

### 8.5 Test and run-record corrections

- The `generate_output_blocked_attempt.txt` NOTE line was wrong (it claimed the empty `private/` directory was removed before the run). The file carries a dated CORRECTION; the raw lines are unchanged.
- Other items noted in the PREREG known deviations are listed above.

## 9. Limitations

- **Synthetic laws.** The oracle laws (OVERLOAD, THERMAL_FAILURE, VERSION_INCOMPATIBLE) are synthetic and not equipment specifications.
- **Small graphs, coarse corruption.** Topologies have E = 4 to 8 edges. Achieved rates (0.25 to 0.40 removal, 0.0 to 0.20 addition) differ from the nominal 30% and 10%, and three topologies have no added edges.
- **THERMAL_FAILURE never occurs in history.** History temperature is drawn from `TEMPERATURE_RANGE_C = (18, 35)` in `src/opsmem/fixtures/generator.py`, and the failure law is `temperature_c > 40`, so generated history never exercises it. Drift states (`DRIFT_TEMPERATURE_RANGE_C = (18, 45)`) do.
- **Residual metadata leak (accepted by the owner, ADR-004).** Units W and C appear only on relevant properties, type `category` only on the component version property, and the Shared PSU owns only relevant properties. Rationale: the registered detector applies one uniform rule to every reachable property and never selects or weights by unit, type or ownership. PREREG rule: M2 detector code must not select, filter or weight properties by unit, type or ownership.
- **Historical tuning claim.** Codex could not independently verify that no distribution was tuned to detector behavior (B7, section 7.1).
- **Codex did not re-review the id projection.** The naming-leak fix (`0e48838`) was reviewed by Antigravity only. Codex's review covers `b32b41d`, not the fixes in `f72f02f` or the projection.
- **Mixed-regime FAMILIAR verdict is an expectation.** It is to be verified against the real detector in M2.
- **Earlier pytest exit code was inferred.** This applies only to the superseded 690-passed run (section 4); the final 712-passed run has exit code 0 from the process handle.
- **Owner-run suite not captured.** The Owner's native-terminal pass has no raw output and no confirmed count.
- **Optional task 9.5 skipped.** The extra Hypothesis property tests were not written. Required property tests exist in `tests/properties/`.
- **Selection bias not quantified.** Only counts are recorded (section 6).
- **Observed mask rate not recorded.**
- **`design.md` is stale** in several places listed in section 8.2 (items 1, 3, 5, 6, 8).
- **Manifest dependence on commit.** The manifest was refreshed from the freezing commit `6e8a5b9`; the `a5eef67` values are history. Any later edit to a hashed input, including `docs/PREREG.md`, requires regeneration and a hash re-check.
- **Generator strictness.** `generate` refuses a target directory that is non-empty and has no manifest, including one holding only an empty directory. The journal raised, and did not act on, whether to relax this.
- **Platform.** Windows only; Linux reproducibility is deferred (ADR-002).

## 10. Unresolved items (Owner)

| Item | Status |
|---|---|
| Independent Codex review of the oracle and generator | Performed (Codex, 2026-12-06, `b32b41d`); owner accepted (ADR-004). Codex did not re-review the fixes in `f72f02f` or the id projection. |
| `docs/PREREG.md` freeze | **FROZEN** (owner approved, ADR-004; checklist 7 of 7). Freezing commit id: `results/m1/freezing_commit.txt`. |
| Manifest refresh and numeric tables | Refreshed from the freezing commit `6e8a5b9` (`results/m1/`). The regenerated `fixtures/m1_demo/` (projected ids) is committed in `bad25f1`; the earlier "uncommitted" note in `results/m1/demo_output.txt` is superseded by a dated note there. |
| Merge to `main` | Not delegated; owner-controlled. |
| M1 -> M2 go/no-go | **GO**, decided by the owner. |
| Approval record for the label-schema regime move and for deviations marked "orchestrator approved" | Open. |

## 11. Cost, hardware and secrets

No network cost, paid service, hardware or real infrastructure was used. No secrets were recorded in this report or in `results/m1`. Antigravity quota use (PR reviews under ADR-003) counts as free-tier usage within the Owner's account.

## 12. Recommendation for M2: GO (owner decision)

The owner decided GO (ADR-004). Evidence figures below are from the freezing commit `6e8a5b9`.

Evidence:

- 12 topologies generated with 30 successes per procedure each and no shortfall; 2,400 evaluation states.
- `verify` exit 0 at `6e8a5b9`; regeneration at `6e8a5b9` was identical (19/19 reproducible keys, digest match, all 147 file hashes).
- Full suite 712 passed, exit code 0 at that commit.
- Independent Codex review performed and accepted; both findings fixed.
- Naming leaks fixed (`0e48838`) and reviewed by Antigravity; Codex did not re-review. Residual metadata leak accepted (section 9).
- Oracle and detector are separate; leakage, isolation and import-isolation tests pass.
- PREREG is FROZEN.

Not a condition but noted: the wall-clock span far exceeded the timebox, the B7 tuning claim is not independently verifiable, and several `design.md` sections are stale. M2 may start under the owner's GO.
