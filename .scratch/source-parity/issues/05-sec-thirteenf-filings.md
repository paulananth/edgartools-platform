# sec.thirteenf.filings: meet the one-source standard

Type: task
Status: open
Blocked by:

## Question

What must `sec.thirteenf.filings` still have to meet the one-source standard, and have it done end to end? Today it has: silver; fixed manager cohort only. Cadence: daily index (13F-HR); quarterly data set. Gap: No daily or quarterly capture; the recent list may omit filings, so decide the capture.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in [the onboarding log](../../onboarding/sec.thirteenf.filings/onboarding-log.md): no new MDM or RDM, retain filing metadata in Silver (configuration reviewed; 2026-12-01 21:00 ET)
- [x] Reuse full retained and complete daily Company submissions captures; no separate quarterly holdings or CUSIP acquisition. Operator selected recent filings and daily updates; older history tracked in ticket 22 (inputs and hosted Bronze inventory checked; 2026-12-01 21:00 ET)
- [x] Source inputs/provider metadata updated; existing registration retained. Scoped rules/sequence/Mapping Document checks and 598 affected tests pass (2026-12-01 21:00 ET)
- [x] Disposable-store proof: retained cohort plus configured initial/daily samples yield 669 exact filing keys, independently matched to SQL; all 15 selected daily index keys matched; each replay loads zero; container stopped (2026-12-01 21:00 ET)
- [ ] AWS: image, silver tables, mirror, a one-step load, catalog read back; logins secret scheduled for deletion again
- [ ] Learning → skill: the skill line this ticket changed, or "none"

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
