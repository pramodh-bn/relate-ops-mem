# Frozen product specification
## Problem and promise
Past successful actions do not establish that present conditions are familiar. OpsMem asks whether current conditions resemble successful executions of this procedure version, scoped to connected dependencies. Target: SRE, MLOps and AI platform engineers. Advisory only; no claim of safety, novelty of algorithm, or validated demand.

## P0 workflow
Record pre-action observations, procedure/version and outcome; persist in Relate. Request a procedure; traverse its dependency closure; retrieve successful historical observations for that exact version; evaluate declared contract independently; compare current observations to numerical ranges and categorical seen sets; show evidence and paths. A scripted requester is sufficient. Human may refine a contract and replay in a separate synthetic sandbox. No actual infrastructure execution.

## Detector semantics
For each reachable property, use only successful pre-action observations with matching procedure/version, property identity, units and type. At least 20 distinct executions with nonmissing valid values per property; duplicates cannot inflate count. Numeric bounds inclusive; categorical exact membership. Missing/stale/invalid current value -> UNKNOWN; fewer than 20 valid historical values -> INSUFFICIENT; outside bounds or unseen category -> UNFAMILIAR; otherwise FAMILIAR. Freshness window 60 simulated seconds, configurable and recorded. Future timestamps invalid. Empty closure -> UNKNOWN. Keep every property result; summary precedence UNKNOWN > INSUFFICIENT > UNFAMILIAR > FAMILIAR; warnings must not disappear behind summary. New procedure version has no inherited history. No automatic history promotion from test runs. No semver inference, derived features or multivariate model in P0.

## Disposition
Contract INVALID -> reject; contract UNKNOWN -> review, no automatic execution; contract VALID + all FAMILIAR -> eligible for separate normal authorization; otherwise advisory review. No familiarity verdict grants authorization. Contract predicates are typed conjunctive comparisons, unknown evidence propagates unless a known false predicate determines INVALID. Human-authored revisions immutable and versioned; contract version distinct from procedure version. Sandbox replay uses explicit test mode, not real authorization. State snapshot and versions captured; any simulated authorized execution rechecks closure versions and contract version, fails closed on change. No production gateway claim.

## Acceptance
Real persistent Relate queries for closure, paths and history aggregation; no hardcoded detector outcomes. Demonstrate familiar success, unfamiliar harm, safe unfamiliarity and familiar harm (mixed-regime history). Demonstrate missing/stale evidence, new version, sparse history and graph missing-edge limitation. Independent oracle only for evaluation. Publish A/B/C/C-prime/H0 results including nulls and raw denominators. Reproduce with no keys and no hardware. Human refinement must reject modeled failure and permit held-out safe case; no claim of completeness.

## Exclusions
Autonomous rule synthesis, production integrations, generic digital twin, multi-agent orchestration, chaos-engineering claims, embeddings, neural anomaly models, mandatory LLM, cloud, Arduino or Pi. Optional extras only after submission-ready core.
