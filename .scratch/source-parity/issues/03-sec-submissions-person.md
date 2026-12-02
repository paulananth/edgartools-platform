# sec.submissions.person: meet the one-source standard

Type: task
Status: in progress
Blocked by:

## Question

What must `sec.submissions.person` still have to meet the one-source standard, and have it done end to end? Today it has: mastering; daily folders. Cadence: as sec.company. Gap: Same files as sec.company read for people; decide silver and RDM needs, else close with the decision.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in the source onboarding log: existing Person MDM; no new RDM; Silver none because this feed supplies identity/classification evidence (configuration and Person projection reviewed; 2026-12-01 20:26 ET)
- [x] No separate capture needed: existing submissions receipts and Company-shared daily input pattern checked; no provider requests (2026-12-01 20:26 ET)
- [x] Existing source, registration points and Mapping Document checked; no configuration edits needed; scoped rules/sequence/mapdoc checks and 538 existing tests pass (2026-12-01 20:26 ET)
- [x] Disposable-store proof: 12 real files, 4 records/masters, 8 reasoned classification set-asides; links succeed after standard Silver setup; replay loads 0 and skips 12 (private reports and store counts checked; 2026-12-01 20:26 ET)
- [ ] AWS: image, silver tables, mirror, a one-step load, catalog read back; logins secret scheduled for deletion again
- [x] Learning → skill: none; existing INSTALL-SOURCE, proof selection, Silver setup and replay guidance cover the path (2026-12-01 20:26 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
