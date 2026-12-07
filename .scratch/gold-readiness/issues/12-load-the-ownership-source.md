# The insider issuers have no company master

Status: open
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

## Parts

- [ ] Count, from the company captures on this machine (no provider request), how many of the 2,016 probable-company issuer CIKs the company
  submissions or company catalog files list, and in which delivery.
- [ ] If listed: read why the company load did not master them (the held-back reason in the hosted mastering store, counts by reason).
  If not listed: the company feed's coverage is the gap, and a capture needs the operator's permission.
- [ ] Decide with the operator: reload company, widen its coverage, or declare the two insider links' share from the measured one row (`inclusion: 0`).
  Gold's two insider tests need one of these; the operator decides.
- [ ] Learning → skill: data-quality (a link test that counts only identifiers outside `set_aside` hides a large held-back share; the held-back share
  is measured beside it) or "none".
