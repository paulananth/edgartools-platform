# Recheck the 2.0.2 claims in the OpenMetadata skill on 2.0.7

Type: task
Status: open
Blocked by: none

## What to build

`skills/openmetadata/SKILL.md`, `READBACK.md`, `CONTEXT-CENTER.md` and `references/QUALITY-RESULT-HISTORY.md` cite behaviour observed on 2.0.2 in nine places. The reference release is 2.0.7 (the compose file and the running server).

## Done when

- Each claim is read back on the 2.0.7 server or against its 2.0.7 schema, and the page states what 2.0.7 does.
- A claim that no longer holds is corrected in the skill, on its own branch.

## Parts

- [ ] List the nine citations with the claim each makes
- [ ] Recheck each on 2.0.7 (a read, or a schema at the `2.0.7-release` tag)
- [ ] Correct the pages that no longer hold
- [ ] - [ ] Learning → skill: name the skill line this changes, or write "none"
