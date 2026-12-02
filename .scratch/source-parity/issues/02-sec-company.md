# sec.company: meet the one-source standard

Type: task
Status: resolved
Blocked by:

## Question

What must `sec.company` still have to meet the one-source standard, and have it done end to end? Today it has: mastering; daily folders. Cadence: real time via daily index. Gap: No silver detail beyond the master; decide whether any company fact outside the master belongs in silver, else record 'none' and close.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in `.scratch/onboarding/sec.company/onboarding-log.md`: MDM gains five fields (ticket 21), RDM waits on provider-page permission, silver none (2026-12-01 20:20 ET)
- [x] Capture: none needed, daily folders already run (2026-12-01 20:20 ET)
- [ ] ~~Source files, registration points and tests updated~~ deferred to ticket 21: silver is none, so only the kind changes
- [ ] ~~One disposable-store load~~ deferred to ticket 21
- [ ] ~~AWS run~~ deferred to ticket 21: no new table or step here
- [x] Learning → skill: none; the TARGETS.md three decisions already cover it (2026-12-01 20:20 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
