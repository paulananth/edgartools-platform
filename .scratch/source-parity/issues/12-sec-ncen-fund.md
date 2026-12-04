# sec.ncen.fund: meet the one-source standard

Type: task
Status: open
Blocked by:

## Question

What must `sec.ncen.fund` still have to meet the one-source standard, and have it done end to end? Today it has: mastering only; four quarters. Cadence: quarterly data set. Gap: Same, for the fund series table.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in the [onboarding log](../../onboarding/sec.ncen/onboarding-log.md): MDM unchanged, no new code set, silver 26 tables `ncen_fund_<term>` (the fund report 14,191 rows; credit-line users 3,727,814) (2026-12-03 20:30 ET)
- [x] Capture: none needed for this ticket (the four quarters are retained; a capture of each new quarter needs the operator's permission first, ticket 33) (2026-12-03 20:30 ET)
- [x] Source files, registration points and tests updated: readers, specs, targets, load steps, the exposure list and the mirror record; `rules check` passes (2026-12-03 20:30 ET)
- [x] One disposable-store load proved on the four retained quarters: silver rows equal the files' total (all 26 tables); an unchanged rerun loads nothing twice (2026-12-03 20:30 ET)
- [ ] AWS: image, silver tables, mirror, a one-step load, catalog read back; logins secret scheduled for deletion again
- [x] Learning → skill: the data-profiling and data-onboarding skills carry the rules from ticket 10; one more finding (a drafted size bound smaller than a member) is in the onboarding log for the drafter (2026-12-03 20:30 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
