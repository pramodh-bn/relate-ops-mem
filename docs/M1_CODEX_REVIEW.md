# M1 independent Codex review

- Reviewer: Codex
- Date: 2026-12-06
- Commit reviewed: `b32b41d8e445741c4db2e6e91bfa9baa28fa1b9d` (bundle snapshot, including its two later copied additions)
- Verdict: **findings that must be fixed** before claiming the mixed-regime fixture demonstrates familiar harm or completing the checklist.

Scope: only `results/m1/review_bundle/` was inspected. References below are to files inside that bundle; `src/...`, `docs/...`, and `tests/...` have the bundle prefix omitted for readability. All 27 listed files matched the README's SHA-256 values after CRLF-to-LF normalization. This was a source review; no fixtures or held-out labels were opened, and no tests or generator were run.

## Findings and PREREG comparison

1. **Mixed-regime example does not establish familiar harm.** The two successful history loads are 55 W and 30 W, while the query load is 90 W (`src/opsmem/fixtures/counterexamples.py:446-460`). The code checks the *sampling distribution* range of 15–90 W (`counterexamples.py:461-470`), not the successful history envelope. Under the registered detector rule of using successful pre-action observations and requiring 20 distinct executions per property (`docs/PREREG.md:128`, `docs/PREREG.md:198`), this history has only two successes and its query load exceeds their maximum. Consequently the stated familiar-looking harmful example cannot yield a FAMILIAR result. Correct the fixture or narrow the claim, then verify the intended case against the actual detector in M2. This is a code/PREREG mismatch in the claimed behavior, even though the literal fixture values match section 8.
2. **B9 diagnostic guarantee is absent for history labels.** `generate_history` calls binding and `Oracle.evaluate` without wrapping an error with the topology seed and attempt index (`src/opsmem/fixtures/generator.py:153-161`). `OracleLabelError` wraps only evaluation labels (`generator.py:337-346`, `generator.py:393-409`). The checklist's broad claim that generation failures name the seed and state index is therefore unsupported for history. PREREG section 6 promises this specifically for *evaluation* states (`docs/PREREG.md:113`), and that narrower promise is implemented. Align the checklist wording or add the history diagnostic.

No other code/PREREG mismatch was identified in the inspected bundle. The journal snapshot reports prior implementation and test activity (`docs/JOURNAL.md:38-64`), but cannot independently establish the historical claim that no distribution was ever tuned to detector behavior; the source itself contains no detector-driven selection.

## Checklist slots

