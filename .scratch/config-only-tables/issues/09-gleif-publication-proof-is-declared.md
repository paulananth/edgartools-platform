# The GLEIF publication proof is declared in sources/gleif

Type: task
Status: open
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

## Parts

- [ ] Failing test first: a publication of an invented second provider attests through its own declaration (fails today: member and version names are in Python)
- [ ] Parity: the real level-1, relationships and reporting-exception captures on the local store attest with the same `domain_content_hash` as today
- [ ] The bounds removed or each kept bound named with the memory it guards; a capture larger than the old limits (invented) attests streamed
- [ ] `FORMATS`, `validate_metadata`'s literals and the limit constants deleted; `rules check` passes
- [ ] Learning → skill: data-operations or data-onboarding names `publication.yaml` as the place; or "none"
