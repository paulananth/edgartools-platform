# Map: every source meets the one-source standard

## Destination

Each source has what the skill's ten steps require: the three decisions recorded, a capture matching its cadence, silver detail where decided, registration, one disposable-store proof, and a hosted run read back. One ticket per source, each implementable by an independent agent.

## Notes

Skills: data-onboarding, data-operations (INSTALL-SOURCE, PROVIDERS). Execution is part of this map. Provider requests need the operator's permission each time. Hosted loads run one at a time. Counts only in the public repo.

## Decisions so far

- Sources already at standard: sec.filing (AWS run pending) and sec.ipo (silver, daily folders); no ticket.
- [A CUSIP is processed and stored, and masked wherever a user sees it](issues/29-mask-licensed-identifiers-for-users.md): stored in full, masked wherever a user sees it; direct mirror reads deferred to ticket 36

## Not yet specified

- Sources not yet onboarded (other forms: D, 13D/13G, older filing pages, filing text): ticketed once a source name and the operator's permission for its requests exist.
- A schedule for the captures.

## Out of scope

- Gold models.

## Tickets

- [Tests read the source and step lists from the rules](issues/01-source-lists-from-the-rules.md): removes the shared-list conflicts; does not block the others.
- [sec.company](issues/02-sec-company.md): No silver detail beyond the master; decide whether any company fact outside the master belongs in silver, else record 'none' and close.
- [sec.submissions.person](issues/03-sec-submissions-person.md): Same files as sec.company read for people; decide silver and RDM needs, else close with the decision.
- [sec.ownership](issues/04-sec-ownership.md): No daily capture: a capture command for forms 3, 4 and 5 named by the daily index, then a daily inputs pattern.
- [sec.thirteenf.filings](issues/05-sec-thirteenf-filings.md): Recent metadata from shared submissions captures; daily updates. The operator scoped older history separately.
- [sec.thirteenf.securities](issues/06-sec-thirteenf-securities.md): The official list is not read; decide the quarterly capture and the status-flag comparison.
- [sec.nport.registrant](issues/07-sec-nport-registrant.md): No silver detail and one quarter captured: decide silver and a quarterly capture.
- [sec.nport.fund](issues/08-sec-nport-fund.md): Same as the registrant ticket for the fund series table.
- [sec.nport.security](issues/09-sec-nport-security.md): One quarter captured: a quarterly capture and an unchanged-rerun proof.
- [sec.ncen.registrant](issues/10-sec-ncen-registrant.md): No silver detail: decide silver and a quarterly capture.
- [sec.ncen.adviser](issues/11-sec-ncen-adviser.md): Same, for the adviser table.
- [sec.ncen.fund](issues/12-sec-ncen-fund.md): Same, for the fund series table.
- [sec.ncen.class](issues/13-sec-ncen-class.md): Same, for the share class table.
- [sec.company-facts](issues/14-sec-company-facts.md): No daily capture: a capture for filers the daily index names, then a daily inputs pattern.
- [sec.prospectus](issues/15-sec-prospectus.md): No daily capture; each filing request needs the operator's permission.
- [sec.registration](issues/16-sec-registration.md): No daily capture; each filing request needs the operator's permission.
- [iapd.adv](issues/17-iapd-adv.md): No capture script: a monthly capture and a month-over-month comparison.
- [iapd.adv.fund](issues/18-iapd-adv-fund.md): No silver detail for the private fund tables: decide silver; monthly capture shared with iapd.adv.
- [gleif](issues/19-gleif.md): No silver detail (Level 2 relationships, reporting exceptions): decide silver and RDM code lists.
- [openfigi](issues/20-openfigi.md): No silver detail and no change feed: decide silver and the re-map schedule.
- [Recorded answers by one command](issues/22-recorded-answers-by-one-command.md): onboarding edits no test.
- [Append table refused before the load](issues/23-append-table-refused-before-the-load.md): a check in seconds, not a 23-minute load.
- [Register accepts a load mode change](issues/24-register-accepts-a-load-mode-change.md): no hand update of the registry.
- [13F filing history](issues/25-sec-thirteenf-filing-history.md): Older submissions pages and their historical completeness, separately scoped from ticket 05.
