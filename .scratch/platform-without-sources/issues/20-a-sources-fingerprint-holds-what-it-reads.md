# A source's fingerprint holds only what it reads

Type: task
Status: open
Blocked by: 18

## Question

A source's processing identity holds every shared section of the merge policy (its name, `lists`, `reference_pins`,
`relationships`, `required_consumers`), so a change one source never reads reprocesses every source. How does each
source's identity hold only what it reads, and how does a change that cannot change output avoid a full reread?

## Decisions

- **The policy has no name** (operator, 2026-12-13: "decouple policy name and rules"): nothing read
  `version: sec-company-local-v2`.
- **A fingerprint holds only what its source reads; a change proved equal on a sample is not reread** (operator,
  2026-12-13: "is there a way to not run the whole re-process just need a few to validate unless the rule again is
  included in other fingerprints that is also a bad design"; "yes").

## Parts

- [ ] The policy's name removed (#2638, folded in here)
- [ ] The slice holds a source's own kinds, rules and contracts only; each reference pin it reads joins its identity as
  a shared input; `required_consumers` and the top-level `lists` leave it. Evidence: change each shared section alone
  and count which sources' identities move, before and after
- [ ] Links rebuild only when what links read changes (the relationship types and their pin), not on any policy change
- [ ] Lifting a quarantine is not refused by a policy change the quarantined record does not read (`check_lifts`)
- [ ] The slice's test fixtures name no provider (from ticket 19)
- [ ] The step names `normalize_text@edgar-conformed-v1` and `normalize_text@sec-legal-form-kept-v1` name no provider,
  with the one identity move (from ticket 19)
- [ ] The place-tag quality fix takes the places it accepts as its rule's argument, not US subdivisions in code (from
  ticket 19)
- [ ] The merge stage's batch identity holds the source's slice, not the whole policy's digest
  (`mastering_merge._identity`), so another source's rule change merges no batch again
- [ ] A change proved equal on a sample carries the Change Journal's receipts to the new identity, once the journal's
  boundary allows it; the sample follows refining-rules' delta method, and the carry records the run that proved it
- [ ] Learning → skill
