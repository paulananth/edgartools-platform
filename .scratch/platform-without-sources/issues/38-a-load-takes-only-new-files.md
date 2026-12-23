# A load takes only new files

Type: task
Status: open
Owner: claude

## Question

Operator, 2026-12-22, asked whether files loaded under unchanged rules should be read again after the fingerprint's own make-up
changed: "skip and load only the new files 7 wastes analysis if design doesnt support". How does a load skip every file it has loaded?

## Decisions

- **Seven wastes:** reading a loaded file again is over-processing. The next load would read about 470K file and step pairs it holds
  already, against about 750K new ones (counted 2026-12-22 on the hosted journal and this Mac's captures).
- **A file is skipped when the same source and target processed it with the same key and content, under whatever rules.** Each
  record still names its rules' fingerprint. This replaces ticket 20's one full reread.
- **A changed rule reaches loaded files by a forced load of the subpipelines its ticket names.** `--force` serves this, so there is
  no new option.
- GoF consult: leave it. One function that selects, one lookup in each store; no pattern.

## Parts

- [x] The loader's selection asks under every identity of its own target (2026-12-22 18:38 ET): `test_a_load_takes_only_new_files.py`; before the
  change `test_a_file_loaded_under_earlier_rules_is_skipped_and_a_new_one_is_taken` had no function to call: a changed identity took every file
- [x] The journal's and Bookkeeping's lookups on PostgreSQL and MySQL (2026-12-22 18:38 ET): 21 and 20 store tests pass
- [x] A fingerprint names one target (2026-12-22 18:38 ET): all 438 on the hosted store do, each with its run held
- [x] The real selection, read only, on the hosted store (2026-12-22 18:38 ET): 52 loaded 13F files give 0 to load, 512 filings give 1, 512 insider
  filings never loaded by that target give 512, in 2 to 3 s a bundle
- [x] The rule stated in CLAUDE.md, CONTEXT.md and each skill that held the earlier one (2026-12-22 18:38 ET)
- [x] Reviews (`reviewer`, three axes) answered (2026-12-22 18:41 ET): GoF leave it; Standards: nine more passages corrected (README, docs, four skills); Spec:
  a run's id is written one way on every store; the fingerprint does not name its target,
  so a test holds that no two targets of a source take the same steps (125 configured targets, none do); a fingerprint whose run is not held loads again
- [x] `ncen-adviser` and `ncen-fund-adviser-silver`, the two the operator agreed to force, are loaded again (2026-12-23 06:28 ET): run
  `local-20261223-ncen`, 4 documents each, `chain done`, mirror applied
- [ ] The subpipelines whose rules changed since the last hosted load are listed with the time a forced load of them takes, and the
  operator names which to force
  - [ ] `ncen-adviser` and `ncen-fund-adviser-silver` forced after the main load: CRD numbers without leading zeros, 8 files, under 30 minutes
    (estimated); operator, 2026-12-22: "agreed"
  - [ ] `adv-mastering`: the LEI and name rule, about 24 minutes (estimated); to be put to the operator
- [x] Learning → skill (2026-12-22 18:38 ET): change-journal, "Skipping and forcing"; mdm-engineering REFINING-RULES
