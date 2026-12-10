# Video script

## Roles

Superseded for the submitted video. This file is the earlier terminal-capture script, kept for reference and for anyone who wants to record the CLI live. The submitted demo video follows the Maya story described in `docs/SUBMISSION.md` ("Demo video story"): its visuals, animation, music and edit were generated with AI assistance (Kiro), the story and creative direction are the author's, and the narration is the author's own voice (see the AI disclosure in `docs/SUBMISSION.md` and `README.md`). Commands and filters below were measured on 2026-12-07 (`results/m6/video_commands.txt`); the narration stays inside the ADR-007 narrowed claim: in this synthetic setting, connected history adds harm detection over contract-only checks and over other-procedure history, at a high review burden. OpsMem output is advisory and is not authorization.

All commands run from the repository root with the Python 3.12 virtual environment active and OpsMem installed with `python -m pip install -e .` (see `docs/INSTALL.md`). No `PYTHONPATH` setting is needed. The recorded timings were measured with `PYTHONPATH=src` from a source checkout, which gives the same output. `$env:TEMP\opsmem-store` stands for any empty directory outside the repository.

## Submission cut (at most 120 seconds)

Target length 118 seconds. Scenes are contiguous: each start second equals the previous end second. Narration is 242 words, under the 260-word limit (about 2.1 words per second). Measured waiting times: `seed` 2.1 s, `inspect` 2.1 s, each `check` 1.0 s, `safe_unfamiliarity` demo 2.1 s, `familiar_harm` demo 4.3 s, `evaluate` 1.1 s. Speed up or cut waiting during editing.

In the table, `\|` is a literal pipe inside a command.

| Scene | Start (s) | End (s) | Command | On screen | Narration |
|---|---|---|---|---|---|
| 1 Problem | 0 | 14 | none | Title card or the top of `README.md`. | A passing checklist does not show that today's conditions resemble past runs of this procedure version. OpsMem is an advisory second look from connected history in Relate. It is not safety certification. |
| 2 Graph evidence and history warning | 14 | 54 | `python -m opsmem seed --out $env:TEMP\opsmem-store` (run before recording, output shown); `python -m opsmem inspect --store $env:TEMP\opsmem-store --procedure-version t4101-procedure_1-v1 \| Select-Object -First 36`; `python -m opsmem check --store $env:TEMP\opsmem-store --state fixtures/m4/demo/states/unfamiliar_harm.json --procedure-version t4101-procedure_1-v1 --contract-revision 1 \| Select-Object -Last 7` | Seed summary with execution, observation and relationship counts. Then the closure: each property with its explanation path through the graph (for example `t4101-p15`, reached through `DEPENDS_ON` links to `t4101-c05` and `t4101-psu02`). Then DISPOSITION ADVISORY_REVIEW, reason: contract VALID, detector summary UNFAMILIAR. | The seeded Relate store holds executions, observations and the connected history of this procedure version. Each property is reached through a dependency path in the graph, and that path is the evidence. Contract revision 1 is valid and its three predicates pass. Yet the history check returns advisory review, because a property of this state is unfamiliar. |
| 3 Sandbox and human refinement | 54 | 82 | `python -m opsmem inspect --store $env:TEMP\opsmem-store --procedure-version t4101-procedure_1-v1 \| Select-Object -Last 16`; `python -m opsmem check --store $env:TEMP\opsmem-store --state fixtures/m4/demo/states/unfamiliar_harm.json --procedure-version t4101-procedure_1-v1 --contract-revision 2 \| Select-Object -Last 9` | Contract versions r1 (three predicates) and r2 (one added), hash verified. Then DISPOSITION REJECT, reason: contract INVALID, the false predicate pr04 with inputs 100 and 90 and computed 10 W against threshold 45 W, mode TEST. | Contract versions r1 and r2 are hash verified. Revision 2 is written by a human and adds one predicate. In test mode it rejects the same state. On four held-out states, revision 2 rejects harmful states 2 of 2 and permits no-harm states 2 of 2. The refinement encodes the simulator's own law, so it is a demonstration, not a discovery. |
| 4 No-harm unfamiliarity | 82 | 95 | `python -m opsmem demo --scenario safe_unfamiliarity \| Select-Object -Last 13` | DISPOSITION ADVISORY_REVIEW and the summary row `safe_unfamiliarity 2 ADVISORY_REVIEW ADVISORY_REVIEW yes`, matching runs 1/1. | A state can be unfamiliar and still cause no harm. It still gets a review warning. That is the cost of the narrowed claim. |
| 5 Familiar-harm limitation | 95 | 108 | `python -m opsmem demo --scenario familiar_harm \| Select-Object -Last 6` | Summary table: familiar_harm revision 1 expected ELIGIBLE, actual ELIGIBLE; revision 2 expected REJECT, actual REJECT; matching runs 2/2. | Now the limitation. In the familiar-harm scenario, revision 1 returns eligible for separate normal authorization, although the state is harmful. Only revision 2 rejects it. Familiarity is advisory, not safety certification. |
| 6 Results and reproducibility | 108 | 118 | `python -m opsmem evaluate \| Select-Object -First 30`, then the README quick start | Gate outcome NARROW, recall 809/931, warnings 128/204, H0 604/931, C-prime mismatches 0/2400, replay rejected harmful 0/2 then 2/2. Then the README quick start. | In this synthetic setting, 809 of 931 harmful states were flagged, against 604 for other-procedure history. 128 of 204 no-harm drift states drew a warning. The review burden is high. No key and no hardware are needed. |

