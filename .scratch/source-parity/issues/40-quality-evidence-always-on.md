# Every load records its quality results, and every quality rule is written with the data-quality skill

Type: task
Status: open

## Question

Operator, 2026-12-03: "Hosted quality results stay off until you opt in. this always opt in quality rules must be written using data quality skill".
Read as two standing rules: (1) a load always records quality evidence (the opt-in is given for good, not per run); (2) every quality rule (a silver spec check, an MDM `quality.yaml` check) is written by following the data-quality skill, never by hand from the source's own wording.

Today a frozen step requests evidence only when its `checks` name it (`silver.quality.evidence.v2` on a land step, `mdm.quality.evidence.v1` on a merge step), and the worker refuses the request unless `SILVER_QUALITY_EVIDENCE_V2` / `MDM_QUALITY_EVIDENCE_V1` is `enabled` (skills/bookkeeping/RECOVERY.md). Steps are frozen from `edgar_warehouse/rules/shape.py` (`KINDS`).

Risk to settle first: a changed frozen step may change the run's processing identity, which makes every file load again. Prove on a disposable store that adding the check reloads nothing, or say what it reloads and the cost, before any hosted run.

## Checklist

- [x] Pre-code consult: the change is about ten lines in one function plus two deleted guards, which CLAUDE.md says needs no consult (2026-12-03 23:01 ET)
- [x] Measured on a disposable store (2026-12-03 23:01 ET, N-CEN registrant, one quarter, 1,796 registrants): under the new step shape a mastering input already loaded loads once more (1 document, 1,796 masters before and after, none added), a silver input already loaded loads 0, and a second run of either loads 0. A rerun under a different capture-run name than the first load is refused as contradictory (local runs only; same name loads once). Cost on a hosted store: each mastering source's inputs reload once, with no change to the masters.
- [x] Recovery proofs on a disposable PostgreSQL 16 (2026-12-03 23:01 ET): `tests/integration/test_quality_recovery_postgres.py` and `test_mdm_quality_evidence_postgres.py`, 2 passed in 9.3 s, against the 5-minute maximum
- [x] `shape.py` names the evidence check on every land and merge step; the two environment switches and their guards are deleted (the load machine set neither); `test_one_shape.py` expects the merge check, the silver-land test no longer expects a refusal (2026-12-03 23:01 ET)
- [ ] Every source's quality rules rewritten or confirmed by the data-quality skill's method (a table per source: rule, evidence, disposition), written in its silver specs and `quality.yaml`
- [x] Skills say it as the current rule: bookkeeping RECOVERY.md, data-quality, openmetadata QUALITY-RESULT-HISTORY.md, data-operations UNIT-GRAIN.md, data-onboarding (quality rules come from data-quality) (2026-12-03 23:01 ET)
- [ ] A hosted run's quality results read back from the Mac (the open part of ticket 35)
- [ ] Learning → skill: named in the PR, or "none"
