# sec.thirteenf.securities: meet the one-source standard

Type: task
Status: resolved
Blocked by:

## Question

What must `sec.thirteenf.securities` still have to meet the one-source standard, and have it done end to end? Today it has: mastering and silver; fixed cohort only. Cadence: quarterly official list. Gap: The official list is not read; decide the quarterly capture and the status-flag comparison.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in `.scratch/onboarding/sec.thirteenf.securities/onboarding-log.md`: MDM unchanged, RDM 13(f) status list waits on provider permission (ticket 27), silver unchanged (2026-12-01 21:18 ET)
- [ ] ~~Capture~~ deferred to ticket 26: the capture command cannot fetch an information-table document yet; a code change
- [ ] ~~Source files, registration points and tests updated~~ deferred to ticket 26: no configuration changes without the capture
- [ ] ~~One disposable-store load proved~~ deferred to ticket 26
- [ ] ~~AWS: image~~ deferred to ticket 26: no new image or table
- [x] Learning → skill: none (2026-12-01 21:18 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