### Commands per scene (copy and paste)

Scene 2:

```powershell
python -m opsmem seed --out $env:TEMP\opsmem-store
python -m opsmem inspect --store $env:TEMP\opsmem-store --procedure-version t4101-procedure_1-v1 | Select-Object -First 36
python -m opsmem check --store $env:TEMP\opsmem-store --state fixtures/m4/demo/states/unfamiliar_harm.json --procedure-version t4101-procedure_1-v1 --contract-revision 1 | Select-Object -Last 7
```

Scene 3:

```powershell
python -m opsmem inspect --store $env:TEMP\opsmem-store --procedure-version t4101-procedure_1-v1 | Select-Object -Last 16
python -m opsmem check --store $env:TEMP\opsmem-store --state fixtures/m4/demo/states/unfamiliar_harm.json --procedure-version t4101-procedure_1-v1 --contract-revision 2 | Select-Object -Last 9
```

Scene 4:

```powershell
python -m opsmem demo --scenario safe_unfamiliarity | Select-Object -Last 13
```

Scene 5:

```powershell
python -m opsmem demo --scenario familiar_harm | Select-Object -Last 6
```

Scene 6:

```powershell
python -m opsmem evaluate | Select-Object -First 30
python -m opsmem demo
```

Notes:

- The `check` command needs `--procedure-version t4101-procedure_1-v1`. Its exit code is 0 for every disposition, REJECT included.
- If a tail filter cuts the line you want, use `-Last 10` on revision 1 (adds the UNREAD line) or `-First 14` (shows the contract verdict VALID and the three TRUE predicates).
- `inspect | Select-Object -First 36` shows the disclaimer, the procedure version and the first 14 properties of the closure, each with its explanation path (the Relate graph part). It is the graph shot of scene 2. `inspect | Select-Object -Last 16` shows the contract versions and is used in scene 3.
- Many lines are long and wrap. Use a wide terminal window.

## The familiar-harm limitation scene

Scene 5 states a limitation, not a success. In `demo --scenario familiar_harm`:

- Revision 1 returns ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION although the state is harmful, because the history of this procedure version looks familiar and the contract revision 1 predicates pass. Eligible means only that OpsMem has no objection of its own. The normal authorization process still decides.
- Only revision 2, which adds a human-written predicate, returns REJECT.
- The summary table shows both rows (`ELIGIBLE` then `REJECT`), each marked `yes` for match with the expected result.

