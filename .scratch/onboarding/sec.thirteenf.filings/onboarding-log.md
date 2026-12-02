# SEC 13F filing metadata onboarding

## Decisions

- **MDM:** none for this source. A filing is a transaction; its manager joins the Company master by the retained CIK. Company mastering remains the Company source's duty.
- **RDM:** no new code set or reference pin. Form is retained as filed; this target declares no RDM dependency.
- **Silver:** retain `thirteenf_filing`, keyed by accession number and manager CIK, with form, filing date, report date, acceptance time and primary document. The managed mirror already declares this table. No holdings or CUSIP acquisition is part of this source.

## Retained evidence

The retained manager capture has 10 receipted submissions documents. An independent JSON count finds 168 selected recent filings: 160 reports and eight amendments. Six documents reference 22 older pages. Those references do not prove those pages were captured, and the configured reader reads only `filings.recent`.

The Company source captures submissions for every filer named by each daily index. Its daily folders can supply this metadata source without a second provider request. The retained full submissions delivery can expand the initial population beyond the manager cohort. A daily pattern is configuration, not evidence of an available local delivery: this machine currently holds no completed daily Company folder.

## Scope decision

The operator selected: "Recent filings and daily updates; track older history separately". Initial inputs read the full retained submissions delivery, then every completed daily Company delivery. Older-page coverage is tracked in [the history ticket](../../source-parity/issues/25-sec-thirteenf-filing-history.md). No provider request has been made. Quarterly holdings downloads are unnecessary for this metadata contract; the source acquires no holdings or CUSIP files.

The operator requires "only skills and config generic scripts allowed". This change uses the existing capture, reader and load implementations. The existing generic daily-input test has another configured step as a parameter; no runtime script or production code is changed.

## Checklist evidence

All ten retained documents match their receipt sizes and SHA-256 hashes. The configured reader's accession, form and manager keys match an independent JSON enumeration of all 168 selected rows.

Disposable PostgreSQL load `e6d15cf3-da5e-4b25-b147-218ae0067438` completed: ten documents, 168 Silver rows (160 reports, eight amendments). SQL readback agrees with the independent count. Unchanged replay loaded zero documents and skipped all ten. The six-store disposable environment is stopped; its volume and private evidence remain available.

The daily-input regression failed before configuration changed: expected the completed daily folder, received an empty list. It passes with the input pattern. Scoped source, sequence and Mapping Document checks pass. The CLI expects `--root <worktree>/rules`; passing the worktree itself refuses the missing adjacent sources folder.

Private reader, SQL and load evidence: `~/.local/share/edgartools/mdm/research/source-parity-05/`. The retained-cohort sample proves the recent-reader path; configured initial/daily coverage is checked below. Older history is outside this ticket's agreed scope.

## Configured-input proof

The initial Company delivery sample selects three real files from the first 19 receipts: reports, amendments and no selected 13F rows. Original bytes are read through private symlinks, with no copy. Independent JSON enumeration gives 140 filing rows. Load `9e8567a8-7f3a-44d0-a3c6-4ff781914514` completed for all three documents.

The hosted November 30 Company daily delivery has 2,377 receipts. Its retained index has 4,922 filing rows, including 15 13F filings from nine managers. All nine captured manager documents match their receipt sizes/hashes. The configured reader returns all 15 indexed filing keys, with zero missing, among 361 recent filing rows. Only the nine relevant documents (77,258 bytes) were copied into the empty private proof folder, after checking the destination. Load `51a645e7-0ab3-41da-bb8c-079c1f1838b9` completed for those nine documents.

Across the retained cohort, baseline sample and daily sample, independent enumeration gives 168 + 140 + 361 = 669 distinct accession/CIK/form tuples. SQL reads exactly those 669 tuples, with zero missing and zero unexpected. Unchanged initial/daily replays load zero documents and skip three/nine respectively. The disposable store is stopped. These are samples of the configured deliveries, not a claim of all-baseline or all-history completeness. The daily index reconciliation covers every selected 13F filing for that date.

Affected existing tests: 598 passed. Parallel Standards, Spec and GoF reviews use the available runtime; requested Haiku is unavailable. Review identified that the original cohort alone did not exercise the configured inputs; the baseline and daily proofs above resolve that finding. The existing generic configuration tests retain a matching expected initial folder and add this step to shared daily-delivery coverage; there is no new runtime code or source-specific script.

## Hosted qualification pending

AWS has no running load at preflight. The newest ECR image is the deployed runtime; the repository has no ECR push-role variable, so the image workflow alone does not publish new configuration to ECR. Hosted execution and catalog evidence remain pending until this configuration is merged and its built image is published through the existing operations procedure.
