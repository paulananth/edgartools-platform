# SEC ownership onboarding log

## Decisions

- **MDM:** retain the reporting-owner Person/Company contracts and issuer links by CIK. The separate security-symbol target matches existing Securities by issuer ticker; it does not create Securities.
- **RDM:** retain `sec-ownership-transaction-codes` version 1, pinned by the ownership readers. Daily capture does not change a code or pin.
- **Silver:** retain `insider_reporting_owner` and `insider_position` for filing owner rows and position lines, with source keys for joining to MDM. Both tables are declared in the managed mirror.

## Delivery

The SEC daily form index names complete filing submissions. Capture Forms 3, 4 and 5 and their `/A` amendments as SGML text under the existing `filing_artifact` bronze family. The key takes its CIK and accession from the archive path; the ownership reader takes the issuer CIK from the filing itself. Each complete daily delivery feeds the same three targets as the retained cohort.

Run `uv run --no-sync python scripts/ops/sec_daily_capture.py --source sec.ownership --plan --since YYYY-MM-DD` to see the first capture window without contacting the SEC. Once approved, omit `--plan`, set `EDGAR_IDENTITY` from the configured environment file, and bound the dates with `--until` or `--max-dates`. Each complete folder keeps the index and its revision; a missing indexed filing leaves the date open, while a valid index naming no ownership filings is a complete delivery that feeds no work.

Approved one local capture of the November 30, 2026 form index and its named Forms 3, 4 and 5 including amendments, at no more than nine requests per second. Capture began at 2026-12-01 20:26 ET and made 1,225 requests. Of 4,922 index rows, the 1,224 selected submissions all matched their receipt size and SHA-256 and their indexed form type. Counts: 71 Form 3, two 3/A, 1,117 Form 4, and 34 4/A. The index named no 5 or 5/A. All three load targets selected all 1,224 files.

## Local proof

Disposable PostgreSQL loaded nine real retained SGML files in each of `mastering`, `security_symbols` and `silver`. The sample contains two Form 3, two 3/A, two 4, two 4/A and one 5; there was no 5/A in the sample. The unchanged silver rerun loaded zero files. This proves the load path, not the completeness of a daily SEC delivery.

## Hosted proof

- The prior AWS load succeeded. The November 30 delivery is present in hosted Bronze: 1,227 objects, including 1,224 filing receipts. The hosted receipt manifest matches the verified local manifest byte for byte.
- Both hosted silver tables matched their specifications. The managed mirror matched its configured 26-table scope; both ownership tables were `REPLICATING`. OpenMetadata answered an authenticated read.
- [PR #2314](https://github.com/paulananth/edgartools-platform/pull/2314) merged after full CI. The [loader build](https://github.com/paulananth/edgartools-platform/actions/runs/46789289904) published `8968541723ca` to GHCR but skipped ECR: `ECR_PUSH_ROLE_ARN` is unset and the publishing role is absent. The operator chose workflow publishing rather than copying the image from GHCR (2026-12-01 20:48 ET).
- Resume when ECR has a loader image containing PR #2314. Deploy the image, run only `ownership-silver`, compare the loaded count with the verified delivery, and verify mirror refresh and pipeline status. The logins secret remains scheduled for deletion; no qualification execution or catalog publication started.
