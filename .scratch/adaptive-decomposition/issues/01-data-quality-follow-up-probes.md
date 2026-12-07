# Follow the evidence after a mixed-cause Data Quality trace

Status: resolved
Type: task

After a full, read-only mastered-entity trace, choose the smallest probe that can distinguish unresolved causes. Preserve the original coverage and per-result denominators. Keep probe evidence in the existing audit or source resume record; this policy does not change an evaluator, load, or catalog.

## Parts

- [x] Add follow-up, stop and reconciliation rules to the entity trace and evidence resume guidance; verified through both synthetic walkthroughs. (2026-12-07 06:30 ET)
- [x] Exercise mixed-cause, stale-evidence, deduplication and budget-stop cases. The mixed-pointer walkthrough shared one lookup across two field groups, excluded the stale claims, preserved field denominators, and narrowed the next probe to the preparation-to-landing boundary without asserting a root cause. The resume walkthrough retained 10 verified and 8 expected-no-key rows, marked 12 of 30 rows unresolved, and declined further reads at the bound. These were invented policy walkthroughs, not store reads. (2026-12-07 06:30 ET)
- [x] Verify genericity, skill line budget and bundle links: 197 checks passed; `SKILL.md` is 489 lines. (2026-12-07 06:30 ET)
- [x] Learning → skill: `data-quality/SKILL.md`, “Choose follow-up probes,” owns branch admission and reconciliation; `data-quality/RESUME.md`, “Resume an entity trace,” owns evidence reuse and invalidation. Verified in the mixed-pointer and resume walkthroughs. (2026-12-07 06:30 ET)