Say this plainly and do not soften it. The detector finds unfamiliar harm; it does not find harm in a state whose properties resemble past runs. The refinement that catches it comes from a human reading the failure, and encodes the simulator's own law.

## Extended walkthrough (3 to 5 minutes)

**Not for the Devpost entry.** The Devpost entry takes the submission cut above (at most 120 seconds). This walkthrough is optional, for a longer public video or a README link, and runs about 4 minutes.

| Part | Approx. seconds | Command | What to show |
|---|---|---|---|
| Orientation | 30 | none | README top, the narrowed claim, the advisory notice. |
| Seed and graph | 50 | `python -m opsmem seed --out $env:TEMP\opsmem-store` then `python -m opsmem inspect --store $env:TEMP\opsmem-store --procedure-version t4101-procedure_1-v1 \| Select-Object -First 36` | Counts, closure and evidence paths from the Relate graph. |
| Contract versions | 30 | `python -m opsmem inspect --store $env:TEMP\opsmem-store --procedure-version t4101-procedure_1-v1 \| Select-Object -Last 16` | r1 and r2 predicates, hash_verified true, unread lists. |
| Revision 1 check | 30 | `python -m opsmem check ... --contract-revision 1 \| Select-Object -First 14` | Contract VALID, pr01 to pr03 TRUE, then the advisory disposition. |
| Revision 2 check | 30 | `python -m opsmem check ... --contract-revision 2 \| Select-Object -Last 9` | REJECT and the false predicate pr04. |
| Both demo scenarios | 40 | `python -m opsmem demo --scenario safe_unfamiliarity \| Select-Object -Last 13`, then `python -m opsmem demo --scenario familiar_harm \| Select-Object -Last 16` | No-harm unfamiliarity warning; the limitation. |
| Evaluation | 40 | `python -m opsmem evaluate` | The full 33 lines, including the replay limitation lines. |
| Close | 10 | none | Limitations, license, repository link. |

Here `...` stands for `--store $env:TEMP\opsmem-store --state fixtures/m4/demo/states/unfamiliar_harm.json --procedure-version t4101-procedure_1-v1`. Type the full command on screen.

## Pre-recording checklist

- [ ] Python 3.12 virtual environment active (`python --version` shows 3.12) and OpsMem installed with `python -m pip install -e .` (no `PYTHONPATH`).
- [ ] Clean working directory (`git status` shows no changes) at the repository root.
- [ ] `seed` target directory removed or empty (for example `Remove-Item -Recurse -Force $env:TEMP\opsmem-store`).
- [ ] Terminal font size large enough to read at 1080p; window wide enough for long lines.
- [ ] No host name or user path visible in the prompt (use a short prompt such as `PS> `, and a store path under `$env:TEMP`).
- [ ] Dry run with a stopwatch; total at most 118 seconds.
- [ ] Narration read aloud against the narrowed claim and the scan lists; no forbidden wording.
- [ ] Audio and any third-party material (music, images, fonts) are permitted for use, or none is used.
- [ ] The uploaded video is visible without login (public or unlisted link opened in a private window).
- [ ] Final length at most 2 minutes (120 seconds) in the player.
- [ ] Exit code of each command is 0 (`$LASTEXITCODE`), as in `results/m6/video_commands.txt`.

## Screenshot suggestions

1. `inspect` closure with explanation paths (`-First 36`): shows the connected history in the Relate graph.
2. `check` revision 1: DISPOSITION ADVISORY_REVIEW with reason lines.
3. `check` revision 2: DISPOSITION REJECT with the false predicate pr04.
4. `demo --scenario familiar_harm` summary table: ELIGIBLE then REJECT, matching runs 2/2.
5. `evaluate` first lines: gate outcome NARROW, recall 809/931.

Capture each at a readable font size, with no host name or user path in the frame.
