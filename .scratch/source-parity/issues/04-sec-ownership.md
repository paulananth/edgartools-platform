# sec.ownership: meet the one-source standard

Type: task
Status: open
Blocked by: production ECR lacks the merged loader image; workflow publishing requires its ECR role and `ECR_PUSH_ROLE_ARN`.

## Question

What must `sec.ownership` still have to meet the one-source standard, and have it done end to end? Today it has: mastering, symbols, silver; fixed cohort folder only. Cadence: daily index (forms 3, 4, 5). Gap: No daily capture: a capture command for forms 3, 4 and 5 named by the daily index, then a daily inputs pattern.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded: MDM, RDM, silver, in the [onboarding log](../../onboarding/sec.ownership/onboarding-log.md) (2026-12-01 20:31 ET)
- [x] Daily capture: owner-approved November 30 delivery; 1,224 filing receipts matched the index and all three targets selected every filing (2026-12-01 20:31 ET)
- [x] Source inputs and provider metadata updated; existing registration covers all three targets. `rules check`, `rules sequence check`, and 652 affected tests passed (2026-12-01 20:31 ET)
- [x] Disposable PostgreSQL: 9 retained submissions loaded by each of mastering, security symbols and silver; unchanged silver rerun loaded 0 (2026-12-01 20:31 ET)
- [ ] AWS: loader image in ECR, one-step load, mirror refresh and catalog readback
  - [x] Hosted Bronze has the November 30 delivery (1,224 filing receipts), both hosted silver specs matched, and both tables were replicating (2026-12-01 20:48 ET)
  - [ ] Restore the load logins for the qualifying run only, then verify the deletion schedule
- [x] Learning → skill: [provider registry](../../../skills/data-operations/PROVIDERS.md) records that the index leads to full SGML submissions, not the quarterly dataset, and that the load reads the daily and cohort deliveries (2026-12-01 20:31 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
