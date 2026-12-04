# sec.ncen.registrant: meet the one-source standard

Type: task
Status: resolved
Blocked by:

## Question

What must `sec.ncen.registrant` still have to meet the one-source standard, and have it done end to end? Today it has: mastering only; four quarters. Cadence: quarterly data set. Gap: No silver detail: decide silver and a quarterly capture.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in the [onboarding log](../../onboarding/sec.ncen/onboarding-log.md): the registrant is a Company (built), no new code set, 15 silver tables named `ncen_registrant_<term>`; persons deferred to ticket 39 (2026-12-03 18:00 ET)
- [x] Capture: none needed for this ticket. The four quarters are retained and loaded; a capture of each new quarter is a provider request that needs the operator's permission first (the capture schedule is ticket 33) (2026-12-03 18:00 ET)
- [x] Source files, registration points and tests updated: 15 readers and specs, 15 targets, 15 load steps, the exposure list and the mirror record; `rules check` passes; 634 tests of the lists, load jobs, one-shape, skills and architecture pass, and the exposure and mirror tests (2026-12-03 18:00 ET)
- [x] One disposable-store load proved on the four retained quarters: every table's silver rows equal its files' total (15 of 15; the CIK is text, the signature and named individuals `personal`; e.g. 3,371 filings, 24,150 directors), an unchanged rerun loads nothing twice; found and fixed a type measured on one quarter, a table left out of a quarter (`read.optional`) (2026-12-03 18:00 ET)
- [x] AWS (2026-12-03 19:12 ET): image 7e5708eb in ECR and deployed; the 15 specs registered on the hosted store; the mirror add-only (46 to 61 tables, all REPLICATING, read back exact); one hosted load `aws-2026-12-03-ncen-registrant`, 18:36 to 19:03 ET (27 min), 15 steps done, 4 deliveries each; every table's hosted rows equal the four quarters' files' total (15 of 15); all 2,740 distinct registrant CIKs find a Company master identifier; the catalog plan published (a Pipeline for each new target) and 15 statuses confirmed as Successful; the logins secret scheduled for deletion at 19:12 ET (deletion date 2027-01-02)
- [x] Learning → skill: data-onboarding TARGETS (KISS and the seven wastes; short business-friendly names the agent picks), data-profiling PERIODIC-AND-PEOPLE (every delivery; people tables), data-platform READING (`read.optional`); PRs 2385, 2386, 2387 and 2388 (2026-12-03 18:00 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
