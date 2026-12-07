# Antigravity read-only review of feature/m4-gateway

Conversation id: 6078d4ad-20d6-45b8-b91c-00a5cd6ed1f0 (agy, plan mode, reviewer ran no commands). Verdict: request changes (3 major, 11 minor, 0 blockers, 0 label leakage). The raw decoded review is kept locally in `.review_tmp/m4_review.md` (not committed). Host name redacted as `<redacted>`.

Rules applied: holdout predictions, scores, contract fixtures, detector rules and thresholds, and frozen files were not touched. Predict and score were not re-run. The replay calls only `Gateway.assess`.

| # | Severity | Location | Finding | Disposition |
|---|---|---|---|---|
| 1 | major | assess.py simulate_execution | Recheck compares the stored `content_hash` without recomputing it from stored predicates and READS edges, so tampering after assessment passes | DEFERRED. A fix (recompute via `from_record`) was tried and reverted: it broke Property 9 (`test_eligible_recheck_outcome_matches_mutation`), whose fake records carry arbitrary hashes and no predicates. Fixing it needs real contract records in those fakes. No production code changed. Owner decision. No effect on the replay. |
| 2 | major | snapshot.py, render.py | NaN/Inf observation values raise in `request_hash` and rendering | DEFERRED. `assess` already fails closed (REVIEW with error). No effect on the replay (finite values). |
| 3 | major | M4_REPORT.md 135-137 | cx07 and clean view labels swapped in the demo table | FIXED, verified against demo_build_log.txt lines 16-18. |
| 4 | minor | assess.py | Gateway uses its own config and `DETECTOR_VERSION`, not the detector's | DEFERRED |
| 5 | minor | assess.py | `unread=()` for a known version with no contract | DEFERRED (would change demo scenarios output) |
| 6 | minor | io.py | PredicateError, ContractFormatError, ContractChainError escape instead of ContractIntegrityError on tampered records | DEFERRED (still fails closed through the generic assess handler) |
| 7 | minor | store.py, queries.py | `unread(contract_version_id=...)` not scoped to the procedure version | DEFERRED |
| 8 | minor | demo.py | `_guard` does not resolve symlinks | DEFERRED |
| 9 | minor | m4_replay.py:302 | `permitted_safe` counts a `None` verdict | DEFERRED (replay code, scores committed) |
| 10 | minor | evaluate.py | Linear sum overflow to inf not checked | DEFERRED |
| 11 | minor | evaluate.py | `combine()` accepts unexpected states | DEFERRED |
| 12 | minor | m4_authoring.py, id_resolution.json | "safe iff capacity - load >= draw" overstates the overload predicate | DEFERRED. The text feeds committed provenance and is not edited after the contract commit. Wording limitation. |
| 13 | minor | M4_REPORT.md | Mentions nonexistent `tests/unit/m4_fakes.py` | FIXED |
| 14 | minor | M4_REPORT.md, EVIDENCE_INDEX.md | `pytest_final.txt` not indexed | FIXED |
| 15 | minor | M4_REPORT.md | `scores.json` predictions_commit is 042639c, report says d8ac803 | FIXED (explained in the report) |
| 16 | minor | M4_REPORT.md line 18 | Wrong section reference (11 vs 12) | FIXED |

Label leakage: no findings. Claim discipline in gateway code, demo scenarios and report: no findings except item 12.

Tests: no production code or test changed, so the full suite in `pytest_final.txt` (1462 passed, exit 0) still applies.
