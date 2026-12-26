# The two targets: MDM and silver

Part of the `data-onboarding` skill: [SKILL.md](SKILL.md) says when to read this.

## Which target a source goes to

Decide the target for each part from what it is, before writing any reading. Every part goes to exactly one place; a
source with several kinds of part is several parts.

| The part is | It goes to | Its id and links |
|---|---|---|
| A thing that persists and is referred to by other records | MDM, as a master of its entity type, through a Dataset Contract and the entity type's merge rules | MDM issues the id; the source's own key is kept as a cross-reference |
| A code list | RDM, as a code set; a master keeps its values as filed until a meaning is needed | The code is the key |
| A transaction or event that happens to a master | Silver, one table of its own facts | A link key to each master it names; the master's MDM id is found by a join on the master binding, never copied onto the row |
| A published reference table | RDM when other records take a meaning from its codes, silver when it is only looked up | A link key, or none |
| Run bookkeeping (what was captured, when) | Bookkeeping or the Change Journal, not a source | None |

- **An event is never a master.** Its table holds its own facts (its kind, dates and document names) keyed by its own
  identifier and the key of each master it names; a record naming several masters is one row each. A table of a
  document's content is its own part with its own link.
- **An id an MDM master issues is never stored on a silver row.** A master field lives on its master only, so a later
  merge that changes the master cannot leave a row pointing at a stale id.
- **A part that needs no request of its own** (rows read from files another source already captures) takes those
  captured files as its input and adds no capture step.
- **A list of kinds is data.** A source of several kinds of event takes them as a list in its reading, so adding one is
  a line and one test, never a copy of the source.
- **A family of kinds is one pattern.** Where the provider names kinds with variants (an amendment, a transition or
  an older form), the reading selects them with one pattern and records the family and the amendment as columns; the
  proof counts the reading's rows on real captured files against an independent count of the same files.
- **A list a row owns, read as the provider writes it** (a comma-separated list of items), stays text as filed until a
  reader needs its members; then it becomes a child table, never JSON in a column.
- **A list inside a record is keyed by its place in the list.** The reading declares the spec's key, and a key holding the
  item's value refuses the whole file when one record repeats a value. Keyed by position, each item lands as filed.
- **A table is landed by the source that holds its spec.** A second way to fill it from another source's captured
  files is another target of the spec's source, whose `inputs.yaml` names those folders; the load refuses a target that
  lands another source's table. Before choosing which file fills a row, count on real files that it lists the rows
  expected: a party's own list may leave out what others file about it, while each document's own header names it.

- **A silver spec's `load_mode` is `upsert`.** Landing inserts a new key, updates a changed row and leaves an equal row
  alone, so the same rows landed again change nothing. `append` is not used: it refuses a changed row, and a provider
  restates fields between captures (an acceptance time changed on about one in eight shared rows, a document name on a
  few), so every later capture folder, daily or initial, can deliver a key seen before. `snapshot` is for a table a
  builder command rebuilds whole: a file read in pieces lands each piece as its own delivery, and a snapshot would keep
  only the last. Where a provider's full file drops a row to withdraw it, give the row the publication's date as a column,
  so a row older than the newest publication reads as withdrawn. A table already registered as `append` moves to `upsert` when its source is next
  touched: the registration records the new mode over the held spec, since the columns and key stay the same. A changed column, key or partition is a new table; an added [index](../performance-tuning/SKILL.md#find-missing-indexes-and-wrong-column-types) is created in place.

### Three decisions for every source, written in the onboarding log

1. **MDM:** which entity types the source masters, or "none": a source of events masters nothing and finds each master by
   its link key.
2. **RDM:** each code list the source reads or adds, with where its meanings come from; a code whose meaning another
   record takes belongs in RDM, and a list that needs the provider's page waits for the operator's permission for that
   request.
3. **Silver:** each table, its grain and its link keys.

**Complete, a must.** The three decisions together account for the whole source: every master data field is on its master,
and every other fact the source carries (each table, each column, each member of a delivery) is in a silver table. A
decision that leaves data out names it, and stands only with the operator's word recorded in the onboarding log; "no
question needs it today" is not that word. Check it by listing the source's tables or members and where each lands.

**Design every silver table simply: KISS and the seven wastes, a must.** A table is the source's own table, landed; nothing
more. Check each table against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) before its spec is registered:

