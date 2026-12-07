# The insider issuers have no company master

Status: resolved
Priority: P2
Type: research

Ticket 09's premise was wrong: the insider tables are loaded. On the hosted mirror `insider_position` holds 23,889 rows (2,294 distinct issuer
CIKs) and `insider_reporting_owner` 9,247 rows. Gold's link test counts only rows whose identifier is not in `set_aside` (company phase 2,
decision 10), and 23,888 of the 23,889 position rows (9,246 of 9,247 owner rows) have an issuer CIK that `set_aside` holds, so the test sees
one row, with no master and not set aside: a CIK 10 digits long that no feed has bound or held back.

Why the issuers are held back (distinct issuer CIKs in `set_aside`, counts): 2,016 by `sec.submissions.person.v1` as `classification_deferred`
with probable kind `company`; 263 `classification_entity_undetermined` by the same feed; 65 by `sec.company.v1` as probable fund structure; the
rest under 30. So about 2,000 issuers of insider filings are probably companies, and no company feed has made their master. Gold shows them as
the unknown member; the test cannot see it, because set-aside identifiers are out of scope by design.

The operator chose "load them" (ticket 09) on the premise that the tables were empty. There is nothing to load.

## Question

Why do about 2,000 probable-company issuer CIKs have no company master: does the company feed's coverage (a capture of the company submissions
files, or the catalog the company load reads) omit them, or does a classification rule hold them back that a later load would settle?

## Finding

The company feed's captures list 2,014 of the 2,016 probable-company issuer CIKs, and 2,009 of them already have a company master through `sec.company.v1`. The
person feed's held-back row only says the CIK is no person: another feed owns it. Gold's link test dropped every row whose CIK the Set Aside table holds, even
when a master holds it, so it saw one row. Measured with the test's own master join and no scope: 23,844 of 23,889 position rows, 9,145 of 9,247 owner rows
and 9,158 of 9,247 issuer rows resolve. With the scope fixed (only a held-back key no master holds is out of scope): 23,844 of 23,845 and 9,158 of 9,159.

## Parts

- [x] Count the issuer CIKs the company captures list (no provider request): 2,014 of 2,016 in `sec.submissions.company` captures (76,230 CIKs), 1,968 in the ticker catalog. (2026-12-06 20:39 ET)
- [x] Read why they have no master: they have one (2,009 of 2,016 bound under `sec.company.v1`); the test's scope was wrong, not the data. (2026-12-06 20:39 ET)
- [ ] ~~If not listed: the company feed's coverage is the gap, and a capture needs the operator's permission.~~ not needed: the captures list 2,014 of the 2,016.
- [x] Decision: none of the three options (reload company, widen its coverage, declare `inclusion: 0`) was needed, because the data was right and the test's scope rule was wrong. The operator asked for this ticket ("2 and 10", 2026-12-06 20:39 ET); the scope fix follows the root-cause rule in CLAUDE.md ("Debugging") and is reported in the PR for the operator to overrule. Changed: the link test's scope rule in `edgar_warehouse/gold/views.py` (a held-back key a master holds counts as resolved); test `test_a_key_held_back_by_one_feed_that_another_feed_mastered_still_counts_as_resolved` failed before with `(3, 2) != (5, 4)`. Declared `inclusion: 0.999` on the two insider issuer links, from the measured scoped 99.996% and 99.99%. The unscoped shares (every filled issuer CIK, held back or not) are 99.81% for positions (44 rows with no master) and 99.04% for owners (89 rows); those rows hold a CIK a feed held back that no master holds, which Gold shows as the unknown member by design. (2026-12-06 20:39 ET)
- [x] Learning → skill (2026-12-06 20:39 ET): `skills/data-modeling/GOLD.md`, the link test's scope sentence (a key held back by one feed and mastered by another resolves); `skills/data-quality/SKILL.md`, "Every link resolves" (the unscoped share is read beside the scoped one).
