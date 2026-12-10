# Final Gold build and read-back of all views and tests

Status: resolved
Priority: P1
Type: task
Blocked by: 01, and a reload of the N-PORT holdings (the stored keys are old)

When the link causes are decided, Gold is rebuilt as the deployer and every view and test is read back. This ticket closes the
effort. PR #2446's ticket 08 keeps its own rebuild part; this one is the final proof for the whole effort.

## Parts

- [x] The declared shares are on `main` (#2446, #2450, #2456, #2458 merged). (2026-12-06 21:06 ET)
- [x] Dress rehearsal, before the N-PORT reload (operator: "go for step 1", 2026-12-06 21:06 ET), `snowflake_deploy.py gold` as the deployer from a worktree at `main` (5d02206f0), 38 s: dbt reports 190 nodes (115 views and 75 tests): 188 pass, 1 test fails, 1 view is skipped. The failing test is `nport_holding_security_key_resolves` (77.07% against its declared 0.99, silver still holds the old keys); the skipped view is `fact_nport_holding`, which waits on that test. Every other link test passes, so the reload is the only blocker left.
- [x] `registration_offering_ticker_resolves` declares its measured share, 0.98 (2026-12-07 19:31 ET): read-only on the mirror, 580 of 591 filled tickers find a Security (98.1%), against the 1.0 it declared by default. The 11 that do not are tickers no Security holds (10 with a mapped exchange, 1 without; counts from the mirror's `mastering_identifier`), so neither the unique-holder join nor the venue tie-break can find them, and none is held back in `set_aside`. A cover proposes a symbol for an offering that may not be listed yet.
- [x] Run `uv run --extra mirror python skills/data-platform/scripts/snowflake_deploy.py gold` from the agent worktree, with the
  expected view and test counts from the render stated before the run. Expected 190 nodes (115 views, 75 tests); built as the deployer from f40f46d4 in 49 s, `gold succeeded`. (2026-12-07 20:13 ET)
- [x] Read back (dbt exits 0 only when every view built and every test passed, so no test failed; the per-node counts were not kept by the deploy script): 115 views exist, 75 link tests run, and each failing test is named with its count. Target: no failing test, or each
  remaining one declared with its measured share. Met: no failing test, `registration_offering_ticker_resolves` passes at its declared 0.98. (2026-12-07 20:13 ET)
- [x] `readiness.py` prints READY (2026-12-07 20:13 ET: `READY: a load may start`, `PASS GOLD` evidence `built`) with the GOLD check from ticket 01 passing.
- [x] Learning → skill: aws-snowflake-operations (the Gold build as the deployer, counts said first, read back by dbt's exit and
  `readiness.py --gold`) and data-modeling `GOLD.md` (Gold is proved by a read-back of its views and link tests) (2026-12-10 13:36 ET)
