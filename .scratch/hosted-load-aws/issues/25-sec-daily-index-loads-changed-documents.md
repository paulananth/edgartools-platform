# The SEC daily index selects the changed documents

Status: open
Type: feature

Operator, 2026-12-01: "there use to be a loader to download changed documents from sec can you check", then "yes, write up
what restoring it needs". The capture "starts wit sec company with edgar identity". This ticket says what restoring it needs;
nothing is built yet.

## What the removed loader did

Removed in #764 (commit `7f753322e`, "Remove the legacy code the enabled commands cannot reach"). Read at `7f753322e^`.

- `daily-incremental` took every business date since the last successful one (weekends and US federal holidays skipped) up
  to the latest date whose index is due (06:00 ET the next day), and for each date downloaded SEC's daily form index
  (`Archives/edgar/daily-index/<year>/QTR<n>/form.<yyyymmdd>.idx`), wrote it to bronze and kept a checkpoint per date.
- Each index line gave a form, company name, CIK, filing date and file name; the accession came from the file name.
- Only the CIKs in those lines had their submissions fetched again, then the listed filings' documents. Form 15 filers
  were marked deregistered.
- `catch-up-daily-form-index` filled missed dates; `load-daily-form-index-for-date` loaded one date.
- SEC requests went through one 9-a-second limiter and one platform-wide SEC fetch lease.
- An EventBridge rule, off by default, started it Monday to Saturday at 12:00 UTC.
- Its comments give a run of about 7 hours, later about 2 to 2.5 hours. Those are the removed code's notes, not measured here.

## What exists today

- `sources/sec.company/source.yaml` declares the `submissions` feed: `provider.capture` with `fetch: sec.conditional`, one
  unit per CIK file under `https://data.sec.gov/submissions/`. An unchanged file answers 304 against its earlier receipt.
- `edgar_warehouse/workers/provider_capture.py`: a frozen request per unit, 1 to 9 requests a second, the `provider:sec`
  lease, `EDGAR_IDENTITY` as the User-Agent, receipts and immutable writes to S3. Qualified offline only;
  `docs/configured-capture.md` names live SEC acquisition as Issue 20 L8 work.
- A load reads the folders its source's `inputs.yaml` names (`sec.company`: `sec.submissions.company/all-76230`), and the
  Change Journal skips a file with the same key, hash and processing identity.

## What restoring needs

1. **The day's index as a capture.** A feed for the daily index file. It is plain text: `provider.capture` keeps a `text`
   feed's bytes and reads nothing, so a configured reading of its lines (CIK and accession) is needed.
2. **The date window.** The first date not yet captured to the latest one due, weekends and federal holidays skipped, a date
   not yet due waits. Bookkeeping's run grain holds only a run's start and completion; the per-date record needs a home
   (a Change Journal receipt for each index file, keyed by its date, is one candidate).
3. **Changed companies only.** A frozen request for each CIK the index names, into a dated folder
   (`sec.submissions.company/daily-<date>`), conditional on its earlier receipt.
4. **The load finds the dated folders.** `load_jobs.py` `resolve_input` takes fixed folders by name. An `inputs.yaml` entry
   naming a folder pattern, listed in date order, each folder its own delivery (decided below).
5. **The capture on AWS.** A capture state before the load. The load task holds no provider identity, and the identity
   secret (`edgartools-prod-edgar-identity`) is scheduled for deletion: it is restored for a capture only and deleted again,
   as the daily-run runbook says.
6. **A schedule.** Loads start by hand today. A daily schedule is a new switch-on.
7. **Live qualification.** Issue 20 L8: a real capture of a few dates, with the operator's permission for those requests.
8. **Other sources.** Ownership and 13F filings take their accessions from the same index lines. GLEIF publishes its own
   24-hour Golden Copy deltas (CONTEXT.md, "GLEIF Daily Delta Refresh"); they are a separate capture.

## Decisions

Operator, 2026-12-01: "1. daily index, 2.keep it as is for now, 3.started by hand now in future want to schedue with zero
cost, 4. download folder must be aligned with current processing".

