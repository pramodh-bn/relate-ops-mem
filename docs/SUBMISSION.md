# OpsMem submission text for the Devpost entry

All wording stays inside the narrowed claim of ADR-007.

## Title

OpsMem: ask the past before you run a fix

## Description (at most 120 words)

At 3 AM, an on-call engineer's checklist says a restart looks fine. OpsMem asks the past first. It keeps every past run of a fix, and how the machines connect, in an embedded Relate graph. Before the fix runs, it follows dependencies to properties the checklist never reads and compares today with earlier successful runs of the same procedure. If today looks new, it asks for a second look; a team rule can reject with the reason. In this synthetic test it flagged 809 of 931 harmful states, missed 24 that looked familiar, and warned on 128 of 204 harmless drift states. Advisory only: a person decides. Run `python -m opsmem demo`.

## Demo video story

Maya, a fictional on-call engineer, is paged at 3:07 AM: node c01 is down. Her checklist is green and her teammate says to restart it. OpsMem, the narrator, remembers the 41 earlier runs of that restart in the Relate graph and follows the chain c01 → c05 → power supply psu02. Tonight the supply carries 90 W, outside every good run (15 to 82 W), so OpsMem asks for a second look. A teammate's rule (keep 45 W spare) then rejects the restart: only 10 W are spare. The video also shows the honest limits: a harmful case that looks familiar gets past memory and only the rule catches it, and a harmless new case still raises a false alarm. Every product screen in the video is real CLI output.

## Long description

**What it does.** A procedure contract lists the properties a procedure checks. Equipment dependencies can reach other properties that the contract does not read. OpsMem walks the dependency graph from the procedure version, finds those unread properties, and looks up how often each one appeared in earlier successful executions of the same procedure version. A property whose current value falls outside the range (numeric) or the set of values (category) seen in at least the minimum number of earlier successful executions is reported as unfamiliar. A property with too little matching history, or none, is reported as insufficient history, not as unfamiliar. The gateway returns an advisory disposition with the evidence paths and execution counts behind it.

**Contract refinement.** A human writes a new contract revision that reads the unfamiliar property. The revision runs in a sandbox in TEST mode against held-out states. The refinement encodes the oracle's own law, so it shows the mechanism and does not show that a person would find the rule without help.

**Why it is useful.** A passing checklist says nothing about whether today's conditions resemble past successful runs. Connected history gives a reviewer a concrete reason to look again, with a path from the procedure to the property and the executions that did or did not cover it.

**Results (synthetic evaluation, raw counts).** The M3 gate outcome is NARROW. Incremental harm recall is 809/931. Drift warnings on no-harm states are 128/204. Connected history flags 809 harmful states against 604 for other-procedure history (H0). The independent adjacency check shows 0 mismatches in 2400 checks. The sparse-history condition is STOP. In the replay on four held-out states, contract revision 1 rejects harmful states 0/2 and revision 2 rejects 2/2, with no-harm states permitted 2/2.

**Demo.** `python -m opsmem demo` runs 13 runs over 9 scenarios, all matching the expected result, exit code 0. The commands `seed`, `inspect`, `check` and `evaluate` show the store, the graph evidence, one assessment and the evaluation summary.

