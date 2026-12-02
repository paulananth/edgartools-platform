# N-PORT registrant onboarding

## Decisions

- **MDM:** retain the existing Company contract. One registrant CIK produces one Company record per quarter; the latest filing supplies name/address and identifiers, the first filing supplies a provisional observation of its fund registration. CIK and valid LEI participate in the configured matching rules; the SEC file number remains a cross-reference. These are existing approved decisions, not new matching-rule activation.
- **RDM:** no new code set or reference pin. Retain the source's existing policy and provisional-date quality flag. Country and region are the Company's address fields; this source introduces no new code vocabulary.
- **Silver:** none. REGISTRANT contains Company identity, name, file number, LEI, address and phone; these are master attributes. Filing accession and dates support provenance and the Company registration observation. Phone is excluded under the source's retained profiling decision. There is no additional registrant transaction fact to land in Silver without copying master attributes. Other N-PORT parts have their own source tickets.

## Retained delivery

The declared 2026q2 capture holds one receipted archive of 440,699,889 bytes. Independent reads of only `REGISTRANT.tsv` and `SUBMISSION.tsv` each find 14,416 rows. REGISTRANT has 1,947 distinct CIKs. Its columns are accession number, CIK, registrant name, SEC file number, LEI, address, country/region/postcode and phone. No holdings member was read or downloaded for this check.

## Quarterly acquisition

Only the retained quarter is declared. The operator approved one documentation-page request with "Allow this documentation request" (2026-12-02 06:41 ET). The [SEC N-PORT datasets page](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets) states quarterly updates, the 5:30 p.m. ET quarter-end cutoff and links to quarterly ZIPs, including 2026q3. It does not advertise separate REGISTRANT/SUBMISSION downloads. No archive, linked readme, member endpoint or range request was fetched.

The CUSIP restriction excludes downloading a full holdings-bearing archive as a shortcut. The existing capture worker accepts bounded JSON/text completeness; it does not establish selective-member capture of a remote ZIP. Selective delivery and server range support remain unverified. [Ticket 28](../../source-parity/issues/28-quarterly-selected-member-capture.md) owns the generic capability and its request scope; it must preserve immutable allowed bytes and receipt/delivery completeness evidence.

## Local qualification

The source already declares a mastering target, source sequence, load job and Mapping Document. Doctor selects this worktree, and scoped rules, sequence and Mapping Document checks pass. No production code, test code, source configuration or matching-rule change is required for the retained quarter. The affected existing source-sequence and skill checks pass: 222 tests.

Parallel Standards, Spec and GoF reviewers found no documentation issues. Requested Haiku is unavailable; the available runtime performed these bounded reviews. The evidence qualifies this retained quarter only; acquisition and hosted checklist items remain open.

Disposable six-store PostgreSQL run `6dad103b-5812-4799-9938-6281d3424a7a` completed for the real receipted quarter: 1,947 records, zero repeated and zero deferred; SQL reads 1,947 Company masters. This agrees with the independent 1,947 distinct registrant CIKs over 14,416 source rows. The unchanged replay loads zero documents, skips the one archive and starts no new mastering work. The disposable environment is stopped, retaining its volume and private evidence under `~/.local/share/edgartools/mdm/research/source-parity-07/`.

## Hosted qualification pending

Hosted Bronze holds this quarter's receipt manifest. Another source's execution, `aws-2026-12-02-13f-filings`, is active at preflight. No hosted load, deployment, catalog update or logins-secret change was made for this source while it runs. There is no new Silver table or mirror entry for the registrant decision.

## Operational handoff

Coverage is the registrants named by one quarterly delivery; absence does not retire a Company. Filing dates are provisional observations, not registration inception. A daily load must not invent a new quarterly capture. Before operationalization, name and approve an acquisition method that excludes disallowed holdings data before download, verify completeness of both required members and their join keys, then declare each completed quarter with its receipt/provenance and publication order. Capture scheduling remains separate from loading.

The reusable method is documented in [Data Operations quarterly deliveries](../../../skills/data-operations/QUARTERLY-DELIVERIES.md), with a pointer and verified registrant entry in its provider registry (PR #2323). That guide distinguishes qualification, permitted acquisition and recurring readiness; it adds no runtime script or schedule.
