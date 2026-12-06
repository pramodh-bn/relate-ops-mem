# M1 independent review checklist (Oracle and generator)

**Review status: PERFORMED by Codex (2026-12-06, commit `b32b41d`); findings are in `docs/M1_CODEX_REVIEW.md` (two findings, fixed in `f72f02f`; Codex has not re-checked the fixes). Owner acceptance of the review is pending, so no box below is ticked and the sign-off block stays blank.**

Reviewer rules:

- The reviewer (Codex) is read-only. Do not edit `src/`, `tests/`, `docs/PREREG.md` or fixtures. Write findings only to `docs/M1_CODEX_REVIEW.md`.
- The reviewer must not see or tune against held-out labels. Do not open `fixtures/m1/private/` (in particular the holdout labels and Oracle records). Review the source in `results/m1/review_bundle/`.
- This file contains no findings. Nobody writes findings on Codex's behalf. Each slot below is filled in by the reviewer.

Slot: `yes` / `no` / `finding: <text>`. Paths are relative to the repository root (bundle copies are under `results/m1/review_bundle/`). PREREG section numbers refer to `docs/PREREG.md`.

## A. Oracle (`src/opsmem/simulator/oracle.py`, `Oracle.evaluate`)

| # | Item | Inspect | Slot |
|---|---|---|---|
| A1 | OVERLOAD iff `load_w + draw_w > capacity_w` (strict). Equality is SUCCESS. | `oracle.py` `Oracle.evaluate`, `hit` dict | |
| A2 | THERMAL_FAILURE iff `temperature_c > 40` (strict). 40 is SUCCESS, 41 fails. Limit is `THERMAL_LIMIT_C`. | `oracle.py` `THERMAL_LIMIT_C`, `Oracle.evaluate` | |
| A3 | VERSION_INCOMPATIBLE iff v3 on procedure_1 or v1 on procedure_2; v2 is compatible with both. | `oracle.py` `Oracle.evaluate`, `hit` dict | |
| A4 | Precedence OVERLOAD > THERMAL_FAILURE > VERSION_INCOMPATIBLE; outcome is the first triggered; all triggered conditions are recorded in that order; none triggered gives SUCCESS. | `oracle.py` precedence constant and `Oracle.evaluate` | |
| A5 | Draw is 45 W for procedure_1 and 25 W for procedure_2; a different draw raises `DrawMismatchError`. | `oracle.py` `ACTION_DRAW_W`, `Oracle.evaluate` | |
| A6 | Unknown procedure raises `UnknownProcedureError`; unknown version (not v1/v2/v3) raises `UnknownVersionError`; no record is produced. | `oracle.py` `Oracle.evaluate` | |
| A7 | Oracle reads only the latent state fields. It never reads masked observations, contract inputs, observed graph, detector output or unrelated properties. | `oracle.py` `LatentState`, `Oracle.evaluate` | |
| A8 | Oracle imports only the standard library and `opsmem.domain`; it reads top to bottom without the rest of the simulator. | `oracle.py` import block | |

## B. Generator, streams and distributions

| # | Item | Inspect | Slot |
|---|---|---|---|
| B1 | Five separate `random.Random` instances per Topology, constructed from their own seeds, never reseeded per state or procedure. | `fixtures/streams.py` `make_streams` | |
| B2 | Seed formulas: topology +0, history +4000, evaluation +1000, corruption +2000, masking +3000 (PREREG section 1). | `fixtures/streams.py` `stream_seeds` | |
| B3 | Seed-distinctness guard covers all 60 Stream_Seeds. The text makes no claim of statistical independence between streams, only separate generators. | `fixtures/streams.py` `check_seed_distinctness`; PREREG section 1 | |
| B4 | History distributions match PREREG section 3 in absolute units: capacity {100,150}; load randint 15-90 (procedure_1) and 25-100 (procedure_2); temperature 18-35; version v1 p=0.9 / v2 p=0.1; contract inputs 0.95/0.05/0.95. | `fixtures/generator.py` `_sample_state`, `generate_history` | |
| B5 | Drift distributions match PREREG section 3: capacity {80,100,150}; load 20-110; temperature 18-45; version v1/v2/v3 at 0.5/0.3/0.2 via `u = random()`. | `fixtures/generator.py` `_sample_drift_state`, `generate_evaluation` | |
| B6 | Draw order within each stream matches PREREG section 1.1 (property order ascending by `property_id`; topology draws in the listed order). | `generator.py` `generate_history`, `generate_evaluation`; `simulator/topology.py` `TopologyGenerator.generate` | |
| B7 | No distribution, threshold or constant was tuned to detector behavior. No detector output or familiarity envelope selects, accepts or rejects any state. | `generator.py` (whole); `docs/JOURNAL.md` | |
| B8 | Labels derive only from `Oracle.evaluate` on the unmasked latent state. No label depends on a historical envelope, masking, or the observed/corrupted graph. | `generator.py` `generate_evaluation`, `generate_history`; `simulator/binding.py` `resolve_latent_state` | |
| B9 | Generation fails if a label cannot be computed: evaluation names seed and state index (`OracleLabelError`), history names seed, procedure role and attempt index (`HistoryLabelError`); seeds are not resampled when history has fewer than 30 successes. | `generator.py` `OracleLabelError`, `HistoryLabelError`, `generate_history` | |

