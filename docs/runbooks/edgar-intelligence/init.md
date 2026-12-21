# Edgar Intelligence runbook: initialize

A hosted store initialized from nothing, then its first load of every captured source, and the dependencies between loads. Index: [README](README.md).

## Initialize a hosted store

A hosted PostgreSQL instance (Snowflake Postgres) is initialized with the same commands as the local store, in this
order, by skills and their own commands only. Use
[Connection URLs and environment](../../../skills/data-platform/SKILL.md#connection-urls-and-environment) for the private connection
files, roles and credential handling. The commands below are the whole procedure; each prints names and checksums, never
a connection value.

**Run every step, 1 to 9, in order, and say which ran.** The readiness gate (step 9) reads the result of steps 2b to 8b (steps 5 to 7 by its
`REGISTERED` check, step 8b by `MIRRORED`) but does not run them: a store reset and given its schemas, with the registration, rules and worker grants skipped, passed an
earlier gate, and every load subpipeline then stopped within seconds at "permission denied for schema mdm".

Run this sequence only after the operator explicitly requests hosted initialization. The agent runs the PostgreSQL steps with the store owner and the Snowflake steps with the deployer.

The stores folder is `~/.config/bezalel/hosted/`, one folder for the store: `owner.env` (the owner login, `DATA_URL`, `CONTROL_URL` and `CONFIG_URL`),
`worker.env` (the runtime logins and the manifest root), `governance.env` (the registration login). `load --stores`
takes it. A second copy of these files elsewhere goes stale, and a stale copy fails `doctor` with a login error.

1. **Instance.** [aws-snowflake-operations](../../../skills/aws-snowflake-operations/SKILL.md) creates it (snowflake-postgres skill,
   `pg_connect.py --create`; its comment takes letters and spaces, a `;` is refused). Wait for `state` to read `READY`,
   then for its hostname to resolve on this machine. A lookup made before the name existed can stay cached as "not
   found" for up to an hour while a public resolver already answers (`dig +short @8.8.8.8 <host>`, count the lines,
   never print them): the operator flushes the cache (`sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder`
   on macOS). A rotation of a login's password needs the operator's word, and nothing below needs one.
   Run every command below from a checkout of today's `main` with its environment built
   (`uv sync --extra mdm --extra s3`) or a bundle installed from it: an older `bezalel`
   creates older schemas.
1a. **Existing hosted stores.** For a fresh reload, use the
   [hosted reset](../../../skills/data-operations/HOSTED-RESET.md).
   It keeps the PostgreSQL databases, Rules and the existing Snowflake mirror.
   Use the steps below to initialize a fresh instance.

2. **Databases.**
   A fresh instance gets its three databases (`data`: mdm, rdm and silver; `control`: bookkeeping and the change journal; `config`: rules,
   each store a schema) and their restricted logins from the stores folder's own files, each login with the password its URL already holds (no login
   is rotated; the first confirmed run also makes the diagnostic login `ops_reader`, with `pg_monitor` and `SELECT` on every table of every store (never a write), and its
   `reader.env`). Each login gets CONNECT on its databases, never TEMPORARY, and PUBLIC gets nothing: no load creates a
   table, temporary or not. Every URL then
   names the new instance, and the administrator's URLs its new password:
   ```bash
   python <data-platform skill>/scripts/provision_hosted_store.py --service <the instance's saved service>            # lists
   python <data-platform skill>/scripts/provision_hosted_store.py --service <the instance's saved service> --confirm
   ```
   Every load uses one login, `edgar_loader`, which can create nothing: add `--loader` (with `--confirm`) and every
   runtime URL in `worker.env` names it (the old file is kept as `worker.env.before-loader`). It is a member of the six
   runtime roles, so it holds exactly their privileges, and the command refuses it if it could create in any schema of any
   store, owns an object, or is a superuser or can create databases or roles. A store's schema is made and changed by its
   owner login in step 3, never by a load. With `--loader` every runtime URL in the stores folder names it, and `--retire` (with `--confirm`) then makes the six runtime logins
   NOLOGIN groups; the loader keeps its privileges through its membership. NOLOGIN stops new logins and ends no open session: the command
   refuses, leaving each role a login, while a URL still names one or a session is logged in as one, so run it after a load that started
   under them ends.
   The service is the one the instance's creation saved (snowflake-postgres skill, `pg_connect.py --create`). Wait for
   its hostname to resolve first. Done when the second run prints that every URL names the new instance.
