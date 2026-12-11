# The GLEIF publication proof is declared in sources/gleif

Type: task
Status: resolved
Blocked by: none

## Question

`mdm/gleif_publication.py` holds, as code, what a publication must prove: `FORMATS` (member to CDF version and record
kind), the archive formats `json.zip` and `xml.zip`, the record-count bound (zero to 10 million), the full and delta
publication rules (a full has no predecessor; a delta starts no earlier than its content date), the header references it
builds for the read, and the text hashed into every attestation (`gleif-native-record-v1`, never to change). `waterfall.py`
adds the spool and output limits (`GLEIF_BYTES` 1 GiB, `GLEIF_ROWS` 10 million, `CONTRACT_BYTES`) and the full-copy test
for the name count.

## Design to implement

- `sources/gleif/publication.yaml`: per member, its CDF version, kind name and reading file; the allowed formats; the file
  contents and the predecessor rule (as a declared comparison of two instants); the attestation version text.
- One generic `attest_publication` reads that file and builds the header references from the metadata; no member, version
  or format name is written in Python. A second provider's publication is another file.
- Size and count bounds follow the standing rule (operator, 2026-12-01: remove a size bound, never raise it): the byte and
  row limits are removed and the read streams; the record-count check stays, as the publication's own stated count and not
  a cap. If a bound guards memory, the ticket names which and streams instead.
- The attestation hash text stays as the file's constant; a test pins its digest for one invented publication so any change fails.

## Decision

`sources/gleif/publication.yaml` declares the members (CDF version, kind, the readings' file name), the formats, the
metadata fields of the content date and the predecessor, each file content with its predecessor rule (`none`,
`before_content_date`), the header references (each a metadata field, written as an instant or text, and
`requires_predecessor`), and `attestation_version`. A member's "kind name" from the design is left out: nothing reads it. One generic `publication.attest_publication(source=...)` reads any
source's file; `gleif_publication.py` keeps only `dataset_contract`. Bounds: the 10 million record-count cap is gone (the
count is the publication's own, and the read stops at it); the waterfall reading's 1 GiB and 10 million row caps are
gone (`OpenedExtract` takes no cumulative bound; it streams one partition at a time and reads its index within
`INDEX_BYTES`, 32 MiB). Kept, each guarding memory: one record at most 1 MiB (`MAX_RECORD`, held while it is hashed),
the header read at that plus 64 KiB (`HEADER_BYTES`), and the reading's contract at 1 MiB (`read_units.CONTRACT_BYTES`,
read whole).

## Parts

- [x] Failing test first: `tests/mdm/test_publication.py::test_a_second_providers_publication_attests_through_its_own_declaration` (an invented provider with its own member, version, formats, date fields and file contents); on origin/main there is no declaration to read and the member and version names are Python's (2026-12-11 14:20 ET)
- [x] Parity: the retained GLEIF golden-copy archives (no provider request) attest with the same `domain_content_hash` and the same whole report as origin/main's code: level 1 3,428,477 records (284 s both), relationships 487,721 (21 s), reporting exceptions 6,351,397 (55 s) (2026-12-11 14:20 ET)
- [x] Bounds removed or named (Decision); an invented publication of 10,000,001 records (above the old cap, which refuses it: "Invalid GLEIF record count") attests streamed: 340 MB expanded, 47 s, 59 MiB peak memory (a recorded run, too slow for the test suite) (2026-12-11 14:20 ET)
- [x] `FORMATS`, `VERSION`, `validate_metadata`'s literals, `attest_publication` in `gleif_publication.py` and the waterfall's `READING_BYTES`, `READING_ROWS` and its own `CONTRACT_BYTES` deleted; the pinned attestation reports of every member and format (`tests/engine/fixtures/gleif-attestation-reports.json`) are unchanged, and the invented provider's `domain_content_hash` is pinned as a literal; `rules check` all ok (2026-12-11 14:20 ET)
- [x] Learning → skill: data-onboarding REFERENCE "Publication proof" names `sources/<source>/publication.yaml` and what it declares; data-onboarding SKILL points at it (2026-12-11 14:20 ET)
