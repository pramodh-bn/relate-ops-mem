# ADR-001 — freeze V4.1
Status: proposed baseline authorized for M0 only; owner approval needed after gate.
Accepted: advisory familiarity, exact procedure-version partition, n_min=20, Relate closure and aggregation, independent contracts, human refinement, independent synthetic oracle, H0 mandatory, C-prime equivalence, raw null results. Rejected: automatic rule synthesis, safety claims, graph superiority claims, fourth conceptual review, mandatory hardware/LLM, reuse of unverified triage workspace. Simulator is evaluation-only, not a customer prerequisite.
Pack-author defaults requiring owner review before preregistration: 60-second freshness, summary precedence, synthetic distributions/seeds, H0 shared-property fixture, warning-only metric excluding abstentions, stop precedence, separate contract/procedure versions. No threshold tuning after evaluation. Record deviations with date, reason, impact and owner approval. M0 failures are not permission to replace Relate with another DB.

# ADR-002 — M0 accepted; environment and M1 decisions (2026-12-03, owner approved)
M0 accepted: all gates G1–G8 accepted at report level (commit d850a81). Environment: native Windows primary; Python 3.12.10; relate-db==1.5.0; Linux reproducibility deferred. G7 interpretation confirmed: 65 W load + 45 W demand vs 150 W capacity is the safe control.
M1 owner decisions (source: .kiro/specs/m1-simulator-fixtures/requirements.md, "Owner Decisions"):
1. Oracle precedence OVERLOAD > THERMAL_FAILURE > VERSION_INCOMPATIBLE > SUCCESS; private oracle record keeps all triggered conditions.
2. Procedure 2 history load shift +10 W gives 25–100 W, no clipping.
3. Version distributions and compatibility laws retained; low procedure-2 success rate intentional; report attempts/successes/failures/selection bias; no seed resampling.
4. Fixed UTC simulated clock, origin 2026-01-01T00:00:00Z; executions 120 s apart; observations 5 s before action; all history before evaluation; freshness 60 s.
5. Masked observations: explicit null with masked=true; originals never detector-visible.
6. H0: other procedure's history in same topology; shared property IDs only; matched own and foreign histories with equal distinct eligible successful counts per property; conflicts excluded; deterministic matching fixed before evaluation; no fabricated property mappings.
7. Incremental harm recall = harmful contract-VALID cases with >=1 UNFAMILIAR property / harmful contract-VALID cases; UNKNOWN/INSUFFICIENT are not novelty detection; H0 ties do not establish superiority.
8. Regimes = history-distribution and drift-distribution evaluation states.
9. v1 contract VALID iff availability=true, maintenance=false, permission=true; known violated predicate -> INVALID; otherwise missing evidence -> UNKNOWN. Evaluator not built in M1.
10. Decision precedence: invalid experiment, C-prime mismatch, zero required denominator or incomparable H0 coverage -> INCONCLUSIVE; otherwise STOP, then NARROW, then GO; thresholds unchanged.
11. Holdouts expanded with temperature 25 C, component version v2, availability true, maintenance false, permission true.
12. Conflicting duplicates kept raw; M2 excludes conflicting execution-property pairs from aggregation and reports counts; identical duplicates count once.
13. SHA-256 over canonical JSON; manifest excludes itself and never contains its own commit hash; input commit recorded; freezing commit recorded separately.
14. Codex performs an independent read-only review of oracle and generator before freeze; not claimed until findings exist.
Corrections P0-1..P0-4 (design review): distinct stream seeds (topology=seed, history=+4000, evaluation=+1000, corruption=+2000, masking=+3000), one continuous masking stream per topology, no claim of statistical independence; no privileged information in detector-visible fixtures (no relevance flags, closures, original graph or corruption spec); simulator inputs bound to true-topology property IDs through a simple private mapping with one shared PSU property ID; H0 returns both matched histories, C_full primary, C_matched vs H0 on identical cases and scope, both directions reported, incomparable coverage INCONCLUSIVE.
Additional approved items A1–A11: random.Random.sample for corruption; allow_nan=False; stable duplicate tie-break; manifest hash exclusion and source hashing; explicit rejection of unknown procedure IDs/versions; action draw from procedure definition (45 W / 25 W); pinned jsonschema; labels private and private utilities not importable by detector code; clock origin; Hypothesis as pinned dev dependency used selectively; prior distributions, thresholds and four-hour timebox retained.
Protocol refinement approved by owner: Arm C reported as C_full (primary) and C_matched (comparator for H0). Gate thresholds unchanged. PREREG.md remains DRAFT until freeze checks, independent review and owner approval.

