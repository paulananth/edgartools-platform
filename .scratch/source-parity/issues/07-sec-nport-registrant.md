# sec.nport.registrant: meet the one-source standard

Type: task
Status: open
Blocked by: quarterly registrant/submission-only acquisition design and provider-request permission; hosted qualification waits for the active 13F load.

## Question

What must `sec.nport.registrant` still have to meet the one-source standard, and have it done end to end? Today it has: mastering only; one quarter. Cadence: quarterly data set. Gap: No silver detail and one quarter captured: decide silver and a quarterly capture.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in [the onboarding log](../../onboarding/sec.nport.registrant/onboarding-log.md): existing Company MDM, no new RDM, Silver none because registrant attributes belong on Company (retained columns and contract reviewed; 2026-12-02 06:35 ET)
- [ ] Capture for the cadence above, or "none needed" with the reason (every provider request needs the operator's permission first)
- [x] Existing source and registration require no edits for the retained quarter; scoped rules/sequence/Mapping Document checks and 222 affected existing tests pass (2026-12-02 06:35 ET)
- [x] Real quarter: independent 14,416 rows/1,947 CIKs reconcile to 1,947 mastered records/Company masters, zero deferred; replay loads zero and skips one archive; disposable store stopped (2026-12-02 06:35 ET)
- [ ] AWS: image, silver tables, mirror, a one-step load, catalog read back; logins secret scheduled for deletion again
- [x] Learning → skill: none; existing data-onboarding HANDOFF requires excluded fields to be excluded before download, and INSTALL-SOURCE covers retained proof and hosted qualification. No verified new procedure to add while quarterly acquisition is unresolved (2026-12-02 06:35 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
