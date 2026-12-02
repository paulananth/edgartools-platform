# sec.nport.registrant: meet the one-source standard

Type: task
Status: open
Blocked by: ticket 28, quarterly selected-member acquisition and its provider request scope; hosted qualification waits for the active 13F load.

## Question

What must `sec.nport.registrant` still have to meet the one-source standard, and have it done end to end? Today it has: mastering only; one quarter. Cadence: quarterly data set. Gap: No silver detail and one quarter captured: decide silver and a quarterly capture.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in [the onboarding log](../../onboarding/sec.nport.registrant/onboarding-log.md): existing Company MDM, no new RDM, Silver none because registrant attributes belong on Company (retained columns and contract reviewed; 2026-12-02 06:35 ET)
- [ ] Quarterly capture: retained quarter qualified; approved SEC page lists quarterly ZIPs without separate member downloads. Generic member-only acquisition is ticket 28; no archive/probe request authorized
- [x] Existing source and registration require no edits for the retained quarter; scoped rules/sequence/Mapping Document checks and 222 affected existing tests pass (2026-12-02 06:35 ET)
- [x] Real quarter: independent 14,416 rows/1,947 CIKs reconcile to 1,947 mastered records/Company masters, zero deferred; replay loads zero and skips one archive; disposable store stopped (2026-12-02 06:35 ET)
- [ ] AWS: image, silver tables, mirror, a one-step load, catalog read back; logins secret scheduled for deletion again
- [x] Learning → skill: Data Operations QUARTERLY-DELIVERIES guide and PROVIDERS pointer/registrant row in PR #2323; 182 skill checks and three-axis review pass, no runtime changes (2026-12-02 06:41 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
