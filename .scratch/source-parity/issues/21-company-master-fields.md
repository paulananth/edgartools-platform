# The company master keeps EIN, phone, former names, filer category and entity type

Type: task
Status: open
Blocked by:

## Question

The submissions files carry five company facts the master lacks (counts in `.scratch/onboarding/sec.company/onboarding-log.md`). Add them to the company kind: EIN as a lookup identifier namespace (never a join), the others as master fields, with their quality checks and Mapping Document. A change to a merge rule and kind: ask before coding.

## Checklist

- [ ] Kind fields and EIN namespace written; `rules check` passes
- [ ] One disposable-store load on real files; counts only
- [ ] Learning → skill: none, or the line changed