| Waste | In a silver table | Instead |
|---|---|---|
| Transport | A table rebuilt from another table's rows, or a copy of a master field or a parent's column | One table per source table, each fact once; a join answers the rest (Gold, a view) |
| Inventory | A staging, summary, history or pivot table beside the real one | Only the landed table; a derived view is a Gold requirement, built when a question needs it |
| Motion | A column filled by a lookup in the reader that the parent record's own key already gives | The file's key and its parent's key, as filed; the link says where the master is |
| Waiting | A landing that needs a merge or another table loaded first | Land the source key only; the master is found by a join on its link |
| Over-processing | Splitting, merging, renaming by hand or recomputing what the file states | The drafter's measured types and the file's grain; hand work is the names, the definitions and the key |
| Over-production | A column, index, check, link or table no reader uses | A table keeps every column the file carries (complete, above) and adds none; a link and a check only where a reader needs them |
| Defects | A key that two rows can share, a type guessed, a row count never compared | The key is the file's own plus the parent's, and a row number where the file has none; compare every table's rows with its file's |

The grain is the file's, the key is the file's, the types are measured, and a table has one link, to its parent. When the
design seems to need more (a joined column, a second link, a table of its own for a code), it is the over-engineering this
table refuses: record the question in the onboarding log and ask the operator.

**Meaningful names, a must.** A silver table, its readers and its columns are named for what they hold, in the words of the
source's own form or standard (`CONTEXT.md` first), never for the provider's file, section or column code: a table is "the
auditors of a private fund", not a schedule, a section number and a letter. The provider's code stays in the table's
`definition` and each column's `source`, so a reader finds a table by its meaning and by its code. A column is named for
its meaning too, never for its position or a number (`value1`, `year2`, `column_7`) nor the provider's column code: the
name says what the value is (the price, the fiscal year, the amount held), and one column is split or described until it can be named
so. A row that holds several numbers by position (cells of a table row, a number for each month of a quarter) is
read into one row for each number, keyed by the heading the data gives it (its period, as filed), never by a count of its position, or each column is
named for what it is (`sales_flow_first_month`). Before a spec is registered, every column's name is checked against the profile of its values: the name says
what they hold.
Spec registration and `rules check` refuse a position name. A drafted spec (from profiling) is renamed before it is registered. The name is the source's
own term, not an invented one. The agent picks each name by this rule and lists them in the onboarding log; the operator reviews the
list in the pull request and changes a name by saying so, and is never asked to choose a name. **Short and business-friendly:** the name
starts with the short name of its source or form, so tables of different sources never clash and a list says where each comes
from, then the one or two words a business reader would use for what a row is (`<source>_<term>`); never the item number,
the section title or a whole sentence. Propose the shortest name that is still clear, and give the longer official name in the
table's `definition`. Reports, tickets and replies name a table
by its meaning too; a code alone is not a name.
The standards are in [NAMING.md](../data-modeling/NAMING.md). A source of statements (income, balance sheet, cash flow) follows
[STATEMENTS.md](../data-modeling/STATEMENTS.md): one row for each number, one table for each statement, keyed by the period heading.

