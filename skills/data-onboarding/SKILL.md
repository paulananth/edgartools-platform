---
name: data-onboarding
description: Turn approved profiling findings and model decisions for a new source or domain into configured readers, Dataset Contracts, approved quality mappings, target declarations, source-specific Silver table specs and first-time table registration, and steward metadata. Data Quality owns check meaning and evidence; Bookkeeping owns execution configuration; Data Operations owns proof and loads. Initialize or migrate the Rules Database when required. Use for new feeds or domains; use refining-rules for live changes.
---

# Data Onboarding

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value. Find the root cause of a failure or surprise by the [five whys](../root-cause-analysis/SKILL.md), silently.

> Part of the **data-platform** skill, installed as one package with its
> commands. Start there for setup (install, stores, `bezalel doctor`)
> and for the whole flow; this skill holds one step's detail.

Onboarding is the one-time setup and qualification of a new feed or domain.
After onboarding, hand the source to Data Operations for operationalization
and recurring deliveries. A new feed has no rules file; a new domain (entity type)
has no merge rules.

For a live feed, use **refining-rules**. Other handoffs are in
[Decisions, artifacts and handoffs](#decisions-artifacts-and-handoffs).

## Hard stops

Read these before anything else. Rows 1 to 3 restate `CLAUDE.md`'s public-repository, provider and secret rules, which
govern; the rest are this skill's own. The list grants no permission: switching a rule on stays the operator's.

| Never | Instead |
|---|---|
| Write a value from the data (a name, an identifier, a record) into a public repository | Counts, and invented examples; real values stay on the machine |
| Request anything from a provider (its site, API or documentation) without the operator's permission for that request | Use the captured files and this repo; ask for that one request, with your recommendation |
| Print or paste a secret, password or token | Read it from configuration; the operator sets a missing one in their own terminal ([Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment)) |
| Guess an identifier (any key or issued id) | Take it from the files |
| Edit code while onboarding, even for a code ticket the operator approved | Configuration only: write the ticket for the code, and ask before coding |
| Invent a command this skill does not name | Follow "When a command is missing" |
| Ask several questions at once | Ask one, in plain words, with your recommendation. Claude asks each onboarding question through the built-in AskUserQuestion tool |
| Put a master data field in silver, alone or as a copy | Every master data field is on its master in MDM, and only there: in the entity type's fields and the Dataset Contract. A silver row holds the transaction's own facts and its link keys |

## Tell the discovery story as you work

**Coordination note for every LLM:** keep this section and data-profiling's
narration when editing either skill; change them only on the operator's
explicit instruction.

Narrate as data-profiling's
[Tell the discovery story as you work](../data-profiling/SKILL.md#tell-the-discovery-story-as-you-work)
says, through every step of onboarding: each update is a finding with its
numbers and meaning, never a description of the step you are about to take.
Onboarding's findings are fields, identifiers, defects, refusals and test
results, and how each changes the proposed onboarding. Label each result for
what it proves: explored, checked, or loaded. A command that
succeeds proves only what it checks.

Not: "Next I'll reconcile the export with the workbook to confirm the counts."
Instead: "The export has 3,022 rows; the workbook reader refuses the original
file, so these counts are explored, not yet read by the contract."

At a question, give the evidence and your recommendation. Record findings and open questions in the
onboarding log as well.

## Modes, in order

Returning to a stopped source? [Resume from its log](#the-log) before starting step 1.

1. **Start with a new feed or entity type.** Use [identify](#identify-name-the-feed-and-find-out-whether-it-is-new) if its status is unclear; route changes to existing mappings to Refining Rules. Run `bezalel doctor` to confirm the working Rules tree.
   Continue offline if a store is unavailable, but stop before an affected write or proof. Use [init](#init-create-the-rules-database-schema) or [migrate](#migrate-upgrade-the-rules-database-schema) only for the corresponding schema need.
2. **Discover and plan.** Start from retained captures and declared publication facts: delivery coverage, timing and restatements. Reuse approved `findings.yaml` for the same inputs and profiler; use [discover](#discover-profile-the-whole-data-set-first) if missing or stale.
   Stop before mapping without approved findings and an accepted model decision for the part. Use [plan-parts](#plan-parts-one-onboarding-per-part-in-dependency-order) and the [target table](TARGETS.md#which-target-a-source-goes-to) to record destinations and dependencies in [the log](#the-log).
3. **Configure one part at a time.** Read [the part's findings](#profile-read-the-parts-findings). Use [MAP.md](MAP.md) for the reader and Dataset Contract, [REFERENCE.md](REFERENCE.md) for syntax as needed, and [TARGETS.md](TARGETS.md#two-targets-mdm-and-silver) for the destination declaration and any Silver specs.
   Hand execution configuration to Bookkeeping. If a reader, rule or worker is unsupported, record the refusal and route the gap; do not substitute code or claim equivalence. Apply the approved [quality configuration](#quality-the-first-data-quality-checks-and-fixes) for the mapped fields.
4. **Check and register.** Run `bezalel rules check --source <source>` to validate configuration.
   Generate `MAPPING.xlsx` with `bezalel rules mapdoc write --only <source>`; follow [metadata](#metadata-the-mapping-document-and-the-data-catalog) for review and consistency checking. Resolve refusals before proof.
   Verify declared worker profiles (`bezalel workers describe <profile>`) and [create and verify source-specific Silver tables](TARGETS.md#two-targets-mdm-and-silver) where required. A declaration or offline check does not prove registration, loading or activation.
5. **Prove and hand off.** Use [LOAD.md](LOAD.md#prepare-a-new-source-for-handoff) to hand Data Operations the checked configuration, verified registrations, reviewed Mapping Documents and retained capture.
   Record its local load, reconciliation, repeat check and blockers per [Operational handoff](HANDOFF.md). Report completion only with [the required evidence](#the-files-are-the-rules); hosted loading and activation have separate gates.

[Command setup](#how-to-run-commands) selects the installed bundle or the checkout.

Cite each artifact at its handoff. Open a reference when its phase or target applies, not just because it is listed.

## Decisions, artifacts and handoffs

Data Onboarding turns captured files and approved decisions into source
configuration and source-specific Silver tables. Data Operations proves and
loads that approved configuration; it does not create source artifacts or tables.

| Decision or artifact | Owner | Handoff |
|---|---|
| Source readiness, the route into onboarding, and connection setup for onboarding's commands | [Data Platform](../data-platform/SKILL.md#decisions-artifacts-and-handoffs) | Data Platform routes new captured work here. Onboarding's commands take their connection variable names from [Connection setup](../data-platform/CONNECTIONS.md); it never holds credentials. |
| Profile measurements, `REPORT.md` and approved `findings.yaml` | [Data Profiling](../data-profiling/SKILL.md) | Data Onboarding consumes these retained findings; it does not profile to make modeling or quality decisions. |
| Part class, identity, relationships, time and destinations | [Data Modeling](../data-modeling/SKILL.md#decisions-artifacts-and-handoffs) | Data Onboarding writes configuration from its accepted decision and proof report. |
| New-source readers, Dataset Contracts, source sequence, entity type rules, target declarations, Silver specs and first-time source-table creation | Data Onboarding | `sources/<source>/source.yaml`, `rules/source-sequence.yaml`, new-kind rules, Silver specs and registered tables; `rules check` validates the configuration. |
| Check/fix meaning, measured counts, dispositions and MDM `quality.yaml` | [Data Quality](../data-quality/SKILL.md#decisions-artifacts-and-handoffs) | Data Onboarding applies approved MDM checks to contracts and silver checks to table specs. |
| Mapping Documents and technical catalog metadata | Data Onboarding prepares metadata from the reviewed configuration; [Data Catalog](../data-catalog/SKILL.md) owns business definitions and catalog publication. | `MAPPING.xlsx` and generated catalog metadata stay with the source configuration; catalog publication follows its own owner. |
| The `bookkeeping` execution section, run-control semantics and worker orchestration | [Bookkeeping](../bookkeeping/SKILL.md) | Hand Bookkeeping the feed, intended target and required worker profiles; it owns execution configuration and run control. |
| Journal receipts and delivery evidence | [Change Journal](../change-journal/SKILL.md) | Carry receipts to Data Operations; Bookkeeping records execution against them. |
| Initial local proof, loads, operational readiness and handoff | [Data Operations](../data-operations/SKILL.md) | Hand over checked configuration, agreed Mapping Documents, retained capture/provenance and the source log; do not claim a load from an offline check. |
| Changes to an already configured source or domain | [Refining Rules](../refining-rules/SKILL.md) | Carry the approved configuration and changed-delivery comparison; Data Onboarding handles new feeds or domains. |

For contract syntax, use [REFERENCE.md](REFERENCE.md); source and silver
shapes remain in [MAP.md](MAP.md) and [TARGETS.md](TARGETS.md).

When renaming a source identity, update its folder, `source:`, Dataset Contract
IDs, source sequence, Bookkeeping bindings, cross-source references and
Mapping Document together; retain prior run and capture evidence as recorded.

The files in `sources/` show Dataset Contracts.
For configured complete JSON source extract, find a feed that keeps each
document whole (`grep -l "format: json" sources/*/source.yaml`, then
its `read:` block) and read [data-platform READING](../data-platform/READING.md). A declared target is
not evidence that its workers exist; check every profile before submitting.

## How to run commands

- Use the installed `bezalel` command (see [Data Platform setup](../data-platform/SKILL.md#0-setup)); in a repository checkout, prefix it with `uv run --extra mdm --extra s3`. The optional `bezalel source-onboarding-guide --source <source>` opens a read-only local workflow guide, not live progress.
- Run the `bezalel` command, never the `bezalel.cli` module
  through Python. The module prints nothing and exits 0,
  so a missing command looks like success.
- Read rules files only through `bezalel.rules.files` (`load`,
  `source`), which refuses YAML that would change a value silently (`yes`,
  `010`, a date). Write a new file with `files.dumps` or
  `files.write_source`. Change an existing file as text instead, since those
  functions drop its comments, which hold decisions. Either way, check it
  with `bezalel rules check --source <source>`.
- **Where you write.** On your own branch, write a source into its domain's ark, `arks/<ark>/sources/<source>/`, and
  the ark's shared rules into `arks/<ark>/rules/`; the core's `rules/` names no domain. The paths in these skills are
  the install's: run `bezalel ark assemble`, then read `install/`. The PR is the review. To draft without touching the repo (a
  trial, a sandbox), copy `rules/` to a folder and pass that folder:
  - to Python: `root=<folder>` in `files.source`, `files.mdm_contract` and
    `files.policy`;
  - to commands: `--root <folder>` in `rules check`, `rules mapdoc` and
    `rules catalog`.
  In a sandbox or trial, keep the log beside that folder, not in the repo.
- **Connections:** use [Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment)
  for Rules, migration, activation and catalog credentials, environment loading
  and connection recovery.

## The log

Keep `.scratch/onboarding/<source>/onboarding-log.md` on your branch. At a
stop or handoff, update its [shared `## Resume` record](../data-platform/RESUME.md#the-record)
using [Resume an onboarding part](HANDOFF.md#resume-an-onboarding-part).
Keep questions and answers, missing commands, guesses and invented test inputs
in the same log. On return, compare evidence before choosing the first unfinished action.

### The files are the rules

Onboarding is complete when approved findings and Mapping Documents match the
configuration, scoped checks and affected tests pass, Data Operations retains
the initial capture-load and repeat-check evidence, full-tree CI passes, and
the operational handoff below names every target and unresolved blocker.

- The run's inputs are named where the source declares them: each fact and file its target needs, how it is
  produced, and where its captured files are (`sources/<source>/inputs.yaml`, never the load jobs file). Write how each is
  produced in a comment above the target; `scripts/run_inputs.py [source]` prints them with those comments.
- The order it needs is declared in the source sequence in the change that adds the source: `requires` for a genuine required input,
  `after` for each source whose masters or files it reads (a `from: <source>/<file>` lookup). `rules sequence check` refuses an
  undeclared read, directly or through other sources; two sources that read each other's files need no order.

**A source extract has the fewest steps that make its records**, one per destination where it can. MDM and
silver are two paths: a source that feeds both splits into at least two, one to MDM and one to silver, never
one step holding both (each reader then parses only its own rows, and each step's memory is only its own state).
Within one path, each step reads and writes every row again, so a step earns its place only by work no earlier
step can do:
- **The read** streams each file once and computes every per-row value: a cleaned identifier, a date turned
  into an instant (`transform` reformats a looked-up value too), a value joined from another reading by a
  pair set (`member_value`). A file with one row per record needs nothing more: the target prepares the
  read's table.
- **A combine** runs only to group or join rows by key: the latest row of a key, the values of its other
  rows. Its table reads the read's rows directly, and the target prepares the combine's table, one record
  per key (`distinct_on`), with no record column: each row is the record.
- **A reduce** stays only where it cuts the rows a later step carries by orders of magnitude; measure the
  rows with and without it first. Two reduces stay two when one would hold both states at once: a step's
  memory is the sum of what it keeps (its output streams out a batch at a time), so measure the peak before
  folding them. On macOS the peak is the physical footprint (`vmmap --summary <pid>`), not RSS, which hides
  what swap holds.
- **No step only reshapes another step's rows** (a record step): `rules check` refuses a pass that reads only
  another step's pieces. Move its work into the read, or into the combine's joins.

**Design a source extract against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes)**, a new
one and each rework. Before changing a step, write down every target's steps and what each one reads and
keeps, name the waste each step holds, and propose the fold or split that removes it:

| Waste | In a source extract | Instead |
|---|---|---|
| Transport | A step that writes rows only so that the next step reads them again | Fold it into the read, or into the combine's joins |
| Inventory | One step's output holding both paths' rows, or two reduces' states at once | One path per destination; keep two reduces when one would hold both |
| Motion | A second read of the same files, for a table the first read could emit | One read emits every table its path uses |
| Waiting | A silver landing that waits for a merge | Silver lands the source key only; its master is found by a join on the master binding |
| Over-processing | A combine or a record step computing what the read could, or a read emitting tables its path never uses | Compute per-row values in the read; give each path the tables it lands |
| Over-production | A reduce that does not cut rows by orders of magnitude; a target, table or column no reader uses | Measure the rows with and without it; delete what nothing reads |
| Defects | A fold that is not proved, or a proof that ran an old engine build | Compare the records and the silver rows with main's, on disposable stores, with today's engine |

**A lookup reads its own small file.** A read that needs one pair set from another source (one key's
identifier, nothing more) takes it from a read file holding only the key and the value, with no lookups of
its own, never from that source's whole read. The whole read brings its own lookups as steps that wait on each
other, computes columns no one uses here, and makes every change to that read a change to this one.

Write `grain: run` on the target: [the grain](../bookkeeping/SKILL.md#grain-how-much-bookkeeping-a-target-uses).

A step the engine cannot fold yet (for example, a combine that would need an expression) stays as it is.
Name the engine limit that keeps it, and leave the engine change for the operator to approve. Before proposing
that change, time the steps it would remove: each step starts when the one before it ends, so the times of its
pieces give each step's share of one bundle. Bring the change only when those steps are a large share of the load.

**Run each long step once per part.** Profiling and the load each run once. Before a long run, check what can
stop it partway: the reader accepts the format; no size bound, cap or limit is below the data's measured
size (profiling gives it). Never re-run a step to confirm a result: the first run's report is the evidence.
Questions the findings do not answer go to the part's one load in a disposable store, never to another scan
of the data.

### discover: profile the whole data set first

**Know the source first.** Before the one profiling
run, read once what is already known about the source, and write it in the
onboarding log under "The source":
- the repo: `rules/identifiers/` (each identifier type: shape, check digit,
  stand-ins), `docs/specs/`, `rules/reference/published/`, existing
  contracts and their comments, and earlier onboarding logs for the same
  provider;
- the provider's own documentation for the data set (field definitions, its
  identifiers, stand-in values such as all-zero ids, how often it publishes,
  full files or changes only), only with the operator's permission for that
  request (Hard stops);
- what MDM already holds: `entity-types`, and a name asked of AutoOntology (the auto-ontology-product-query skill).

Then pass what it gives to the run: the existing entity types (`--entity-types`), and each
known stand-in and identifier type, named in the log, so a finding that
matches it is expected and not news. Whatever the source's documentation
leaves open, the one profiling run measures. This is the same reading the
**map** step's "Research first" asks for, done once here; map reuses the log.

Before running profiling, inventory the captured formats against its supported
inputs. When an input is unsupported, record the actual reader refusal. Keep
that format gap separate from any exploratory export: a profile of an export
does not qualify reading the original capture or the installed worker path.

An investigative export must retain the raw capture hash, the exporter and its
version/hash, explicit sheet or region selections, original row coordinates,
and output hashes. Reconcile rows and cell values, preserving identifier text,
leading zeros, types, blanks, and every excluded header or metadata region in
the audit. Record unmeasured regions and unknown meanings in the onboarding
log. Bring findings to the operator before choosing keys, entity types or bindings;
leave production format support open until it has its own qualification.

Use the [data-profiling](../data-profiling/SKILL.md) skill on every file or
table of the data set, unless approved findings for these same copies already
exist (`approval.status: approved` in its `findings.yaml`, and the same input
files). Profile each source once, into its own folder, and reuse its findings
while its inputs and the profiler are unchanged (data-profiling, "Profile
once"). It says what each part is (master, reference, relationship,
transaction or metadata), its record key, its links, code lists, hierarchies,
time roles and personal columns, with evidence. Its questions go to the operator one at a time; approval of the
findings and of any designed key is their exact words ([data-profiling hard stops](../data-profiling/SKILL.md#hard-stops)). Do not go on without approved
findings.

**Output:** the path of the approved `findings.yaml`, in the log.

### plan-parts: one onboarding per part, in dependency order

From the approved findings and accepted model decisions, list one onboarding per part in this order:
1. master parts (MDM), each with the relationships marked `onboard: together`;
2. reference parts: the findings' `code_sets` become RDM code sets, needed
   where a value's meaning comes from a code (a master keeps its values as
   filed until then);
3. transaction parts and the relationships marked `separate` (silver target).

Metadata parts go to Bookkeeping, not here. Show the list to the operator,
then take the first part through **identify**.

When a part lands in silver (not before: the summary declares every part a
silver table, landed or not, and two parts may name one table), write the
approved findings' public summary into the repo, so the Data
Catalog shows every part's silver fields, its data quality rules and the code
sets (names and counts only, never a value from the data):

```bash
uv run --with duckdb --with pyyaml python <data-profiling>/scripts/profile_data.py catalog \
  --findings <folder>/findings.yaml --out sources/<source>/profile.yaml
```

`bezalel rules catalog plan` then shows them in its `silver` and `rdm`
databases.

**Output:** the ordered list of parts, in the log; `profile.yaml`.

### init: create the Rules Database schema

```bash
bezalel rules init
```

- **Before you run it:** provision the Rules database, roles and owner connection
  through [Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment).
  This command creates the schema, not the database or logins.
- **Worked:** it prints the table it made.

### migrate: upgrade the Rules Database schema

```bash
bezalel rules migrate
```

This runs the same schema setup as **init** after a schema change; it does not activate rules.

### identify: name the feed, and find out whether it is new

1. Look at the files: their names, formats, sizes and first records. Name
   the provider and the dataset (a provider, what the files hold, how often
   and in what format). Ask: "These look like X. Is that right?"
2. Search `sources/` and the repo for the provider's and dataset's
   names. Leave out `.scratch/**/trials/`: those are earlier trials, not
   the repo's decisions.
   - **Its rules file exists, and you are changing what it already maps:**
     stop. This is **refining-rules**.
   - **Its files already feed one entity type, and you are adding another entity type from
     them:** this is onboarding. It gets its own folder and source code (see
     "Names").
   - **The repo names it** (a source code, a reader, a rank in the merge
     rules) **but it has no rules file:** carry on here, and keep every name
     the repo uses.
3. Check registration:
   `bezalel rules status --source <name>`.
   - An empty list `[]` means no run has used it yet.
   - `KeyError` naming `DATA_URL`, `CONTROL_URL` or `CONFIG_URL` means no database is configured. Log
     it and go on; it is only needed at **load**.
   - An error saying the table of rules a run used (`bezalel/rules/db.py`) does not exist means the Rules
     Database needs **init**.
4. **Names.** When the repo does not fix a name, derive it from the names
   it already has, and never invent a new pattern:
   - one folder per source, even when one reader reads several files;
   - a data set whose tables carry another source's columns (a sibling
     data set of the same provider) reads them through that source's own
     readings, named in `pass.lookups` as `from: <source>/<file>.yaml`, never
     a copy; a step (`reduce`, `combine`) names files of its own folder, so
     only those are copied;
   - one source code per file or record type, `<source>.<record type>.v1`;
   - a second entity type from the same files gets its own folder named for the
     entity type, the way the first one is, and its code is `<folder>.v1`;
   - the capture family the repo already names for these files; if it names
     none, the folder name. Log it either way.
5. **A new domain.** If the records are an entity type with no merge rules yet (no
   `rules/merge/entity_types/<kind>.yaml`), say so. An entity type is a code of the RDM code
   set `entity-types` ([data-profiling](../data-profiling/SKILL.md), "Identify an
   MDM entity type"); a new one needs the operator's ruling, then one change publishes
   `entity-types` with it and its rules file. Its spec in `docs/specs/` is its requirements.

**Output:** a line in the log with the name, the source code(s), the family,
and whether it is a new domain.

### profile: read the part's findings

The approved `findings.yaml` (from **discover**) is the profile. For this
part, take:
- `record_key`: the key, and whether it was found or designed (a designed
  key carries its rule and the operator's answer);
- `identifiers`: the cross-reference proposals and check-digit families;
- `columns`: types, fill, distinct counts, masked samples, `sensitivity`;
- `code_lists`, `time` and the part's `relationships`;
- `quality`: defects found while profiling, for **quality**.

Ask only what profiling cannot know: which MDM field each column fills,
which source wins a field, and the `on_fail` of each check. A defect always
blocks; do not ask whether it does.

**Output:** the part's findings path and its summary, in the log.

### map: write the Dataset Contract

Follow [MAP.md](MAP.md) in full: research the source, infer each record type, ask the decisions one at a time, stream [Rules Try milestones in chat](MAP.md#visual-rule-trial) when a supported family applies, then write `source.yaml` (and an entity type file for a new domain).

### quality: the first data quality checks and fixes

Every quality rule, MDM or silver, is written by the [data-quality](../data-quality/SKILL.md) method (plan, measure, decide, write), never by hand from a source's own wording; a spec's `dq_checks` follow the same measure-first step.

Use the [data-quality](../data-quality/SKILL.md) skill on this part, with
its approved findings and the field each column fills (from **map**):
**plan** (its `quality` items become the engine's checks; anything else is
new code, for a ticket), **measure** (on the records a **load** builds),
**decide** (each `on_fail` and each fix with the operator, one at a time),
**mark** (invalid hierarchy rows, with evidence-backed fixes, for the
steward) and **write** (`sources/<source>/quality.yaml`, never inside
the contract). Each `exception` check's reason `quality_<id>` goes in the
contract's `nonblocking_deferred_reasons`.

**Output:** `quality.yaml` that `rules check --source <source>` passes (it
loads `quality` into each contract), and the data-quality skill's `QUALITY.md`.

### metadata: the Mapping Document and the Data Catalog

A dataset's owner is one line at the top of its `source.yaml`: `owner: <team-name>` (lowercase letters, digits and hyphens;
a team, never a person, since the rules are public). `rules catalog publish` creates the team and makes it the owner of
the source's and silver schemas, whose tables inherit it; a source with no line shows no owner, and a line removed from
the rules removes the owner from the catalog. The owner is read by no load, so changing it processes no file again.

The rules' sign-off is `certified:` beside it (`date` and the silver `tables` signed off; no person or team signs it, operator, 2026-12-16). `rules check` refuses it unless each table has a business description (table and every
column), the source an owner, every field a sensitivity label, a target of the source landing the table (its lineage) and
at least one quality rule, and unless the table is inside the exposure ceiling (`destination/authorised_data_sharing.yaml`).
`rules catalog publish` puts the `governance.Certified` tag on those tables and takes it off a table the rules no longer
sign off; the Gold and Silver certification field is not touched. A load then lists each Certified dataset's failing rule
with its failure action and row count, and `rules catalog check` fails while a Certified table's rule has no result in the catalog (a load never fails on it). The sign-off is the rules': a table that holds the five parts may be listed, and `rules check` is the gate.

Use [Business catalog](CATALOG.md) for platform-wide regeneration, restoration, business domains, glossaries or quality-case publication. It is not required for a source workbook.

1. Generate the Mapping Document:
   ```bash
   bezalel rules mapdoc write --only <source>
   ```
   For a new entity type, run it again with `--only <kind>`. It writes
   `MAPPING.xlsx`, and its Notes sheet starts with your comments.
2. Give the workbook to the stewards and the operator. Apply their changes through **refining-rules**
   ("change-mapping"), and repeat until the review is done. Record the reviewers' agreement as given; ask again
   only for a new entity type or a matching-rule switch-on. Only a reviewed mapping goes on to **load**.
3. Check that it matches the rules:
   `bezalel rules mapdoc check --only <source>` exits 0 on a match.
   Check the new entity type with `--only <kind>` if you generated its workbook.
   Commit the workbook with the rules. The installed `bezalel-data` bundle includes
   these workbooks; for changes to catalog identities or merge rules, verify
   the installed bundle sees the committed Mapping Documents as well.
4. If catalog publication is in scope, run `bezalel rules catalog plan`
   offline and hand the plan to Data Catalog. Follow its publication procedure
   after merge; publication does not run or activate a pipeline.

### check and load

A data set published as one file per period restates the same records in
each: load the periods oldest first with `--revision` 0, 1, 2 and so on
([data-operations](../data-operations/SKILL.md), "A reload whose inputs
changed"); at one revision the Stage refuses the second period as
contradictory publications.

Follow [LOAD.md](LOAD.md): check the changed source with
`rules check --source <source>` and run owner-specific tests for changed
Source Extracts. The local guard checks changed merge and pipeline documents;
CI validates the full Rules tree. Data Operations runs initial source loads with
[Load a capture](../data-operations/SKILL.md#load-a-capture); Bookkeeping owns run-control/completion and Change Journal receipt evidence.

## Operational handoff

After the initial proof, follow [Operational handoff](HANDOFF.md) to transfer
qualification evidence and source semantics to Data Operations.

## When a command is missing

Discover current capabilities through CLI help. Use the documented alternative
when one exists; otherwise record the exact refusal and hand the capability gap
to its owning skill. Keep the unfinished step in the onboarding log.

## Examples (this repo's sources)

These name today's sources only as examples; nothing above depends on them.

- **Provider requests:** none without the operator's permission for that request. For an SEC feed, use its
  existing contract and comments, `docs/specs/`, and the published code sets.
- **Names:** GLEIF is one folder, `gleif`, for three files, with codes
  `gleif.level1.v1` and `gleif.relationships.v1`. One provider file that feeds two entity types is two
  sources, each with its own folder and code under `sources/`.
- **A record key's order:** GLEIF relationships: start, end, type.
- **Fields:** Company's are its contract reading's `fields` column
  (`sources/<source>/source.yaml`, and the Fields sheet
  of its `MAPPING.xlsx`); Person has none in code, so
  its consumer spec (`docs/specs/person/consumer.md`, "The Person
  projection") holds them. A list-shaped field: Person's `name_variants[]`.
- **Another entity type's value:** a ticker belongs to Security, not Company.
- **Classification:** SEC types people and firms alike as `other`; the SEC
  Company contract names its rule under `adapter.classification`; a
  `company` verdict in a Person rule is deferred with `probable_kind`
  (in the source's `merge.yaml`). `person-cik` on `cik` is shaped like
  `company-cik`. SEC submissions carry no effective date, so Company sets
  `allow_unknown_effective`.
- **A mastering target to copy:** an existing Person source's `source.yaml`,
  `bookkeeping.targets.mastering` (read, prepare, merge, with the target's
  grain and each step's input).
- **Platform facts the SEC Company chain needs:** its code reads the
  switched-on `sec-company-candidate` from the policy when it loads; its
  preparation (`bezalel mdm prepare-capture --source <source>`) reads the
  main documents and the exchange catalog; no file is needed (the waterfall pass pairs the stored
  Companies with GLEIF after the load).
- **Source checks in code:** for Company,
  `merge.check_company_sources(files.policy(), assertions)`.
- **What a new source changes:** update its entry in `rules/source-sequence.yaml` and its subpipelines in
  `rules/load-jobs.yaml`. Validate its own configuration through `rules check`, `rules mapdoc check` and
  `rules sequence check`. When the source changes matching rules, check the "Who wins" row of each affected
  Mapping Document and verify the affected mastered results in the database acceptance suite.
- **A source that adds silver specs also adds them to the hosted stores:** the hosted registry (`deploy-silver.sh`) and the managed mirror
  ([HOSTED-LOADS](../data-operations/HOSTED-LOADS.md) names both steps) must hold each new table before its hosted load, or the readiness gate
  refuses the run. `deploy-silver.sh` prints each table as `created`, `recorded` (a spec changed only in its links, words
  or load mode, written over the held one) or `unchanged`.
- **One identifier, two paddings:** when two sources write one identifier with
  and without leading zeros (a CRD number), its declaration compares it with
  `compared_as: {leading_zeros: dropped}` (`rules/identifiers/`), a new version
  and a matching-rule change. The value stays stored as filed.
- **An identifier a filer states about itself** (an LEI on an SEC form) joins records only where it is one to
  one in the files: count the keys per value both ways before making it a matching rule. A value several
  filers state (one LEI filed under several CIKs) is lookup only; a join by it puts distinct companies on one
  master. Where the join is wanted anyway, the identifier's contract names the key it gives way to
  (`yields_to: [cik]`): the value finds a master only where that master holds no other value of that key, and
  otherwise the record joins by its own key alone. `conflicts_with` sends such a record to review instead.
  A record that lists several values of a key its master holds once (an adviser's CIKs with its funds') lends none.
- **A secondary key** (a ticker) finds a master only where one master holds it; a value several hold goes to
  review, and a record with neither key creates a master by its own primary key.
- **A link's capacity** is the source's own term (N-CEN's `advisor`, `subadvisor`), added to RDM's
  relationship types in the same change.
