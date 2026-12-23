# Profiling findings (`findings.yaml`) and the silver table spec

Status: draft for operator approval (profiling ticket 01a). Research:
`.scratch/profiling/research/01-classify-and-profile.md`. Plan decisions 1–18.

`findings.yaml` is what the data-profiling skill writes for agents, and what
data-onboarding, data-quality and refining-rules read. `REPORT.md` says the
same in prose for the operator. Both are generic: any data set, any domain.

## 1. Rules for every value

- Every claim carries its **evidence**: the counts, the percentage, the test
  that produced it, and whether it came from a full scan or a sample.
- A claim without evidence is left out. A class the tests do not pick is `silver`, never a guess at another class.
- Samples of fields tagged `personal` or `sensitive_personal` are masked to
  their shape (`Aaaa Aaaaa`, `999-99-9999`).
- A column's tag comes from its `sensitivity_signals`: words in its name,
  detectors on its values (email, a card or account number with a valid
  check digit), a vote over its values (a column named for people or names,
  and not for organisations, places or things, whose distinct sampled values
  are at least half people's names), and whether its part describes people
  (its column names carry given-name or birth words, or a column wins the
  vote). In a part that describes people, an address and other personal
  words count too. The vote errs toward masking: a firm name with no legal
  form may read as a person's.
- Plain words, and the next step named, so an agent can act without asking.

## 2. Top level

```yaml
version: 1
dataset:
  name: <operator's name for the data set>
  inputs:                       # every file or table read
    - {kind: file|table, location: <path or db.schema.table>, format: csv|json|jsonl|xml|parquet|zip|postgres|sqlite|duckdb|snowflake,
       bytes: <n>, rows: <n>, sha256: <files only>, encoding: <a CSV not in UTF-8 only: {read_as: windows-1252|latin-1, inferred: true, files_not_utf8: <n>, files: <n>, first_invalid_byte_offset: <n>, declare: <the reading contract's read.encoding: windows-1252, [utf-8, windows-1252], or none>}>}
  not_read:                     # tables the reader could not read; the rest of the input is profiled
    - {location: <path or zip#member>, format: csv|parquet, bytes: <n>, reason: <the reader's error, or why the file is not one table: a skipped preamble, a row with another field count, a quote that only closes under another reading, one column whose header holds a delimiter, UTF-16 or NUL bytes>}
  scan: {mode: full|sampled, reason: <e.g. "6.2 GB > 5 GB">, seed: <n|null>, elapsed_seconds: <n>}
  profiled_at: <ISO time>
  profiled_by: <agent and skill version>
  profiled_with:                # what the findings were made from; a rerun with all of it unchanged reuses them
    {profiler_sha256: <sha256 of the profiler's code>, duckdb: <version>, python: <version>, name: <the data set's name>,
     inputs: {<input name>: {location: <absolute path>, sha256: <hex>}}, kinds: [<kind>], limit_gb: <n>, sample: <n>, seed: <n>}
     # null for a database input, which is always profiled again
parts: [...]                    # §3, one per table, file or child table
relationships: [...]            # §4
code_sets:                      # the RDM code sets the data set needs, one per existing or proposed set
  - {code_set: <name>, existing: true|false, codes: <n, the most any column holds>,
     columns: [<part.column>, ...], label_columns: [<part.column>, ...]}
hierarchies: [...]              # §5
dependencies_not_hierarchies: [...] # §5, a flag or a coincidence, never a hierarchy
questions: [...]                # §8, open questions for the operator, one at a time
approval:                       # §9
  status: draft|approved
  approved_by: null
  approved_words: null
  approved_at: null
```

## 3. A part

```yaml
- part: <name>                  # table, file, or child table (parent.list)
  parent_part: <name|null>      # for a child table made from a nested list
  derived_from: <name|null>     # for an entity found inside another part (§3.2)
  rows: <n>
  class: master|reference|relationship|transaction|metadata|silver
  confidence: <0..1>            # share of the class's tests that passed
  tests: [{class: <scored class>, test: <name>, value: <measured>, passed: true|false}]
  kind: <existing MDM kind|null>
  proposed_kind:                # when no existing kind fits (needs approval)
    {domain: <name>, kind: <name>, why: <plain words>}
  record_key:
    columns: [<col>, ...]
    found: true|false           # false = designed
    design: natural_composite|surrogate|null
    rule: <for a surrogate: how it is computed>
    evidence: {unique: true, null_rows: 0, persistence: <0..1|null>}
  identifiers:                  # other identifier-shaped columns
    - {column: <col>, shape: <pattern>, check_digit: <family|null>,
       pass_rate: <0..1>, chance_rate: <0..1>, defective: <bool>,  # under 0.99: failures go to quality
       fill: <0..1>, unique: <0..1>,
       proposal: cross_reference|record_key|none, why: <words>,
       pairs: [{with: <col>, part: <part, when B is reached through a link>,
                via: [{from: <B-part col>, to: <col>}], a_values: <n>, b_values: <n>,
                distinct_pairs: <n>, a_with_one_b: <n>, a_with_several_b: <n>, a_without_b: <n>,
                b_with_several_a: <n>, one_to_one: <n>, one_holds_the_other: <n>,
                scan: full|sampled}]}
                                # a master part only: how this identifier pairs with each other
                                # identifier on its rows, and on a part linking to them (one link)
  columns:
    - {name: <col>, type: <detected>, fill: <0..1>, distinct: <n>,
       unique: <0..1>, top: [<masked samples>], role: <key|identifier|name|code|measure|date|text|flag|other>,
       sensitivity: none|personal|sensitive_personal,
       distribution: <null | {kind: categories, shares: {<value>: <0..1>}, other: <0..1>}
                     | {kind: quantiles, points: [21 numbers, 0% to 100% by 5%]}>}
                                # for compare; a code's 200 commonest values, a number's or
                                # date's quantiles (dates as epoch seconds); null for a personal
                                # column, whose values are never written out
  code_lists:                   # columns whose values are a code set
    - {column: <col>, distinct: <n>, label_column: <col|null>, code_set: <existing RDM code set|null>,
       proposed_code_set: <name|null>}
  time:
    delivery: snapshot|changes|unknown
    as_of: {from: <col|null>, to: <col|null>}      # valid time
    as_at: <col|null>                               # record time
    event_time: <col|null>
    versions_per_key: {p50: <n>, p99: <n>}|null   # when the key holds its recording or valid-from time
    series: {key: [<cols>], time: <col>, step: <duration>, gaps: <n>}|null
    refresh: <duration|unknown>
  quality:                      # handed to data-quality: every rule the part needs, with the rows that
                                # fail it (0 for a rule the clean data passes: a key column filled, an
                                # identifier's one shape or check digit, a link that resolves, a code list)
    - {check: <id from the check list>, column: <col>, rows: <n>, examples: [<masked>],
       args: {<what a check needs: regex, values, family, length>}, why: <words>,
       proposal: exception|withhold|flag|blank, fix: <proposed fix|null>, fix_evidence: <words|null>}
  silver: <silver table spec, §6, for every part>
  store_suggestion: {store: mdm|rdm|mdm_relationships|silver|bronze_only|bookkeeping, why: <words>, advisory: true}
```

### 3.1 Fields the first version also writes

Beyond the schema above, data-profiling 1 writes these, for the operator and
for drift: on a part, `scan` (full or sampled) and `runner_up` (the next class
and its score); on a column, `stored_type` (the type as stored; `type` is the
logical type a full read proves), `shape`, `shape_share` (masked shapes), `pattern`, `pattern_share` (the shape with
each run of one character class collapsed: `X-26740` and `X-123` are both `A-9`;
a text pattern with a separator `-/_:` on 99% of values, one prefix before it on 90%
(`prefix_share`) and fewer than half its values read as a date or a time
(`pattern_temporal_share`) makes a column identifier-shaped, as numbers issued
under a prefix are; both shares are written only for a column with such a
pattern, so a look-alike shows why it failed) and
`sensitivity_signals`; on an identifier, `local_counter` and `shape_test` (which
test made it identifier-shaped: one length, one shape, or one pattern under one
prefix, with its share) and, on a master part, `pairs`: counted over distinct
pairs of values (blanks and stand-ins left out; no value written; `scan: sampled`
when either part was read as a sample), how many of its values
come with one value of the other identifier, with several, or with none; how
many of the other's values come with several of its own (a matching rule on the
other would merge those); how many pairs are one to one both ways; and how many
hold one value inside the other. An entity found inside a part is measured on
the rows of the part it came from, leaving out the other entities found there,
and the other identifier may sit on a part linking to those rows (one link, a
nested list's rows too). Each pair is measured once. On a record key,
`alternatives` (other unique keys) and, for a sampled part, `evidence.full_pass`.
A column's `role` may also be `link` (it points at another part's key).
`persistence`, `delivery` and `refresh` stay null and `unknown` until
`compare` sees a second delivery (ticket 01d). For that, a fully read
top-level part with a found key keeps a `fingerprint`: `{prefix, capped,
latest, latest_column, sampled, file, file_sha256}`; its sample, `{<sha256 of
the key>: <sha256 of the row>}` per part, is written beside the findings in
`fingerprints.json` (never inside the file the operator approves), and
`compare` reads it back from beside the approved findings, refusing one whose
sha256 differs. The sample holds the keys whose hash starts with `prefix` (every key of a part of at most 4,096 rows;
about one in sixteen above, at most 4,096), so two deliveries sample the same
keys. It keeps hashes only; a short key can still be found again by hashing
every candidate, so a key holding a personal value is never sampled, and
personal columns stay out of the row hash. A number is hashed by its value. A
part read as a sample keeps none (its sample differs each run). `compare`
writes, per part, `deliveries` in `drift.yaml`: `persistence` (the share of the
approved sample's keys still present, over the keys both samples cover when
one is capped), `changed` (of those kept, the share whose row changed; the
research note's attribute stability is 1 minus it), `added` (the share of the
new sample that is new), `delivery` (`snapshot` from 98% kept; `changes` under
20% kept, with at least one kept; else `unknown`, as the research note's
section 5; keeping none cannot tell new records only from a renumbered key)
and `refresh` (days between the two deliveries' latest record or event time:
one gap; more deliveries give the usual one). The new findings carry them;
once approved findings carry a measured entity type, a later change of entity type is a
drift item. `versions_per_key` counts rows per business key when the record
key holds the recording, valid-from or event time.