- **The daily index** selects the companies to fetch, not a conditional fetch of all 76,230.
- **The identity stays as it is**: the secret is restored for a capture only and its deletion scheduled again afterwards.
- **Started by hand.** A schedule comes later and must cost nothing of its own.
- **The download folder follows the current captures' layout** (`receipts.jsonl` and
  `bronze/submissions/sec/cik=<cik>/main/<yyyy>/<mm>/<dd>/CIK<cik>.json` under `sec.submissions.company/<delivery>/`),
  so the current load and Change Journal read it as they read today's captures. Gap 4 is kept as small as that allows.
- **One folder a day, found by a pattern** (operator, 2026-12-01, after a seven-wastes analysis: "Pattern"). A load reads one
  `receipts.jsonl` per folder (`edgar_warehouse/mdm/raw_capture.py:85`) and a receipts file is never replaced
  (`skills/data-operations/scripts/capture_receipts.py:10`, `:40`), so one folder that grows is refused. A new `inputs.yaml`
  line each day is a commit and a wait before every load. An `inputs.yaml` entry naming `sec.submissions.company/daily-*`,
  listed by `load_jobs.py` `resolve_input`, is one change made once. Its cost: each load lists past days again, the Change
  Journal skipping their files at one call each, and the daily folders accumulate; neither is measured yet.
