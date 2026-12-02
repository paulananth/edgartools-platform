# iapd.adv.fund: meet the one-source standard

Type: task
Status: open
Blocked by:

## Question

What must `iapd.adv.fund` still have to meet the one-source standard, and have it done end to end? Today it has: mastering and advisers; no silver; two monthly files. Cadence: monthly bulk file. Gap: No silver detail for the private fund tables: decide silver; monthly capture shared with iapd.adv.

Work it with the skill alone (data-onboarding, then data-operations INSTALL-SOURCE "Everything one new source needs"). Record the three decisions (MDM, RDM, silver) in the onboarding log first.

## Checklist

- [x] Three decisions recorded in `.scratch/onboarding/iapd.adv/capture-log.md` (2026-12-02 11:52 ET)
- [x] Capture: a `listing` capture file (`sources/iapd.adv/capture.yaml`) reads the provider's monthly listing automatically; real month captured with 2 requests (2026-12-02 11:52 ET)
- [x] Generic capture gained a listing trigger (50 unit tests incl. invented listings); monthly inputs line added to both sources; `rules check` ok; 419 related tests pass (2026-12-02 11:52 ET)
- [x] Shared monthly files with iapd.adv; proof in ticket 17 (2026-12-02 11:52 ET)
- [ ] AWS: image, silver tables, mirror, a one-step load, catalog read back; logins secret scheduled for deletion again
- [x] Learning → skill: data-onboarding LOAD.md, the `listing` capture (2026-12-02 11:52 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. Shared files (`rules/source-sequence.yaml`, `rules/load-jobs.yaml`, `sources/managed-mirror.yaml`, `tests/unit/load_target_steps.json`) take one line per source: rebase onto main before pushing and keep both sides. Two AWS loads at once need the operator's word; hold the hosted part until the machine is free.
- [ ] Schedule: nothing runs the monthly capture on its own yet (the capture finds the files by itself; the trigger is the operator's decision)
- [ ] Silver tables for the fund's Schedule D facts (private fund identity, assets, investor counts and every other column of the fund tables in the monthly file): a source is completely mastered and stored; reader, spec, registration, disposable load, hosted run
