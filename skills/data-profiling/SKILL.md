---
name: data-profiling
description: Profile ANY data set and record the silver fields it needs - every number, every identifier, and commentary text only when that text is material - plus the part's class, keys, links, code lists and time roles. Writes REPORT.md and findings.yaml. Use before onboarding a new data set (data-onboarding calls it), or to compare a new delivery with approved findings (refining-rules calls compare).
---

# Data Profiling

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

> Part of the **data-platform** skill set. This skill only reads data and
> writes findings. It never changes a store, a rule or a source.

Given a data set, it records **what silver needs from each part**: every
numerical column and every identifying column (keys, codes, links, dates and
names), and commentary text only when that text is material. It also says how
the parts connect. The store suggestion is advice only.

A failure, a surprise or two readings that disagree: find the root cause first, by the [five whys](../root-cause-analysis/SKILL.md), silently, and report the conclusion.

## Decisions, artifacts and handoffs

This is discovery: profile captured copies once and write evidence for candidate master/reference/relationship/transaction parts.
Class scores, keys and links are structural evidence, not business-domain or identity decisions.
When captured text can change the handoff, run portable NER as a companion step within this profiling phase; it yields mention evidence, not resolved identities.
Data Modeling decides; hand off once without rescanning, configuring or loading.

| Decision or artifact | Authoritative owner | Handoff |
|---|---|---|
| Inventory, column profiles and shapes, class tests, record keys, entities, links, identifiers and their pairs, hierarchies, time roles, sensitivity, code-set and quality proposals with their failing rows | Data Profiling: `findings.yaml`, `REPORT.md`, `invalid_rows.jsonl`, `fingerprints.json` | A new data set: [Data Onboarding](../data-onboarding/SKILL.md) reads the approved findings in its **discover** step |
| The operator's approval of the findings | Data Profiling (`approve`), in the operator's exact words | Every later skill reads `approval.status: approved`; none approves for the operator |
| A changed delivery's differences from approved findings | Data Profiling (`compare`): `drift.yaml` | [Refining Rules](../refining-rules/SKILL.md) decides each change; the approved findings stay as they are |
| A part's class, master entity type or code set, which identifiers decide identity, the final outputs and their current/history scope | [Data Modeling](../data-modeling/SKILL.md), from approved findings | The class tests, the new-kind tests ("Identify an MDM entity type") and `identifiers.pairs` are its evidence; a proposed entity type stays a draft until the operator rules |
| The mapping that converts each field's one declared shape, source and merge rules, the plan of parts, silver tables, the catalog summary and its timing, RDM code set versions | [Data Onboarding](../data-onboarding/SKILL.md) for a new feed; [Refining Rules](../refining-rules/SKILL.md) for a live one | They run `catalog` and the RDM steps in [CODE-SETS.md](CODE-SETS.md) from the approved findings |
| Engine checks, `on_fail`, and the fix or steward decision on an invalid row | [Data Quality](../data-quality/SKILL.md) | It reads the `quality` items and `invalid_rows.jsonl`; the profiler's proposed fix and its evidence are inputs, not a decision |
| Exposure eligibility | [Final exposable tables](../data-platform/FINAL-TABLES.md): Data Modeling defines the outputs, Data Onboarding records the approved selection | The report's trace of each candidate ("Exposure tags follow requirements and mappings") |
| The proof level a merge change needs | [MDM Engineering](../mdm-engineering/SKILL.md#choose-the-cheapest-proof) | The batches picked by kind ("Choose a proof sample by kind") |
| A field's source order, and the matching rule for an id made from a name | Data Onboarding or Refining Rules, with the operator | The measurements of [SOURCE-RANKING.md](SOURCE-RANKING.md) and [NAME-IDS.md](NAME-IDS.md) |

## Silver fields

Operator. This is the rule the silver spec follows.

- A number is a silver field when it is filled on any row. The column profile
  records its minimum, maximum, how many values are zero, how many are
  negative, and, for a decimal or fraction, the most decimal places seen.
  Cardinality (`unique`, distinct divided by filled rows) near 1 is an
  identifier; near 0 is a category or a repeated measure.
- An identifier is a silver field: the record key, a code, a link, a date, or
  a name. A check digit and a second unique shape are recorded on
  `identifiers`, as data-onboarding's identifier types already expect.
- Commentary is text that is not an identifier. It is a silver field only when
  it is material: filled on at least half the rows, at least two values, and
  the most common value is under nine tenths of the filled rows. A constant
  sentence, an empty column, or a rare note stays in the column profile and
  stays out of the silver spec.
- **Name a field from what its values hold:** record its value shapes with counts and propose a name that says it. Numbered fields (years, months 1 to 3)
  are one measure repeated over the heading the data gives; a position count (cell, row, column number) never names or keys a field: never `value1` or `column_number`. Statements: [STATEMENTS.md](../data-modeling/STATEMENTS.md).
- When the five class tests do not pick one class, the part's class is
  `silver`. The tests stay in the findings. The run still writes the silver
  fields. It does not stop to ask which class the part is.

## Exposure tags follow requirements and mappings

[Final exposable tables](../data-platform/FINAL-TABLES.md) is the rule for
managed mirroring and AutoOntology, its eligibility and its review checkpoint.
This skill supplies the evidence, from the one profile:

- In `REPORT.md` and the onboarding handoff, trace each candidate output to the
  requirement it serves and the source-to-final mapping: source part/fields,
  transformations, destination table/fields, grain, keys, master links, time
  roles, sensitivity and applicable quality checks, with the requirements and
  mapping versions.
- Where mapping or approval is not yet available, record the candidate and the
  missing evidence; do not tag it as final. A profiled class, store suggestion,
  table name or catalog certification is not an exposure tag. Do not add
  unsupported fields to `findings.yaml` or a table spec.
- Reuse approved findings without another data scan; a changed requirement or
  mapping reopens only the affected selection.
- This skill grants no access, applies no live tag, creates no mirror and
  starts no ingestion.

## Every date, number and identifier has one written shape

Standing rule, worked [adaptively](../adaptive-profiling/SKILL.md) and lean against
[the seven wastes](../data-platform/SKILL.md#the-seven-wastes).

- **A stand-in for "none" in an identifier column (the filers' own text, all zeros, all nines) is nulled in every source rule that reads
  the column**, so the record falls through to its next identifier; it is never left as a key that fails a link test.
- **Start from what the profile already holds** (Motion, Over-processing). The
  column profile records each field's shape counts; read them before touching
  the files again. A field with one shape on every filled row is done.
- **Widen only where the sample says so, and stop when it converges.** A
  seeded sample first; read a field in full only when the sample shows two
  shapes, a shape the mapping does not parse, or rows that fit none. One more
  pass that adds no new shape ends that field.
- **Check only the fields that feed a silver field, a key, a link or a
  matching rule** (Over-production). Commentary and fields no step reads are
  left alone.
- **One answer per input field** (Inventory). Two mappings reading the same
  input field share the result: profile the field once, and a test feeds both
  mappings the same record and compares what they give.
- **Report counts, never a value from the data:** the shapes seen, each
  one's count, and the rows that fit none.
- **The mapping fixes it** (data-onboarding's **map**, or refining-rules for a
  live feed): one declared shape per field, converted once, to the
  same calendar form wherever sources share an entity type (a date is `YYYY-MM-DD`). A
  row that fits none becomes none and is counted, never guessed.
- A profiled number is typed `BIGINT` (integer), or exact `BIGDECIMAL` in code and
  `NUMBER(precision, scale)` in a database (decimal), never a float; the profile
  records the digits and decimal places that set the precision and scale.
- **Carry the result forward** (Waiting, Defects): the shapes go in
  `findings.yaml`; `compare` reports a field whose shape counts moved, and only that field is checked again.

**A date is never stored as text.** A text column whose every value is a date, in any spelling
`scripts/profiling/date_formats.py` lists, is profiled as `DATE` (`TIMESTAMP` with a time, with its time zone),
and its findings name the `date_formats` that hold it. A doubt is resolved before it is asked: a day above 12 in
the column, then the day or month order of the table's other dates, then of the whole input; a two-digit year by
the years of the other dates. `date_settled_by` says which. Only what stays in doubt is a question for the
operator, answered with the format the source documents. Three short numbers with dots or dashes (`1.2.10`) and
eight digits are dates only in a column named one. A spelling the list lacks is a line added there and a case in
`tests/contracts/test_dates_stay_dates.py`.

## Periodic data sets and tables of people

A source published each month or quarter is profiled across every retained delivery, and a table that holds named individuals reports what
decides a person master: read [PERIODIC-AND-PEOPLE.md](PERIODIC-AND-PEOPLE.md).

## Choose a proof sample by kind

Any proof on a large delivery starts from the smallest set that could prove the claim wrong, and a
full run needs a named reason: the data itself is the deliverable, or it is the last check before
something is deleted. Pick the sample by kind, since a random share misses the rare records that
break things. A random sample only estimates a rate.

1. Name the claim, and the kinds of record that behave differently under it, rarest first: records
   reaching two masters, value clashes, name matches, waiting and set-aside records, new masters.
2. Score every file or batch read-only, counting each kind. Scoring reads and merges nothing, so a
   full pass is usually seconds a batch and is what makes the choice reliable.
3. Take the batch richest in each kind, a rare kind whole, and one ordinary batch.
4. Say which kinds had no records, so the report names what the sample cannot prove.

## Hard stops

A shared rule names its home beside it; the rest are this phase's own. This list grants no permission.

| Never | Instead |
|---|---|
| Approve findings for the operator, or record words they did not say | Ask one question, wait, record their exact words with `approve`; `compare` refuses findings without it |
| Guess a class, key, link or master domain from a label or a single row | Report measured tests, source/parent grain, cross-source evidence and unknowns. One row can show shapes but not uniqueness, lifecycle or shared use; a `master` class is a candidate, not a domain verdict. |
| Treat NER as entity resolution or a standalone Data Scientist/ML phase | Use a portable local script only as a companion to profiling captured text; `profile_data.py` remains structural. NER yields mentions, not identities. Keep text private and hand resolution to Data Modeling/MDM under approved rules. |
| Print or keep a database address, a password or a raw personal value | Put the address in an environment variable (`env:<VARIABLE>`), never printed ([data-platform hard stops](../data-platform/SKILL.md#hard-stops)); a personal column's samples are masked to their shape; the run's working copy is deleted when it ends |
| Commit or publish `REPORT.md`, `findings.yaml`, `invalid_rows.jsonl`, `fingerprints.json` or `drift.yaml` | Keep them on the machine, outside the repository: a non-personal column's top values and failing examples are values from the data, and a short key can be found again from its hash. Only `catalog`'s `profile.yaml`, names and counts, is public (`CLAUDE.md`, "Commits, PRs and secrets") |
| Request anything from a provider (its site, API or documentation) | Profile the local copies only; a capture or a fact that only the provider holds is a blocker named to the operator ([data-platform hard stops](../data-platform/SKILL.md#hard-stops)) |
| Edit the profiler's code while profiling a source | A gap in what it measures is a profiler fix: write its ticket and ask before coding ([data-onboarding hard stops](../data-onboarding/SKILL.md#hard-stops)) |
| Pin a finding on one source or one domain | Use the tests; names in this skill are generic (`CLAUDE.md`, "Build generic") |
| Start a long pass silently | Say the size and the time estimate first (the run prints both); `CLAUDE.md`, "Long steps and runs", holds the rest |
| Profile the same inputs twice | Profile once; reuse the findings while the inputs and the profiler are unchanged ("Profile once", below) |
| Ask several questions at once | Ask one, in plain words, with your recommendation ([data-onboarding hard stops](../data-onboarding/SKILL.md#hard-stops)) |

## Run this phase

Use this phase for every new captured data set. Use `compare` only when a
delivery changes after its findings are approved. Start with the capture
inventory: name every input and its local file, folder, archive or read-only
database location; retain the capture hashes. Bring the existing `entity-types`,
the declared identifier types (`rules/identifiers/*.yaml`, the only place an
identifier's format is written) to check against measured identifier shapes, and the
intended `--limit-gb`, `--sample` and `--seed` settings. Read the entity types with
`bezalel context entity-types`. Hashes are recorded by `run` in
`dataset.profiled_with`; do not substitute a provider lookup for a missing
capture.

**Captured files or archives:** From `scripts`, run `uv run --with duckdb --with pyyaml python profile_dataset.py --task <private task.json>` with the caller's registered scope and retained capture hashes. See the command's `--help` for the task schema.
Advance only on exit zero and a receipt from that invocation. Keep it private; `--reuse <caller-retained receipt.json>` verifies the same task without re-profiling. Chat text is not a receipt.
On refusal, keep the existing output and report the mismatch. Register a new task and output for changed captures or settings; compare against the approved baseline after approval. Advice alone needs no call.

For a captured folder or read-only database input, use the profiler directly. A database input names what it reads, `env:<VARIABLE>#<schema>`
(each table of a schema) or `env:<VARIABLE>#<schema>.<table>`, comma separated: the address stays in the variable, no system catalog is
listed, and each table is read through SQLAlchemy into a working copy the run deletes (an empty text reads as none). Add `--with sqlalchemy` and a `--with` for the driver the
address names; a table over `--limit-gb` is listed as not read.
Run these commands from this skill's `scripts` folder:

```sh
uv run --with duckdb --with pyyaml python profile_data.py run --name "<data set>" \
  --input <name>=<folder|database file|env:VARIABLE#schema.table> [--input ...] \
  --out <private folder> --entity-types <existing kind>,... [--limit-gb 5] [--sample 100000] [--seed 0]
```

This writes private `REPORT.md`, `findings.yaml`, `fingerprints.json` and
`invalid_rows.jsonl`. Read `REPORT.md`; review measured class/tests, keys,
identifiers, links, embedded-entity evidence, time roles and unknowns. Ask any
remaining question one at a time and record the answer in `findings.yaml`.
Before approval, follow [VISUAL-REVIEW.md](VISUAL-REVIEW.md) to make a private
Archify page and show it with the report. Wait for explicit approval in chat;
the page is read-only, not consent. Then record the operator's exact words:

```sh
uv run --with duckdb --with pyyaml python profile_data.py approve \
  --findings <private folder>/findings.yaml --by "<operator>" --words "<their exact words>"
```

Stop if no suitable captured copy exists, an input cannot be read, or a fact
exists only at a provider. Report unreadable inputs; do not profile around them
silently. Do not replace approved findings with changed inputs: use the
supported compare command instead:

```sh
uv run --with duckdb --with pyyaml python profile_data.py compare \
  --approved <approved private folder>/findings.yaml --input <name>=<new delivery> [--input ...] --out <new private folder>
```


Compare requires approved findings and writes private `drift.yaml` to a separate folder. It refuses before writing if resolved `--out` is the approved folder, preserving the findings and adjacent artifacts. Hand its changes to Refining Rules.
Hand approved new-dataset findings to Data Onboarding, with `quality` and `invalid_rows.jsonl` available to Data Quality. Keep these evidence files outside the repository.
The Hard stops above remain in force throughout this route.

## Tell the discovery story as you work

**Coordination note for every LLM:** keep this section when editing the skill;
read its latest version first, and change it only on the operator's explicit
instruction. Operator: live narration; then "fix the skill to be
more story telling ... i need to know what it is finding no more ... discussion
and slop".

Tell the operator what the data is, as you find it. Every update is a finding:
what the data turned out to be, its numbers, and what that means.

- **One finding, with numbers, and its meaning.** "Every order names its
  supplier: 63 suppliers by an issued id, one name each. The supplier is an
  entity carried inside the orders."
- **No process talk.** Do not announce commands, say what you will check
  next, explain why you chose a step, think aloud or restate the plan. Name a
  step only when it blocks the story (a refusal, a failure) or will take long:
  then once, with its size and a measured time estimate.
- **Say when evidence overturns an earlier finding**, in one sentence.
- **Mark what is not proven**: "measured" against "not yet tested".
- **While a command runs**, give an update at least every 60 seconds: a new
  finding, or the stage and elapsed time if there is none. Start long commands
  in the background and check at most every 30 seconds.
- **At the end, tell the whole story in a few lines**: what each part is, how
  the parts connect, what is unresolved. Then ask the one question. Approval
  still comes only from the operator's exact words.
- Mask sensitive values, as Hard stops require.

Not: "I'll check the key candidates next, then look at links." Instead: "Each
order line is identified by its order and its place in the list; no column of
its own is unique."

## Setup

Run the commands from this skill's own `scripts` folder, with DuckDB as a transient tool (nothing is installed into the platform):
`uv run --with duckdb --with pyyaml python profile_data.py --help`.

## Modes

| Mode | What it does | Output |
|---|---|---|
| inventory | Lists every input, its format, size and parts (nested lists become child parts; equal-length lists of records stay separate parts, and only lists of plain values are read as a table stored by column) | `dataset.inputs`, parts |
| profile | Exact counts per column: fill, distinct, cardinality (`unique`), shape, length, top values; for a number, zero rows, negative rows, and decimal places | `columns` |
| entities | An entity carried inside another part (an identifier-shaped column that repeats, with a name-like column of the same object that follows it on at least 95% of rows) becomes its own part, one row per identifier; the part it came from links to it. An id with only a name is a code with its label until other attributes show otherwise | `derived_from` |
| keys | The record key: one unique column, else the smallest unique set of up to 3; a designed key when none exists (a nested record with none of its own: its parent's key and its place in the list, which classification counts as a key) | `record_key` |
| links | Each column pointing at another part's key (inclusion ≥ 0.9), with cardinality and evidence; a column that names another entity than its row's own (a master fund, an alias id) is measured against the parent feed's listing across its periods, and its inclusion is declared at that measured share, never 1; a composite key two parts share by column names is compared as text, since each part reads a column as a number or as text on its own evidence | `relationships` |
| classify | The five classes, each from named tests. When the tests do not pick one class, the part is `silver` and its fields are still recorded | `class`, `confidence`, `tests` |
| hierarchies | Per source: parent columns, functional dependencies, code nesting, separate level tables (a list naming its coarser list); a yes/no flag, or a dependency that holds by coincidence (a near-constant parent, or child values seen once), is listed apart, never a hierarchy | `hierarchies`, `dependencies_not_hierarchies` |
| time | As of (valid from/to), as at (record time), event time, time series | `time` |
| sensitivity | none, personal, sensitive personal, each with its signals: words in the column's name, detectors on its values, a vote over its values (a column named for people whose values are mostly people's names), and whether the part describes people (then its address counts too); samples masked, and free-text samples too, since a sentence can name anyone. An identifier whose provider bars users from seeing it is `personal` in effect: the platform processes and stores it in full and masks it in everything a user sees (samples, catalog text, answers, published views); it is never refused or dropped | `sensitivity`, `sensitivity_signals` |
| quality | Every data quality rule each part needs on every load, with the rows that fail it: a defect when above 0, a rule the clean data passes at 0 (a key column filled, an identifier's one shape or check digit, a link that resolves, a code list); masked examples; each invalid hierarchy row marked with an evidence-backed fix or "needs steward" | `quality`, `invalid_rows.jsonl` |
| code sets | The RDM code sets the data set needs: each existing or proposed set, the columns that use it, how many codes | `code_sets` |
| suggest-store, silver | Advice: MDM, RDM, MDM relationships, silver, bookkeeping; a silver table spec per part under "Silver fields" (a master's rows link to their own master) | `store_suggestion`, `silver` |
| catalog | From approved findings, the public summary the Data Catalog shows: every part's silver fields and quality rules, and the code sets; names and counts only. It declares every part as a silver table, landed or not, and two parts may name one table, which the catalog's profile check refuses; so data-onboarding writes it when a part lands in silver (its **plan-parts** step) | `sources/<source>/profile.yaml` |
| report | `REPORT.md` and `findings.yaml` | files |
| approve | Records the operator's approval in their exact words | `approval` |
| rank sources | Several sources of one entity type, joined on the identifier they share: per field, how much each fills, how often it states one value, how often each pair agrees; a recommended source order (`rank_sources.py`, below) | `ranking.yaml`, `RANKING.md` |

- **Profile once.** The findings record what they were made from
  (`dataset.profiled_with`): the profiler's sha256 and its DuckDB and Python
  versions, the data set's name, each input's location and sha256, and the
  run's settings. A run into the same `--out` with all of them unchanged prints
  `reused` and changes nothing, so an approval stands. Anything changed profiles
  again (`--again` forces it), but never over approved findings: compare the
  new delivery, or profile into another `--out`. Any change to the profiler's
  code counts, so after a fix say which sources it changes and profile only
  those. A database input has no file to fingerprint, so it is always profiled
  again.
- **Resume from the source log.** Use the onboarding log's `## Resume` record ([Data Platform resume](../data-platform/RESUME.md#the-record)); do not make a profiling state file. Record mode, input fingerprints (`unfingerprinted` for a database), profiler version and sha256, settings, the private output folder, each output path and sha256, applicability, and the next unchecked action. `run` retains `REPORT.md`, `findings.yaml`, `fingerprints.json` and `invalid_rows.jsonl`; `compare` also retains `drift.yaml` and names the approved baseline. Names, paths, hashes and counts only.

  Reuse only when input identity, profiler, settings, output paths and hashes still match and the findings are applicable. The captured-file gate returns `reused_verified`; the direct profiler returns `reused`. A missing or changed output, input, profiler or setting reopens unapproved evidence: keep the old files and write the new run to another folder. Do not replace approved findings; a changed delivery uses `compare`. A database input cannot be reused. If an artifact cannot be checked, the phase is blocked. Leave unfinished review or approval unchecked. Hand the next action to Data Modeling, Data Quality or Data Onboarding as the findings require.

  A matching completed `run` with `review findings` unchecked resumes at review. A changed input hash before approval starts a new `run`. A missing `REPORT.md` is not a reusable phase. After an approved delivery changes, keep that baseline and `compare`; hand `drift.yaml` to Refining Rules. The genericity check does not exercise this.
- **One run captures everything**. The one run's findings are
  the only profiling every later step reads:

  | Consumer | Findings it reads |
  |---|---|
  | MDM | `class`, `kind`, `record_key`, `identifiers` (shape, check digit, join or cross-reference), `relationships`, `master_data` hierarchies, `time` |
  | RDM | `code_sets`, `reference` hierarchies, `code_lists` |
  | Data quality | `quality` (every rule with its failing rows), `invalid_rows.jsonl` |
  | Data catalog | `catalog` (`profile.yaml`), from approved findings |
  | Silver | `silver` (a table spec per part), `sensitivity`, `time` |

  Before the run, make sure it can finish and leaves nothing to ask the data
  again:
  - pass every input of the data set in one run, so links between its parts
    are measured;
  - a data set published as one file per period (a quarter, a month) with the
    same tables: profile one delivery, the largest, and `compare` each other
    one against its approved findings. Run as several inputs, each delivery's
    tables are parts of their own (a table whose name an earlier input took
    gets its input's name in front), and keys and classes are counted per
    delivery, not over the data set;
  - pass the existing entity types (`--entity-types`);
  - check that no limit is below the inputs' sizes.

  A question the findings leave open goes to onboarding's one test or Proving
  Run, never to a second scan of the data. A gap in what the profiler
  measures is a profiler fix with its own ticket, written before any code
  (Hard stops), used on the next source.
  Never re-profile a source whose findings are already approved just to fill
  that gap.
- **One data set per source.** Profile each source into its own `--out`, so a
  change to one source, or a fix to a rule only one source needs, profiles that
  source alone. Before profiling, look for findings that already cover the
  inputs (an earlier `--out`) and reuse them. After a profiler fix, profile
  again only the sources the fix changes, and say which and why.

- **Formats:** CSV, Parquet, JSON (an array, one object per file, or an object
  wrapping one list), JSON Lines, XML, zip members (a zip of CSV or Parquet
  files gives each member as its own file; a readme or metadata file beside
  the tables is listed under `dataset.not_read`), a SQLite or DuckDB file, or a
  read-only database whose address is in an environment variable, from the schemas and tables the input names.
- **Objects keyed by data:** an object with at least eight nonempty record
  values sharing the same immediate fields and value kinds is inferred to be
  a dictionary of records. It becomes a child part: `_key` keeps each key,
  `_value.<field>` keeps its fields, and the parent row and position keep its
  provenance. A dictionary at the document root uses an `_entries` child.
  Smaller, empty or mixed-shape objects keep their dotted columns. This is a
  reading inference, not a proved business key or class: check the resulting
  parts in the findings before approval. Reuse existing approved findings;
  this reader change calls for a new profile only of affected, unapproved
  inputs, not another scan of unrelated sources.
  Full-scan numeric text promotes only to exact fitting types; sampled numeric text stays exact VARCHAR and its range/scale is not a full-column proof.
  Source-typed signed-width integers may widen to BIGINT; unproven HUGEINT/UBIGINT and full-scan values outside BIGINT stay exact text in Silver.
  Values over HUGEINT or 38 decimal digits stay text. A keyed field mixing large integers and fractions is refused by name. Never use DOUBLE.
- **Unreadable tables:** a CSV that is not UTF-8 is read as Windows-1252 (else
  Latin-1); its input's `encoding` says so, marked inferred, with the first byte
  that is not UTF-8, and `declare` gives the reading contract's `read.encoding`
  (none when only Latin-1 reads it). Each CSV is read once more with the standard library to
  prove it has one shape (no skipped preamble, every row the header's field
  count, quotes that close). A table that fails, or that the reader cannot
  read, is listed under `dataset.not_read` with the reason, and the rest is
  profiled. Report each one; never profile around it silently.
  These checks read each CSV in full several times, even when it is sampled:
  about three times as long as a plain read (88 MB, 2 million rows: 9 s, not 3 s).
- **Size:** inputs up to `--limit-gb` (default 5) are read in full. A larger
  one is read once into a seeded sample, then read again in full for its key
  candidates. The run prints the estimate before it starts.
- **Entity types:** pass the master entity types that already exist, read from the RDM code
  set `entity-types` (`bezalel context entity-types`), and ask AutoOntology for a few of
  the part's names (the auto-ontology-product-query skill), so a
  matching part is not proposed as new. See "Identify an MDM entity type" below.
- **Code sets:** before proposing a code list as new reference data, look for
  it: `bezalel rdm list`, then
  `bezalel context <code set> --search "<a label>"` on a few of its
  values.

## Identify an MDM entity type

An entity type is the category of a golden record. The list of entity types is
reference data: it classifies the golden records (DAMA: reference data classifies other data; master
data describes the entities), so it is the RDM code set `entity-types`, beside `mdm-relationship-types`,
whose types name the entity types at each end. An entity type is rules, one file per code (`rules/merge/entity_types/<kind>.yaml`);
how each source's records are matched to it is in that source's `merge.yaml`. MDM products keep the same split: an entity type is model
configuration, and code lists live in reference data management (Reltio's entity types and lookup
types). Nothing else holds a list of entity types.

For each `master` part and each `silver` part whose `master` tests tie for the top score above 0.5, report an entity candidate and preserve `silver`.
Record available evidence for Data Modeling's three new-kind tests: independent references; an own identifier or designed key persistent across deliveries; and no existing entity type or identity namespace match.
A single `run` cannot prove persistence; absent tests or source evidence stays unknown. Widen only signals that can change the handoff and stop when a pass adds none.
For the private aggregate review page, follow [VISUAL-REVIEW.md](VISUAL-REVIEW.md).
The run may draft `proposed_kind` for a top-level `master` part with no matched entity type; its generated question may recommend yes from class tests.
Treat both as provisional, not approval or proof of persistence.
Hand approved findings to [Data Modeling](../data-modeling/SKILL.md#2-a-master-part-its-entity-type), which checks existing entity types and all three tests before proposing a code.
The operator decides; Data Onboarding publishes the approved mapping and rules.

A code with `golden_records: false` has no rules file and no golden records: a classification rule labels
held-back records with it as the entity type they probably are, the evidence for onboarding it later. Before
removing an entity type, count the held-back records labelled with it and the rules that name it: it is unused only
when both are zero.

## An id from a name: only when no id exists

Ids and cross-reference ids always come first. Read [NAME-IDS.md](NAME-IDS.md) only for records that carry no id in either source.

## Rank several sources: which one a field trusts first

Read [SOURCE-RANKING.md](SOURCE-RANKING.md) when an entity type has more than one source and a field's priority order must be set: measure the sources together, never rank by hand.

## How to work

Follow [Run this phase](#run-this-phase) for capture, commands, approval and
stop conditions. Read `REPORT.md` first, then inspect every silver field,
designed key and proposed entity type in `findings.yaml`. Ask each open question one
at a time with a recommendation; record the operator's answer in its `answer`
field. Claude asks each open question through the built-in AskUserQuestion tool; approval of the findings stays the operator's own words, typed in the chat. Hand approved findings to the owner listed in
[Decisions, artifacts and handoffs](#decisions-artifacts-and-handoffs). Data
Onboarding writes the catalog summary as each part lands in silver; Data
Quality takes the `quality` items and `invalid_rows.jsonl`.

## Reference data: a draft code set in RDM

A part classed reference data becomes a draft code set version, which only the operator approves. Data-onboarding (a new feed) or refining-rules (a live one) drafts it from the findings' `code_sets` by [CODE-SETS.md](CODE-SETS.md).

## Reading the findings

The schema is `docs/specs/profiling/findings.md` in the repository. The parts
that matter most:

- **class and tests:** each part's class, with every test, its measured value,
  and whether it passed. Confidence is the share of tests passed.
- **record_key:** `found: true` is a key in the data; `found: false` is a
  design (a parent key plus the place in a list, or a surrogate with its rule)
  that needs approval.
- **identifiers:** other identifier-shaped columns. A check-digit family is
  named when its pass rate is at least five times chance and at least 99%
  (clean), or at least 50% (`defective`: the failing values are mistyped or
  invented identifiers, handed to quality, and the column is still issued);
  the family names are the ones an identifier type is declared with
  (data-onboarding [REFERENCE.md](../data-onboarding/REFERENCE.md),
  "Identifier types"). `cross_reference` means "propose for the MDM cross-reference
  table": lookup only, never used to join (a Dataset Contract's
  `cross_references`, in data-onboarding [REFERENCE.md](../data-onboarding/REFERENCE.md)).
  On a master part, each identifier's `pairs` says how it pairs with every
  other identifier on its rows or on a part linking to them: one to one,
  several either way, none, or one holding the other. A second joining
  identifier's matching rule is decided from these counts, so the data is
  never scanned again for them.
- **relationships:** `onboard: together` is mastered with its master (a link
  part between masters, or an attribute list); `separate` comes after.
- **hierarchies:** `reference` hierarchies group codes in one code set (RDM);
  `master_data` hierarchies are relationships between master records (MDM).
  `invalid_rows` are rows that break the rule; each is marked in
  `invalid_rows.jsonl` beside the findings, never dropped. Each part's key
  sample for `compare` (hashes only) is in `fingerprints.json` beside them;
  keep it with the approved findings.
- **silver:** the table spec for every part, under "Silver fields". Its links
  point to master parts only, each with an empty `kind` and `source_code` that
  data-onboarding fills; a master part's rows link to themselves by their key,
  and silver finds each master by a join on the master binding.
  Creating the table from that spec is data-onboarding. This skill does not create the table.
- **code_sets:** the RDM code sets the data needs, one per existing or
  proposed set, with every column that uses it (see "Reference data", below).
- **catalog:** once approved, `profile_data.py catalog --findings <folder>/findings.yaml
  --out sources/<source>/profile.yaml` writes the public summary; the
  Data Catalog (`bezalel rules catalog`) shows it as the `silver` and
  `rdm` databases. It holds names, types and counts only: never an example, a
  top value or a check's values, since the repository is public.
  A table onboarding registers (`sources/<source>/silver-*.yaml`, what
  `silver register` makes) replaces the profile's proposal of the same name, so
  the catalog shows each table as it lands, with its MDM id, quality and load
  time columns; a source with a registered table and no profile gets its silver
  schema from the specs alone.

## Compare a new delivery

refining-rules runs this before changing a live feed. It profiles the new
delivery and lists each difference from the approved findings in `drift.yaml`:
parts, columns, types, fill rates, sensitivity, keys, links, code counts,
codes not in an approved code list, hierarchies, volume, and distributions
(a code's value shares by population stability index, a number's or date's
quantiles by Kolmogorov-Smirnov distance; findings approved before
distributions were kept are compared without them). Each item names the skill
that handles it (data-quality, refining-rules or rdm).

```
uv run --with duckdb --with pyyaml python profile_data.py compare \
  --approved <approved folder>/findings.yaml --input <name>=<new delivery> [--input ...] --out <new private folder>
```


It refuses same-folder output before writing and rejects findings that are not approved. Key persistence (the same record
keeping its key between deliveries), snapshot-or-changes and the refresh rate
need two deliveries: a single run leaves them for `compare`, which
measures them from each part's key sample (`deliveries` in `drift.yaml`).
Versions per key are measured in one delivery when the key holds a time.

**Read drift against the files first.** Before acting on a `column_new` or
`column_missing` item, compare the header lines of the part's table in the
approved delivery and the new one. When they match, a column new or missing
on a derived part (`<PART>.<COLUMN>`, an entity found inside a part) is how
the profiler cut that part from this delivery's values, not a change in the
file. Volume, fill and distribution items follow what each delivery covers: a
yearly report lands in the period its year ended, so periods differ in size
and mix. Keep the items on the columns the onboarded parts read, and write
them to the log by name and count, never a code or value from the data.

## Examples

- A folder of eight CSV files from a sales sample (customers, products,
  stores, a calendar, exchange rates, orders, order lines, sales) gives three
  master parts, a calendar reference part with its year > quarter > month
  levels, a daily rate series, and transaction parts linked to the masters.
- A legal-entity register (one large zipped JSON file) and its parent
  relationship file give a master part keyed by a 20-character identifier with
  a mod 97-10 check digit, and a relationship part whose two ends point at it,
  forming a master data hierarchy per relationship type.
