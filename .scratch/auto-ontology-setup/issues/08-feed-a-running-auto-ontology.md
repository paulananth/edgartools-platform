# 08. One command feeds a running AutoOntology the approved definitions

Status: open

The review of the semantic model found the generated definitions in place of the rules' own: 0 of 83 Certified Silver tables and
0 of their 973 defined columns matched, and some were wrong. The operator chose to feed them, then "update this to a skill"
with a token that expires in 7 days (2026-12-19).

- [x] `catalog-feed-apply.py` saves a backup, writes each description as its own edit, reads back, and after any failure sends the whole run again; `restore` puts a backup's descriptions back. 9 tests in `test_autoontology_feed_apply.py` over a stand-in HTTP server that answers as the probed release does (2026-12-19 13:41 ET)
- [x] `token` saves an API token (7 days by default) in an owner-only file, its password typed at a hidden prompt: run against the throwaway stack, the file's mode was 0600 (2026-12-19 13:41 ET)
- [x] Proof on a throwaway stack (v1.4.0 images, today's model without its sample values, stand-in embeddings): the feed made 1,056 table and column edits and 1,036 term and attribute edits in 128 s, 0 failed, 0 different when read back; a second feed edited nothing (5 s); the restore put all 2,092 back (128 s). Stand-in embeddings prove the writes, not that answers improve (2026-12-19 13:41 ET)
- [x] The seven findings on PR 2859: a backup has its own name and is never written over; the pending file is replaced whole; a redirect is refused, so the token stays with its address; a Certified table that is not imported fails the run; `feed --all` sends our definitions again, for an index failure only AutoOntology's log shows; the skill states the exact scope and the marks an edit leaves. 6 of 15 tests failed on the merged code: two on the missing exclusive write and `KeyboardInterrupt` not raised, one on `Refused` not raised for a redirect, three on a command that took no arguments. Review on `risky-reviewer`: Standards and GoF no blocker; Spec: `--all` sent descriptions that are not ours (fixed, tested) (2026-12-19 13:52 ET)
- [ ] The sample values AutoOntology holds for the CUSIP columns: each edit sends an item's samples to the embedding model; the operator chooses to clear them first or to feed as it is
- [ ] Feed the running AutoOntology, on the operator's word
- [x] Review: Standards, Spec and GoF on `risky-reviewer` (credentials), Standards and Spec twice. Spec, first round: a replacing import deleted terms added meanwhile and left stale vectors for good (the import is gone; every description is its own edit), a node that is gone counted as written and one pending file served every address (fixed); second round: an index failure that answers 200 (any failure resends the run), and a restored term stays marked as generated (stated in the script). Standards: an unguarded answer, a fake checked against itself, a crash with no table left (fixed). GoF: leave it (2026-12-19 13:41 ET)
- [x] Learning → skill: auto-ontology SKILL.md, "Feed definitions; what an insight claims" and "Qualify an import on a throwaway stack" (2026-12-19 13:41 ET)
