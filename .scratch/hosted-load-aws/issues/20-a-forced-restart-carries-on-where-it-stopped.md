# A forced step started again carries on where it stopped

Status: open
Type: task

A forced load runs with `--all`, so a step started again (a retry, or other workers) prepares every document again,
those its earlier attempt loaded too. On a forced load of 2026-11-30 a restarted step began again at bundle 1.

## Checklist
- [ ] Decide what a forced attempt skips: the documents the Change Journal recorded under this same forced publication.
- [ ] A failing test, then the change.
- [ ] Learning → skill.
