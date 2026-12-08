# Let evidence choose the next Data Scientist follow-up

Status: resolved
Type: task

Use authorized aggregate evidence to choose the next analysis. Preserve the metric, population, grain and time basis. Reconcile the original comparison and keep exploratory findings distinct from confirmatory decisions.

## Parts

- [x] Add evidence-led probe admission, aggregate reconciliation, bounded stopping and reuse. The invented aggregate case reconciled 29/110 versus 81/110 from disjoint groups, rejected session counts on the user grain and stopped without another read. (2026-12-07 07:03 ET)
- [x] Protect confirmation from exploratory subgroup selection, interim looks and false equivalence claims. The invented experiment case kept its original stopping rule and population, treated a searched subgroup as exploratory, and refused to call a wide nonsignificant interval equivalent. (2026-12-07 07:03 ET)
- [x] Verify the skill with two independent invented walkthroughs: 198 role, genericity, line budget and bundle checks passed; `SKILL.md` is 161 lines. No live data or experiment was used. (2026-12-07 07:03 ET)
- [x] Learning → skill: `data-scientist/SKILL.md` “Choose follow-up probes” owns evidence selection and reconciliation; “Confirm separately” governs moving from exploration to confirmation. Both rules were exercised in synthetic walkthroughs. (2026-12-07 07:03 ET)