**Setup.** Python 3.12, clone, `pip install -e .`, then `python -m opsmem demo`. Full steps: [docs/INSTALL.md](https://github.com/pramodh-bn/relate-ops-mem/blob/main/docs/INSTALL.md).

## Links

- Repository: https://github.com/pramodh-bn/relate-ops-mem
- Rules: https://relate.devpost.com/rules
- Install guide: [docs/INSTALL.md](https://github.com/pramodh-bn/relate-ops-mem/blob/main/docs/INSTALL.md)
- License: MIT, see `LICENSE` at the repository root

## Relate capabilities used

Taken from `docs/ARCHITECTURE.md` and the code under `src/opsmem/repository/`:

- Embedded `relate-db==1.5.0`, called as a Python library inside one process. No server.
- Persistent local store: `seed` writes it to a directory, one process owns it, `check` and `inspect` open it read-only.
- Graph model with nodes ProcedureVersion, Component, Property, Execution, Observation, ContractVersion and Predicate, joined by edges such as ACTUATES, DEPENDS_ON, HAS_PROPERTY, HAS_EXECUTION, HAS_OBSERVATION, OF_PROPERTY, HAS_CONTRACT, REQUIRES and READS.
- Cypher queries run by Relate in `src/opsmem/repository/queries.py`: a variable-length `DEPENDS_ON*0..50` traversal for the dependency closure with a deterministic shortest evidence path per property, and per-execution `count`, `collect(DISTINCT ...)`, `min` and `max` aggregation for history per exact procedure version. Python only sorts the unordered results.
- Write-time loading with parameterized `UNWIND ... CREATE` statements. No other Relate feature is used or claimed.

No LLM, key, network call or paid service is used at run time.

## Third-party tools

- relate-db 1.5.0 (runtime dependency)
- pytest 9.2.0, hypothesis 6.155.7, jsonschema 4.26.0 (development and test)
- setuptools (build backend for `pip install -e .`)

## AI tools used

Kiro, Codex and Antigravity. Kiro was the primary writer of the code and documents. Codex ran independent reviews of milestones M1 and M2, of the dev branch before M6 and of the M6 pull request. Antigravity ran read-only reviews of milestones M3 to M5 and merged pull requests on the owner's instruction. The runtime uses no AI tool.

Demo video: the visuals, animation, music and edit were generated with AI assistance (Kiro, with storyboard reviews by Kiro sub-agents and an alternative cut by Antigravity). The story and creative direction are the author's. The narration is the author's own voice. Every product screen in the video is real CLI output captured from the repository.

## Reuse statement

No earlier code is reused. The project started on 2026-12-03, inside the contest period that began on 2026-11-11. The only third-party runtime library is relate-db.

## Claim and limitations

Narrowed claim (ADR-007, verbatim): in this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history (H0, with the asymmetric version-compatibility confound noted), at a high review burden.

Limitations in short:

- Synthetic evaluation only; no real system was examined. No significance claim.
- High review burden: 128 of 204 no-harm drift states receive a warning (239 of all 498 no-harm contract-VALID states, counting 111 of 294 history states).
- Tested on native Windows with Python 3.12.10 only. TEST mode only.
- The M4 refinement encodes the oracle's own law. `familiar_harm` is a stated limitation: revision 1 returns ELIGIBLE for that state and only revision 2 rejects it.
- Deferred review findings, listed in the README: M5 finding 8 (possible OverflowError in `contracts/evaluate.py` near the float limit, the gateway still fails closed); M5 finding 12 (two test files call `main` in-process); M4 finding 4 (gateway has its own config and detector version); M4 finding 5 (`unread=()` for a version with no contract); M4 finding 6 (some tampered-record errors surface as other exception types, still failing closed); M4 finding 7 (`unread(contract_version_id=...)` not scoped to the procedure version); M4 finding 9 (replay counts a None verdict as permitted); M4 finding 12 (predicate text in provenance overstates the predicate).
- Also open: M4 finding 8, `_guard` in `demo.py` does not resolve symlinks.

## Owner action checklist

The agent does none of these. Rule sources refer to https://relate.devpost.com/rules.

- [x] Add the GitHub topic `relate` and keep the repository public. Done: the repository is public with the topic `relate`. Source: rules section 3 (public repository with the topic).
- [ ] Watch the final video once, then upload it (at most 2 minutes, publicly visible without login) and paste its link into the form. Source: rules section 4 (video up to 2 minutes).
- [ ] Check that the setup instructions let a judge install and run the project (`docs/INSTALL.md`, README quick start). Source: rules section 3.
- [ ] Paste the title, description, long description, Relate capabilities, third-party tools and AI tools from this file into the Devpost form. Source: rules sections 3 and 4 (disclosure of Product capabilities, third-party tools and AI tools).
- [ ] Merge this text into `main` (`dev` → `main` pull request) so the repository shows the final version (Owner decision, no rule source).
- [ ] Submit before 9 PM ET (6 PM PST) on Friday 2026-12-11. Source: rules, contest period (Friday, December 11, 2026, 6:00 PM PST).

The license is decided: MIT, see `LICENSE`. It is not an open action.

Verification note: the agent could not fetch https://relate.devpost.com/rules on 2026-12-08 (HTTP 403). An independent reviewer (Codex, PR #17 review, `results/m6/codex_review_pr17.md`) read the rules page on 2026-12-08 and confirmed the points in this checklist: the December 11, 6:00 PM PST deadline, a public repository with the `relate` topic, a video of up to two minutes or a working demo link, and disclosure of significant AI use. The Owner should still read the page once before submitting.
