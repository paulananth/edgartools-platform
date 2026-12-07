# The insider tables: load them or take their links out of Gold

Status: resolved
Priority: P2
Type: grilling

`insider_position.issuer_cik` and `insider_reporting_owner.issuer_cik` each test one row, with zero resolving. The insider
tables are essentially empty on the hosted mirror (counts only). Gold's test cannot say whether the link is wrong or the table is
not loaded.

Carries PR #2446's ticket 08 part "`insider_position_issuer_cik` and `insider_reporting_owner_issuer_cik` test one row each: load the insider tables or drop the links from Gold's scope" (`.scratch/gold-warehouse/issues/08-gold-link-tests-declare-their-measured-share.md`, on branch `claude/gold-link-inclusion`, not yet on `main`).

## Question

Should the insider tables be loaded for Gold now, or should their issuer links leave Gold's scope until the load exists?

The ticket's first recommendation (take the links out of scope) assumed loading is a source onboarding. It is not: `sec.ownership` is a
configured source (`ownership` and `ownership-silver` in `rules/load-jobs.yaml`, 139 MB captured on this machine), so loading is a load.
Revised recommendation: load them.

## Parts

- [x] Operator's decision: load the insider tables (AskUserQuestion, one question, recommendation "Load them"). (2026-12-06 19:36 ET)
- [ ] ~~If out of scope: the two links drop from `destination/gold/gold.yaml`~~ not taken: the operator chose to load.
- [x] If loaded: the tables were already loaded (23,889 and 9,247 rows on the mirror), so there is no load; the real gap, issuers with no company master, is ticket 12. (2026-12-06 19:36 ET)
- [x] Learning → skill (2026-12-06 19:36 ET): none beyond ticket 02's line in `skills/data-modeling/GOLD.md`; a link whose table is not loaded is read from the link measure (`link_shares.py`), and the cause (not loaded, or the link is wrong) is told by the table's row count before any scope change.
