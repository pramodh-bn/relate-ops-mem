# OpsMem: project status report

Prepared 7 December 2026 for management. Project owner: Pramodh Nanjayya (team All Vibes). Hackathon: Relate by Neo4j.

## 1. What OpsMem is, in plain words

Automation agents and engineers run the same operational procedures many times, for example "restart the cooling unit". Before a run, a checklist (the "contract") confirms a few basics such as "the unit is available" and "we have permission". The checklist can pass even when the surrounding situation is unlike anything this procedure has succeeded in before. One example is a shared power supply that is already heavily loaded.

OpsMem is a second opinion before the run. It looks up the procedure's connected dependencies in a graph database (Relate) and compares today's readings with the readings from past successful runs of the same procedure version. It then says, per reading, "familiar", "unfamiliar", "not enough history" or "unknown". It is advisory only. It never approves or performs an action by itself.

## 2. Where we are

| Milestone | What it delivers | Status |
|---|---|---|
| M0 Feasibility | Proof that Relate can store the history and answer the connected queries we need | Done, all 8 checks passed |
| M1 Test world | A simulated set of 12 systems with known right answers, and the experiment plan locked in advance | Done; plan frozen 6 Dec (commit `6e8a5b9`) |
| M2 Engine | The Relate-backed store and the familiarity checker | Done; independent review found no blocking issues |
| M3 Experiment | The pre-planned test of whether connected history actually helps | Done; result **NARROW** (explained below), accepted by the owner |
| M4 Gateway and refinement | The advisory decision step, plus a human-improved checklist tested on held-back cases | Starting now |
| M5 Demo | A one-command demo with no keys or hardware | Planned |
| M6 Packaging | Clean install, documentation, two-minute video | Planned; video needs the owner |

Target: code complete Thursday 10 December, submission Friday 11 December (deadline to be checked against the official rules).

## 3. The key result, in plain words

We tested OpsMem on 2,400 simulated "should we run this now?" situations whose true outcomes were hidden from the checker until after it had made all its calls.

- Of the 931 situations that the basic checklist approved but that would actually have caused harm, OpsMem flagged **809 (87%)**.
- A deliberately weaker comparison, which used another procedure's history instead of this procedure's own, flagged **604**. So using the procedure's own connected history caught more harm.
- But OpsMem also raised a warning on **128 of 204 (63%)** situations that were in fact safe but looked new. Our pre-agreed rule says that if more than half of these safe-but-new situations are flagged, we may only make a **narrowed** claim. That is what "NARROW" means.

What we can say: in this simulated setting, connected history adds harm detection beyond the checklist alone and beyond unrelated history, at the cost of a high review workload. What we cannot say: that OpsMem is safe, complete, or proven on real systems.

## 4. Why these results can be trusted

- **Rules fixed before results.** The experiment plan, thresholds and definitions were frozen on 6 December, before the checker was built. Nothing was tuned afterwards.
- **No peeking.** The checker's answers for all 2,400 situations were saved and committed to the code history (commit `5e63449`) before the true outcomes were opened. A test confirms the prediction step cannot open the answer files.
- **Independent checks.** Codex, a separate AI reviewer, independently reviewed the simulator and the engine. Antigravity, another AI tool, reviewed each change before it was merged. Their written findings are in the repository, and every finding was either fixed or answered with a reason.
- **Repeatable.** Re-running the generator and the prediction step produced byte-identical outputs, confirmed by hashes.
- **Automated tests.** 1,183 automated tests passed at the last full run (M3 checkpoint).
- **Honest reporting.** Results that did not favour OpsMem are reported too. For example, when history is sparse the checker abstains by design.

## 5. Known limitations

- Everything is simulated. There is no real infrastructure and no real customer data.
- No statistical significance claim; these are counts from one pre-planned run.
- The comparison with "other procedure's history" is partly affected by how the simulation treats software versions differently for the two procedures.
- Some property metadata (units such as watts) can hint at which readings matter. The checker is forbidden by the plan from using that, and code tests enforce it.
- A small number of held-back cases were seen once during development (recorded openly; no change to the checker followed).
- Work ran over its original time estimates, mainly because of tool and environment setup.

## 6. How management can check progress

The companion document `docs/HOW_TO_VALIDATE.md` lists simple checks. The two quickest are:

1. Look at the merged pull requests on GitHub: https://github.com/pramodh-bn/relate-ops-mem/pulls?q=is%3Apr+is%3Amerged. Each milestone has its own reviewed pull request.
2. Read the one-page outcome of each milestone: `docs/FEASIBILITY_REPORT.md` (M0), `docs/M1_REPORT.md`, `docs/M2_REPORT.md` and `docs/M3_REPORT.md`, plus the owner's decisions in `docs/DECISION_RECORD.md`.

## 7. Decisions still with the owner

- Approval of the M4 refinement results and the final public wording, which must stay within the narrowed claim.
- Merging into the main branch for release.
- Recording the two-minute video and submitting.
