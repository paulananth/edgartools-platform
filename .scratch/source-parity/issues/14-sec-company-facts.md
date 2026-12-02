# sec.company-facts: meet the one-source standard

Type: task
Status: open
Blocked by:

## Question

What must `sec.company-facts` still have to meet the one-source standard, and have it done end to end? Today it has: silver; fixed cohort only. Cadence: re-read per changed filer. Gap: No daily capture: a capture for filers the daily index names, then a daily inputs pattern.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in `.scratch/onboarding/sec.company-facts/onboarding-log.md`: no MDM; RDM waits on provider-page permission; silver kept, `company_fact` now `upsert` (2026-12-02 11:22 ET)
- [x] Capture: `sources/sec.company-facts/capture.yaml` (a file, no code) and the daily inputs line; real day 13 filers, 13 files, 14 requests (2026-12-02 11:22 ET)
- [x] Reader selects `*.json`; spec `upsert`; Mapping Document and recorded steps regenerated; `rules check` ok; 416 related tests pass (2026-12-02 11:22 ET)
- [x] Disposable store: 165,485 fact rows equal to an independent count; replay loaded 0 (2026-12-02 11:22 ET)
- [ ] AWS: image, silver tables, mirror, a one-step load, catalog read back; logins secret scheduled for deletion again
- [ ] Learning → skill: the skill line this ticket changed, or "none"

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
