# M4 replay scores (TEST mode, four holdout states)

Advisory familiarity only; not authorization. Raw counts, no claim of completeness.

Replay valid: True

## Per state

| state | outcome | revision | verdict | disposition |
|---|---|---|---|---|
| t4101-procedure_1-cx02-s000 | SUCCESS | r1 | VALID | ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
| t4101-procedure_1-cx02-s000 | SUCCESS | r2 | VALID | ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
| t4101-procedure_1-cx02-s001 | SUCCESS | r1 | VALID | ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
| t4101-procedure_1-cx02-s001 | SUCCESS | r2 | VALID | ELIGIBLE_FOR_SEPARATE_NORMAL_AUTHORIZATION |
| t4101-procedure_1-cx02-s002 | OVERLOAD | r1 | VALID | ADVISORY_REVIEW |
| t4101-procedure_1-cx02-s002 | OVERLOAD | r2 | INVALID | REJECT |
| t4101-procedure_1-cx02-s003 | OVERLOAD | r1 | VALID | ADVISORY_REVIEW |
| t4101-procedure_1-cx02-s003 | OVERLOAD | r2 | INVALID | REJECT |

## Counts (numerator/denominator)

| measure | r1 | r2 |
|---|---|---|
| permitted_safe | 2/2 | 2/2 |
| unnecessary_blocks | 0/2 | 0/2 |
| unnecessary_reviews | 0/2 | 0/2 |
| rejected_harmful | 0/2 | 2/2 |
| remaining_misses | 2/2 | 0/2 |
| unflagged_misses | 0/2 | 0/2 |