A child table's designed key (its parent's key and `_position`, its place in
the list) is unique by construction, so the class test "has a unique key"
passes on it; `record_key.found` still says false (designed).

### 3.2 An entity found inside another part

A part may carry another entity on every row: its identifier and its
attributes. When an identifier-shaped column repeats (at most half as many
values as rows) and at least one name-like column of the same nested object
(or, for a top-level identifier, of the top level) follows it on at least 95%
of rows, the entity becomes its own part, named `<part>.<object>` (or
`<part>.<identifier>`), with `derived_from` naming the part it came from. It
holds one row per identifier value, each carried column at its most common
value (a tie goes to the smallest value). A column filled on fewer than half
the identifier's rows, or one value on 95% of all rows, follows by
coincidence and is not carried. The part it came from links to it by the
identifier, and its carried columns leave its own name-like and attribute
counts. The part writes `derived_evidence`: `{rows, values, repeats (values
per row), follows: {<column>: <share of rows following>}, disagreeing_rows:
{<column>: <rows giving another value than the one kept>}}`; each column with
disagreeing rows is a quality item `carried_value_disagrees` for a steward.
An entity is not an input: `dataset.inputs` leaves it out, and it never takes
a full pass of its own. An id with only a name is indistinguishable from a
code with its label, and is classed by the same tests.

