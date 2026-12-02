# sec.registration: meet the one-source standard

Type: task
Status: resolved
Blocked by:

## Question

What must `sec.registration` still have to meet the one-source standard, and have it done end to end? Today it has: silver; fixed cohort only. Cadence: daily index (S-1, F-1). Gap: No daily capture; each filing request needs the operator's permission.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in `.scratch/onboarding/sec.registration/onboarding-log.md` (2026-12-02 11:24 ET)
- [ ] ~~Capture~~ deferred: requests are permitted filing by filing and a document's name comes from the company submissions; a daily capture needs the operator's rule changed and a design
- [ ] ~~Source files, registration points and tests updated~~ deferred: no configuration change in this ticket
- [ ] ~~One disposable-store load proved~~ deferred: no configuration change in this ticket
- [ ] ~~AWS: image~~ deferred: no configuration change in this ticket
- [x] Learning → skill: none (2026-12-02 11:24 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