# ADR-003 - Approval delegation for the rest of M1 (2026-12-05, owner approved)
The owner delegated routine approvals so M1 can finish without per-step owner action.
Delegated: Kiro runs the remaining M1 tasks (11.1, 11.2, 12.x) and commits and pushes to feature/m1-simulator-fixtures. Kiro command approvals are handled by Kiro's approve-for-me permission preset, set by the owner in ~/.kiro/settings/permissions.yaml. Antigravity (agy -p, read-only plan mode, no merge rights while reviewing) reviews each PR from local git; Kiro fixes its findings. After a clean agy review and a passing test suite, agy may merge feature/m1-simulator-fixtures into dev.
Not delegated (remain with the owner): merges into main; the PREREG.md freeze; acceptance of the independent Codex review of the oracle and generator; the M1 -> M2 go/no-go decision. No agent may mark PREREG.md FROZEN, claim the Codex review occurred, or start M2.

# ADR-004 - M1 closing decisions (2026-12-06, owner approved)
1. PR #5 (Codex-finding fixes) merged into dev by the owner.
2. Owner accepted the independent Codex review (docs/M1_CODEX_REVIEW.md) and its two fixes.
3. Owner approved the PREREG.md freeze.
4. Owner required the naming leaks to be fixed before the freeze: detector-visible property ids must not reveal relevance roles, and counterexample identifiers and paths must not reveal categories.
5. Owner authorized M1 -> M2 (GO) and a PR merging dev into main.
Order of execution: fix naming leaks and regenerate first, then freeze PREREG and refresh the manifest, then record the freezing commit separately, then open the dev -> main PR. The naming-leak change is made after Codex's review; whether Codex re-checks it is the owner's decision and is recorded in docs/M1_REPORT.md.
# ADR-005 - Release M1 + M2 to main (2026-12-07, owner approved)
Owner chose to release M1 (PR #7) and M2 (PR #8) together to main via PR #9 (Option B), accepting docs/M2_REPORT.md including its exploratory deviations D1-D10 and the recorded single holdout-label exposure (no detector change followed; artifact removed). The M3 gate remains a separate owner decision.
# ADR-006 - M3 GO (2026-12-07, owner approved)
PRs #9 (M1 + M2 to main) and #10 merged by the owner. Owner authorized M3: run the preregistered evaluation (arms A, B, C_full, C_matched, C-prime, H0; graph-corruption and sparse conditions) exactly as frozen in docs/PREREG.md and docs/EXPERIMENT_PROTOCOL.md, report all results including nulls and raw denominators, and apply the frozen gate. No threshold, distribution or detector change after labels are joined. The M3 result gate decision belongs to the owner.
# ADR-007 - M3 result gate: NARROW accepted (2026-12-07, owner approved)
PRs #11 (M2 Codex fixes) and #12 (M3) merged by the owner. Owner accepted the official M3 gate outcome NARROW (safe drift warning rate 128/204 > 50%; incremental harm recall 809/931; C_matched 809 vs H0 604 harm flags; C-prime 0 mismatches; experiment valid). Per EXPERIMENT_PROTOCOL, NARROW permits a narrowed claim and the demo, not a general positive claim. Narrowed claim (as proposed in docs/M3_REPORT.md, owner accepted): in this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound noted), at a high review burden. All public text must stay within this claim. Owner authorizes M4 (advisory gateway, contract refinement, replay) per ROADMAP; holdouts are used only for refinement evaluation, never for detector tuning.