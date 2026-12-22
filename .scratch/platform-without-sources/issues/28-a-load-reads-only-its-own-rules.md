# A load reads only its own rules

Type: task
Status: resolved
Owner: claude

## Question

A load skips a file it has already read under the same rules (its processing identity). The identity held the whole rules folder of
the source and the whole engine catalog, so a change no load reads made every file load again. How does each target's identity hold
only what that target reads?

## Decisions (operator, 2026-12-22)

- "This is a bad design fix it"; "Run 7 wastes analysis and further trim and decouple. Source should read only its rules nothing
  more than required".
- Asked whether to carry the Change Journal's records to the new identities: "No fix the issue". Each target reads its files once
  more at its next load. 13F securities alone is about 16 hours or more on this Mac (an estimate from its last load: 8,904 documents
  in 17,889 s, 29,383 documents held).

## What was measured (the real rules, 122 targets, 2026-12-22, on this Mac)

| One change | Targets it moved | Now |
|---|---|---|
| A search weight no load reads | 122 of 122 | 0 |
| One full stop in one column's definition: Form ADV funds, N-CEN funds, N-CEN registrants | 38 of 38, 27 of 27, 25 of 25 | 0, 0, 0 |
| The two lookup settings removed | not measured | 0 |
| A new company source, ranked last | not measured | 0 |
| A pair setting (only the company kind pairs by name) | not measured | 7 |
| The CUSIP identifier type | 0: the identity did not hold it, so its change was skipped in silence | 7 |
| The reading rules of one Form ADV fund table's file | not measured | 1 of 38 |
| The load mode of one Form ADV fund table | not measured | 2 of 38 (its two files) |

## The seven wastes

| Coupling | Waste | Verdict |
|---|---|---|
| A target holds its source's whole folder, words included | Over-processing | Fixed here |
| Every target holds the whole engine catalog; a table that merges nothing holds it too | Over-processing | Fixed here |
| A new source moves every source of its kind, through the ranking and the issuers | Over-processing | Fixed here for a source ranked below |
| An identifier type is read and not held | Defects | Fixed here |
| The master lookup table (9.4 GB), built by every finish, read by no load or question | Over-production | Ticket 29; its two settings now move nothing |
| Rules files no target, product code or test names (GLEIF's XML and field files among them) | Inventory | Ticket 29 |
| `rules`, `mdm`, `mastering`, `workers` and `silver_writer` import each other both ways | Motion | Left: it reloads nothing, and splitting them moves code with no gain a user sees |
| `load_jobs.py`: 2,829 lines, 89 commits since 2026-11-20 | Motion | Left until its next change needs a part of it alone |
| The capture worker reads a variable named for one provider (`EDGAR_IDENTITY`) | Motion | Left until a second provider needs an identity |

## Parts

- [x] The identity is built from the target's own steps, contracts, Dataset Contract, landed tables, policy slice and the engine
  settings, pins and identifier types those name (`changed_files.rules_read`, `read_inputs`); a contract section or an engine setting
  no one has placed is refused or counts. `tests/contracts/test_a_target_is_identified_by_what_it_reads.py`, one case for each kind
  of rule in both directions; the old code moved 122, 38, 27 and 25 targets where 0 should (2026-12-22 11:37 ET)
- [x] The policy slice drops the kind's version label, the sources ranked below and the other issuers; the new
  `policy_slice` tests pass (2026-12-22 11:37 ET)
- [x] Each change in the table above counted on the real rules after the fix (2026-12-22 11:37 ET)
- [ ] ~~Rules files nothing reads are deleted~~ deferred to ticket 29: an unread file moves no
  identity, so it can follow
- [x] Learning → skill: change-journal, "Skipping and forcing": what the identity holds, built from the run's objects and never a
  folder, proved in both directions; data-platform, "Couple nothing that does not need it" (operator, 2026-12-22: "Update the skills to
  never couple when not need"); company-financials, ADR 0019 (2026-12-22 11:37 ET)
