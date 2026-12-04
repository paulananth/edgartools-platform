# Every load records its quality results, and every quality rule is written with the data-quality skill

Type: task
Status: open

## Question

Operator, 2026-12-03: "Hosted quality results stay off until you opt in. this always opt in quality rules must be written using data quality skill".
Read as two standing rules: (1) a load always records quality evidence (the opt-in is given for good, not per run); (2) every quality rule (a silver spec check, an MDM `quality.yaml` check) is written by following the data-quality skill, never by hand from the source's own wording.

Today a frozen step requests evidence only when its `checks` name it (`silver.quality.evidence.v2` on a land step, `mdm.quality.evidence.v1` on a merge step), and the worker refuses the request unless `SILVER_QUALITY_EVIDENCE_V2` / `MDM_QUALITY_EVIDENCE_V1` is `enabled` (skills/bookkeeping/RECOVERY.md). Steps are frozen from `edgar_warehouse/rules/shape.py` (`KINDS`).

Risk to settle first: a changed frozen step may change the run's processing identity, which makes every file load again. Prove on a disposable store that adding the check reloads nothing, or say what it reloads and the cost, before any hosted run.

## Checklist

- [ ] Pre-code consult (`/gof-refactor-reviewer`) on `rules/shape.py` and the two workers
- [ ] Measured on a disposable store: a step with the evidence check added loads 0 documents again when its inputs are unchanged (or the reload cost is stated)
- [ ] `shape.py` adds the quality check to every land and merge step; the load machine's task sets both switches to `enabled`; a test per kind of step fails before and passes after
- [ ] Every source's quality rules rewritten or confirmed by the data-quality skill's method (a table per source: rule, evidence, disposition), written in its silver specs and `quality.yaml`
- [ ] Skills say it as the current rule: bookkeeping RECOVERY.md (always on), data-onboarding (quality rules come from data-quality), data-operations UNIT-GRAIN.md line
- [ ] A hosted run's quality results read back from the Mac (the open part of ticket 35)
- [ ] Learning → skill: named in the PR, or "none"
