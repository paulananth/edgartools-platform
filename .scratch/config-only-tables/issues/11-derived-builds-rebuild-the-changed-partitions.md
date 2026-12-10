# A derived build evaluates its steps once and rebuilds only the partitions a load changed

Type: task
Status: open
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

## Parts

- [ ] A build's steps are evaluated once for each table that takes them (`steps_of`): the engine gives each table's
  rows from one evaluation of a partition, and `derived.run` lands each table; measured on the hosted store
- [x] The writer replaces a snapshot table's rows within named partitions only, on each store silver supports
  (PostgreSQL, MySQL): `land(..., within={column: values})` makes those partitions' rows the delivery's, keeps the
  others, refuses a record outside them (a value compared as its text), and refuses `within` on any other load
  mode, on a column outside the key (a delivered row could move another partition's row), or with no partition or
  an empty one (review). The two storage tests failed first on both engines (`land()` took no `within`); storage 28 and 28,
  unit 158 (2026-12-10 11:22 ET)
- [ ] A load names the partitions it changed in the tables a build reads, and the derived builds evaluate and land
  only those; a store's first build, or a changed build, rebuilds every partition
- [ ] Measured: the first full build and a daily rebuild against the load window, with the store size
- [ ] Learning → skill: performance-tuning or data-operations names the per-partition rebuild; or "none"
