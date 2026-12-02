# sec.thirteenf.filings: meet the one-source standard

Type: task
Status: open
Blocked by:

## Question

What must `sec.thirteenf.filings` still have to meet the one-source standard, and have it done end to end? Today it has: silver; fixed manager cohort only. Cadence: daily index (13F-HR); quarterly data set. Gap: No daily or quarterly capture; the recent list may omit filings, so decide the capture.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in [the onboarding log](../../onboarding/sec.thirteenf.filings/onboarding-log.md): no new MDM or RDM, retain filing metadata in Silver (configuration reviewed; 2026-12-01 21:00 ET)
- [x] Reuse full retained and complete daily Company submissions captures; no separate quarterly holdings or CUSIP acquisition. Operator selected recent filings and daily updates; older history tracked in ticket 25 (inputs and hosted Bronze inventory checked; 2026-12-01 21:00 ET)
- [x] Source inputs/provider metadata updated; existing registration retained. Scoped rules/sequence/Mapping Document checks and 598 affected tests pass (2026-12-01 21:00 ET)
- [x] Disposable-store proof: retained cohort plus configured initial/daily samples yield 669 exact filing keys, independently matched to SQL; all 15 selected daily index keys matched; each replay loads zero; container stopped (2026-12-01 21:00 ET)
- [x] AWS: image of the merge commit, no new table (the mirror already listed `thirteenf_filing`), one-step load `aws-2026-12-02-13f-filings-2` SUCCEEDED, 78,606 documents in 2 deliveries, table 392,254 rows; logins secret scheduled for deletion again (2026-12-02 10:00 ET)
- [ ] Catalog read back: blocked by ticket 30
- [ ] Learning → skill: the skill line this ticket changed, or "none"

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.

- [x] The hosted load failed after 40 minutes with `silver.thirteenf_filing is append only: delivered rows change rows already landed under the same key`. Measured on 60 companies against the daily folder: 48,981 shared filings, acceptance time differs on 5,948 and primary document on 12. The table has no `observed_at`, so the earlier reading (identical rows) was wrong. The table is `upsert` (2026-12-02 07:34 ET).
