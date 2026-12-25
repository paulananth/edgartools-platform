# No limit on file size

Status: open
Type: feature

Operator, 2026-12-01: "We should never have a limit on file size". Said after GLEIF's full golden copy (1,155,346,435
bytes, 15,796,420,005 unzipped, 3,512,566 records listed) was over the load's 1 GiB input limit. A file is never refused
for its size, in a capture or a load, zipped or unzipped. A file too large for the machine fails on disk space (200 GiB on
the AWS task). The hash, the listed size and the record count are checked. Limits on one record, a lookup set, a manifest
or a journal key protect memory and the databases; they are not file size limits.

## What this change does

- Streamed reads of every source: no zipped, unzipped, spool or partition-count limit in the code. A reading may still
  state the four keys; nothing reads them.
- The GLEIF readings state none of them. This changes GLEIF's processing identity (`changed_files.source_rules` digests
  every rules file of the source), so the first load after a deploy processes the September publisher folder again, for
  `gleif-pairs` and `gleif`, beside the newest daily copy. Other sources' rules files are untouched, so they process
  nothing again.
- The daily captures: no size limit on a SEC or GLEIF download; GLEIF's file must still have the size its listing states.
- Matching preparation and the publication attestation: no size limit.

## Checklist

- [x] Streamed reads, preparation, attestation, daily captures and the GLEIF readings refuse no file for its size (test_a_file_is_never_refused_for_its_size and six more failed first, "Stream ZIP member exceeds expanded byte bound" and the like; 285 passed in the affected files) (2026-12-01 11:38 ET)
- [x] Review (Spec, Standards, GoF on `risky-reviewer`; GoF no findings): a delimited record with no end was read whole before its refusal, now refused as it is read (test_a_delimited_record_with_no_end_is_refused_before_the_rest_of_the_file_is_held: 8,388,618 bytes taken against a bound of 4,096); MDM preparation's 16 GiB byte budget over a whole reading removed (no test, which would need 16 GiB; today's Level 1 reading measured 8,051,299,865 bytes, under half of it); the docs claim streamed reads and the daily captures only (2026-12-01 11:52 ET)
- [ ] The daily captures hold each SEC body in memory: write it to a file
- [ ] The target manifest reads each captured file whole into memory to take its size (`target_manifest.py`), and planning refuses a `source_input` over 16 MiB (`journal_evidence.py`)
- [ ] Three qualification scripts cap a file at 1 GiB
- [x] Today's full GLEIF file (publication 2026-12-01 08:00: 1,155,346,435 bytes, 15,796,420,005 unzipped, 3,512,566 records) through preparation, reading and MDM preparation on a disposable store on this Mac, at commit 3a5a4b8be: preparation done 11:49 ET (about 11 min; 9 SEC records, 6 pairs applied), reading done 11:57 (960 pieces, 8,051,299,865 bytes), MDM preparation done about 12:03 (3,512,566 records in 3,513 files); stopped during the merge at 413,060 GLEIF records merged, so the merge did not finish (2026-12-01 12:13 ET)
- [ ] `source.read` without a stream holds a whole file in memory: 32 MiB unless declared, at most 16 GiB. Stream it
- [ ] `provider.capture` holds a body in memory: 128 MiB, and a feed's `completeness.max_bytes` at most 1 GiB (`acquisition_authority.py`, `sources/*/source.yaml`). Stream it
- [x] A derived lookup reads a producer's reading of any size; `max_input_bytes` may be stated and nothing reads it (the third quarter's N-PORT securities' identifier file is 269,098,230 bytes, over its 256 MiB) (`test_a_derived_lookup_reads_a_producer_reading_of_any_size` failed first: refused for stating no byte limit, and for going over it) (2026-12-25 18:27 ET)
- [ ] Byte limits on files one step makes for the next: reductions, combines, silver and MDM preparation (16 GiB), the name pairs' projection (`GLEIF_BYTES`, 1 GiB), derived lookups
- [ ] The Rust engine's whole-file `max_bytes` (512 MiB unless declared) and the reduction's 16 GiB
- [ ] Take the unread stream keys off the other sources' readings when their rules next change
- [x] Learning → skill: data-platform READING.md "No file is refused for its size"; data-onboarding TARGETS.md (2026-12-01 11:38 ET)