2a. **One deployment login.** The provision above also makes `deployer` and the group `store_owner`, and hands the group
   every store schema that exists. After step 3 on a fresh store, run the provision again with `--confirm` so the new schemas
   are the group's too. From then on a schema change is deployed with `deployer.env`, never `owner.env`.
2b. **Role guards.** With `owner.env` sourced, `python infra/scripts/harden-hosted-roles.py` lists what each login lacks, and `--confirm` applies it:
   a connection limit per login, statement and idle-transaction timeouts, a `work_mem` ceiling for the loader and the audit classes
   for the logins that change schemas, policy or approvals. Done when it prints that every login role holds its guards. The guards belong to
   the roles, which a reset of the databases keeps, so the step is safe to run again. Read [HOSTED-LOAD-ONETIME.md](../../../skills/data-operations/HOSTED-LOAD-ONETIME.md) before the first load.
3. **Schemas** (data-platform's step, [STORES.md](../../../skills/data-platform/STORES.md)), each by the owner login, in one shell that holds `owner.env`, on a store the deployment group does not own yet (a fresh or reset store; later changes use `deployer.env`). Each command finds its store's database by its group: `DATA_URL` for mdm, rdm and silver, `CONTROL_URL` for bookkeeping and the change journal, `CONFIG_URL` for rules:
   ```bash
   bezalel mdm init --application-role mdm_runtime
   bezalel rdm init --runtime-role rdm_runtime
   bezalel rdm reference   # the rules assembled: one view per published code set
   bezalel bookkeeping init --runtime-role bookkeeping_control
   bezalel change-journal init --runtime-role change_journal_runtime
   bezalel silver init --runtime-role silver_runtime
   bezalel rules init --agent-role rules_agent
   ```
   `init` is the whole step, on a fresh store and again when a later schema file arrives. Done when
   each prints its schema file's checksum. RDM's `init` also creates `rdm.published_code`, the codes of each code set's one published version as a table
   for the mirror; `rdm.published_code` is filled each time a version is published (step 4 publishes them), never edited.
4. **RDM codes.** With `worker.env` sourced, `python <data-operations skill>/scripts/rdm_restore_published.py`
   (no approval is asked: the operator's standing approval is in the approval record, under an approver other than the drafter, since the store refuses a self-approval).
   A half-restored RDM cannot be edited (published and approved versions are guarded): drop the `rdm` schema as its owner and, with `owner.env`, run `rdm init` again. Once the group owns the stores, drop it with `deployer.env` (the group creates no schema, so `init` stays the owner login's), then hand the new schema over: `provision_hosted_store.py --service <pg service> --confirm`.
   Run it once: a second run is refused at its first insert, since every version exists, and changes nothing; to check, count `rdm.code_set_version` (one per pin) and `rdm.published_code`. Done when every pin reads `pin ok` and
   `SELECT count(*) FROM rdm.published_code` equals the codes of the published versions.
5. **Registration login.** With `owner.env` sourced on a fresh store (`deployer.env` once the group owns it), `bezalel rules init` (its `--registrar-role`, `rules_governance`, may add to
   the registry, `rules.policy` and `rules.dataset_reading`, and nothing else; its `--deployer-role rules_policy_deployer` (named where provisioning made the group) may add to
   `rules.policy` and read it, and nothing else; the loader's role reads it).
6. **Source configurations.** `bezalel rules check` (every source, offline), then, with `governance.env`
   sourced, `bezalel rules register`. Done when it prints a digest for the merge rules and every Dataset Contract.
   A merge rule changed later is deployed on purpose, never by a load: with `rules-deployer.env` sourced (the `rules_deployer` login, which
   may add to `rules.policy` and read it, and nothing else), `bezalel rules deploy` adds the rules files' policy under its digest
   (`rules deploy --check` says whether it is deployed, and writes nothing). A run whose files' policy is not deployed stops.
   Then apply the approved Silver specs with Data Platform's generic deployment:
   `bash infra/scripts/deploy-silver.sh ~/.config/bezalel/hosted/deployer.env`.
   For a new source, Data Onboarding owns its Silver spec and first-time table
   registration ([TARGETS.md](../../../skills/data-onboarding/TARGETS.md)).
   If a table holds another spec, stop and hand the change to Data Onboarding;
   register the changed table as a new table. Do not drop the table or delete
   `silver.table_spec` during store initialization.
7. **Worker grants**, with `owner.env` sourced, one per worker profile:
   ```bash
   for p in $(python -c "from bezalel.workers import PROFILES; print(*PROFILES)"); do
     bezalel bookkeeping grant-profile --profile "$p" --worker bookkeeping_runtime
   done
   ```
   Done when `doctor` prints `"ok": true` under `worker.env` (it checks MDM, Rules, Bookkeeping and the Change Journal; steps
   4 and 6 prove RDM and Silver) and `load --prerequisites` reads a capture.
8. **Catalog (its own step, no gate of a load).** A catalog (the [openmetadata skill](../../../skills/openmetadata/SKILL.md)) describes the rules, so a reset of the stores
   changes none of it, but its text may have moved since it was last published. With the catalog's private file sourced:
   `bezalel rules catalog --root rules publish`, then `... check`. Done when `check` prints `confirmed` with no differences.
   The statuses it already holds for the subpipelines are the previous load's history; the new load's statuses supersede them (see
   [data-operations](../../../skills/data-operations/SKILL.md#publish-a-subpipelines-quality-results-and-status-to-the-catalog)).

8b. **First mirror** (data-platform's [hosted mirroring guide](../../../skills/data-platform/HOSTED-MIRRORING.md#at-init-mirror-only-what-gold-reads)).
   Step 6 creates the source tables before any load. For a fresh instance, run the exposure checks,
   `mirror_sql.py exists`, `plan` and `create` with the approved new target. Run Snowflake statements through
   `mirror_run.py` as the deployer. Grant the Gold role the target's `<target>_ADMIN` database role: `mirror_sql.py grant-reader --role <its role> | mirror_run.py`. Require exact table readback and `REPLICATING` before
   recording `verified: true` in `sources/managed-mirror.yaml`. For a schema reset, restart the
   existing mirror using the hosted reset runbook instead.

8c. **Gold** (data-modeling's [Gold](../../../skills/data-modeling/GOLD.md)). Gold is views over the mirror, so it is built here, once, and a load
   adds no Gold step: the mirror carries each load's writes and the views read them. Run `uv run --extra mirror python skills/data-platform/scripts/snowflake_deploy.py gold`.
   This generates the dbt project and runs `dbt build` as the deployer with the Gold role. Done when every view and test passes. The link tests read what the loads and
   the finish write, so the build is run again only when Gold's configuration changes; after a load, once its `mirror: applied at` line shows the mirror's refresh applied it (an AWS load: in the worker's log), `dbt test` reads the links.

9. **Ready.** `python <data-operations skill>/scripts/readiness.py --stores <stores folder>` reads the infrastructure and writes `readiness.json` only when every check passes (guards, reference data, quiet instance, each duty file's login, the run's state file). Done when it prints `READY` (eight checks; `REGISTERED`: the merge policy, the Dataset Contracts and every worker profile; `MIRRORED`: the mirror is exactly its record, every table replicating). At init, run it with `--gold` so a ninth check, `GOLD`, reads the Gold schema as the read-only Gold reader and fails while any view the configuration renders is missing (counts only; it does not run the link tests, `dbt test` does). Before the Gold build, `python <data-onboarding skill>/scripts/link_shares.py` prints each link's measured share beside its declared one and exits 1 when a link is below it. A load's gate never asks for Gold. The gate is not this runbook: say which steps ran and which did not before a load starts. A load does not start without it, and a reset of the databases or a day's age closes it again.

A missing grant or login that a command names is a gap to fix through the central connection section, not to work around.

## Load a fresh store

`rules/load-jobs.finance.yaml` (the finance ark's part of `rules/load-jobs.yaml`) lists the source and target for each subpipeline, its dependencies, inputs (the source names each delivery's folder in `sources/<source>/inputs.yaml`), workers, and the facts and revision no capture states, and
`scripts/load_jobs.py` runs it, so a store is loaded the same way every time and nobody rewrites the list:

After truncating tables for a full reload, confirm the state is fresh with zero done subpipelines, and take the subpipeline
count from the current loader's job list. Start the complete plan with `bash infra/load-pipeline/load.sh` (no subpipeline
arguments): with no `RUN` set it makes a fresh label (`run-label.sh`, never one used before) and prints it. Set
`RUN=<that label>` only to resume this same load.

A load runs only in the loader image the build published from `main`, started by `infra/load-pipeline/load.sh [--prerequisites|--force] [--finish] <subpipeline>...`
(data-operations, HOSTED-LOADS.md, "Where a load runs"). In a checkout `load_jobs.py` reads (`--prerequisites`, `--list`, `--status`) and
refuses to start, resume or finish a load. The commands below are what the image's worker runs:

```bash
python <data-operations skill>/scripts/load_jobs.py --prerequisites     # delivery folders found, per subpipeline; writes nothing
python <data-operations skill>/scripts/load_jobs.py --auto      # watch the loads; start each ready subpipeline when a slot is free
python <data-operations skill>/scripts/load_jobs.py            # one process, the subpipelines in file order; stays awake
python <data-operations skill>/scripts/load_jobs.py --from <subpipeline>   # carry on; a subpipeline that is done costs one call
```

**`load.sh` is the way to load a store**: the state machine runs every lane at once, and each lane takes the next subpipeline whose waits are done until none is left. `load_jobs.py --auto` is the scheduler for a machine that cannot run every lane at once (the command above, in the image). It starts the subpipelines whose waits are done, longest
first, while a slot is free (`--slots`, by default half the machine's gigabytes, at most its cores, at least two) and the machine has
headroom (a load average under one and a half times the cores, and memory not short: swap over three quarters used counts only while less than a quarter of memory is free, since the system keeps swap long after the load that filled it; under a tenth of memory free presses on its own, and an unreadable memory counts as short); it also reads the database as the reader login (a subpipeline starts only while fewer than three sessions wait on locks, none for a minute, and
less than four fifths of its connections are in use), and it starts one subpipeline a
cycle, since the load average lags. It changes no running subpipeline's workers: those change only by the limits stated for the load
(HOSTED-LOADS, "Adjusting a running load"). Priorities and the projected end use each subpipeline's measured minutes (its first start to its `done` line) where it has run, and
an estimate where it has not: its bound times the share of its bound the done subpipelines used. A running subpipeline that outruns its
estimate has disproved it, and the projection then counts its bound, so it is an upper bound, never a promise. With `--hours H` or
`--deadline HH:MM ET` the run is held to that schedule: a run behind it is allowed twice the cores in load, and at the
deadline the miss is reported once, naming what is left, while every load goes on (a deadline never stops one; the run says how long
after it the last subpipeline finished). A subpipeline that uses up its attempts blocks whatever waits for it; the
rest carry on, and the scheduler stops, naming what cannot start, when nothing else can. Every subpipeline runs as
`load_jobs.py --only <subpipeline>`, so the attempts and the one-load-of-a-source-and-target rule are the same as by hand.

**A fresh store starts a fresh state file, and a run label can be used again.** The run's `done` lines are read from
`chain-<RUN>.log`, which names the store it belongs to: its instance (by the address, never shown) and its database's creation
identity, so a store whose databases were made again is another store even at the same address. A run whose file was written for
another store, another generation of this one, or no store at all (an old run's file, from before markers, under a label used
again) sets it aside beside it (`chain-<RUN>.log.<store>`, `.<store>-<generation>`, `.unmarked`; never deleted, never overwritten) and starts a fresh one,
so an earlier load's lines never satisfy a wait and never stop a run. A generation that cannot be read changes nothing, and a file written without one (from before generations, or while it was unreadable) is trusted and learns it the next time it can be read; only from then is a reset of the stores caught for that file, so a label used again right after a reset should be a new one when the file is older than the generations. `--status` prints when the next run would set the file aside, and does not count its done lines.
`--adopt-state` is for the operator who says an unmarked file is this store's and keeps it.

A fresh store takes hours, and the shape is the same each time. The longest subpipeline is the GLEIF merge, which holds the mastering lease, so a subpipeline that
writes silver for the same masters shows no CPU, no session and no rows until that merge ends, then runs at once: `--status` says "no sign of work"
for it, and the log of a subpipeline with one document stays silent. That is a wait, not a stall; read the leases (below) before stopping anything. The finish
(`--finish`) follows the last subpipeline and builds the links tables, `master_binding` and `set_aside` whole from the stored records; no silver row is rewritten.

Masters come first and each source's silver target last, so silver rows find their masters as they land; a silver subpipeline
needs none before it (a row lands with its link key and finds its master by a join on `master_binding`, which `--finish` builds). A source's later
delivery is a new publication and carries the next `--revision`. The load stops at the first subpipeline that does not finish
in its attempts and names why in that subpipeline's log. After the last subpipeline it brings the lookups up to date (they read only the masters that changed since the last build), then builds the derived tables, the links tables and `master_binding` once (`--finish` runs only those). Check a running load every 30 minutes; a subpipeline that stops reports at its
check, never on a tighter loop.

### The derived tables, the links tables and `master_binding` are built once

The links tables and `master_binding` (each source key's master) are built whole from every stored record
(`bezalel silver links`), so no target carries a step for them. No master id is written on a silver row. A `load` run alone builds it after its last bundle when it mastered anything; a load that is one of several
passes `--defer-builds` and the load's `--finish` builds them. A newly mastered record can be the end a
stored link waited for, so any load that masters builds, whatever its source states.

A derived table (a company's line items and measures) is built from its spec's declared build, for the companies the
change list names. A measure reads each filer's Company master, which another subpipeline masters, so a load that is one
of several defers it the same way (`bezalel silver derive` builds all of them, once every master is in). Until the finish runs, the derived
tables hold what the last finish built: a load that fails, or runs named steps without a finish, leaves them so.

### Dependencies between loads

Loads depend on each other only as the rules say, and `python <data-operations skill>/scripts/infer_dependencies.py` prints it from
the rules files: nothing here comes from a machine's size. No source needs another loaded first: the Merge Stage holds a
record that finds no master and releases it when a later file gives one, so a load that runs early is never wrong. The
rules state three kinds of ordering:

- **Must** (a load leaves something out otherwise). A target that publishes a second batch of its source's records follows the
  target that publishes the first. The links tables and `master_binding` follow every load (`--finish`).
- **Prefer** (records wait until the other load is done; never wrong, only later). A source with a
  matching rule that waits follows the source the rule names (`holder_source`), else the sources whose minting rules use the
  same identifier namespace, else the sources that mint its kind. Links set no order. Two sources that each prefer the
  other have no order to keep.
- **Alone** (these take turns; they are not dependencies). Merges of one kind of master data that merge golden records or create them by exact name (one that joins stored ones, or creates by an identifier, runs beside the others), and two loads of one source and target (their outputs would collide).

Everything else runs at the same time. The load jobs file states the order only as `waits_for`: the preferred and the must edges.
Tests hold every wait to one of the two and every preferred edge to a wait, so a rule change that adds a dependency fails a test
until the load jobs follow it. No subpipeline names a lane: a lane is a slot that takes the next ready subpipeline, and the loads that take
turns do so by the engine's own database lock.

By hand, instead of `--auto`:

```bash
python <data-operations skill>/scripts/load_jobs.py --begin
for lane in $(seq "$(python <data-operations skill>/scripts/load_jobs.py --lane-count)"); do python <data-operations skill>/scripts/load_jobs.py --lane $lane & done
python <data-operations skill>/scripts/load_jobs.py --finish          # once every lane has ended successfully
```

A subpipeline also waits for any other load of its own source and target to end.

#### Fit the whole load into the window

The window is met by the longest chain of subpipelines that wait on one another, never by the sum of the subpipelines. Plan it from
the rules:

1. Print the edges: `python <data-operations skill>/scripts/infer_dependencies.py`. A subpipeline with no edge to a subpipeline still
   to run is ready at once.
2. Declare a wait only for a dependency: a preferred edge, or a later batch of a source's records after the batch before it.
   A wait that is not needed leaves lanes idle.
3. Every lane starts at once and takes the ready subpipeline whose `priority`, then whose own `minutes` plus the longest chain of
   subpipelines that wait on it, comes first.
4. Read the critical path from the logs, not the plan: the subpipeline still running when the other lanes have ended sets the
   total. If it is not the subpipeline the plan named, a subpipeline waited for something the rules do not state; fix the load jobs file
   and verify the next load plan against the observed dependency.
5. The lanes are as many as the workers the load carries (see daily run, "Resource sizing"). Memory in use beyond the
   machine's, shown by short memory (swap used while little is free) and a load average above the cores, slows every lane:
   size the compute or the store, never the order of subpipelines.

**`--prerequisites` proves the delivery folders, not the rest.** It checks that each subpipeline's folders are complete; it does not read a document or open a file a subpipeline reads
beside its capture, and it does not write, so it cannot find a missing right. A fresh store's first minutes find them:
a subpipeline that uses up its attempts (the load jobs file sets them for each subpipeline) stops what waits on it and is named. Read its reason where the subpipeline's log points, the stores folder's
`load-errors.log` (one file for every subpipeline, rotated at 10 MiB into `load-errors.log.1` and gzipped `.2.gz` to `.5.gz`: find the subpipeline's own command and its last lines), fix the cause, and run the
load again; a subpipeline that is done costs one call. A silver subpipeline that reports "a value is not its column's type or a storage
constraint refused the delivery" adds the database's SQLSTATE and the constraint or column it names; a SQLSTATE
42501 is a missing right, not a value.

#### Files a load needs beside its capture

Some sources read a second file kept in their own capture folder, which no other load supplies. Such a load is **Needs**: it
stops until the file is there, with the reason above. The load jobs file's subpipelines for
these sources name the file by its fact (`facts`); the file is an additive copy of one already on this machine, with its
receipt (the file, its bytes and its sha256), never a provider request.

| Source | File | Where it comes from |
|---|---|---|
| OpenFIGI (every capture folder it loads) | the SEC's `company_tickers_exchange` file dated the subpipeline's `ticker_file_date` fact (the rules read whichever file is there and stamp that fact on the rows, so the date is the operator's to keep right) | the SEC Company capture that retained it (`bronze/reference/sec/company_tickers_exchange/<year>/<month>/<day>/`); copy it to `company_tickers_exchange/<year>/<month>/<day>/company_tickers_exchange.json` in the OpenFIGI capture folder, check its sha256 against the Company capture's receipt, and append its receipt line to the folder's `receipts.jsonl` |

#### Examples: this store's dependencies

From the shipped rules: no source is a must for another, and a source that only finds (never mints) is GLEIF, which
follows the SEC Company masters its rule names. The links table is built by the N-PORT fund, N-PORT security, N-CEN
fund, N-CEN class and GLEIF targets, and its contracts are stated by those and by Form ADV and ownership, so GLEIF, the
last build, follows Form ADV and ownership. Form ADV follows the Company registrants (SEC Company, N-PORT and N-CEN),
ownership follows SEC Company, and ownership's ticker symbols follow OpenFIGI, 13F and N-PORT securities. OpenFIGI,
13F securities and N-PORT security each prefer the others: either order. SEC persons, the silver-only sources and each
quarter's N-CEN registrants and advisers have nothing to follow, so they start at once.

## Load priority

When several subpipelines can start at once, `load_jobs.py --auto` starts them in the order of the load jobs file's `priority`, then the longest
chain behind a subpipeline (its own time plus the longest run of subpipelines waiting on it, by measured times). A priority orders only what is ready:
a subpipeline still waits for its `waits_for`. The rule that sets a tier, and the measured chain that placed each subpipeline in it
from the first full load, so a change of tier is a change of evidence (edit `priority` in `rules/load-jobs.finance.yaml`; a test holds this
table to that file):

| Priority | Subpipelines | Why |
|---|---|---|
| 1 | `13f-filings`, `registration`, `ipo`, `company`, `company-named`, `nport-security`, `gleif-companies`, `openfigi-answers` | The critical path: 100 minutes or more of chain behind each (measured: 242, 222, 214, 162, 147, 135, 134 and 111). `company` holds GLEIF behind it, and `company-named` (the same source's named deliveries) holds what `company` holds; `13f-filings`, `registration` and `ipo` are among the longest subpipelines and start first |
| 2 | `company-facts`, `nport-security-silver`, `person` | 30 to under 100 minutes of chain (measured: 90, 90 and 50): long, but nothing waits on them |
| 3 | every other subpipeline | Under 30 minutes of chain (the longest measured: 28) |

Every other subpipeline is priority 3, and a subpipeline added without a `priority` is priority 3. Measure again after a load that changed the
critical path (`load_jobs.py --status --run <RUN>` shows its progress and `chain-<RUN>.log` its time) and move a subpipeline only on that evidence.

## Mirror the final tables

One Snowflake mirror of the data database carries the final tables: the tables named in `sources/managed-mirror.yaml`, each of which
`destination/authorised_data_sharing.yaml` lets leave the stores, in the schemas `MDM`, `RDM` and `SILVER`, with the target database `mirror.database` of
`rules/snowflake.yaml`. It is made at init (step 8b), on the empty tables, and keeps them current while the loads and `--finish` write. The
procedure, its read-only checks and its approval are [the data-platform skill's hosted mirroring guide](../../../skills/data-platform/HOSTED-MIRRORING.md#at-init-mirror-only-what-gold-reads).
`--finish` writes `finish took <n> min` to the run's state file (the first finish after a reset also builds every lookup; later ones only what changed): record that figure on the ticket.

The Snowflake database names are in `rules/snowflake.yaml`, nowhere else. A target database cannot be renamed, and while its mirror replicates the Snowflake application owns it (the owner role can own it only after `DROP_MIRROR(<mirror>, FALSE)`, [HOSTED-MIRRORING](../../../skills/data-platform/HOSTED-MIRRORING.md)), so a new
name means a new mirror: create it beside the old one, wait until every table reads `REPLICATING` with equal counts, change the name in
`rules/snowflake.yaml`, then `DROP_MIRROR(<old mirror>, TRUE)` ([HOSTED-MIRRORING](../../../skills/data-platform/HOSTED-MIRRORING.md)).

A store **reset** (step 2) breaks a mirror: the guide says what to plan first. Before a reset, list the mirrors (`SHOW DATABASES LIKE '%MIRROR%'`, read-only).
