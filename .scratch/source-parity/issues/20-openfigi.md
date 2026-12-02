# openfigi: meet the one-source standard

Type: task
Status: resolved
Blocked by:

## Question

What must `openfigi` still have to meet the one-source standard, and have it done end to end? Today it has: mastering only; answers kept as measured. Cadence: on request, API only. Gap: No silver detail and no change feed: decide silver and the re-map schedule.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in `.scratch/onboarding/openfigi/onboarding-log.md` (2026-12-02 11:24 ET)
- [x] Capture decided in the log: no new capture (2026-12-02 11:24 ET)
- [ ] ~~Source files, registration points and tests updated~~ deferred: no configuration change in this ticket
- [ ] ~~One disposable-store load proved~~ deferred: no configuration change in this ticket
- [x] AWS: nothing changes in this source's configuration; the hosted full run already read it and loaded 0 (unchanged rerun) (2026-12-02 11:24 ET)
- [x] Learning → skill: none (2026-12-02 11:24 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
