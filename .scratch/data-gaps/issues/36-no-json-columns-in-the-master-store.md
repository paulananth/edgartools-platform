# The master store keeps JSON text in columns

Status: open

Operator, 2026-12-24: "we already said no json columns", "kiss design not acceptable which fool designed json colums".
Five tables of the `mdm` schema hold a `body` of JSON text: `golden_record`, `golden_record_role`, `source_record`,
`match_decision`, `deferred_record`. Ticket 31 (slow security names) is one effect.

The design: every fact a reader or the merge uses is a column, or a row of a child table where a record holds many. No
table holds a `body`. All five tables, not the golden record alone.

## Checklist

- [x] What each of the five bodies holds, from the code that writes it: every key, one or many, and who reads it (see "What the bodies hold": code search, and a sampled count on the hosted store as `ops_reader`) (2026-12-26 12:19 ET)
- [x] The tables and columns, one design for all five, shown to the operator before code (in chat; the operator answered with the order below) (2026-12-26 12:26 ET)
- [ ] The merge stage writes and reads them; the master views, Gold and the held-back report read columns
- [ ] Every existing store brought to the new tables
- [ ] Learning → skill: MASTER-FIELDS.md holds "no JSON text column" in place of its stored-text rule

## What the bodies hold

Sampled by page (`tablesample system`), so the figures are estimates; match decisions were read in full.

| Body | Rows (planner estimate) | Sample | Keys |
|---|---|---|---|
| `golden_record` | 3.64M | 0.3% | `fields` (10.7 a master, a winner and its conflicts, 0.1 conflicts), `details.listings` with a list inside each row, two hashes |
| `golden_record_role` | 191K | 3% | role columns, `authority`, `registration`, `evidence` (a list), `fields` (empty in the sample) |
| `source_record` | 10.06M | 0.1% | 8.5 fields, 1.1 identifiers, 0.24 relationships a record; `profiles`, `details`, `cross_references`, `provenance` |
| `match_decision` | 24K | all | scalars, `depends_on` and `evidence` (lists) |
| `deferred_record` | 1.28M | 0.3% | scalars, `raw_record`, `provenance` |

A decision has more keys than the stored ones show, by the engine that reads them (`decisions.rs`, `field_values.rs`):
`target`, `survivor`, `field`, `value`, `profile_id`, `expires_at`, `source_code` and `withheld`.

Shapes a one-value-a-row table does not hold by itself: null, an empty list, an empty object, and lists inside lists
(`raw_record` to depth 9, `provenance` to depth 11).

Two parts are most of the text:
- `raw_record` is 87% of a held-back body (5.4K of 6.2K bytes). The one reader found is the held-back identifier
  snapshot (`bezalel/mastering/links.py`), which takes the contract's identifiers from it. The record itself is in the
  captured file.
- `provenance` is 66% of a source record body (2.4K of 3.6K bytes): `source` 1,316, `quality` 659, `matching` 221,
  `classification` 66, the rest under 50. Code reads `matching` and `quality`; no reader of `source` was found.

## Design

Operator, 2026-12-26, asked whether the new tables keep only what something reads: "Only what is read". A held-back
record keeps its identifiers, not the raw record; a source record keeps its matching, quality and classification
values, not the copied source values (`provenance.source`). Of those, code reads `matching` and the quality `withheld`
list from a stored record, so the tables hold those two. The originals stay in the captured files. A new identifier
path reaches held-back records by a forced load of that source.

Three rules:
1. A fixed key is a column, nullable where the key can be empty.
2. A list, or a set of names a contract chooses, is a child table: one value a row, `name` (dotted for nesting,
   `address.city`), `position` (the place in each list on the way, `0` or `2.1`), `value` (text) and `value_type`
   (text, integer, decimal, boolean; empty for a null).
3. A field claim always writes its row, with its operation, even with no value (`unknown`, `clear`, `retract`, a
   cleared master field). A null inside a list writes a row, to keep its position. An empty list or object writes
   nothing; reading puts back the keys every record has.

| Table | Columns | Child tables |
|---|---|---|
| `golden_record` | as today without `body`, and `content_sha256` over everything survivorship gave: it moves `changed_file`, as the body's text does now | `golden_record_field` (field, rank: 0 wins, the rest conflict; name, position, value; cleared, operation, source code, record key, assertion id, effective time, reason). `golden_record_detail` (list, key, name, position, value) |
| `golden_record_role` | profile, role, authority, registration, jurisdiction, valid from, valid to | `golden_record_role_value` (`evidence`, `fields`) |
| `source_record` | assertion id, subject, entity id, bound id, source code, record key, publication key, revision, schema version, mapping version, effective time, entity type, match value | `_field`, `_relationship` with `_relationship_value`, `_role` with `_role_value`, `_detail`, `_matching`, `_withheld_path` |
| `match_decision` | decision id, operation, actor, reason, time, left, right, survivor, target, subject, entity id, field, profile id, expiry, source code, rule id and version, policy digest | `match_decision_value` (`value` of an override, `evidence`, `depends_on`, `withheld`) |
| `deferred_record` | deferred id, source code, reason, blocking, publication key, record locator, schema version, probable entity type | `deferred_record_identifier` (identifier type, value) |

`cross_reference` holds every identifier of every entity type (CONTEXT.md, Cross-reference; operator, 2026-10-25: "no
need for identifier table"), one row for each a record states: assertion id, identifier type, value, matching or lookup
only, source, record key, master id (empty while the record waits), and held by the master (yes for the current records'
identifiers that were not withheld). It replaces `golden_record_identifier` and the source record's `identifiers` and
`cross_references`. First seen and last seen have no reader and are left out.

Ids do not change: `assertion_id` and `deferred_id` are computed over the whole body as now, and `provenance.source`,
`raw_record` and the unread provenance are left out only when the row is stored. Search found no caller that re-hashes
a stored record.

Checked against every entity type (hosted store, reader login, 2026-12-24):

| Entity type | Masters | Identifiers it holds | Also needs |
|---|---|---|---|
| Company | 2.97M | LEI 2.93M, CIK 29K, CRD 23K, broker-dealer number 0.3K | address as dotted names; adviser role |
| Security | 459K | FIGI 1.39M, ISIN 397K, CUSIP 392K, seven other types 130K | listings; masked CUSIP |
| Fund | 139K | PFID 124K, series id 15K, LEI 15K (until ticket 29's reload) | nothing more |
| Person | 56K | CIK 55K, CRD 1K | roles |

Checked while building, before the tables are final: the keys of each body against its builder (the sample holds only
what has happened so far); the types of a relationship's `held`, `on` and `scope`; and that two copies of one revision,
one read back and one delivered again, are still seen as the same record.

Order (operator, 2026-12-26): build and conversion come "after the ticket 43 loads, as you recommend".

The build is held unmerged, as a draft pull request: every merge to `main` builds the loader image, and a load from that
image stops until the hosted store has these tables (ticket 43).

`master.cross_reference` today lists source keys, not identifiers: it takes another name. `silver.master_binding` stays, the
derived source-key-to-master join silver reads.

Cost, estimated from the sampled counts: at least 85M source record field rows (10.06M records, 8.5 fields) and 39M
master field rows (3.64M masters, 10.7 fields), an address being up to six rows a claim; matching, relationship and
identifier rows come on top. A merge writes many rows where it writes one. Write time is not measured.
