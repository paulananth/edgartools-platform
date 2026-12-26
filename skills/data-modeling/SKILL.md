---
name: data-modeling
description: Decide where one profiled part of a data set sits in the model - its class, its master entity type or code set, which identifiers decide identity and which are lookup only, how a code list becomes a code set (hierarchy, crosswalk, usage, hints), how a relationship is typed, and its time model - from approved profiling findings and the language the platform already has. Use when the operator asks what a part is in the model, which entity type or code set a column belongs to, whether an identifier may join records, how a code list or relationship should be modeled, how approved final tables become a Gold fact and its conformed dimensions, or to review the model itself.
---

# Data modeling

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

## Decisions, artifacts and handoffs

This skill decides where one profiled part sits, from approved findings and the
language the platform already has, and writes that decision in plain words. Its
scope and refusals are [REQUIREMENTS.md](REQUIREMENTS.md). It does not measure
files, write configuration or a code set version, write a check, or approve
anything: it proposes, and the operator rules.

| Decision or artifact | Authoritative owner | Handoff |
|---|---|---|
| Approved findings (`approval.status: approved` in `findings.yaml`): class tests, new-kind tests, keys, `identifiers.pairs`, links, hierarchies, time roles, the silver spec | [Data Profiling](../data-profiling/SKILL.md#decisions-artifacts-and-handoffs) | The input. None approved, or a count the decision needs is missing: hand back to profiling; this skill does not scan the files again |
| The part's class; its entity type or a proposed new entity type; which identifiers match and which are lookup only; the code set and where each code field goes; a relationship's type, ends, capacity, hierarchy rules and dates; a transaction or child part's grain, key and links; business and recorded time; the final outputs and their current/history scope; a Gold fact and its dimensions | Data Modeling: the written decision (Workflow step 5) and the proof report (section 9) | A new entity type, a new identity namespace, a second type for one fact, or which field is the identity: one question to the operator |
| `source.yaml`, a new entity type's rules file and `entity-types` code, a code set version drafted in RDM by [CODE-SETS.md](../data-profiling/CODE-SETS.md), the plan of parts, silver tables, the approved exposure selection | [Data Onboarding](../data-onboarding/SKILL.md) for a new feed; [Refining Rules](../refining-rules/SKILL.md) for a live one | They write configuration from the accepted decision; this skill does not restate their steps |
| A check or a fix for a defect the decision exposes (a clash on a lookup-only identifier, a provisional start date) | [Data Quality](../data-quality/SKILL.md) | It reads the decision, the findings' `quality` items and `invalid_rows.jsonl` |
| The data class tag, relationship assets and catalog words | [Data Catalog](../data-catalog/SKILL.md) | It projects the decision and never decides a class |
| The proof level a merge change needs | [MDM Engineering](../mdm-engineering/SKILL.md#choose-the-cheapest-proof) | Section 9's archetypes and population counts |
| Building the accepted Gold shape; a question contract for AutoOntology | [aws-snowflake-operations](../aws-snowflake-operations/SKILL.md) (dbt); [semantic-views](../semantic-views/SKILL.md) | [GOLD.md](GOLD.md) |

## Hard stops

A shared rule names its home beside it; the rest are this phase's own. This list grants no permission.

| Never | Instead |
|---|---|
| Approve findings, a designed key or a code set version, or write words the operator did not say | Findings and designed keys require explicit approval in the operator's exact words ([Data Profiling](../data-profiling/SKILL.md#hard-stops)); each new relationship-type/capacity code-set version requires exact operator words before publication—standing routine approval is insufficient ([CODE-SETS.md](../data-profiling/CODE-SETS.md)); switching a rule on remains the operator's (`CONTEXT.md`, "Rule Activation Approval") |
| Guess a class, a key, a link or a meaning | Leave it unknown and name the failing tests from the findings |
| Add an entity type, or treat a profile as an entity type | A missing entity type is an operator ruling |
| Treat an NER mention or name similarity as identity, join on a lookup-only identifier, or merge text matches | NER locates mention spans; resolution uses an entity type's Identifier Contract or operator-switched matching rule. Ambiguity remains review, never an automatic merge. |
| Put a part in RDM that fails any test of what may be in RDM (`docs/specs/rdm/spec.md`, section 1.1): a licensed or personal identifier, an identifier of a record, a value from a delivery, a list that changes with each load | A code set is stored in full, published to git and mirrored, so every reader sees its codes. Such a part lands in silver (a list with a status, its identifier column `personal` where it is one) or in MDM (an entity), never RDM |
| Split one entity type into loads by the identifier asked, or pair two identifiers of one master in a source's own rules | One record carries every identifier it has; the Merge Stage looks each one up in the Cross-reference and puts them on one master |
| Name a new relationship type when an existing one, or its inverse, means the same | Use it, or ask the operator why a second type is needed |
| Write rules, contracts, quality files, or a code set version | Hand off by the table above: Data Onboarding (a new feed) or Refining Rules (a live one) drafts a code set version in RDM by [CODE-SETS.md](../data-profiling/CODE-SETS.md) |
| Request anything from a provider (its site, API or documentation) without the operator's permission for that request | Use the captured files and this repo; a fact only the provider holds is a blocker named to the operator ([data-platform hard stops](../data-platform/SKILL.md#hard-stops)) |
| Propose a domain rule (a key, an order of precedence, a definition) from the captured data alone | First find how a public standard or the main vendors do it. Write it in a research note the next decision reads, mark what is unverified, and follow the standard unless the operator rules otherwise. A standard published by the data's own provider is a provider request: it needs the operator's permission for that request |
| Write a value from the data (a name, an identifier, a record) into a public repository (a committed decision, proof report or example) | Counts, shapes and invented examples ([data-onboarding hard stops](../data-onboarding/SKILL.md#hard-stops)) |
| Create a JSON database column, `JSON`, `JSONB` or JSON text in a text column, in any store (operator, 2026-12-26: "never create json database columns") | A value with fields is real columns; a list is a child table |
| Ask several questions at once | Ask one, in plain words, with your recommendation ([data-onboarding hard stops](../data-onboarding/SKILL.md#hard-stops)) |
| Design one Gold fact alone, or build a Gold object no named requirement needs | Design the whole bus first and build the least: [GOLD.md](GOLD.md), "Design the whole bus first" |
| Write a table spec, or start a build, from its own ticket alone | Review every ticket it builds on and every build ticket that cites it: each ruling since it was written, each dependency it leaves out, each stale "or" a ruling closed, each hard case its test lacks. Record the findings on the spec's ticket and fix the stale tickets in the same change |

## Start here: decide one part

Use this for each part whose class, identity, relationship or destination needs mapping. Start only from approved `findings.yaml` and `REPORT.md`. Read `CONTEXT.md`. Do not rescan the files.

1. Require `approval.status: approved` and the class tests, new-kind tests, key and identifiers. Missing approval or a needed measurement goes back to [Data Profiling](../data-profiling/SKILL.md#decisions-artifacts-and-handoffs).
2. Read held entity types with `bezalel context entity-types` and the entity type's Identifier Contract in `rules/merge/entity_types/<kind>.yaml`. A proposed entity type needs all three new-kind tests; otherwise use the existing entity type or leave it unknown. An identifier pair or a profile is not an entity type.
3. For a reference code set or relationship type, run `bezalel rdm list`, then `bezalel rdm describe <code set>`. Compare the part with the published rows. An absent or uncertain meaning stops under the hard stops.
4. Write one decision: class and destination, entity type or code set, matching identity versus lookup-only identifiers, and why. Carry an unknown with the finding that failed to settle it.
5. Hand the decision and the approved findings to Data Onboarding for a new feed, or Refining Rules for a live one. A change to joins or row grain also completes [Prove the model](#9-prove-the-model-on-the-data-before-building) first.

Open [GOLD.md](GOLD.md), [DIMENSIONAL.md](DIMENSIONAL.md), [TEMPORAL.md](TEMPORAL.md) or [EXTERNAL-SOURCES.md](EXTERNAL-SOURCES.md) (an outside registry's relationship or identifier) or [STATEMENTS.md](STATEMENTS.md) (income, balance sheet and cash flow numbers) only for that kind of decision. The [hard stops](#hard-stops) stay in force.

## What the platform already says

Read these before deciding, and use their words:

- `CONTEXT.md`: the glossary (data classes, code set, crosswalk, reference
  and master data hierarchies, the entity types and their profiles). The data catalog
  projects these words and the classes below. It does not decide them, and this
  skill does not publish the catalog. Projection rules are the data-catalog skill.
  Gold and Silver certification of a store is that projection, not a class decision.
  A relationship type is vocabulary; the catalog keeps it as one glossary term, not
  a table and not a member of every permitted endpoint domain. For actual facts and their
  evidence layers, follow data-catalog's **Confirm relationships before showing
  them**. Metadata lineage describes data flow, not a link between masters.
- RDM code set `entity-types`: the master entity types, one code each with its definition
  ([data-profiling](../data-profiling/SKILL.md), "Identify an MDM entity type").
- `bezalel/mdm/evidence.py`: `PROFILE_ENTITY_TYPES` (a profile and the entity types it may hang on).
- `rules/merge/entity_types/<kind>.yaml`, `identifiers`: the entity type's Identifier
  Contract, the namespaces that decide identity.
- RDM code set `mdm-relationship-types`, at the version and sha256 pinned in
  `rules/merge/reference-pins.yaml`: the authority for code → `label` /
  preferred `labels`, plain-language `definition` and source, allowed endpoint
  entity types (`properties.from` / `to`), optional endpoint profiles (`from_profile` /
  `to_profile`), hierarchy rules (`hierarchy`, `cycles`, `one_parent`,
  `ultimate_parent`, `ultimate_type`) and other type constraints. A capacity is
  a child code with `parent_code` naming its type and its own label. Read the
  pinned published rows under `rules/reference/published/`; allowed endpoints
  describe valid links, not evidence that any link exists. See onboarding's
  [Relationship types](../data-onboarding/REFERENCE.md#relationship-types) for
  the property contract and
  [Mapping Documents](../data-onboarding/REFERENCE.md#mapping-documents) for its
  generated workbook view.
- **Types and reference data live in RDM, never in files**. A relationship type, a code list or an earlier version of
  either is a code set version in RDM. A yaml table, a test fixture, a Python or Rust constant or a
  second copy in a test is a copy outside RDM: read the code set (by its pinned version, for a
  historic one) instead. `rules/reference/published/` is the form RDM publishes a version in, not a
  place to edit or copy from. The owner publishes it by [CODE-SETS.md](../data-profiling/CODE-SETS.md), step 5.
- `docs/specs/rdm/spec.md` and `docs/specs/agent-context/spec.md`: how
  reference data and agent context are kept.

Ask what is already held, only for the question at hand:

```bash
bezalel context <kind> <namespace>:<value>     # a master already held
bezalel context <code set> --search "<words>"  # a code already held
bezalel rdm list                                 # every code set
bezalel rdm describe <code set>                  # its meaning, version, where used, hints
```

## Decision rules

### Final outputs and exposure

Use [Data profiling's exposure evidence](../data-profiling/SKILL.md#exposure-tags-follow-requirements-and-mappings)
and [Final exposable tables](../data-platform/FINAL-TABLES.md) when defining
outputs for managed mirroring and AutoOntology. From the requirements and
source-to-final mapping, define each final master or silver table's purpose,
grain, keys, fields, links and time scope. Decide current-only or approved
history per output from its requirement, not a platform-wide default. Keep
drafts, candidates, processing metadata and mixed internal/final outputs out
of the proposed exposure list; missing evidence stays unknown.

Present that exact list, its reasons and exclusions within the existing
requirements-and-mapping approval, with profiling evidence. The operator's
decision covers the included list/version; do not add another tagging approval
round. This skill proposes structure and never approves it. Onboarding records
the approved mapping and selection in configuration after physical verification;
OpenMetadata projects that selection and both consumers use it. A changed
requirement or mapping reopens affected entries. Consumer activation and
billable mirror creation retain their own gates.

### Gold warehouse

Read [GOLD.md](GOLD.md) when the question is how approved final tables become Gold facts and conformed dimensions. The fact and dimension techniques, additivity and history types are [DIMENSIONAL.md](DIMENSIONAL.md). History, as-of joins, corrections and keys are [TEMPORAL.md](TEMPORAL.md).
Apply it to any business domain: approved configuration supplies the entity
list, each entity's dimension view, and facts at their own grains. Reuse one
modeling path; concrete entity examples do not restrict the supported domains.

### 1. Class

Take the class from approved findings and check it against the glossary. A class is structural evidence; a shared master domain also needs a coherent business noun, its own identity and lifecycle, and references across sources or independent records. Check the part's parent and event grain before naming its domain:

| Class | The part... | Lives in |
|---|---|---|
| Master data | describes things with their own identity and lifecycle; grows with the business | MDM, as an entity type |
| Reference data | gives other values their meaning; small, near-constant, changed as a whole new version | RDM, as a code set |
| Relationship | links two masters, with a type, ends, and dates | MDM, with its masters |
| Transaction data | records events or facts about masters over time; only grows | silver |
| Metadata | describes the data itself (counts, files, runs) | bookkeeping, not modeled here |

**One system of record:** Master attributes belong in MDM. A Silver fact
stores the transaction's own fields and [declared links](#6-a-transaction-part-its-silver-table),
not copies of master attributes, even when the source reports them.
Add a missing master attribute to MDM before excluding it from the fact.
The unit of a transaction measure stays with that measure, even if the master has its own unit.

**A retired column leaves a store by a new table, never by a drop**. The silver writer adds
columns and never drops them, and a spec whose table changes (a column, the key, the partition, a check or the load mode)
is refused for a registered table. So a spec that loses a
copy is registered under a new table name (`silver register`), the loads go to it, and the old table is dropped
by its owner after the people reading the shared server are told. A store that holds no Silver needs nothing.
At onboarding, compare the Silver specification with fields mapped by the same source’s Dataset Contract.
Keep link keys, record keys and dates needed by the fact. Record any additional field retained by a ruling.

**No silver column holds JSON**: a list a row owns is a child table keyed on the parent's key
and a position (`may_be_empty: true` on its snapshot spec when the parent can own none); a fixed set of words or
properties is typed columns. A spec redesigned this way keeps its table name once the store's owner drops the old table and its registered spec.

A part that looks like two classes is usually two parts: a code list inside a
master file is reference data plus a master attribute that holds its codes.

### 2. A master part: its entity type

- The entity type is a code of the RDM code set `entity-types`, the one list of entity types (the engine reads its pinned
  version as `ENTITY_TYPES`). A role a thing plays (an adviser, an auditor) is
  a profile on an entity type (`PROFILE_ENTITY_TYPES`), never an entity type. A fund is a collection of securities, never a profile.
- **A new entity type only when all three hold,** each read from the findings'
  new-kind tests ([data-profiling](../data-profiling/SKILL.md), "Identify an
  MDM entity type"): other records or another source point to the part's key; it
  carries its own identifier, or a designed key that persists from one
  delivery to the next; and no code of `entity-types` names it (its names find no
  golden record of an existing entity type, and its identifiers are no existing
  entity type's namespace). A part that fails one is a role an existing entity type plays, a
  detail of one, or silver; a value list that names no entity (a trading
  venue's MIC) is a code set. All three hold: say why the part is master data,
  propose a code, a label and a definition, and ask the operator. Stop.
- **One entity type, however many identifiers.** Two identifier schemes for one
  thing (a national number and an international number) are two identifiers
  of one master, never two entity types, two contracts or two loads. A provider
  asked once per scheme still describes one thing: each answer is a record of
  the same entity type that carries every identifier it has, and the Merge Stage
  puts them on one master. Pairing two schemes in a source's own rules, or
  loading one scheme after the other so the second can read the first, is the
  smell to remove.

### 3. Identity or cross-reference

The Cross-reference is the one table of every identifier a master carries,
each joined to the master id and marked matching or lookup only. For each identifier, decide which it is:

- **Matching:** a namespace the entity type's Identifier Contract declares
  (`rules/merge/entity_types/<kind>.yaml`, `identifiers`): two records with the same
  value are one entity. A record looks up each matching identifier first and
  mints a master only when none is found ("first lookup if not exists then
  master"). Records of two sources also join through the matching rules the
  operator switched on (each source's `merge.yaml`, `automatic`). A name
  rule's passes compare address parts from a vocabulary declared once in
  `rules/mastering/engine-v1.<ark>.yaml` (`pair_passes`: the address and its key, each
  part's field and comparison, the flags); model a new part there, never in code.
  Nothing else joins records.
- **Lookup only:** an identifier that one value can give to two different
  masters (a trading symbol, a vendor key). Measure it before you decide:
  count the values the data gives to two or more masters. It finds records
  and never joins them, even when two records share it.
- **Today:** the engine stores only lookup-only identifiers in the
  cross-reference (`cross_references`) and the matching ones apart
  (`identifiers`), one value per entity type. The one table, with a list of values
  for one entity type, is decided and not built; see the Examples.
- **Know the identifier's level.** Some identifiers name a thing at several
  levels (one trading line, one country group, the thing worldwide). Match on
  the level that every source's records carry and that pairs them; a level
  most records lack pairs nothing however unique it is. For each level,
  count the records that carry it and the pairs it makes, before choosing.
- **Read a clash before deciding.** For each value the data gives to two or
  more masters, compare those masters (name, type): the same means one thing
  under two identifiers (a renumbered one), different means the identifier is
  not unique at that level. Different on more than a handful: lookup only, or
  matching that sends a clash to review. Report both counts.
- **Who may join masters.** A source whose job is to answer by identifier
  (an identifier service) may show that two masters are one, by an
  identifier both share. A pair of identifiers a transaction source reports
  together never merges two masters: the record binds by its identifiers in a
  declared order (the strongest first), adds the others only when no master
  holds them, and never moves an identifier from one master to another.
- **The result must not depend on load order.** The same records give the
  same masters and the same identifiers on each, whichever source or bundle
  arrives first. Prove it by running every order (section 9).
- **No identifier at all:** an id made from the name (`name_id@1`) is the last
  resort, as a cross-reference too (data-profiling, "An id from a name").
- A new identity namespace changes how records merge: an operator ruling.

### 4. A reference part: its code set

- **One code set per list of codes with one meaning.** Codes of two meanings
  in one column (places and their types) are two code sets.
- **Check what exists first** (`rdm list`, `context <code set> --search`). A
  list that is already held gets a new version, never a second code set.
- **Each field of a code goes to exactly one place:**

  | The field is... | It becomes |
  |---|---|
  | what the code stands for, in a few words | the `label` |
  | what it stands for, in full | the `definition` |
  | another name for the same code | a `synonym` |
  | the code above it, itself a code of the same set | its `parent_code` (a reference hierarchy, with level names) |
  | a code of another list (a grouping, a standard's code) | a crosswalk row to that code set: `exact`, `close`, `broad` (the target is broader) or `narrow` |
  | a code of an outside standard RDM does not hold | a crosswalk row with `to_version: outside` |

- **Never make a grouping into parent codes when the grouping's values are not
  codes of this set:** the grouping values would become valid codes, and a
  check would accept them. Make the grouping its own small code set and link
  each code to it with a `broad` crosswalk row.
- **Write the semantic layer for agents:** `usage` (each store, object and
  field whose values are codes of this set, and how a value compares: `exact`
  or `upper_trimmed`) and `hints` (`meaning`, `use_when`, `avoid_when`,
  `example_question`), from evidence only.
- A field with no place stops the import: nothing is dropped silently.

### 5. A relationship: its type

- **Name it as reality does:** the term the source or the standard uses,
  never an invented one; variation (stated or calculated, an event type, a
  threshold) goes on the link, not into a new name. A rename is the
  operator's, one name at a time.
- **Look for an existing type first,** in both directions: a type whose ends
  are swapped and whose meaning is the same is its inverse. Two types for one
  fact (one per source, or one per direction) make every reader ask both; name
  the existing one, or ask the operator why a second is needed.
- **Check the ends:** the entity types at each end must be the type's `from` and `to`;
  a profile at an end is `from_profile` or `to_profile`.
- **Capacity, not type:** the role a person holds in a link (director,
  officer, owner) is a capacity of one type, not a new type. Check the type's
  name still describes every capacity it holds.
- **A type is an RDM code before anything names it:** every relationship type
  and every capacity (a child code `<TYPE>:<capacity>`) is added to
  `mdm-relationship-types` as a new code set version. The operator must give
  explicit words for that version before it is published; standing routine
  approval does not authorize publication. Then pin it in
  `rules/merge/reference-pins.yaml` before a contract, rule or test names it.
  The same holds for any other type a model uses (an entity type's status, an event
  type, a role): it is a code in an RDM code set, never a list in a rules file,
  a constant or a test. A source's own value for it (a form's adviser type, a
  filer type) is read as the source writes it and named in the code's
  `definition` (its source); a mapping from several source values to one code
  is that code's `crosswalk`.
- **A hierarchy** (parent chains): say whether cycles are invalid or reviewed,
  whether one parent at a time holds per scope, and whether an ultimate parent
  is derived.
- **Dates:** each period has `valid_from` and `valid_to`; say what each comes
  from (stated, first seen, last seen). Prefer a date the source states for
  each record over the delivery's date, which is only a fallback. If several records state one link with different
  starts and it is one link all the same, declare the type with `keeps_start`: it starts at the earliest of them.
  A link no source dates starts at the first of its record's consecutive revisions that state it, so its start
  follows from the stored records alone: a merge, a split or a rebuild never moves it.
- **Events that end links:** if the data holds a succession (one entity
  ceased and another took it over), declare it as a type with
  `ends_parent_links`, so the ceased entity's parent links end on its date.
- **Onboarded together or separately:** the findings' `onboard` says which.

### 6. A transaction part: its silver table

From the findings' Silver spec, record what one row represents, its key,
each master link and its measured overlap, time columns, and load mode.
The spec is advice; this skill does not build the table. Name the table and its columns by [the naming standards](NAMING.md).

- **Source-key link:** Declare the master entity type and Dataset Contract source
  code; store the source key on the fact. At read time, join
  the master binding on the source code and key to resolve the master ID.
  That ID is not a stored fact column.
- **A fact every row repeats about the master** (a category, a country, a
  currency the instrument is in) is a master field, so it must reach MDM: the
  value most rows report, none on a tie, on the entity type's fields and the Dataset
  Contract, and not on the silver row (one system of record). Ask
  before taking a fact that describes the holder's view (a valuation level, a
  position) to the master: that one stays on the row.

### 7. Time

Keep two times apart: **business time** (`--as-of`: when it was true) and
**recorded time** (`--as-at`: when the platform knew it). For every part, say
which columns carry each (the findings' `time.as_of` and `time.as_at`), and
for a transaction part also its `event_time` (when the event happened) and,
for a time series, its `series` (key, time column, step). Each code set
version has its own `valid_from`; publishing the next one closes its
`valid_to` at the new one's `valid_from`. A code's own dates are business
time.

### 8. A child part: its key

A part that a master has many of (its listings, its offices, its lines)
is a child table on the master id, with a key of its own.

- **Ask what the provider's unit is.** It can be finer than the business
  unit: a thing listed once per venue can still come as one record per
  trading line (a line per currency). Count the business key's repeats in
  the data before proposing it; if it repeats, find what tells the repeats
  apart.
- **A column read from another column is a guess, not a key.** A value
  taken from a code's suffix, or a default where the source states none, is
  a column and an index; prove it unique before it is any part of a key.
- **Prefer the provider's own identifier of its unit** when it has one and
  the data shows it unique: nothing is dropped, and the business key becomes
  an index.
- **Say what one row is, in one sentence,** and give the count of rows the
  key would drop or merge (zero, or the operator decides).

### 9. Prove the model on the data before building

A decision read from code or a glossary is not proof: the untested case is
where a gap hides. This proves the model before any build; a built change is
then proved by [MDM Engineering](../mdm-engineering/SKILL.md#choose-the-cheapest-proof)
on a real capture, the way production runs it (`CLAUDE.md`, "Stay close to
reality"). Before a build starts:

1. **Pick the archetypes by shape, at run time:** the common case; a
   look-alike that must stay apart (two things sharing a name or an issuer);
   a case that carries only the weaker identifier; the case with the most
   rows (the most lines, the most reports).
2. **Run the decided rules in memory** over the captured files for those
   cases: a short program outside the repository, reading the captures,
   printing counts and shapes only. Run every load order.
3. **Report per case:** masters formed, the identifier kinds each holds and
   their counts, what each source's records did (bind, mint, merge), and
   whether every order gave the same result. Give each count with the
   captures it was measured on, and mark what was not run as not yet tested;
   a committed report names each case by its shape.
4. **Then measure the whole population** for each rule the cases exercised:
   the records it would merge, drop, set aside or leave with one identifier.
   A count above a handful is the operator's question, with the count and a
   recommendation, before the build.

## Workflow

1. **Name the part.** If the operator has not said which part, ask and stop.
2. **Read the approved findings** for it: `class`, `record_key`,
   `identifiers`, `relationships`, `hierarchies`, `silver`. Missing or not
   approved: hand off to data-profiling.
3. **Read what the platform already says** (above) and ask what is held.
4. **Decide with the rules above,** one part at a time. Mark every unknown,
   with the failing test that left it unknown. Measure every proposed key and
   every identifier's uniqueness on the data before proposing it; a key or a
   matching identifier goes to the operator with its repeat count.
5. **Write the decision in plain words:** class; entity type, code set or silver
   table; identity and cross-references; for a code set, where each field
   goes, its usage and hints; for a relationship, the type, its ends, its
   capacity and its dates; the time columns. For a Gold fact, the technique,
   the grain sentence, the fact type, the conformed dimensions and the time
   scope ([GOLD.md](GOLD.md)).
6. **Ask at most one question** when the choice is the operator's: a new entity type,
   a new identity namespace, a second type for one fact, or which of two
   fields is the identity. Give the recommendation. Only the part it decides
   waits; carry on with the parts it does not touch. Claude asks the modeling choice through the built-in AskUserQuestion tool.
7. **Prove the model on the data** (section 9) when it changes how records
   join or what a row is, before any build starts.
8. **Hand off** by "Decisions, artifacts and handoffs". Do not restate that skill's steps.

**Resume from the shared source log.** Use the existing `## Resume` record in the source's onboarding or refining log ([Data Platform](../data-platform/RESUME.md)); do not create a separate Data Modeling state file. Keep each part as its own checklist item. In `Phase`, link the decision artifact and approved findings hashes, and name unresolved semantics plus downstream contracts affected; `Next action` is the earliest unchecked part decision.

Reuse a part decision only while its source, approved findings and decision artifact identities still match. If relevant evidence changes, reopen that part and its dependent handoffs only; unchanged parts remain complete. Unapproved findings or a required missing measurement block that part and return it to Data Profiling.

## Reviewing the model itself

Asked to review the model, check:

- **Overlapping types:** two relationship types with the same ends and the
  same meaning in their codes' definitions (`mdm-relationship-types`).
- **Inverse types without a note:** two types for one fact in opposite
  directions, which the definitions do not say are inverses.
- **Names that need their definition:** a type whose capacities its name
  alone does not describe.
- **Reference data outside RDM:** code lists an entity type's fields or a contract
  carry with no code set behind them.
- **Code sets that cannot be checked:** a crosswalk to a code set RDM does not
  hold.
- **One entity type split by identifier:** two contracts, targets or loads for one
  entity type that differ only by the identifier asked; a source's rules that pair
  two identifiers of one master.
- **A key the data repeats:** a child table or record key whose values
  repeat in the captured data, or that rests on a column read from another.
- **A master in review for holding many values:** an entity type whose Identifier
  Contract lets one master hold many values (`reverse` open) but whose
  masters are set to review when they do.

Report each with its evidence and the decision it needs; rulings are the
operator's.

## Examples

Examples only; nothing above depends on them.

- **Identity:** the company entity type's Identifier Contract declares `cik`
  (`rules/merge/entity_types/company.yaml`); its records join GLEIF's through the
  matching rules switched on in the policy. An EIN mapped by a contract's
  `cross_references` would be a cross-reference, lookup only (no contract maps
  one today).
- **One entity type, many identifiers:** a CUSIP and an ISIN are two
  identifiers of one Security, not two entity types or two loads. An OpenFIGI answer
  has no CUSIP or ISIN field; the CUSIP answer and the ISIN answer of one
  security share their listing FIGIs, so the FIGI, matching in the
  Cross-reference, puts them on one master id. A ticker and exchange stays
  lookup only: many such pairs are on two or more CUSIPs. The one table is built for Security first; the other entity types follow
  in their own tickets.
- **A grouping as a crosswalk:** the EDGAR place codes (`DE`, `X1`, `XX`)
  carry a `type` (US, CANADIAN, FOREIGN, UNKNOWN). Parent codes `US` and
  `FOREIGN` would make "FOREIGN" a valid state code, so `type` became its own
  code set, `sec-place-types`, with a `broad` crosswalk row from each place
  code; the ISO 3166 codes are `exact` rows to `iso-3166` (`outside`).
- **Real names:** a review found
  `ACCOUNTING_PARENT` beside `IS_DIRECTLY_CONSOLIDATED_BY`, and
  `REPORTED_ULTIMATE_PARENT` beside `IS_ULTIMATELY_CONSOLIDATED_BY`: invented
  names for what GLEIF's relationship file already names. The operator kept
  GLEIF's two names, each link marked stated or calculated, and approved every
  other name one by one from its source: `BENEFICIAL_OWNER_OF` (13D/13G, Forms
  3/4/5), `IS_SUBSIDIARY_OF` (Exhibit 21), `INVESTMENT_ADVISER_TO` (Form ADV,
  N-CEN) beside GLEIF's `IS_FUND-MANAGED_BY` (a fund's manager, a different
  role), `SUCCESSOR_ENTITY` (GLEIF).
- **Who decides is not who owns:** an adviser's discretion (discretionary or
  non-discretionary, Form ADV Item 5.F) is on its link; ownership is
  `BENEFICIAL_OWNER_OF`.
- **The Security model: every rule above, applied.**
  The domain ark's security skill states the rulings and holds the measurements.
  - *One entity type, many identifiers.* OpenFIGI loads as one target, one record
    per answer with every identifier, whether the question was a CUSIP or an
    ISIN.
  - *The identifier's level.* A FIGI exists per trading line, per country
    (composite) and worldwide (share class). A shared listing FIGI
    pairs nearly every ISIN answer with one CUSIP answer; the composite and
    the share class pair few, because most CUSIP answers carry no composite. The listing FIGI matches; the other two are
    lookup only.
  - *Reading a clash.* Some composite and share-class FIGIs sit on two or more
    CUSIPs, most with the same name and type, a few different. Many ticker
    and exchange pairs do too, so lookup only.
  - *Who may join.* A few filed CUSIP and ISIN pairs lead to two
    Securities; they bind by the CUSIP and merge nothing. Many pairs have
    only one side known to OpenFIGI, so a filing adds the other identifier
    when no Security holds it.
  - *A child key.* "(master id, exchange code)" repeats: OpenFIGI gives a FIGI
    per trading line, and multi-currency venues carry a line per currency
    (most same-venue groups have currency-suffixed tickers). The
    currency, read from the ticker, still repeats on some
    lines, so the listing FIGI is the key and (master id, exchange, currency)
    is neither a key nor an index.
  - *Proving it.* A large US common stock (the common case), an ADR and its ordinary share
    (look-alikes that must stay apart: two Securities, one issuer), and a
    European stock (ISIN only) gave the same masters in all three load orders.
  - *A master fact from transaction rows.* N-PORT reports an asset category,
    issuer type, country and currency on each holding; the Security takes the
    most-reported value; the holding row in silver does not repeat it.
