# A derived build evaluates its steps once and rebuilds only the partitions a load changed

Type: task
Status: resolved
Blocked by: 10

## Question

At full size the configured line-item build would miss the load window. Make each load rebuild only the companies
whose facts it changed, and evaluate a build's steps once for every table that shares them.

## Measured and estimated

- Hosted store, read only (395 companies, 6.0M facts; measured from this Mac):
  - the SQL query built `company_line_item` and its inputs in 39.6 s;
  - the configured build took 166.2 s for the figures and 220.4 s for the inputs;
  - one evaluation of the figures took 225 s: 91 s fetching the facts, 38 s converting their cells, 76 s in the engine.
- The captured company-facts files on this machine hold 7,730 filers (58 GB). At that size (estimated, linear from the
  hosted figures):
  - the SQL: about 13 min;
  - the configured build: about 2.4 h against the 2-hour window (`LOAD_DEADLINE_HOURS`);
  - one evaluation for both tables: about 1.2 h;
  - a daily load's 20 to 60 changed filers (the daily capture folders): about 1 min.

## Decisions

- **Rebuild the changed companies** (operator, 2026-12-10: "Rebuild changed companies (Recommended)"): each load
  rebuilds only the partitions whose read rows it changed, and a build's steps run once for every table that shares
  them, so only the first full build of a store reads every company (about 1.2 h at the size above). The Python
  line-item SQL is still deleted (ticket 03), once this ticket's parts hold.
- **The change list is a registered silver table** (operator, 2026-12-10: "A registered silver table (Recommended)"):
  `changed_partition` (`rules/silver/`), registered like any table, so it lands on PostgreSQL and MySQL with no schema
  change (MySQL's silver schema is frozen). The writer adds a row a partition and delivery, in the delivery's own
  transaction; each build removes the rows it read once its own rows have landed, so a change recorded while it runs
  is kept. It holds no master (operator, 2026-12-10: "Yes, a control table"), the second exception beside Set Aside.

## Parts

- [x] A build's steps are evaluated once for each table that takes them (`steps_of`): the plan's `also` names each
  taking table's select, columns and key, the engine checks each as the build's own and gives every table's rows from
  one evaluation of a partition, and `derived.run(..., together=True)` lands each (a taking table's rows held until the
  table's own have landed: 7,760 on the hosted store). The Rust test could not compile before (no `evaluate_tables`);
  the line-item fixture's `together` build passes its 5 tests; crate 264, unit 127, storage 53 and 53. Hosted, read
  only: both tables in 155.0 s from one evaluation, against 166.2 s and 220.4 s alone (2026-12-10 11:16 ET)
- [ ] ~~The rebuild builds a table with the tables taking its steps, from one evaluation~~ deferred to 03: it applies
  when the line items switch from the SQL, the only build another table takes the steps of (a worker unit's lease
  holds one table, so a unit still builds its own)
- [x] The writer replaces a snapshot table's rows within named partitions only, on each store silver supports
  (PostgreSQL, MySQL): `land(..., within={column: values})` makes those partitions' rows the delivery's, keeps the
  others, refuses a record outside them (a value compared as its text), and refuses `within` on any other load
  mode, on a column outside the key (a delivered row could move another partition's row), or with no partition or
  an empty one (review). The two storage tests failed first on both engines (`land()` took no `within`); storage 28 and 28,
  unit 158 (2026-12-10 11:22 ET)
- [x] A delivery records the partitions it changes for each registered build that reads its table: every delivered
  and removed row's value of the build's partition column, as a `changed_partition` row of its own (build, value,
  delivery), in the delivery's transaction; PostgreSQL takes the removed rows' values from the delete, MySQL reads them
  first; a store with no change list records none; the registry is read for each delivery. A build's partition is
  part of each read's key, never empty (checked when it is registered): a row can neither move between partitions nor
  sit in none (review), so the empty-partition path and its test are gone. The two storage tests failed first on both
  engines (`assert ([], 0) == ([('pair_total', 'a', 'pair_part'), ...], 1)`), as did the two refusal cases (no
  refusal); storage 82 and 82, unit 155 (2026-12-10 11:50 ET)
- [x] The derived builds evaluate and land only the partitions their change rows name (`within`), the tables taking
  their steps too, and remove exactly the rows they read once landed (a change recorded meanwhile is kept); a new or
  changed build names every partition when it is registered, and so does registering the change list for the builds
  already there (it registers first in a deploy); a store with no change list, or `silver derive --all` (a damaged
  table), rebuilds every partition. Proof on a disposable store: the real company_fact, company_split and line-item
  builds with one company's facts changed equal a whole rebuild of the same facts, all three tables; it failed first
  on code that rebuilds every company (`assert (115, 0, 1, 0) == (23, 0, 1, 0)`). Storage 87 and 87 (a whole-number
  partition, a change recorded mid-build, the change list registered after its builds, `--all`); integration and unit
  190; derive worker and measures 27 (2026-12-10 12:18 ET)
- [x] Measured on the hosted store (395 companies, 6.0M facts), read only, from this Mac: both line-item tables for 50
  companies spread over their sizes (the largest included) in 16.7 s, a daily rebuild; every company in 155.0 s, a
  first full build. At the captured size (7,730 filers) the first full build is about 50 min (estimated, linear), within
  the 2-hour window (2026-12-10 12:18 ET)
- [x] Learning → skill: data-onboarding TARGETS "The engine evaluates a build" names the change list: a build's
  partition is a never-empty key column of each read, a delivery names the partitions it changed, and a build rebuilds
  only those (2026-12-10 12:18 ET)