**Draft many tables of one delivery from their header rows.** For a ZIP of CSV tables (`delimiter: tab` in the plan for tab-separated members), write a plan (table name, meaning,
members, approved column names and definitions) and run `scripts/draft_csv_tables.py --plan <plan> --out sources/<source>`:
it writes each member's reader and each table's silver spec, with column types measured over every row. A date column is typed `DATE` or `TIMESTAMP` and read with its own
formats; a doubt is settled by the other dates of the delivery and printed. What no date settles stops the draft:
the plan's `dates` states the format, or `not_dates` says the column holds no date. Never answer a stop by typing a
date as text. Review and
complete every draft by hand; a `TODO` definition is refused at review. When a table has more than one member (a
registered and an exempt adviser's file), each numbers its rows from 1, so the plan's `flavor_column` goes in the key:
without it an upsert keeps one of two rows silently. After the disposable load, compare every table's silver row count
with its file's row count; a difference is a lost row, never rounding.

### Examples (this repo's sources)

- A filing is an event: its silver table holds the form, dates, items and primary document, keyed by accession number
  and CIK, and its Company is found by the join on the master binding.
- A country or currency list is a code set; the IPO filings table takes its forms as a list, and the company filings table takes the annual, quarterly and current report forms as one pattern.

## Two targets: MDM and silver

Every step says what differs for each target.

- **MDM target.** The feed's records become MDM records through its
  Dataset Contract (`dataset_contracts` section) and its entity type's merge rules. Everything in
  this skill builds it.
- **Silver target.** A transaction or published reference part lands in a
  silver table made from its approved silver table spec (the part's `silver`
  in `findings.yaml`). The spec's links point to master parts only; fill each
  link's `kinds` (every entity type its master may be) and how it finds that master:
  `identifier` (a namespace the master holds, such as `cik`; found on any
  master of its entity types, whichever feed mastered it) or `source_code` (the
  Dataset Contract whose record key the column holds). The spec checker
  refuses a link without them. An identifier several masters may hold (one
  per trading venue) names the row's exchange column as its `venue`.
  - **One link, one Dataset Contract.** The writer finds a row's MDM id by
    the source key among the records that one Dataset Contract staged. When
    a key may have been staged by either of two contracts (one column holding
    either of two identifier types), give that column two links; each row finds
    its master through the contract that staged its key.
  - **A link's `inclusion` is its measured share.** Gold tests that at least that share of a link's filled keys finds a master
    through the master binding (1.0 when none is declared). Declare it only from that measure on a first load, with where it was
    measured, by `python <data-onboarding skill>/scripts/link_shares.py` (read-only on the mirror: each link's filled keys, those that find
    a master and the declared share); a column that names another entity than its row's own, or a placeholder in the key, is
    explained first.
  - **A master whose record key has several parts** is found by that key as
    MDM writes it: the parts as a compact JSON list (`["<part 1>","<part 2>"]`).
    Build that text as a column in the reading (`concat` of the parts) and
    test it against `adapters.record_key` on the master's contract.
  - **Keep the source's own shape for rows several parties share.** When one
    record names several parties for the same lines, land the lines once and
    the parties in their own table, joined by the record's key, as the source's
    own published data sets do; never repeat a line per party, or a sum over
    parties counts it several times.
  - **The spec goes in the repo.** Write the approved spec to
    `sources/<source>/silver-<table>.yaml` (comments carry the rulings),
    put the same spec in the part's `silver` in `findings.yaml`, and
    regenerate `profile.yaml` (**plan-parts**), so the catalog shows the table
    that is registered.
  - **Its checks are in the spec.** The data-quality skill writes them into
    the spec's `dq_checks`; a failing row lands and the landing report counts it, and a DQ check adds no column to the table.
    Checks may be added or changed on a table a store holds: register the spec again before the next load, and files already
    processed are skipped until they are loaded again with `--force`. Before an identifier check, count what it flags on a real delivery: a filers'
    stand-in for none ("N/A") is nulled in the reader (`null_if`) so the check flags only real failures, and a stand-in that is
    part of the table's key cannot be nulled, so leave that column out.
  - **A table built from other silver tables declares its build in the spec**
    (`build`), as data, never SQL text: the platform is database neutral. It
    names the tables it `reads`, its `steps` and final `select` as queries
    (`from`, `join`, `where`, `group_by`, `columns` and named operations),
    typed `values` (a rules file beside the spec may hold them, `from: {file,
    at}`, or a published RDM code set, pinned by `{code_set, version, sha256}`)
    and `lookups` of each key's master fields; the grammar is in
    `silver_writer/derived.py`. Its `derive` step names only `silver` and
    `reads`. Two tables made from the same steps write them once: the second
    spec's build is `steps_of: <table>` and its own `select`, and reading its
    spec file takes that table's build from the spec file beside it.
  - **A rules file the build reads is checked by the build's own `refusals`**,
    never by code: each is the words it refuses with and a query over the values
    whose rows break a rule of the file (an unknown name, positions out of order);
    registration and `rules check` refuse the build on a row. A file row naming a
    column its value does not declare is refused, so a misspelled key never
    reaches the build as an empty value.
  - **The engine evaluates a build, one partition at a time.** Python reads
    each declared table for a batch of partition values (only the columns the
    build names), the engine (`source_contract.Derivation`) evaluates, and the
    writer lands the rows. The build declares `partition`, a column every read
    holds in its key, never empty (the master's key, `<kind>_key`): a delivery to
    a read names the partitions it changed by it (the change list), and the build rebuilds only those, landing them within
    their partitions; registering a new or changed build names every partition.
    The check refuses a step
    that would compare two partitions or repeat rows in each:
    - a join between partitioned reads that does not equate the partition;
    - a window that is not partitioned by it, or a `group_by` that does not hold it;
    - an `exists` or `in` over a partitioned read that is not correlated on it;
    - `on: true`, or a left join from `values`, onto a partitioned read;
    - a recursive step whose `start` reads no partitioned table;
    - a `union` step whose queries do not all read a partitioned table, or all
      read none.
    It also refuses what SQL refuses: a column outside the groups, `having`
    with no grouping, an aggregate inside another expression's argument.
  - **A build answers as PostgreSQL numeric does, on every store.** Whole
    numbers are 64-bit and overflow is an error; decimals are exact, and a sum
    of whole numbers is a decimal; `coalesce`, `case`, `lag` and `lead` give
    their branches' common type, so a whole-number branch beside a decimal is a
    decimal, and a recursive step's columns keep `start`'s types (the check
    refuses `then` giving a decimal where `start` gives a whole number: cast
    `start`'s); logic is three-valued; nulls sort last when
    ascending; a date equals the timestamp of its midnight; values cross into
    the engine as text, never as floats. Three differences are kept and
    listed: text orders by code point, not by a collation; a quotient keeps 40
    places, compared at the column's scale; an instant's text is RFC 3339.
    Write each operation's test with its answer by hand in
    `crates/source-contract/tests/derivation.rs`.
  - **Prove the link.** A test lands invented rows beside the master's
    records, keyed apart from the identifier, and asserts each MDM id; a link
    pointed at another Dataset Contract must fail it.

  - **A link stated on each transaction row is a lookup, not an MDM record**
    (a fund's holding of a security, an order's supplier). Land the rows in
    silver with one link per master; the writer fills each MDM id by its key.
    Never stage one MDM record per row only to master the link.
  - **Never carry a many-to-many link as a list on a record.** A reduction keeps
    at most 1,000 members per list (`sample_limit`), so a widely held entity
    loses links silently: one row per link instead.
  - **A row that states an identifier the master holds links by it**
    (`identifier: <namespace>` in place of `source_code`): Gold finds the master
    only when exactly one master of the link's entity type holds the value, and its
    generated test fails a value two masters hold. A test reads a value one
    master holds, one two hold and one none holds.
  - **The row's link key is the master's record key, as its contract makes
    it.** Repeat the contract's own choice (an identifier, else another, a
    folded key) in the rows' contract, and prove every row's key is a record
    key the master's contract makes from the same files.
  - **Rows for silver get their own reading**, beside the master's, so the
    master's reading and its pinned digests do not change.
  - **Limits on a production feed are the engine's ceilings**.
    A file's size has none: a stream states no byte or partition limit for its file ([reading](../data-platform/READING.md)).
    The engine requires each other limit to be declared, so "no limit" means its ceiling:
    `max_records` and `max_output_rows` 10^12,
    `max_record` 32 MiB, `partition_bytes` 8 MiB, `partition_records`
    100,000; a lookup set's `max_values` 100,000,000, `max_bytes` 16 GiB,
    `max_value_bytes` 16,384; a combine's `max_rows` 40,000,000; a reading
    over pieces `execution.max_input_bytes` and `limits.max_bytes` 16 GiB,
    `limits.max_records` 100,000,000. A streamed reading's `read.limits`
    bounds one row: at most 32 MiB and 100,000.
  - **Check it on the largest real case before any run**: cut that case's files out of the capture, run the real
    contracts on them in pieces as a run cuts them (8 MiB, 100,000 rows; a
    large combined output arrives as a version-2 index of pieces), and count
    every row by outcome.
  1. Create the table from the approved spec, once, before the source's first load. Only this
  skill (a new source's tables) and data-platform (store setup) create tables.
  Use the owner and runtime connections from [Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment).
  On PostgreSQL the schema owner runs
  `bezalel silver init --runtime-role <runtime login>` once, and
  `bezalel silver register sources/<source>/silver-<table>.yaml --runtime-role <runtime login>`
  for the table (or `register <findings.yaml> --part <part>`). A spec changed
  only in its links, words, load mode or DQ checks is recorded over the held one; any other changed
  spec is refused for a registered table: register it as a new table.
  `bezalel load` creates no table: it checks each table it writes
  (`silver created <spec>...`, one answer for each spec, with the runtime login) and stops when one is missing
  or holds another spec. Register a new source's tables once, before its first load.
  A load issues no DDL: never hand-write `CREATE TABLE`.
  2. A target lands a table through a `silver.land` step (`requires` the reading
     and the merge whose masters the rows link to; `input: {keys: {table, silver}}`;
     the Change Journal's `journal.record` requires it), as a source's transaction rows do.
     Otherwise the runtime, with MDM read access configured through the central
     connection section, runs `bezalel silver land <table> <rows file>` with the
     part's rows as a flat CSV, Parquet or JSON Lines file. A rerun of the same
     delivery changes nothing; a row keeps its source key and finds its master
     through the master binding, built at the finish, so a master onboarded later
     needs no rewrite of rows already landed.
  3. `bezalel context silver <table>` shows an agent what the table holds.

  Scheduled landing through the declared pipeline still needs a verified
  output worker (`bezalel workers describe <profile>`); Bookkeeping
  owns orchestration. A missing profile is unfinished implementation: record
  the gap.
