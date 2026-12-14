# The certification gate to AutoOntology

Type: grilling
Status: resolved
Blocked by: 02

## Question

Only a certified Governed Dataset reaches AutoOntology. Who certifies, where is the certification recorded (repository rules, OpenMetadata, or both), and how does the exposure list that grants AutoOntology its reads follow it? What happens to AutoOntology's imported state when a dataset leaves certification?

## Parts

- [x] The decision taken with the operator, one question at a time with a recommendation (2026-12-14 06:40 ET): five questions, all answered by the operator (system of record; the quality rules' two homes: A; certification adds to the exposure list: B; leaving certification: A; the name: A).
- [x] Read the live catalog before deciding on quality rules (2026-12-14 06:40 ET): the local OpenMetadata holds 68 quality rules on 21 tables, none with a result; the rules come from `quality.yaml` (mastered records and source Dataset Contracts) and from silver `checks:`.
- [x] The answer recorded under `## Answer` (2026-12-14 06:40 ET)
- [x] `CONTEXT.md` gains the term **Certified** (2026-12-14 06:40 ET).
- [x] Learning → skill: none now. The data-catalog and openmetadata skills change when the gate is built; the Certified tag is named in the answer below.

## Answer

**The steward's sign-off lives in the repository rules, adds the dataset to AutoOntology's reads, and is shown in OpenMetadata as a separate tag.**

1. **One system of record for each part of a Governed Dataset.** The inventory reads them; the catalog only shows them.

   | Part | System of record | Exists today? |
   |---|---|---|
   | Business description | the silver spec's `definition` (table and column) | yes |
   | Domain | `sources/catalog-products*.yaml` | yes |
   | Owner | the dataset's rules file, a new `owner` entry | **no** |
   | Sensitivity of each field | the silver spec's `sensitivity` | yes |
   | Lineage | the source and pipeline rules (`source.yaml` targets) | yes |
   | Quality rules | the source's `quality.yaml` for mastered records and source Dataset Contracts, and `checks:` in the silver spec for silver tables; each rule has one home, and the inventory reads both | yes |
   | Quality results | Bookkeeping receipts from the load, posted to OpenMetadata over REST | receipts yes; **no result is posted today** (68 of 68 rules show none) |
   | Certified | the dataset's rules file, a new `certified` entry with the approver, the date and the approval words | **no** |
   | Exposure ceiling | `destination/authorised_data_sharing.yaml` | yes |

2. **Who certifies.** A steward, recorded with the approval words and time as the repository's approval rule already requires (the same shape as `managed-mirror.yaml`). The check that refuses a certification when any of the other four parts is missing follows from "all five, with 5 as the gate".
3. **Certification adds the dataset to AutoOntology's reads (one approval, not two).** The read list is derived: the Certified datasets. The exposure ceiling stays and still bounds what may leave the stores; `rules check` refuses a Certified entry on a table outside it. Today's list names every registered silver table; under this design AutoOntology reads only the Certified part. The mirror keeps its own list (`managed-mirror.yaml`), so certification starts no copy into Snowflake.
4. **Losing certification stops the reads.** The grant is revoked and AutoOntology's imported state stays until an authorised cleanup. A report names what remains imported. This follows the AutoOntology skill, which says a tag change does not delete imported data. Stale answers from a dataset that is no longer Certified remain visible until the cleanup; the report is what makes that visible.
5. **The name.** Certified is the steward's sign-off. The catalog's certification field keeps holding Gold and Silver (how finished a store is), and OpenMetadata keeps one value per asset, so the sign-off is a separate tag. Nothing already published changes.
6. **Seven wastes, checked.** One approval instead of two (waiting), no new list file (overproduction), no purge code (overprocessing), and a mismatch between "certified" and "may leave" is refused at `rules check` (defects).

Open for later tickets: posting quality results (tickets 03 and 04), the owner entry, and per-dataset change detection (the versioning item in the map).
