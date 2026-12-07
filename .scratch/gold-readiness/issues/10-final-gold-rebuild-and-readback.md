# Final Gold build and read-back of all views and tests

Status: open
Priority: P1
Type: task
Blocked by: 01, 12, and a reload of the N-PORT holdings (the stored keys are old)

When the link causes are decided, Gold is rebuilt as the deployer and every view and test is read back. This ticket closes the
effort. PR #2446's ticket 08 keeps its own rebuild part; this one is the final proof for the whole effort.

## Parts

- [ ] PR #2446 is merged to `main` (open today: `gh pr view 2446` reports OPEN), so the declared shares the rebuild reads are on `main`.
- [ ] Run `uv run --extra mirror python skills/data-platform/scripts/snowflake_deploy.py gold` from the agent worktree, with the
  expected view and test counts from the render stated before the run.
- [ ] Read back: 115 views exist, 75 link tests run, and each failing test is named with its count. Target: no failing test, or each
  remaining one declared with its measured share.
- [ ] `readiness.py` prints READY with the GOLD check from ticket 01 passing.
- [ ] Learning → skill: aws-snowflake-operations (the Gold build and its read-back) and data-modeling `GOLD.md` (the final proof
  is a read-back of view and test counts).
