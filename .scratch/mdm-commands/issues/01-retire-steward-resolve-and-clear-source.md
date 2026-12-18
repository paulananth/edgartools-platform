# Retire `mdm steward resolve` and `mdm clear-source`, and measure the rest of `mdm` against the seven wastes

Status: resolved
Priority: P2
Type: task
Blocked by: none

Operator, 2026-12-07: "Yes retire both, apply 7 wastes analysis to mdm commands."

## Why these two

- `steward resolve`: no caller outside its own code and tests. It closed a `conflicting_identifiers` review by hand. The
  Merge Stage now decides a record in review again when what its rules read changes (`mastering-revisions/03`), so the manual
  step is over-production and its reviews are motion for a steward.
- `clear-source`: no caller outside its own code and tests. It deleted a source's rows with the owner login (a hand delete beside
  the load). A source loaded under rules that no longer fit is loaded again: a rule change is a new processing identity.

## The seven wastes, for every `mdm` command (counts are the files that call it outside its own definition and tests)

| Command | Calls | Verdict | Waste named |
| --- | --- | --- | --- |
| `steward resolve` | 0 | retired | Over-production (a manual step the Stage now does); Defects (a hand decision that skipped the rules) |
| `clear-source` | 0 | retired | Over-production, and a hand delete with the owner login |
| `init` | 2 | keep | none: the store's one setup |
| `prepare-capture` | 1 (the load) | keep, internal | Transport: a CLI beside the load's own call; leave until a second caller shows |
| `build-lookups` | 2 | keep | Over-processing if built each load: only the context search reads the lookups, so the finish builds them only with `--lookups` |
| `check-connectivity` | 0 calls (a hint string and a runbook line) | retired | Over-production: `SELECT 1` and a migration count; the readiness gate (LOGINS, GUARDS, REFERENCE) says more, and the other stores name `init` as their check |
| `steward split` | 2 | keep | none: the one steward decision left (reverse a merge, with evidence) |

Also found dead beside them and removed: `Store.bind_record`, `Store.has_open_review`, `Store.waiting_record`, `steward.reached`,
`steward.apart_from`. `_acquire`, `claim_identifiers`, `lock_values`, `next_number` and `release_locks` are called inside `store.py`: they stay.

## Parts

- [x] Both commands, `mastering/clear.py`, `steward.resolve`, the three store methods and their tests are removed; the CLI, the docs, the skills and the rules comment name only what remains (2026-12-07 18:29 ET)
- [x] `check-connectivity` is retired with `_print_mdm_report`; the MDM store's check hint is `mdm init`, as RDM's and silver's are (2026-12-07 18:38 ET)
- [x] Learning → skill: `skills/data-operations/SKILL.md` ("A source loaded under rules that no longer fit it": load it again; no command clears a source) (2026-12-07 18:30 ET)

## Answer

`check-connectivity` is retired with `_print_mdm_report`; the MDM store's check hint is `mdm init`, as RDM's and silver's are. No command clears a source: `data-operations` says to load it again.
