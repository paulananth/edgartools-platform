# sec.ownership: meet the one-source standard

Type: task
Status: open
Blocked by:

## Question

What must `sec.ownership` still have to meet the one-source standard, and have it done end to end? Today it has: mastering, symbols, silver; fixed cohort folder only. Cadence: daily index (forms 3, 4, 5). Gap: No daily capture: a capture command for forms 3, 4 and 5 named by the daily index, then a daily inputs pattern.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [ ] Three decisions recorded: MDM, RDM, silver (silver may be "none", with the reason)
- [ ] Capture for the cadence above, or "none needed" with the reason (every provider request needs the operator's permission first)
- [ ] Source files, registration points and tests updated; `rules check` and the tests the change touches pass
- [ ] One disposable-store load proved on real captured files, counts only
- [ ] AWS: image, silver tables, mirror, a one-step load, catalog read back; logins secret scheduled for deletion again
- [ ] Learning → skill: the skill line this ticket changed, or "none"

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
