# Codex review of PR #17 (feature/m6-release -> dev)

Redaction note: user-specific link prefixes in the original review text (the local repository path) are replaced by `<repo>/`.

---
I reviewed PR #17's committed head (e40dbe7) read-only. I recommend two documentation fixes before the M6 gate. The recorded full suite and clean-install results support Kiro's summary; I did not rerun them.

| Severity | Finding | Fix |
|---|---|---|
| Major | HOW_TO_VALIDATE.md (docs/HOW_TO_VALIDATE.md:69) has  ```2. **Rebuild...** on one line. It does not close the command fence, so the rest of Level 3 can render as code. The command scan still passes because it ignores lines that are not recognized commands. | Put the closing fence and step 2 on separate lines. Add a test that catches an unclosed command fence. |
| Minor | HOW_TO_VALIDATE.md (docs/HOW_TO_VALIDATE.md:72) generates a fresh fixture set at $env:TEMP\m1_check, then verifies fixtures/m1 instead. That leaves the new set unverified. | Verify $env:TEMP\m1_check before comparing its manifest. |

The video script (docs/VIDEO_SCRIPT.md:18) could also show Relate's graph evidence more clearly: the submission cut uses inspect -Last 16, which shows contracts, and check -Last 7, which shows disposition. Neither shows an explanation path. Consider a brief inspect -First 36 shot; the official judging criteria assign 30 points to Relate and connected context.

I was able to read the official rules today. They confirm the December 11, 6 PM PST deadline, required public repository with the relate topic, a video of up to two minutes or a working demo link, and disclosure of significant AI use. Kiro's rules checklist matches those points.

I used git show, git diff, git status, and the rules page; the Git commands exited 0. I made no changes, ran no tests, and ignored the unfinished working-tree files.
---

## Dispositions

| Finding | Disposition | How |
|---|---|---|
| Major: unclosed fence at `docs/HOW_TO_VALIDATE.md:69` | Fixed (commit that adds this file) | The closing fence and step 2 are on separate lines. All five public documents (README.md, docs/INSTALL.md, docs/HOW_TO_VALIDATE.md, docs/VIDEO_SCRIPT.md, docs/SUBMISSION.md) were scanned: this was the only fence problem. New `tests/unit/test_m6_fences.py` checks every fence line (opening may carry an info string, closing is bare, markers never share a line with text) and balance. Negative checks: the review pattern, an unclosed fence at end of file, and a closing fence with an info string all fail the checker. The checker run on `git show e40dbe7:docs/HOW_TO_VALIDATE.md` reports `line 69: fence marker shares the line with other text` and `line 70: closing fence has an info string 'powershell'`. |
| Minor: step 2 verified `fixtures/m1` | Fixed (same commit) | Step 2 now runs `verify --out $env:TEMP\m1_check --check-sources`, the same form as the successful run in `results/m6/fixtures_regen_check.txt`, then compares the manifest of that verified set. |
| Suggestion: graph evidence shot | Fixed (same commit) | Scene 2 of the submission cut now shows `inspect ... \| Select-Object -First 36` (closure with explanation paths); `-Last 16` (contract versions) moved to scene 3. Re-timed: 0-14, 14-54, 54-82, 82-95, 95-108, 108-118 s; 242 words (limit 260); last end 118 s. Output confirmed from a seeded temp store, recorded in `results/m6/video_commands.txt`. Commands per scene, notes and screenshot suggestions updated. |
| Rules confirmation | Consistent with `docs/SUBMISSION.md` | The note that the rules page returned HTTP 403 to the agent now records that this reviewer read the page on 2026-12-08 and confirmed the deadline, repository and topic, video length and AI disclosure points. |