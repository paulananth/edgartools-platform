# The Certified entry, its checks and its report

Type: task
Status: resolved
Blocked by: 01, 03, 04

## What to build

A `certified` entry in the dataset's rules file: the approver, the date and the approval words. `rules check` refuses it when any of the other four parts is missing (description, owner, sensitivity label on each field and lineage; quality rules with a result for the last load) or when the table is outside the exposure ceiling `destination/authorised_data_sharing.yaml`. OpenMetadata shows it as a separate tag, never in the Gold or Silver certification field. After each load a report lists every Certified dataset with a failing rule, its failure action and its row count.

## Done when

- Each refusal has a test that fails before the change.
- The tag is published and read back; the Gold and Silver marks are unchanged.
- The report runs after a load and names a planted failing rule.

## Parts

- [x] Add the entry and its refusals to the rules language, one test per refusal (2026-12-14 16:18 ET): `certified:` at the top of `source.yaml` (approver as a team or role, date, the steward's words, the silver tables signed off); `bezalel/rules/certified.py` refuses a malformed entry, a source with no owner, a table without a business description (table or column), without a sensitivity label, with no target landing it (lineage), with no quality rule, or outside the exposure ceiling (no silver layer in `authorised_data_sharing.yaml`, or no such silver table of the source); `rules check` runs it. `tests/contracts/test_certified_entry.py` (the first run failed with ImportError: the module did not exist; 16 tests, one per refusal). A "result for the last load" cannot be checked by an offline `rules check`: the load report names each Certified rule with no result (`CERTIFIED dataset rule has no result`) and each failing one. Measured on the real `ncen_fund_etf` (proof entry, not kept): `rules check` ok.
- [x] Publish the tag to OpenMetadata and read it back (2026-12-14 16:18 ET): classification `governance`, tag `Certified`, on the certified silver tables; `check` CONFIRMED. On the local server with the proof entry: `ncen_fund_etf` carries `governance.Certified` and `data_class.transaction_data`, its certification field still `Certification.Silver`, another table of the source carries only its data class; with the entry removed the next publish took the tag off. The read-back fails if the tag is missing from a certified table or held by one the rules no longer sign off.
- [x] Build the report of Certified datasets with a failing rule and prove it on planted rows (2026-12-14 16:18 ET): the load prints `CERTIFIED dataset rule failing: <rule> (<action>), <n> row(s)` for each failing rule of a Certified table (`quality_publish.publish`, `certified_failing`; it needs no catalog). `tests/contracts/test_load_quality_results.py` plants 3 failing rows in a certified table and names the rule, its action and 3, and leaves an uncertified table out. A real load of `ncen_fund_etf` (proof entry) printed the four failing rules with 8, 12, 5 and 11 rows.
- [x] Learning → skill (2026-12-14 16:18 ET): `data-onboarding/SKILL.md` (after the owner line: the `certified` entry, its refusals, the tag and the report) and `data-platform/GOVERNED.md` (the Certified row). No source is Certified: the sign-off is a steward's, with their words.

- [x] A Certified dataset's rule with no result fails the check, and the load stays green (2026-12-14 18:06 ET): operator, 2026-12-14: "Failing rules check, load stays green". `rules catalog check` (the read-back) reports `<rule>: Certified dataset rule has no result` for each rule of a Certified silver table whose test case holds no result, so the check fails (exit non-zero, status partial) until a load sends one; a rule that ran and failed rows has a result and is not a difference (it is in the load report), and an uncertified table's rule with no result is not one either. A load never fails on it. `tests/contracts/test_certified_entry.py` (the read-back was ok before the change).
- [ ] ~~Certification adds the dataset to AutoOntology's reads, and losing it stops them~~ deferred to ticket 07 (the AutoOntology adapter): this ticket publishes the sign-off as a tag and reports; the reads are the adapter's.

## Answer

A Certified dataset's rule with no result fails the check (`rules catalog check`) and the load stays green; the sign-off is published as a tag and reported. Adding a Certified dataset to AutoOntology's reads is deferred to ticket 07.
