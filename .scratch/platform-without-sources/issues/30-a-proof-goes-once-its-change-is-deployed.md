# A proof goes once its change is deployed

Type: task
Status: resolved
Owner: claude
Blocked by: 29

## Question

Which proofs does the repository keep after their change is deployed, and what does each cost?

## Decisions

- A proof is a build artifact, discarded once its change is deployed (operator, 2026-12-22: "Proof is a build artifact once deployed
  proofs can be discarded apply 7 waste analysis").

## The seven wastes, measured on the repository

| Waste | Found | Done |
|---|---|---|
| Inventory | Saved samples, answers and scripts of the company matching research: 128 files, 456,000 lines, 21 MB, in every checkout | Deleted; each ticket keeps its result, git keeps the files |
| Over-production | A GLEIF publication proof (`attest_publication`), its publication file and eight readings that no load calls | Deleted |
| Over-processing | Eight qualification scripts and the tests of those scripts, run on every push | Deleted |
| Defects | A search for a file's name said the eight readings were unread; the code builds their names, and 44 tests failed | Every engine test run before the push |
| Motion | Three skill passages and one guide that teach a proof nobody runs | Deleted |
| Waiting, transport | None found | |

## Parts

- [x] The proof code, its files, its scripts and their tests removed. No product code but the proof itself called it (callers searched).
  870 engine tests and 978 architecture, contract and reading tests pass (2026-12-22 12:36 ET)
- [x] The live readings have a test each: Level 1's every record and position, and `parent-links`, which had none, keeps only the
  records that state a parent; the field projection is read from the Dataset Contract itself (2026-12-22 12:36 ET)
- [x] From the review: the reader's whole-archive mode, used by the proof only, removed; the damaged and encrypted ZIP cases test the
  reader the load uses (without its guard the encrypted case fails); two skill passages naming deleted files removed (2026-12-22 12:45 ET)
- [x] No file is read again: none of the 122 targets' identities moves (2026-12-22 12:36 ET)
- [x] The saved proof output of the matching research removed; the tickets' Markdown stays (2026-12-22 12:36 ET)
- [ ] ~~The `attestation` section of the two live GLEIF readings, which nothing reads~~ deferred to the next change of those readings: it
  is in their identity, so taking it out alone would load GLEIF again (about 6 h)
- [x] Learning → skill: testing, "A proof is a build artifact" (2026-12-22 12:36 ET)
