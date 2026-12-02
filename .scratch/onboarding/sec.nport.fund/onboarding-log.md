# N-PORT fund onboarding

## Decisions

- **MDM:** retain the existing `fund_structure` contract, series/one-to-one LEI matching and provisional filing-date `IS_SUBFUND_OF` relationship to the registrant Company. Registrants are mastered first. Reports with no series do not create a series Fund.
- **RDM:** no new code set or reference pin. The provider's one-character non-cash-collateral indicator is retained as reported, with its captured definition; no new vocabulary or value interpretation is invented.
- **Silver:** `nport_fund_report`, one row per filing accession, linked by series id and registrant CIK. Name and LEI remain master attributes. All 42 numeric columns and the collateral indicator are report observations. The captured metadata defines the primary key and every provider column. Definitions are retained from that metadata; no currency conversion or unstated currency constant is introduced.

## Retained profile

Only the existing 2026q2 capture is used. FUND_REPORTED_INFO contains 14,416 rows, 47 columns and zero duplicate accessions. It names 12,944 distinct nonblank series; 729 rows have no series. All 42 numeric columns parse as finite exact decimals when populated. The widest measured integer part has 13 digits and the widest scale is 12. `DECIMAL(38,12)` preserves that scope with integer headroom; negative observations are retained, not clamped. Blank measurements stay null, not zero.

The archive includes `nport_metadata.json` and `nport_readme.htm`. These were read locally, so the requested additional SEC readme fetch is unnecessary and was not made. Provider metadata declares all 42 figures as NUMBER(36,12), and confirms accession as the filing primary key. Storage DECIMAL(38,12) preserves the provider's scale with two additional integer digits. The collateral indicator remains source text. No holdings member or new dataset was downloaded. This source additionally needs FUND_REPORTED_INFO alongside REGISTRANT and SUBMISSION for a future quarter.

Current licensed-identifier policy processes/stores full authorized values and masks user-facing outputs (data-profiling and security-master). That is distinct from acquisition permission: no new quarterly request is authorized here. Confirm the shared quarterly capture scope/method before declaring readiness; ticket 28's selective-member approach is relevant only if the approved acquisition scope actually excludes members. This financial report contains no CUSIP column.

The private per-column profile is `~/.local/share/edgartools/mdm/research/source-parity-08/financial-profile.json`.

## Implementation boundary

Use skills, configuration and existing generic workers. The financial report needs a separate Silver reading/target so that master attributes and report facts retain their own grain. Existing registration tests contain copied source/step lists; any required code change is a separate generic capability task, not an onboarding exception. Mapping Documents and recorded configuration data must be generated from the configured target, never hand-typed answers.

## Pending

The configured Silver target passes the scoped rules check. The generic registration-test fix is isolated in PR #2350, with 327 load-job checks passing. Source onboarding changes only configuration and generated records.

Mastering run `565a29cb-0d95-46ff-a6e5-40692347543f` loaded the real retained quarter after the registrant prerequisite. SQL reads 12,937 Fund records/masters and seven records held for `invalid_lei_checksum`, accounting for all 12,944 distinct series. The prerequisite stores 1,947 Companies. The seven refusals remain blocking under the existing contract; no matching-rule change or invalid-LEI bypass is made. Unchanged Master replay loads zero documents and skips one archive.

## Configured local proof

Silver run `35590416-1558-486e-b206-3a6f868323e5` loaded 14,416 report rows, including all 729 no-series reports. SQL values match independently decoded source values in all 605,472 numeric cells and 28,832 filing/report-date cells. Numeric results are Decimal values, with zero float coercion or value/date mismatch.

Configured links use the published identifier namespaces. The existing generic join renderer, driven by the actual new spec, resolves 13,679 reports to a Fund and all 14,416 to a Company. The 729 no-series reports have no Fund link by design. Eight reports for the seven refused series have unresolved Fund links; the generated `nport_fund_report_series_id_resolves` quality query fails its full-coverage requirement. Both uniqueness queries and Company coverage pass. Using the wrong Fund namespace resolves zero rows. No inclusion threshold is lowered and no invalid LEI is accepted.

Adding the Silver target changes source processing identity. The configured Master run `51190b0a-ebf7-4e23-a89f-93daef20a3a1` processes the archive under that identity; the distinct Fund master count remains 12,937, with seven refused records for that run. Replays of both configured targets then load zero documents and skip the one archive. Delivery publication counters are cumulative across processing identities, not distinct series counts.

The Mapping Document and target-step JSON record are generated from configuration. Only `sec.nport.fund/silver` is added to the target record; existing recorded targets are unchanged. All 101 target-shape checks and 84 exposure/schema checks pass. A scheduling-priority check identified a lane-order issue; the unmeasured financial step follows the existing higher-priority Silver step, and that check passes. The input-routing registration check is addressed by PR #2350.

The new table is declared in authorized sharing and the mirror record. The mirror is explicitly unverified until the hosted table is created and live mirroring is checked; no hosted mirror change has been made. Hosted execution/catalog and quarterly acquisition remain open. Doctor selects this worktree.


## Current-main refresh

Rebased onto main `89932be72` and rebuilt SourceContract. The scoped rules check and 214 affected source/mapping/target/exposure checks pass. Master and Silver replays select zero documents and skip the retained archive; this verifies replay, not a fresh re-extraction. The disposable store is stopped with its evidence retained.

The operator authorized documentation and listing requests only with: Allow documentation and listing requests. The SEC N-PORT dataset page states quarterly publication and lists ZIP links through 2026q3. No archive download or request-method probe was made. The current generic capture supports JSON listings, whereas this publication listing is HTML. Generic HTML-link listing support is provided by PR #2354; acquisition remains open. Documentation: https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets

Standards, Spec and GoF reviews found no remaining configuration issues. Requested Haiku/Sonnet reviewer models are unavailable; the inherited runtime performed the reviews. Open quality and operational gates keep this work in draft.

## Quarterly configuration

The generic HTML-listing capability is approved with the operator words: Implement the generic script capability. The configured XPath and filename pattern read all 28 quarterly publication links from the retained authorized listing, with 2026q3 as the latest and calendar-quarter end dates. The source inputs discover completed quarterly folders alongside the retained initial quarter. This config makes no request and starts no schedule. Archive acquisition still needs separately approved scope; this declaration describes complete ZIP downloads, so an acquisition scope excluding archive members requires the selective-member capability before execution.

The retained 2026q2 folder is the only completed N-PORT delivery on this machine. No quarterly-prefixed copy of that publication exists. The first proposed acquisition window starts 2026-07-01, after the retained quarter, and remains subject to approved archive scope. A first capture must name its starting date; no recurring schedule is configured.

After rebasing onto main c3c88cb99, all 542 affected load-job/source/mapping/target/exposure checks pass. The quarterly candidate XPath selects the stable dataset directory, so renamed publication files reach filename validation. This PR delivers locally qualified configuration; ticket 08 remains open for approved acquisition, Fund link quality and hosted verification.

Quarterly discovery is also declared on the registrant prerequisite: its job must consume the new quarter before Fund mastering. An invented completed delivery, written through the generic receipt producer, resolves into the registrant and both Fund targets; dependency order puts the registrant first. No provider bytes were requested for this check. The initial quarter remains a separate declared input.

All 328 load-job checks pass with the registrant quarterly input. Standards, Spec and GoF reviews accept the final prerequisite/configuration change.
