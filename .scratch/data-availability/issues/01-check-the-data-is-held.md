# A skill that checks the data is held in MDM, RDM or Silver

Type: task
Status: resolved

The operator, 2026-12-23: "write a skill to check if the data is avilable in mdm, rdm, and silver".

## Checklist

- [x] The skill `data-availability` and its script: held, declared and empty, or not found, from the stores' names and definitions (2026-12-23 19:16 ET)
- [x] Its tests (6, PostgreSQL) and the lints on skill names and store addresses pass (2026-12-23 19:50 ET)
- [x] Review (Standards, Spec, GoF, `risky-reviewer`): GoF leave it; Standards and Spec findings fixed (the shared connection resolver, an unmade store reads as not read, an empty column listed beside its matching table, words match word starts, the skill says rows' values are not searched) (2026-12-23 19:50 ET)
- [x] Tried on the hosted store with the read-only login: "entity type" is held in all three stores; an old table name is not found (2026-12-23 19:16 ET)
- [x] In the skills index (2026-12-23 19:18 ET)
- [ ] ~~The row in `skills/data-platform/OWNERSHIP.md`~~ deferred to this ticket's next change: a Codex worktree was editing the file
- [x] Learning → skill: the new skill `data-availability` (2026-12-23 19:16 ET)
