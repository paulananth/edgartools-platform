# sec.ownership: meet the one-source standard

Type: task
Status: open
Blocked by:

## Question

What must `sec.ownership` still have to meet the one-source standard, and have it done end to end? Today it has: mastering, symbols, silver; fixed cohort folder only. Cadence: daily index (forms 3, 4, 5). Gap: No daily capture: a capture command for forms 3, 4 and 5 named by the daily index, then a daily inputs pattern.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded: MDM, RDM, silver, in the [onboarding log](../../onboarding/sec.ownership/onboarding-log.md) (2026-12-01 20:31 ET)
- [x] Daily capture: owner-approved November 30 delivery; 1,224 filing receipts matched the index and all three targets selected every filing (2026-12-01 20:31 ET)
- [x] Source inputs and provider metadata updated; existing registration covers all three targets. `rules check`, `rules sequence check`, and 652 affected tests passed (2026-12-01 20:31 ET)
- [x] Disposable PostgreSQL: 9 retained submissions loaded by each of mastering, security symbols and silver; unchanged silver rerun loaded 0 (2026-12-01 20:31 ET)
- [ ] ~~AWS: one-step load, mirror refresh and catalog readback~~ deferred by the operator (2026-12-02): the load is not run until rotated loader credentials are published
  - [x] Hosted Bronze has the November 30 delivery (1,224 filing receipts), both hosted silver specs matched, and both tables were replicating (2026-12-01 20:48 ET)
  - [x] Hosted run `aws-2026-12-02-ownership` (secret restored for it, operator: "run it") failed at 2026-12-02 22:31 ET in the ownership mastering merge: "Source native revision has contradictory publications" for the cohort delivery (revision 0, content changed since its earlier hosted load); the cohort now states `revision: 1` in `inputs.yaml`
  - [x] Hosted run `aws-2026-12-03-ownership-run` (2026-12-03 09:16 ET): readiness passed (38 specs, 45 silver tables, mirror exact); the cohort merge stopped with "contradictory publications" because the hosted store already holds the cohort's reporting-owner records at revision 1 (4,962) with other content. The cohort revision is raised to 2 (counted by revision with the reader login; an empty local store does not reproduce it). A new hosted run follows the image of the merged fix
  - [x] Second hosted run `aws-2026-12-03-ownership-3` (2026-12-03 09:43 ET): the cohort passed at revision 2; the daily delivery stopped: the store holds 368 reporting owners at the daily folder's own revision from the Dec 2 run, with other content. A pattern input's `revision:` is now a floor under each folder's own (`load_jobs.py`, test first: `test_a_patterns_revision_is_a_floor_under_each_folders_own`); the ownership daily floor is that revision plus one
  - [x] Cause of the daily failure (2026-12-03 11:26 ET), measured on the retained Nov 30 folder and on the failed local bundles: the index names one filing under its issuer and under each reporting owner, and the capture's `unique_by: [cik, accession]` wrote one copy per CIK (1,224 files for 599 filings; 589 filings twice, a few three to nine times). The copies carry equal prepared rows, but their provenance differs, so the same record from two copies at one revision is a contradiction when the copies fall in different bundles (210 keys across two bundles). The cohort's files are named by content, so it has no copies. Capture rule changed to `unique_by: [accession]` (test first: `test_a_filing_the_index_names_under_two_ciks_is_captured_once` failed on a second file under `cik=43`). The existing `daily-20261130` folder still holds the copies
  - [x] Operator (2026-12-03 11:38 ET): "A": load the cohort only for now. A captured folder is never edited or rewritten, so `daily-20261130` cannot be re-captured under its name; the ownership input leaves it out by name (`except:` on a pattern input, test first: `test_a_pattern_input_leaves_out_the_folders_it_names_as_an_exception`), and the days from December 1 are captured with the one-file-per-filing rule
  - [x] Hosted run `aws-2026-12-03-ownership-7` (2026-12-03 12:43 ET): started 2026-12-03 11:49 ET, SUCCEEDED 12:36 ET (47 min), image 91c081b0; every step done (the cohort's 5,356 documents in mastering, symbols and silver; the OpenFIGI, 13F and N-PORT key steps); the mirror refresh was dispatched and applies at its interval (no apply within its 15 minutes); the catalog read published the three ownership steps' status as Successful; the logins secret was scheduled for deletion again at 12:43 ET (deletion date 2026-12-03 12:43 ET)
  - [ ] ~~Restore the load logins for the qualifying run only, then verify the deletion schedule~~ deferred by the operator (2026-12-02): the secret stays scheduled for deletion until the load is authorised; verified 2026-12-02 (scheduled, no run active)
- [x] Learning → skill: [provider registry](../../../skills/data-operations/PROVIDERS.md) records that the index leads to full SGML submissions, not the quarterly dataset, and that the load reads the daily and cohort deliveries (2026-12-01 20:31 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
