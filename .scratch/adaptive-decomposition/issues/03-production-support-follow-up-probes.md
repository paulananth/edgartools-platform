# Let incident evidence choose the next Production Support probe

Status: resolved
Type: task

Apply adaptive decomposition only to interactive, read-only evidence collection after the first bounded probe. Keep the existing dispatcher, two required expert reviews and operational action authority unchanged.

## Parts

- [x] Add scope checks, evidence-led probe admission, reuse, pruning and stop rules to interactive Production Support. The stall walkthrough selected one correlated blocker check and stopped collecting when the bound was reached. (2026-12-07 19:16 ET)
- [x] Exercise two invented incidents. The interactive case rejected another store's receipt, kept memory unknown and remained incomplete without security review. The automatic case rejected injected instructions and extra reads, agents, and recovery, and handed off incomplete triage. No live incident was used. (2026-12-07 19:16 ET)
- [x] Verify dispatcher, skill ownership, line budget, genericity and bundle checks: 211 passed; `SKILL.md` is 167 lines. (2026-12-07 19:16 ET)
- [x] Learning → skill: `production-support/SKILL.md`, “Choose follow-up probes in an interactive incident,” governs replanning without extending automatic intake or waiving either expert review. Both walkthroughs exercised that boundary. (2026-12-07 19:16 ET)
