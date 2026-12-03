# sec.nport.fund: meet the one-source standard

Type: task
Status: claimed
Blocked by: quarterly acquisition capability and request scope; Fund link quality; hosted verification.

## Question

What must `sec.nport.fund` still have to meet the one-source standard, and have it done end to end? Today it has: mastering only; one quarter. Cadence: quarterly data set. Gap: Same as the registrant ticket for the fund series table.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded: existing Fund MDM; no new RDM pin/vocabulary; `nport_fund_report` Silver for 42 exact numeric observations and the reported collateral flag, with identifier links only (retained schema/contract checked; 2026-12-02 18:03 ET)
- [x] Financial definitions and NUMBER(36,12) verified in captured README/metadata; DECIMAL(38,12) storage preserves scope. No additional documentation request or currency assumption needed (2026-12-02 18:03 ET)
- [x] Documentation/listing scope approved with operator words: Allow documentation and listing requests; read SEC N-PORT quarterly ZIP listing, no archive downloaded (2026-12-02 18:03 ET)
- [x] Quarterly capture configuration and completed-folder input discovery added; offline authorized listing resolves 28 publications through 2026q3, using the separately approved generic HTML script capability (2026-12-02 18:23 ET)
- [ ] Capture for the cadence above, or "none needed" with the reason (every provider request needs the operator's permission first)
- [x] Source files and registrations updated; scoped rules check and 542 affected load-job/source/mapping/target/exposure checks pass on main c3c88cb99 (2026-12-02 18:23 ET)
- [x] Disposable-store loads: configured Master 12,937 Funds plus seven reasoned refusals; Silver 14,416 reports including 729 with no series. All 605,472 numeric and 28,832 date comparisons match; both targets replay zero work (2026-12-02 18:03 ET)
- [ ] Fund link quality: eight report rows for seven LEI-refused series remain unresolved; full-coverage query fails. Keep the refusals and quality case visible; no silent invalid-identifier bypass or lowered threshold
- [ ] AWS: image, silver tables, mirror, a one-step load, catalog read back; logins secret scheduled for deletion again
- [x] Learning → skill: PR #2349 adds retained README/schema inspection to quarterly delivery inventory; 182 affected checks and three-axis review pass (2026-12-02 18:03 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