A record key designed on a name (research note 02; operator, 2026-10-05:
"Same record: durable key") also writes `basis` (the name column) and, in its
`evidence`, `unique_raw`, `unique_after_normalization`, `folded_collisions`
(groups of raw variants that normalize to one name, masked) and `provisional`
(true until a second delivery measures persistence). A name is never a found
key; the key is a durable id kept in a key map looked up by the sha256 of the
normalized name, and a rename is kept as an alias.

## 4. A relationship

```yaml
- relationship: <name>
  from: {part: <name>, columns: [<col>]}
  to: {part: <name>, columns: [<col>]}
  inclusion: <0..1>             # share of from-values found in to
  cardinality: 1:1|1:N|N:1|N:M
  via_part: <link part|null>    # for a link table
  role_column: <col|null>
  valid: {from: <col|null>, to: <col|null>}
  onboard: together|separate
  why: <words: e.g. "a role between two masters, mastered with the first">
  evidence: {test: rostin+zhang, score: <0..1>, scan: full|sampled}
```

## 5. A hierarchy

```yaml
- hierarchy: <name>
  type: reference|master_data   # reference: codes in one code set (RDM); master_data: relationships (MDM)
  part: <name>
  evidence_kind: parent_column|functional_dependency|code_nesting|level_tables
  levels: [{depth: 1, name: <proposed|null>, column: <col|null>, samples: [<codes>]}]
  rule: <e.g. "first 2 digits of the code are the parent code">
  holds: <0..1>                 # share of rows that follow the rule
  depth: <n>
  shape: balanced|ragged
  orphans: <n>
  cycles: <n>
  invalid_rows: <n>             # rows that break the rule; each marked in invalid_rows.jsonl (§5.1)
  valid_dates: {from: <col|null>, to: <col|null>}
```