| Slot | Answer and evidence |
|---|---|
| A1 | yes — strict `>` for load plus draw (`src/opsmem/simulator/oracle.py:105-107`). |
| A2 | yes — limit 40 and strict `>` (`oracle.py:59`, `oracle.py:107`). |
| A3 | yes — v3/v1 mapping; v2 matches neither (`oracle.py:60-62`, `oracle.py:108-110`). |
| A4 | yes — ordered precedence, all hits retained, first outcome or SUCCESS (`oracle.py:49-54`, `oracle.py:112-114`). |
| A5 | yes — 45/25 W and mismatch rejection (`oracle.py:57`, `oracle.py:99-103`). |
| A6 | yes — unknown procedure/version rejected before record creation (`oracle.py:93-114`). |
| A7 | yes — latent fields alone determine hits; binding reads four mapped values (`oracle.py:77-84`, `oracle.py:93-114`; `src/opsmem/simulator/binding.py:64-75`). |
| A8 | yes — only standard library and `opsmem.domain` imports (`oracle.py:35-40`). |
| B1 | yes — five separate `Random(seed)` objects (`src/opsmem/fixtures/streams.py:70-76`, `streams.py:91-98`). |
| B2 | yes — all five offsets match PREREG section 1 (`streams.py:70-76`; `docs/PREREG.md:13-19`). |
| B3 | yes — default map has 12 × 5 seeds and pairwise comparison; text disclaims statistical independence (`streams.py:50-58`, `streams.py:101-125`; `docs/PREREG.md:21-23`). |
| B4 | yes — history constants and role-specific draws match section 3 (`src/opsmem/fixtures/generator.py:88-97`, `generator.py:104-121`, `generator.py:146-161`). |
| B5 | yes — drift constants and `u` cuts match section 3 (`generator.py:329-369`, `generator.py:393-401`). |
| B6 | yes — topology draw sequence, sorted properties, and procedure/state loops match section 1.1 (`src/opsmem/simulator/topology.py:257-276`, `topology.py:327`; `generator.py:104-121`, `generator.py:146-157`, `generator.py:393-426`; `docs/PREREG.md:25-61`). |
| B7 | yes for code; historical tuning claim **not independently verifiable** from this snapshot — no detector or envelope controls sampling/retention (`generator.py:104-121`, `generator.py:153-161`, `generator.py:349-369`, `generator.py:393-409`); journal records development but no independent provenance (`docs/JOURNAL.md:38-64`). |
| B8 | yes — history and evaluation labels call Oracle on mapped unmasked values before masking; binding uses the private mapping (`generator.py:157-161`, `generator.py:403-426`; `binding.py:64-75`). |
| B9 | **finding** — evaluation failures include seed/index, but history label errors do not (`generator.py:153-161`, `generator.py:337-346`, `generator.py:403-409`); shortfall records and does not resample (`generator.py:154`, `generator.py:224-235`). See finding 2. |
| C1 | yes — both role maps use the same shared PSU property IDs, and validation enforces it (`topology.py:292-319`, `topology.py:251-254`). |
| C2 | yes — only four mapped property lookups (`binding.py:64-75`). |
| C3 | yes — binding and Oracle do not read observed edges; `with_true_psu` explicitly changes true edges and mapping (`binding.py:64-75`, `binding.py:94-120`). |
| D1 | yes — one draw per observation, with one masking RNG passed through procedure/state/property order (`src/opsmem/fixtures/masking.py:18-38`; `generator.py:393-426`). |
| D2 | yes — masked value becomes null, unmasked flag false; visible evaluation schema permits only the observation fields (`masking.py:29-38`; `src/opsmem/fixtures/schemas/evaluation.schema.json:3-47`, `evaluation.schema.json:93-136`). |
| D3 | yes — exact integer formulas (`src/opsmem/fixtures/corruption.py:84-86`). |
| D4 | yes — sorted candidate sets, two `sample` calls, candidate-count check (`corruption.py:120-143`). |
| D5 | yes — corruption changes only visible graph; labels are computed before that step in the CLI (`corruption.py:164-169`; `src/opsmem/fixtures/cli.py:159-172`). |
| E1 | yes — visible projection omits private roles/mapping, evaluation omits labels and masked originals, history exposes only historical outcomes; schemas reject extra fields (`topology.py:337-351`; `cli.py:175-188`; `generator.py:177-209`, `generator.py:423-465`; `src/opsmem/fixtures/schemas/detector_topology.schema.json:44-45`; `evaluation.schema.json:138-177`; `src/opsmem/fixtures/schemas/history.schema.json:3-41`). |
| E2 | yes for full generation — true topology, labels, corruption spec, counterexample private parts and full manifest paths are under `private/`; `_Writer.emit` writes the paths supplied by `_build` (`cli.py:124-132`, `cli.py:182-210`, `cli.py:379-380`; `src/opsmem/fixtures/manifest.py:67`). Demo's separate `demo_manifest.json` has no labels (`cli.py:91`, `cli.py:256-269`). |
| E3 | yes — neutral names and suffixes, even seed maps clean to slot 0/view 1, assignment stored in private spec (`corruption.py:62-77`, `corruption.py:145-168`; `cli.py:135-139`, `cli.py:163-188`). |
| E4 | yes — builders place expectations in private parts; `validate_detector_visible` schema-validates visible parts only (`src/opsmem/fixtures/counterexamples.py:300-352`, `counterexamples.py:473-495`, `counterexamples.py:691-720`). The mixed-regime behavioral claim has the separate finding above. |
| F1 | yes — success, non-null, no conflict, deduplication by ID (`src/opsmem/fixtures/h0.py:63-75`). |
| F2 | yes — clock/action-time then ID sorting and per-property minimum count; function accepts a direction for separate calls (`h0.py:48-52`, `h0.py:101-115`). |
| F3 | yes — n-positive matched count over target closure, `None` for empty closure (`h0.py:90-109`; `docs/PREREG.md:153-157`, `docs/PREREG.md:224`). |
| F4 | yes — intersection uses identical property IDs only (`h0.py:91-96`). |
| G1 | yes for copied modules — simulator/domain imports contain no detector, contracts or relate import; copied AST test checks direct and transitive imports (`oracle.py:35-40`; `binding.py:11-23`; `topology.py:35-39`; `src/opsmem/simulator/clock.py:18-21`; `src/opsmem/domain/__init__.py:3-8`; `tests/unit/test_import_isolation.py:86-122`). The test was inspected, not executed. |
| G2 | yes — sorted keys, compact separators, UTF-8, LF and `allow_nan=False` (`src/opsmem/fixtures/canonical_json.py:32-44`). |
| G3 | yes — raw fixture hashing, normalized source hashing, manifest excluded; records input commit, not freezing commit (`manifest.py:23-27`, `manifest.py:160-163`, `manifest.py:192-204`, `manifest.py:273-305`). |
| G4 | yes — runtime fields outside reproducible content and digest hashes only reproducible (`manifest.py:116-150`, `manifest.py:309-317`, `manifest.py:347-349`). |
| G5 | yes by default — FROZEN refusal unless explicit override; builds in sibling temp directory then swaps (`cli.py:272-292`, `cli.py:327-393`). |
