# Every silver table is filled by configuration only

Status: resolved

## Destination

No silver table is built by Python code. The five tables `company_split`, `company_line_item`,
`company_line_item_input`, `company_measure` and `company_measure_input` are declared in their silver specs and rules
files, run as load jobs, and `edgar_warehouse/financials/` is gone (operator, 2026-12-09: "I expect every table is
filled using only configuration").

## Notes

- The platform is database neutral (operator, 2026-12-09): no rules file or engine path names a database.
- Domain: silver tables built from other silver tables (`silver.derive`, `workers/silver_derive.py`); skills
  `company-financials`, `data-onboarding`, `refining-rules`, `data-operations`, `bookkeeping`.
- Onboarding rule: configuration only, ticket first, ask before coding. Approving these tickets is the go-ahead.
- Proof per table: one run on a disposable store (`local-test-stores.py up`) whose rows equal the rows the Python build
  gives today, answers written into the test once while the two agree; then the Python is deleted.
- The build grammar is evaluated by the Rust engine; Python reads the declared tables, feeds the engine and lands its
  rows, as for extract and merge (operator, 2026-12-09: "still called by python but not using SQL by SQLAlchemy rules
  using the same way as extract and merge"; ticket 10). Tables 03 and 04 add their operations to the engine; reading
  and landing are tested on each store.
- Master-side tickets (operator, 2026-12-09: ticket the code that is not a table): 06, 07 and 09 start at once; 08 after 07.
  Stored ids and pinned versions must come out byte-identical, so each ticket proves its output equal on real values.
- Order of work: 01, 02, then 10 (the engine evaluates the build); 03 and 04 after 10 (04 after 03 because measures read
  line items); 05 last.
- The Python builds stay in place until the table's ticket proves its configured build; each ticket deletes its own code.

## Decisions so far

- [A silver table built from other silver tables is declared in its spec](issues/01-derived-table-declared-in-its-spec.md): a `build` written as data (no SQL text), compiled for PostgreSQL or MySQL; a unit with no `build` runs it
- [company_split is built from its spec and a rules file](issues/02-company-split-by-configuration.md): its values in `splits.yaml`, the grammar gains `add_days` and `between`; the line items read the landed `company_split`, built after it
- [A derived table's build is evaluated by the engine](issues/10-derived-build-evaluated-by-the-engine.md): the Rust engine checks and evaluates a build one partition (`company_key`) at a time, answering as PostgreSQL numeric does; Python reads, feeds and lands; the SQL compiler is gone; `company_split` is rebuilt this way on the hosted store and read back from Gold
- [A derived build evaluates its steps once and rebuilds only the partitions a load changed](issues/11-derived-builds-rebuild-the-changed-partitions.md): a delivery records the partitions it changed in `changed_partition`, and a build evaluates only those.
- [company_line_item and company_line_item_input are built from their specs and line-items.yaml](issues/03-company-line-item-by-configuration.md): 37 declared steps shared through `steps_of`, the map as flat tables, its rules as the build's `refusals`; the line-item SQL is gone.
- [company_measure and company_measure_input are built from their specs and measures.yaml](issues/04-company-measure-by-configuration.md): RDM code sets and the Company master as values and lookups, both tables from one evaluation, both files' checks the specs' refusals (the engine gains `matches`); equal to the measures SQL on 368 filers' line items; `edgar_warehouse/financials/` is gone.
- [The derived builds are subpipelines of rules/load-jobs.yaml](issues/05-derived-builds-are-load-jobs.md): no subpipeline; every load's finish (`silver derive`) builds the declared tables once every master is in, proved on a disposable store.

- [The SEC and GLEIF fields the matching reads come from the pair comparison, not from Python](issues/07-name-matching-reads-declared-fields.md): the waterfall reads a left and a right record by the declared pair comparison; no source or field is named in its code; 7,069 pairs identical on real records.

- [The strict-to-loose one-to-one assignment runs in the engine](issues/08-waterfall-assignment-is-an-engine-primitive.md): `pair_passes` pairs by the vocabulary declared in `engine-v1.yaml` (address, parts, flags); the Python assignment is gone; 7,069 pairs identical on real records.

- [The GLEIF publication proof is declared in sources/gleif](issues/09-gleif-publication-proof-is-declared.md): `publication.yaml` per source, one generic attestation; the count and size caps gone, memory bounds named; equal hashes on the three real GLEIF archives.

- [The engine's hand-written matching normalizers are declared](issues/12-matching-normalizers-are-declared.md): `compared_as` keeps decimal digits and may drop leading zeros; the CIK, CRD and broker-dealer comparisons are declarations and the merge rules name them; 0 of 32,053 real values differ.

- [The pair tests the matching rules call are named generically](issues/13-pair-tests-are-named-generically.md): `right_record_eligible@1` and `holds_no_other_identifier@1`; the Merge Stage's veto reads the pair comparison's namespace; the waterfall's spec identical before and after.

- [An identifier type crosses into the engine once](issues/14-identifier-formats-cross-once.md): a handle holds the checked declaration and each value crosses alone; 0.5 to 4.3 µs a value, from 8 to 14 µs, the same answers.

- [The mastering code names no source](issues/15-merge-code-names-no-source.md): the two source modules no production code called are gone; the name matching's comments and messages describe any two sources and any kind.

- [The Merge Stage finds a waiting record by the identifier its pair comparison names](issues/16-merge-stage-finds-a-waiting-record-by-its-pair-comparison.md): `mastering_record.match_value` in place of `lei`; two name rules that join one source by different identifiers are refused; an existing store renames the column once.

## Not yet specified

- The silver specs' store-neutral type names moved to [the platform-without-sources map](../platform-without-sources/issues/10-silver-types-have-a-store-neutral-name.md).

## Out of scope

- Gold views, the mirror list and any new table.
