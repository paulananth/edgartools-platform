# A failed step is fixed and restarted without being asked

Status: in progress

Operator, 2026-12-22: "i should not tell you to restart the failed job it mus be a skill".

- [x] The rule: a subpipeline given up on is fixed and restarted in the turn that sees it, never on request
  (`production-support`, pointed at from `HOSTED-LOADS.md`) (2026-12-22 22:24 ET; architecture tests)
- [x] The script: `infra/load-pipeline/restart-failed.sh <run>` waits for a load to be able to start and loads what
  the run gave up on under a new run (2026-12-22 22:24 ET; `test_a_failed_subpipeline_is_run_again.py`, 2 passed)
- [ ] Run `local-20261222`: `company-facts-part-8` loads once the running load ends
- [x] Learning → skill (2026-12-22 22:24 ET): `production-support`, "A subpipeline given up on is restarted without being asked"