- **GLEIF: the daily run takes the full golden copy** (operator, 2026-12-01: "GLEIF needs a decision. take the full
  file"). The GLEIF load reads `*lei2-golden-copy*` only, so the daily capture downloads the latest full JSON golden copy
  into a new publisher folder; the 24-hour delta is not captured. Its size from GLEIF's publication listing on 2026-12-01:
  1.08 GB, 3,512,566 records.
- **A capture command writes today's layout** (operator, 2026-12-01, "Command, today's layout"). `provider.capture` keeps
  each download as a `.capture.zip` with `{file, sha256}` receipts, and no company read takes a zip. A daily capture
  command writes the dated folder as `all-76230` is laid out, through the existing SEC request code
  (`provider_transport.fetch`: the EDGAR identity, at most 9 requests a second). The load is unchanged. Its cost: a second
  capture path beside `provider.capture`.

## Test by hand: a few downloads in the decided layout

Operator, 2026-12-01: "test it by downloading a few diffrant sources": the permission for these provider requests. Cap:
one SEC daily form index, at most 10 SEC submissions files and the SEC ticker catalog, and one GLEIF delta file only if the
repo names its address. Written to a local folder, never to the bronze bucket; `edgar-warehouse load --plan` then reads it.
Operator, mid-test: "check openfigi too": one OpenFIGI mapping request added.

Sent: 12 SEC requests (the 2026-11-30 form index, the ticker catalog, 10 company submissions), 2 GLEIF requests (the
publication listing, one 24-hour LEI delta) and 1 OpenFIGI request. Each folder was written in its source's current layout
and planned against the hosted store, read only:

| Source | Folder | Plan |
|---|---|---|
| SEC company | `sec.submissions.company/daily-20261130`, `all-76230` layout, 11 files | 11 documents, 1 bundle, not blocked |
| GLEIF | `gleif/daily-20261201-0800`, publisher layout, the 5.3 MB delta of 15,076 records | **0 documents**: the delta's name does not match `files: '*lei2-golden-copy*'` |
| OpenFIGI | `openfigi/daily-registration-tickers-20261201`, 54 tickers in 1 request | 2 documents, 1 bundle, not blocked |

- The day's index named 4,922 filings by 2,376 companies; 1,937 are in `all-76230` and 439 are not. At 9 a second that is
  about 4.4 minutes of submissions requests, against about 2.4 hours for all 76,230 (estimates from the limit).
- A GLEIF delta loads nothing today and reads like "nothing new": the GLEIF load takes the full golden copy only.
- OpenFIGI's dated folders each carry a `revision` and a `ticker_file_date`; the pattern must give each daily folder both.
- All 13 files the SEC and OpenFIGI plans name are new keys, so the plans do not show the Change Journal skipping a file.

## Checklist
- [x] Decide: the daily index, or a conditional fetch of every company: the daily index (operator's words above) (2026-12-01 06:38 ET)
- [x] Decide: where the EDGAR identity is held for an AWS capture: as it is, restored per capture (operator) (2026-12-01 06:38 ET)
- [x] Decide: a daily schedule, or started by hand: by hand now (operator) (2026-12-01 06:38 ET)
- [x] Decide: the download folder: the current captures' layout (operator) (2026-12-01 06:38 ET)
- [x] Decide: how the load finds the daily folders: a pattern in `inputs.yaml` (operator, seven-wastes analysis) (2026-12-01 06:42 ET)
- [ ] A schedule with no cost of its own (operator: later)
- [ ] Measure what listing past days costs a load, and a rule for how long daily folders are kept
- [x] Test by hand: SEC company and OpenFIGI daily folders in today's layout plan unchanged; GLEIF's delta plans 0 documents
  (15 provider requests, `load --plan` on the hosted store, table above) (2026-12-01 06:48 ET)
- [x] Decide: GLEIF reads a 24-hour delta, or the daily run takes the full golden copy: the full golden copy (operator) (2026-12-01 06:55 ET)
- [x] Decide: `provider.capture` as built, or a command writing today's layout: the command (operator) (2026-12-01 07:28 ET)
- [x] GLEIF's full golden copy captured into a new dated publisher folder, and the load finds it: `scripts/ops/gleif_daily_capture.py` writes `gleif/daily-<yyyymmdd-hhmm>`, the `gleif` step takes `[publisher, daily]`, the newest daily folder alone (offline tests, no live request; test_gleif_daily_capture.py) (2026-12-01 08:04 ET)
- [x] The pattern gives each daily folder its revision and its facts (OpenFIGI `revision`, `ticker_file_date`): each folder's `delivery.json`, over the entry's facts (test_load_jobs.py, pattern tests) (2026-12-01 08:04 ET)
- [x] The daily index captured, and a configured reading of its lines: the command reads its lines (form, CIK), as the capture-command decision gives, and keeps the index in the folder beside the receipts (offline tests, no live request) (2026-12-01 08:04 ET)
- [x] The date window and its per-date record: business dates with no complete daily folder, from the first captured to the latest due; the complete folder is the per-date record (test_sec_daily_capture.py, invented dates) (2026-12-01 08:04 ET)
- [x] Changed companies captured into a dated folder: `scripts/ops/sec_daily_capture.py` (offline tests, no live request) (2026-12-01 08:04 ET)
- [x] The load reads dated folders: `folders:` in `inputs.yaml`, listed on this disk or in S3; `load_jobs.py --list` showed two invented complete daily folders after `all-76230` and left out one without receipts (2026-12-01 08:04 ET)
- [ ] The capture runs on AWS before the load
- [x] Live qualification on one real date, with the operator's permission ("Only for 1 day to AwS", 2026-12-01 ~12:45 ET): SEC 2026-11-30 (2,376 companies, 2,378 requests, none missing) and GLEIF's 16:00 UTC full file (2 requests), captured from this Mac into the bronze bucket; 41 dates (2026-09-29 to 2026-11-27) are not captured (2026-12-01 16:32 ET)
- [x] The daily-run runbook's capture step names the commands (docs/runbooks/edgar-intelligence/daily-run.md) (2026-12-01 08:04 ET)
- [x] Decide: each daily folder's revision: the capture's start (UTC, to the second) then the date's place in the run, the scale a forced load's revision is on, so a folder captured after a forced load ranks above it in the merge (test_sec_daily_capture.py, through current_claims); one revision with other records is refused as a contradictory publication (2026-12-01 08:15 ET)
- [x] A forced revision's place has five digits: past 999 deliveries a fourth made an earlier forced load rank above a later one (test_load_jobs.py) (2026-12-01 08:04 ET)
- [x] `sec.ipo` and `sec.submissions.person` (the only other readers of `all-76230`) take the daily folders too: a `daily` entry in each `inputs.yaml`; `load_jobs.py --plan` on the bucket names the 2,377 files of 2026-11-30 in 5 bundles for each of person, ipo and company, not blocked (test_each_load_of_the_company_submissions_takes_each_complete_daily_folder_after_its_own failed first for person and ipo: no second delivery) (2026-12-01 16:40 ET)
- [ ] A capture on AWS: the commands hold no `provider:sec` lease, so two SEC captures at once could pass 9 a second
- [x] Review (Standards, Spec, GoF on `risky-reviewer`): GoF no findings; fixed with a test that failed first: an answer that is not wholly an index completed its date; a date skipped by a 404 was never asked again; `--max-dates` below one; a GLEIF file over the load's limit was captured; a `root` on a pattern input was accepted; a pattern folder with no `delivery.json` was accepted; a revision above BIGINT was accepted; every past GLEIF golden copy was prepared again on each load (`newest: true`); the publish copied receipts with the files they name (19 tests failed first, 401 passed in the five files) (2026-12-01 08:34 ET)
- [x] The load's AWS task role may list the captures prefix and the exporter reads the same captures folder (`infra/terraform/load-machine/main.tf`; `terraform fmt -check`; not planned or applied) (2026-12-01 08:34 ET)
- [ ] ~~GLEIF's full golden copy is over the load's limit (1,155,346,435 bytes listed against 1,073,741,824)~~ moved to 27: no file is refused for its size (operator, 2026-12-01)
- [x] Apply the load machine's Terraform and deploy an image holding this change: image 845e06f9 published with `publish_image.py` (the build skips ECR without `ECR_PUSH_ROLE_ARN`), plan read (1 added, 3 changed, 1 destroyed: the task definition, the task role's list permission, the run role and state machine that follow it), applied 13:11 ET (2026-12-01 16:32 ET)
- [ ] A daily folder's records carry the step's `capture_run` and `catalog_run` facts (the first capture's run ids), not their own
- [ ] A company whose submissions file answers 404 is counted and not asked again
- [ ] Two captures of one folder at once can write over each other's files before one writes the receipts: one at a time by hand
- [ ] Whether the SEC answers a missing daily index 403 rather than 404 (a 403 stops the run)
- [x] Decide: the first run's catch-up from 2026-09-29: one folder a date, as built (operator, 2026-12-01: "Let's stick to standard we are still fixing daily run “one folder per day”"); `sec_daily_capture.py --plan --since 2026-09-29` on the bronze captures names 42 dates, 2026-09-29 to 2026-11-30 (2026-12-01 12:37 ET)
- [ ] The S3 stand-in in tests follows botocore's S3 model, with no recorded response behind its paging and refusals
- [x] A real daily folder loaded on a disposable store, no provider request: the hand test's `daily-20261130` folder (10 companies, 11 files) after the same 8 companies from `all-76230`, through `edgar-warehouse load` with the load jobs' arguments: 9 then 11 documents loaded, both folders loaded again: 0 documents. MDM then held 9 companies, 8 with a record from each folder, 1 from the daily folder alone; 1 new filer was set aside by the classification rule. GLEIF was not loaded, and which values the merge chose was not read from this store (the unit test covers ranking) (2026-12-01 08:40 ET)
- [x] The first daily load on AWS, one day: execution `aws-2026-12-01`, 13:28 to 16:21 ET (2 h 53 min), SUCCEEDED. `company` loaded 2,381 documents in 2 deliveries and the other sources loaded 0 (`person`, `ipo` and the rest skipped 76,230 files by the Change Journal); `gleif-pairs` 1 document; `gleif` 2 documents in 2 deliveries (September's publisher folder again, then the 16:00 UTC copy: preparation about 20 min each, the merge of the second 3:15 to 4:04 PM at about 128,000 rows a minute, peak 4.0 GB); finish 15.8 min against a bound of 6 min without lookups; catalog published for the run; the logins secret scheduled for deletion again (2026-12-01 16:32 ET)
- [ ] Capturing from this Mac is slow: SEC 2026-11-30 took 15 min (2,378 requests plus 2,377 uploads one at a time) against about 4.4 min of requests at 9 a second. 41 more dates would take about 10 hours (estimate)
- [ ] Prove an unchanged rerun on AWS: the daily folder's files skipped by the Change Journal (only the local proof exists)
- [ ] `finish` took 15.8 min against its 6 min bound without lookups: find what the bound should be
- [ ] Ownership and 13F daily captures: the daily index filtered to Forms 3, 4, 5 and 13F-HR names the filings, and each filing's directory lists its documents (the research note, A1 and A2); no command fetches them yet
- [x] Learning → skill: data-operations SKILL.md "Where retained files are": folders by pattern, a daily folder's own revision, and why a capture command approves its own URLs; testing SKILL.md: scripts and delegated agents run with AWS pointed at nothing (2026-12-01 08:04 ET)