A functional dependency between code columns is a level only when it is not a
coincidence (ticket 01d): it must explain at least half of what always
guessing the parent's commonest value gets wrong (a lift of at least 0.5), and
at least half the rows must carry a child value seen on two or more rows (a
list of codes, one row per code, is exempt). One that fails is listed in
`dependencies_not_hierarchies` as `{part, child, parent, reason: coincidence,
held, baseline, lift, supported}` and is never a hierarchy (a flag set on
almost every row; a value seen on one row only); the child gets no coarser
parent in its place. A yes/no flag (boolean, or two values reading as yes and
no) is never a level either (operator, 2026-10-08: "Flag is not a level
(Recommended)"): a code determining it is listed with `reason: flag`, and the
code's search goes on to a real parent. A two-valued category with names of its
own is still a level.

Level tables (`evidence_kind: level_tables`, ticket 01d): reference parts kept
apart, each naming one row of the next coarser part by a single column (a
subcategory list naming its category list). A reference part may point at one
smaller part as its coarser level, and only when it is itself a list of codes
(its key has a short label; it has no measures). Each level names one parent
list (a list naming two lists, or one twice, is no chain). Each level's
`column` is `<part>.<key>`, the key the finer level names; `via` lists each
`{part, column}` that names the level above; `holds` is the share of the finer
levels' rows that name a row above, accepted at 0.99 as any hierarchy; a row
naming no row above is an orphan, marked like any invalid row (codes compared
as numbers when one side is a number). The same hierarchy found again by
dependency inside a list (the list carries its parent's code) is left out: the
level tables stand.

### 5.1 Marked rows: `invalid_rows.jsonl`

Beside `findings.yaml`, one JSON object per invalid row of every hierarchy,
never inside the findings (it can be long):

```yaml
{hierarchy: <name>, part: <name>, key: {<record key column>: <value>}, column: <col>, value: <value>,
 reason: parent not found|names itself as its parent|on a cycle of parents|several parents|<parent> differs,
 fix: <value|null>, fix_evidence: <words|null>, needs_steward: <bool>}
```

A part whose record key is designed (no key column yet) gives its rows an empty
`key`: the column, value and parent column find them. A row's place is no name
for it, since a view has none and a sample's is not the source's.

A fix is proposed only with evidence: the one key equal to the value once
case, spaces and leading zeros are folded, or the parent most rows with the
same code have. Otherwise `needs_steward` is true. Values of a personal
column are masked. The part gets one `hierarchy_invalid` quality item with
the count.

The check list (`check` in a quality item): `missing` (an empty record key
column), `placeholder`, `shape_outlier`, `check_digit`, `code_list` (a small
code list, guarded as a whole; `rows` is 0), `link_not_found`,
`no_natural_key`, `hierarchy_invalid`. compare reports a code not in an
approved code list as `codes_new`.

## 6. The silver table spec

For every part, the silver fields are the numbers, the identifiers, and
commentary text only when it is material (data-profiling, "Silver fields",
operator 2026-10-17). Load mode by class: transaction and silver `append`,
reference `snapshot`, master, relationship and metadata `upsert`. A master part with a
one-column key also links to itself (`to_part` its own name), so each row
finds its own master through `master_binding`. The writer (plan row 6) reads
this spec; the spec does not depend on the store.

Its public summary, with the part's quality rules and the code sets, is what
the Data Catalog shows: data-profiling's `catalog` writes it to
`sources/<source>/profile.yaml` from approved findings, names, types and
counts only (no example, top value, distribution or check argument).

```yaml
table: <silver table name>
grain: <one row per ...>
columns:
  - {name: <col>, type: <logical type>, nullable: true|false, definition: <words>,
     source: <part.column or expression>, sensitivity: none|personal|sensitive_personal}
key: [<col>, ...]
links:                          # pointers to masters
  - {columns: [<col>], kinds: [<MDM kind>, ...], source_code: <the master's Dataset Contract>, to_part: <part>,
     source_key: <col>, inclusion: <0..1>}
  # or, found by an identifier the master holds: identifier: <namespace> in place of source_code, and
  # venue: <col> when the row's column naming its exchange decides a value several masters hold
time: {as_of: <col|null>, as_at: <col>, event_time: <col|null>}
partition: [<col>]              # e.g. a date
indexes:                        # optional; each a list of columns that queries filter on and the key does not lead with
  - [<col>, ...]
load_mode: append|upsert|snapshot
why: <plain words for each choice above>
dq_checks:                      # optional; data-onboarding writes them
  - {id: <name>, check: identifier, column: <col>, type: <rules/identifiers name>, on_fail: flag|exception, why: <words>}
  - {id: <name>, check: in_set, column: <col>, values: [...], on_fail: flag|exception, why: <words>}
  - {id: <name>, check: one_value, column: <col>, per: <col>, on_fail: flag|exception, why: <words>}
  - {id: <name>, check: out_of_scale, column: <col>, within: [<col>], order: <col>, times: <number>, side: above|below, on_fail: flag|exception, why: <words>}  # optional ends: true
```

`dq_checks` run on each delivery as it lands (ticket 105; operator, 2026-10-17:
"Flag, land the row"). A row failing a `flag` check lands and the landing report
counts it under the check's id (a DQ check adds no column); a row failing an
`exception` check is not landed. `one_value` holds within the delivery: rows
sharing a `per` value hold one value of `column`, and a row whose value is not
the group's most common one is flagged (on a tie, the whole group). An empty
value passes every check except `reason_if_empty` and `not_null`; `nullable` governs emptiness. `row_count` and `newest` judge the delivery as a whole: when one fails, every row of
the delivery counts as failed, and they take `flag` only. The landing report
counts each check's flagged or refused rows.

Each link keeps the source's own key; the row finds its master by a join
on `master_binding`, so no MDM id is stored on it.

Links point to master parts only; a pointer to another transaction or reference
part stays a relationship finding (§3). Profiling leaves `kind` and
`source_code` empty: data-onboarding fills them from the onboarded master, and
the writer refuses a link without them. A link points from one column, its
source key (`columns: [<source_key>]`); a key column is never empty
(`nullable: false`). The MDM id is read from MDM by
(`source_code`, `kind`, the source key's value as the record key), so a key
that two sources share never resolves to the wrong master (ticket 06; added
2026-10-08, a change to the approved spec).

The writer (`bezalel silver`) adds a `loaded_at` column when `as_at` is
`loaded_at`, and lands each delivery as its load mode says: `append` refuses a
changed row under a landed key, `upsert` updates changed rows, `snapshot` also
removes rows the delivery no longer holds. A rerun of the same delivery changes
nothing; a spec changed only in its links or words is recorded over the held
one, and any other changed spec is registered as a new table. A row's master is found
by a join on `master_binding`, so a master mastered (or merged) later needs no
rewrite of rows already landed; `loaded_at` moves only when a delivered value
changes.

## 7. Drift (`compare`)

`compare` reads an approved `findings.yaml` and a new delivery, and writes
`drift.yaml`: new and missing columns, type changes, fill-rate changes beyond
a threshold, new code values, broken keys and inclusions, hierarchy rule
changes, and distribution shifts (`distribution_changed`: the population
stability index of a code's value shares, reported from 0.1 and called
significant over 0.25; the Kolmogorov-Smirnov distance between a number's or
date's quantile curves, reported over 0.1; chi-square is not used, since on a
large delivery any difference is significant). Each drift item
names the skill that handles it: data-quality, refining-rules or RDM.

## 8. Questions

```yaml
- id: q1
  about: <part, column, relationship or hierarchy>
  question: <one question, plain words>
  recommendation: <answer and why>
  answer: null                  # the operator's exact words when answered
```

## 9. Approval

Data-onboarding refuses a `findings.yaml` whose `approval.status` is not
`approved`. Approval covers the classes, entity types, designed keys and hierarchies.
A proposed new domain or entity type needs its own separate approval, recorded on
its question.
