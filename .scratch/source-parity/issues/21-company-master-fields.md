# The company master keeps EIN, phone, former names, filer category and entity type

Type: task
Status: open
Blocked by:

## Question

The submissions files carry five company facts the master lacks (counts in `.scratch/onboarding/sec.company/onboarding-log.md`). Add them to the company kind: EIN as a lookup identifier namespace (never a join), the others as master fields, with their quality checks and Mapping Document. A change to a merge rule and kind: ask before coding.

## Checklist

- [x] Master fields entity_type, category, ein and phone written (EIN a lookup field, not a join identifier); landing version bumped; `rules check` passes; the 12 recorded mapper answers changed once and seen to fail first (2026-12-01 20:32 ET)
- [ ] ~~Former names~~ deferred to its own ticket: a list of name and date ranges needs a shape decision
- [x] Real files read through the company reader: of 1,000 files, phone on 714 and EIN on 703, equal to the files' own counts (2026-12-01 20:32 ET)
- [ ] One disposable-store load and the hosted run: not done
- [ ] Learning → skill: none, or the line changed