## C. Binding and Private_Mapping

| # | Item | Inspect | Slot |
|---|---|---|---|
| C1 | Both procedures resolve load and capacity to the same Shared_PSU property identifiers (one id per property, no per-procedure copy). | `simulator/topology.py` `TopologyGenerator.generate` (property assignment), `PrivateMapping` | |
| C2 | The binding reads only the mapped properties (load, capacity, temperature, component version). Unrelated properties are ignored and cannot change an outcome. | `simulator/binding.py` `resolve_latent_state` | |
| C3 | Changing only the observed or corrupted graph cannot change an Oracle outcome. | `simulator/binding.py` `resolve_latent_state`, `with_true_psu` | |

## D. Masking and corruption

| # | Item | Inspect | Slot |
|---|---|---|---|
| D1 | One continuous masking stream per Topology, one `random() < 0.10` draw per observation in order procedure, state index, property_id; not reseeded per state. | `fixtures/masking.py` `mask_observations` | |
| D2 | A masked observation is value null with `masked=true`; an unmasked one has `masked=false`. The original value appears in no detector-visible file. | `masking.py`; `fixtures/schemas/evaluation.schema.json` | |
| D3 | Rounding: `n_remove = (3*E + 5) // 10`, `n_add = (E + 5) // 10`, integer arithmetic. | `fixtures/corruption.py` `corruption_counts` | |
| D4 | Algorithm uses `random.Random.sample` only: draw 1 removed edges from sorted true edge ids, draw 2 added edges from sorted non-edge pairs, same corruption stream. No shuffle-and-slice. Fails if `n_add` exceeds the candidate pairs. | `corruption.py` `corrupt_graph` | |
| D5 | The Oracle is never called with the corrupted graph; labels are unchanged by corruption. | `corruption.py`, `generator.py` | |

## E. Private and detector-visible separation

| # | Item | Inspect | Slot |
|---|---|---|---|
| E1 | Detector-visible files contain no label, Oracle record, relevance flag, precomputed closure, Private_Mapping entry, latent value, removed/added edge, corruption reference, expectation or masked original value. | `fixtures/cli.py` `_build`, `_detector_topology`; `schemas/detector_topology.schema.json`, `evaluation.schema.json`, `history.schema.json` | |
| E2 | Private files (true topology, labels, corruption spec, manifest, counterexample and holdout labels) are written only under `private/`. | `fixtures/cli.py` `_build`, `_Writer.emit` | |
| E3 | Topology views are named `topology_view_1.json` / `topology_view_2.json` with fixture_id suffixes `-topology-view-1` / `-topology-view-2`. No detector-visible file name or fixture_id contains "corrupt". View slot is fixed by seed parity (even seed: view 1 is the true-edge file) and recorded only in the private corruption spec. | `corruption.py` `view_assignment`; `cli.py` `_detector_topology` | |
| E4 | Counterexample detector-visible parts contain no expectation or label. | `fixtures/counterexamples.py` `validate_detector_visible`, `build_all_counterexamples` | |

## F. H0 matching and coverage

| # | Item | Inspect | Slot |
|---|---|---|---|
| F1 | Eligible execution: outcome SUCCESS, at least one non-null observation of the property, no conflict-flagged observation of it; identical execution ids count once. | `fixtures/h0.py` `_eligible` | |
| F2 | `n` = smaller eligible count of the two procedures per shared property; earliest `n` in clock order (action time, then execution id) kept on each side. Both directions are run separately. | `h0.py` `match_h0_history`, `_time_key` | |
| F3 | Coverage = matched properties (n > 0) / size of the target's observed closure. Empty closure gives `None` (gate INCONCLUSIVE, not a pass). This is deviation 6 in PREREG section 17. | `h0.py` `match_h0_history` | |
| F4 | No mapping between unrelated properties is created; shared ids only. | `h0.py` | |

## G. Isolation, serialization and manifest

| # | Item | Inspect | Slot |
|---|---|---|---|
| G1 | No module in `src/opsmem/simulator` or `src/opsmem/domain` imports a detector, contracts or relate package. | `simulator/*.py`, `domain/__init__.py` import blocks; `tests/unit/test_import_isolation.py` | |
| G2 | Canonical JSON: sorted keys, fixed separators, UTF-8, LF, `allow_nan=False`. | `fixtures/canonical_json.py` `canonical_dumps` | |
| G3 | Manifest hashing: fixture files hash raw bytes; source, schema and doc files hash bytes with CRLF replaced by LF; the manifest does not hash itself and records no freezing commit. | `fixtures/manifest.py` `hash_source_file`, `build_manifest`, `HASH_NORMALIZATION` | |
| G4 | Reproducible content is separated from runtime metadata (`generated_at`, `host_name`, `elapsed_seconds`); only reproducible content enters the digest. | `manifest.py` `reproducible_digest`, `ReproducibleContent`, `RuntimeMetadata` | |
| G5 | CLI refuses a frozen target and writes via temp directory and swap. | `fixtures/cli.py` `generate`, `_check_target` | |

## Reviewer sign-off (to be completed by Codex only)

- Reviewer: 
- Date: 
- Commit reviewed (see `results/m1/review_bundle/README.md`): 
- Overall verdict: 
