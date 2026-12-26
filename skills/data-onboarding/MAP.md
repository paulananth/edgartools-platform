# map: write the Dataset Contract

Part of the `data-onboarding` skill: [SKILL.md](SKILL.md) says when to read this.

### map: write the Dataset Contract

**Research first.** Start from "The source" in the log (**discover**, "Know the
source first"); read here only what it left out. If a document named here is
missing, go on and log it.
- `CONTEXT.md`: the words MDM uses.
- What MDM and RDM already hold: `bezalel context <kind|relationship|code set> <key>` (`--search words` for a code set)
  (read only, at most 8 KB; [REFERENCE.md](REFERENCE.md), "Reading MDM's context").
  Check a kind's existing records, a relationship type's links, or a code set's
  codes before you map onto them.
- `docs/specs/mdm/source-evidence.md`: what a source's evidence must carry; the entity type you map onto is its entity type file
  and each source's `merge.yaml`.
- MDM entity types: the RDM code set `entity-types` ([data-profiling](../data-profiling/SKILL.md), "Identify an MDM entity type").
- **Declare the entity type first** (step 0 of mastering). Every Dataset Contract states where its records' entity
  type comes from, in `adapter`: `kind` when the source states one type, `classification` when a measured rule
  decides it, or `kind_field` with `kind_values` when the source's own category field does. A record whose type cannot
  be decided is set aside, never mastered. `rules check` refuses a contract that states none; the Mapping Document's
  `kind` row on the Source sheet shows each contract's entity type, and `bezalel rules entity-types`
  lists it per saved source version, the same on every database.
- The fields MDM keeps for an entity type: `bezalel context <kind> <namespace>:<value>`
  shows a live record's fields; the entity type's field list in code, or, for an entity type
  with none, its consumer spec's projection. Use these names; a new field is
  a question for the operator.
- `sources/<source>/merge.yaml`, for each source of the entity type. Its `rank`
  places the source among the entity type's others (the lower wins each field), and
  its comments record which value fills a shared field. Read them before you
  ask about a shared field. A new source of an entity type that has others: rank
  them all with data-profiling's `rank_sources.py` ("Rank several sources")
  and propose the place it measures, not the end of the list by default.
- **Configured source extract.** Inspect the source's `read:` block and
  [READING.md](../data-platform/READING.md). Define the records passed to its
  Dataset Contract explicitly. For complete JSON evidence, `value: {path: .}`
  preserves the object in a named column; `mdm.prepare` selects that column
  with `record_column`. For projected rows, map from the configured columns.
  Qualify types, rows, refusals, assertion identities and provenance on the
  retained capture; a raw projection does not qualify a full pipeline.
- The source's public documentation on the web: field definitions,
  identifiers, how often it publishes, full files or changes only. Read it
  only with the operator's permission for that request. Third-party pages are
  hints, not authority. Without that permission, use the repo instead: the
  existing contract and its comments, `docs/specs/`, the published code sets in
  `rules/reference/published/` and the parsers.

**Infer, for each record type:**
- **Entity type:** from `ENTITY_TYPES`, or the field or rule that decides it.
- **Record key:** its parts, in the order the source defines its unique key.
  The order is part of each record's identity.
  - **No publication time in a record key.** A delivery's date belongs in its
    publication, not the key, or each delivery makes a new record of the same
    entity. A feed that restates its records
    in every delivery gives each delivery its own `publication_key` and a
    rising `revision` (its period, for example YYYYMM) in `mdm.prepare`, with
    `effective_at` its period end; a restatement left at revision 1 is
    refused ("contradictory publications").
  - A one-part record key is the plain value, not a one-item list: a test
    computes its subject from the value itself.
- **Identifiers:** each namespace and its format.
  - Ask about every identifier the source carries; never drop one silently.
  - An identifier with no format yet is declared, not coded: write
    `rules/identifiers/<name>.yaml` from its profiling finding
    ([REFERENCE.md](REFERENCE.md), "Identifier types").
  - Recommend keeping a cross-reference identifier as lookup-only, under its
    own name: map it under `cross_references`
    ([REFERENCE.md](REFERENCE.md)).
  - Only an identifier a binding rule matches on joins two records into one;
    a name joins only through a proven name rule, and a name id stays lookup
    only. Adding a joining identifier is a merge-rule change for the operator.
  - An identifier another authority issues is named for who stated it
    (`<stating source>_<id>`), never for the issuer.
  - A flag, role or type the source states about a record is evidence for a
    rule, never a key and never a decider on its own: such fields are often
    wrong or partial for the very records that matter.
- **Every master field reaches MDM.** Before **load**, list each master field
  the findings name (and each fact every row repeats about the master) and
  check it is in the entity type's fields and the Dataset Contract, and that no
  silver table spec carries it (a link's source key excepted); one found in
  silver is a defect.
- **Fields:** use the entity type's names. A list-shaped field has no contract
  syntax yet: leave it out, say so, and log a ticket.
  - **A date that usually changes stays out of MDM** unless it adds meaning
    to the entity or switches it on or off. A source's record-keeping dates
    (last updated, next renewal) change the master's version without changing the entity: keep
    them in silver, or as the record's own effective time. A creation date, or
    a status change with its date, stays.
  - **Evidence about a link stays on the silver row**, not on the master: the
    issuer's identifier a holding names is the holding's, while the held
    entity reaches its issuer by the link.
- **Relationships:** type, the other end's key, the source it lives in,
  start and end. List every type the source carries. Label each mapped one's
  `scope` `<Provider> <relationship family>`.
  - **Only a link that describes the entities is an MDM relationship**: a
    parent, an issuer, a role, a fund's adviser, which change rarely. A
    position or an event (a holding, a transaction), restated in every report
    with its amount, is a silver row carrying the MDM ids of both ends and
    its as-of date, the date it holds at, beside the date it was reported.
    When a source states two report dates, tell them apart by their values
    before choosing: the as-of date falls just before the delivery, while a
    period end such as a fiscal year end often lies after it. Count the
    values that fall outside the delivery's window; they are why each row
    keeps its own date.
  - A link that states no start takes the time its record was first seen,
    so the record must carry one. Give the adapter `effective_at` naming the
    field that dates it (the month end of its file, a report date); without it
    every such link waits as `unknown_relationship_start`. Count the waiting
    links after the first load of a real file, not only in a test.
  - A relationship ends only on an end the source states. A record missing
    from a later file, or a source that falls silent, closes nothing.
  - Order and compare by the date the event happened, never the date it was
    reported: a late report is not a conflict.
  - A name can state a relationship ("A Series of <trust>", "<name> dba
    <name>", "Trustee", "ET AL"). Count each such wording in the files and
    bring it to the operator as a proposed link, in the same onboarding as
    the entities (relationships come with MDM). Until ruled, the name stays
    as written; never cut it into two entities by hand.
- **Evidence not captured:** when a rule needs evidence the capture does not
  hold yet, the record waits (set aside, with the reason) and the capture is
  a task. Never decide from the row alone.
- **A value of another entity type** (an identifier of a different type of entity)
  stays out of this entity type; log it for that entity type.
- **Provenance:** trace stays beside the record.
  Capture hashes, run ids and sync times never go into `provenance`. Only
  the source's own record may, when the reader keeps it (`native_record`).
- **An unmapped source value:** first test whether configured `value`, paths,
  iteration or frozen references can preserve it. Map only evidence the
  tested source extract emits. If the grammar cannot express it, record a minimal
  failing example and follow data-platform Mode 6 for a reviewed custom step.
- **The publication:** `semantics` (full file or changes only),
  `completeness` and `effective_time`.

**Ask** the real decisions, one at a time, each with your recommendation:
- whether a record type, or a relationship type, is in scope;
- which of two fields is authoritative;
- a new MDM field or entity type;
- each identifier;
- the source code's name, when the repo does not fix it.

Do not ask:
- what the repo's names already fix;
- whether a defect blocks (it does);
- which value fills a shared field, when the entity type file already says.

### A value read from prose is checked for correctness, not only for fill

A pattern over a document's text finds the first sentence that looks right. The same words state an assumed value, an
earlier event, another instrument or a total, so a filled column can be a wrong one. Before the rule is set:

1. **Read the matched sentences** of a sample of captured documents and mark each right, wrong or unclear. Where the
   document states the fact twice (a table and a sentence), compare the two first and read where they differ or only one
   exists. Run the reading directly on the files (`rules/source_engine.py`, `SourceEngine.read`): no store is needed.
2. **Refuse what is not this document's fact** (assumed, illustrative, past, another instrument, a total). An empty
   value is better than a wrong one.
3. **Score again on a sample the wording was not tuned on**, and give both results with the rule.
4. **Before calling a value missing, look in every table the reading writes.** A sibling table may already hold it.

### Visual rule trial

When a supported family applies, run Rules Try **in the current conversation** once the rule meaning is agreed. Use invented inputs and an independently specified expected result. Use `prepare_record` for fixed-type contract mapping, `prepare_by_type_rule` for mapping with a classification rule, `entity_type` for classification, or `check_record` for a quality check. Other families and examples are in the checkout's `docs/rules-try/`.

1. **Start the trial.** Use [Agent Progress](../agent-progress/SKILL.md) for in-chat updates. Give the family, the behavior being tested, and the expected outcome.
2. **Show the full rule.** If using short words, run `bezalel rules try --family <family> --button 'Show the full rule' --rule "$SHORT_RULE"`. When it succeeds, post the relevant word-to-key changes and pass the returned `document` directly to Try as JSON. If it returns only vocabulary, use it to write the full rule. If it refuses, report the refusal and stop the trial until corrected. Skip expansion if the rule already uses stored keys.
3. **Try and compare.** Run `bezalel rules try --family <family> --button Try --rule "$FULL_RULE" --input "name=$INPUT" --expected "$EXPECTED"`; repeat `--input` for each family field. When field names are unclear, inspect `bezalel rules try --family <family>` as text for its input labels. Report the actual result beside the expected result for each case. A mismatch or refusal is not a pass; preserve the reason.

**Interactive trial:** When the user asks to try the rule, use Agent Progress's [native in-chat form](../agent-progress/CHAT-FORMS.md). Collect only the relevant invented family input, describe the expected behavior before running Try, and pass the submission as input to the same rule. For `check_record`'s required-name example, a submitted blank means `fields={}`; a nonblank name goes in `fields.name`. Report the actual check or holdout reason.

The trial is **exploratory**. It does not read real captures, write configuration, save a copy, store a draft, or prove onboarding complete. Keep `rules check`, the reader's owner-specific tests, and Data Operations' source proof as separate gates.

**Write** `sources/<source>/source.yaml`, following REFERENCE.md and
starting from its "Defaults".
- Write the values with `files.dumps`, or both files at once with
  `files.write_source(body, folder)`. In that body, each contract's quality
  block sits inside it as `mdm.<code>.contract.quality`, with its own
  `version`. `write_source` moves it into `quality.yaml`; without it, no
  `quality.yaml` is written. Then add short YAML comments by hand,
  between keys, wherever a choice needs a reason: an operator's answer, a
  field left out, a surprising path.
- Check it: `bezalel rules check --source <source>` loads it as
  a run would, offline. Each file says `ok`, or `refused` with the
  error's kind; it checks that the file loads (the loader refuses a value
  YAML would guess), that each Bookkeeping target and the acquisition hold,
  and that the merge rules pass.
  Run it with no `--source` after a change to the merge rules.
- Write `source`, `bronze`, `execution`, `read` and `dataset_contracts` for a configured
  captured-file path. The source worker requires
  `execution: {profile: source.read, workers: 1, max_artifacts: 1}`; workers
  may be 1 or 2 and max_artifacts 1 to 512 (one reading reads many documents:
  a unit per document wastes a worker start on each). A file read whole states no
  record limit of its own; see [READING.md](../data-platform/READING.md) for output and preparation limits. The `acquisition` section (how
  the platform captures the files) belongs to the Bookkeeping skill: leave it
  out for a feed onboarded from files already captured. The `bookkeeping`
  section is required: its `mastering` target (version 2, each step with its
  `units` and `input`) is what runs the feed into MDM, and without it nothing
  is mastered and **load** cannot run it. Write it with the
  [bookkeeping skill](../bookkeeping/SKILL.md) and its
  [SPEC](../bookkeeping/SPEC.md), shaped like an existing source's target
  (Examples); keep both sections as they are in an existing file.

**A new domain** also needs `rules/merge/entity_types/<kind>.yaml`. Copy the shape
of an existing entity type's file, and declare:
- in your source's `sources/<source>/merge.yaml`, under the entity type: `rank`
  (your dataset code and a number; the lower wins a field), and the rules below;
- **a classification rule**, if the files hold more than one entity type under one
  source type. The contract names it under `adapter.classification` (`kind`,
  `rule_id`, `version`). A rule written for another source cannot be
  reused as it is: the engine refuses a rule whose `source` differs, so
  port it under a new id, and its proof must be measured again on this
  source. A step whose verdict is another entity type becomes `verdict: deferred`
  with `probable_kind: <that kind>`; otherwise it blocks the batch;
- **a matching rule on an issued identifier**, shaped like an existing
  entity type's, with its Identifier Contract. Leave out
  `verification`: it is filled in when the operator approves the contract
  on its proving corpus;
- `bars`, from the entity type's written requirements;
- `defaults.allow_unknown_effective: true` if records carry no effective
  date. If they carry one, map it as `effective_at` in the contract
  ([REFERENCE.md](REFERENCE.md)); a contract that names its effective time
  in plain words but maps no `effective_at` gives its records only the
  publication's time, often none.

Never add the new rules to the entity type's `automatic` in your source's `merge.yaml`;
that is LOAD.md's "A new matching rule". A matching rule on names is never written
here: it needs a measured proof, which is **refining-rules** work. When a
source's records can join another source's master only by name (they share
no issued identifier), list that name matching as its own part in
**plan-parts**, after the identifier rules, and take it through
refining-rules' **change-matching** ("Name matching across two sources"):
the entity type is not mastered end to end until it is done. Say so in the log
rather than stopping silently.

**Execution target:** use the data-platform Parse and Master flow to declare
`source.read` → `mdm.prepare` → `mastering.merge`. Hand Bookkeeping the feed, target and verified worker profiles.

**Output:** `source.yaml` (and a new entity type file, for a new domain) that loads
cleanly.

## A source's rows in the shared lists

A list every source adds to (`sources/providers.yaml`, `sources/managed-mirror.yaml`, `sources/catalog-products.yaml`,
`rules/load-jobs.yaml`, `rules/source-sequence.yaml`, `rules/merge/reference-pins.yaml`,
`destination/authorised_data_sharing.yaml`, `destination/gold/gold.yaml`) is the core's file and one part per ark beside
it, `<name>.<ark>.yaml`. Put a source's rows in its ark's part, never in the core's file. Every reader takes them all
together (`files.combined`); an entry two parts name, or a setting they give differently, is refused. The core's
file names no entity type, identifier, code set or source; Gold's core file holds only its settings, so an install with no
ark renders the platform's silver facts and one view per code set.
