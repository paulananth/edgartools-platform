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
- [x] Silver tables for the fund's Schedule D facts: 19 tables from 36 members (IA and ERA); drafter `draft_csv_tables.py` writes reader and spec from the header row; 17 names approved by the operator; registered (source, load jobs, mirror list, step oracle); disposable load of all 36 targets done, silver rows equal file rows for all 19 tables (0 mismatches), repeat load loads 0 documents (2026-12-02 21:03 ET)
- [x] Engine gap: `text` ignored `path_mode`, so headers with a dot at the end failed; `path_mode: member` now reads the exact header. Test `a_literal_header_ending_in_a_full_stop_is_read_as_the_whole_header` failed before the fix with the empty-segment path refusal; 4 targets had failed on it (2026-12-02 21:03 ET)
- [x] Key collision: IA and ERA members number rows from 1 each, so one key (filing, row) lost rows silently (66 in one table); `adviser_class` is in the key of every two-member table; found by comparing silver counts with file counts (2026-12-02 21:03 ET)
- [ ] Meaning of the placeholder names `fund_adviser_listed_17b` and `fund_adviser_listed_18b` to confirm with the operator (the files name them only by their form item)
- [ ] Hosted run of the 36 new targets: image (engine changed), silver tables, mirror, catalog read back; logins secret restored for the run only, scheduled for deletion again
- [ ] Learning → skill: TARGETS.md header-row drafting paragraph and READING.md `path_mode: member` for `text`
