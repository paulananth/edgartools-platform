# GLEIF's 24-hour delta in daily processing

Status: open
Type: feature

Operator, 2026-12-01: "GLEIF needs a decision. take the full file", then "need a ticket to further analyze the delta file and
add it to daily pocessing". Until this ticket lands, the daily run takes GLEIF's full golden copy (ticket 25). This ticket
analyzes the 24-hour delta and adds it to the daily run; nothing is built yet.

## What is known

- The GLEIF load reads only files named `*lei2-golden-copy*` (`sources/gleif/level1-json.yaml`). A delta file
  (`<yyyymmdd>-<hhmm>-gleif-goldencopy-lei2-last-day.json.zip`) plans 0 documents and gives no error: it reads like
  "nothing new" (ticket 25, test by hand).
- Each Level 1, relationship and reporting-exception read checks its records against `expected_records_context:
  publication_count`, a fact of the full publication set in `sources/gleif/inputs.yaml`. A delta holds only the changed
  records, so that check does not fit it as written.
- The publication rules (`sources/gleif/publication-level1-json.yaml`) require `delta_type: GoldenCopy` ("Name Count
  requires a FULL Golden Copy").
- GLEIF's publication listing names four delta kinds per file type: `IntraDay`, `LastDay`, `LastWeek`, `LastMonth`.
- Sizes on 2026-12-01 08:00 (GLEIF's listing and the test download): the full Level 1 JSON is 1.08 GB, 3,512,566 records;
  the Level 1 `LastDay` delta is 5.3 MB, 15,076 records.
- `CONTEXT.md`, "GLEIF Daily Delta Refresh": once a day, the 24-hour deltas for LEIs, relationships and reporting
  exceptions, without rematching the whole MDM; it names a full golden copy every day as the thing to avoid. Ticket 25's
  full-copy decision holds until this ticket replaces it.

## What the analysis answers

1. **What a delta record is.** Whether a delta row is the record's whole new state or only changed fields, and how a
   retired, lapsed or merged LEI appears (a status in the row, or a row that is absent).
2. **Which deltas.** Level 1, relationships and reporting exceptions; `LastDay` each day, and `LastWeek` or `LastMonth` to
   fill a missed day, or the full copy when more is missed than a delta covers.
3. **The chain.** Whether each delta names its predecessor publication, so a gap or a repeat is found before loading.
4. **The record count check.** What a delta's expected count is (the delta's own record count from GLEIF's listing) and
   which fact carries it.
5. **The Name Count rule and every rule that needs the full set.** Which rules read the whole publication, and whether
   they run on the delta, on the stored set, or only on the periodic full copy.
6. **Matching.** That a delta matches only its changed LEIs, never the whole MDM.
7. **Folder and finding.** A dated delta folder in the publisher layout, found by the same pattern as ticket 25's daily
   folders, with its revision and facts.
8. **A periodic full copy.** How often a full golden copy still loads to correct drift, if at all.

## Checklist
- [ ] Download a few deltas (Level 1, relationships, reporting exceptions; `LastDay` and one `LastWeek`) with the
  operator's permission for those requests, and profile them against the full copy's fields (data-profiling)
- [ ] Answer 1 to 8 above with the profile's numbers
- [ ] Decide with the operator: delta kinds, gap recovery, the full-copy interval
- [ ] Configure the delta reads (file pattern, record count from the delta's own count, rules that need the full set)
- [ ] The daily run captures the deltas into dated folders and the load finds them
- [ ] Prove on a disposable store: a full copy, then two days of deltas, end to end, with the counts that changed
- [ ] The daily-run runbook and ticket 25 take the delta in place of the daily full copy
- [ ] Learning → skill
