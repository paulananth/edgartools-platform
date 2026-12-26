---
name: refining-rules
description: Measure and version an existing feed or domain's mapping, quality or matching-rule change within MDM Engineering. Use Data Onboarding for a new feed or independently new part; use Data Operations for an unchanged delivery or load recovery.
---

# Refining rules within MDM Engineering

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

Use this configuration-first subworkflow of [MDM Engineering](../mdm-engineering/SKILL.md) to
revise a configured part or matching policy. For an independently new part
without an existing contract, even on a configured feed, use **data-onboarding**.
Start with [Data Platform](../data-platform/SKILL.md) for setup.

## Hard stops

Use [Data Platform's hard stops](../data-platform/SKILL.md#hard-stops) for
the shared provider, credential and activation boundaries. They grant no
permission. Start from retained captures and repository evidence; a site,
API or documentation request needs the operator's permission for that
request. Use [connection configuration](../data-platform/CONNECTIONS.md#discover-existing-configuration-first);
the operator sets a missing credential in their own terminal. Keep secrets,
store addresses and source values out of public evidence (`CLAUDE.md`,
“Commits, PRs and secrets”).

Apply standing rulings under `CLAUDE.md`, “Talking with the operator”; log
the decision, its evidence and the exact Rules version it covers. If a
standing ruling does not settle a new kind of decision, ask one question
with a recommendation. Claude asks that decision through the built-in AskUserQuestion tool; switch-on consent stays the operator's own words. [Matching-rule switch-on](../data-onboarding/LOAD.md#a-new-matching-rule)
always needs separate, explicit operator consent for the exact proven version.

**A rule joins or creates only on what the form identifies.** For each form or feed the data profile says three things:
its unique identifiers, the relationships it states between them, and its related data (names, titles, symbols, places).
A rule joins or creates on an identifier the profile shows names one thing. A rule that joins on related data stands
only by the operator's ruling on a count from real records: how often it joins, how many joins another identifier can
check, and how often that identifier disagrees. Read the disagreements: a filer can quote another entity's identifier,
which is the filer's error and not a wrong join. A rule whose joins cannot be checked, or are wrong more often than 5 in
10,000, is removed. A one-time pick (a list of pairs to join) meets the same test: every value must agree, never any one
of them.

**A rule never guesses.** It acts only on what the records state: where they do not settle which master, it waits or
goes to review. **Nothing is claimed about a rule until it has run**, not that the engine can express it, not that two
sources state one value, not that real files still read:

- run the real reading on invented input before saying configuration can do it;
- where two sources must state one value to meet, a test runs both real readings; a matching case that types the value
  by hand proves only the match;
- before a rule is set, read real captured files with it: count the files it refuses and the records that state what
  the rule rests on;
- measure how often the new match disagrees with a match already trusted, and put that number in the choice given to
  the operator.

## Start here: refine one configured part

1. **Pin the starting point.** For interrupted work, [resume the revision](#resume-a-live-revision).
   Otherwise, in the [refining log](#shared-with-data-onboarding), identify
   the source or entity type, target, current approved Rules and Mapping
   Document, the requested change, and the capture receipt manifest and
   reference pins. Reuse applicable findings and prior proof. For a new
   delivery, [compare first](../data-profiling/SKILL.md#compare-a-new-delivery).
   If required findings, identity decisions or inputs are missing, record
   the blocker; do not guess or fetch a substitute.
2. **Measure and apply one delta.** Open only the applicable [change mode](#modes)
   and record what moves and what must stay unchanged on the pinned input.
   Apply the supported change in configuration; keep the prior version and
   evidence. If configuration cannot express it, [hand off the capability gap](#decisions-artifacts-and-handoffs).
3. **Check the revision.** Follow [check and load](#check-and-load) for the
   exact offline commands, affected Mapping Documents and refusal handling.
   Passing Rules and workbook checks do not show stored results; the tests do.
4. **Hand off the revision.** Give Data Operations the checked revision, pins,
   target and expected effects, which the next load is read back against. Record any missing evidence and
   the next owner. Proof is not switch-on or permission for a hosted load.

## Decisions, artifacts and handoffs

Refining Rules owns the measured configuration change: take the current
approved Rules and Mapping Document, the requested revision or applicable
[Profiling comparison](../data-profiling/SKILL.md), and a pinned capture.
Return the checked Rules revision, affected Mapping Documents, and a link
to the scoped before/after evidence in the refining log. Keep the prior
version, original run pins and proof available; a revised configuration does
not rewrite an accepted batch or authorize a matching-rule switch-on.

| Decision or artifact | Owner and handoff |
|---|---|
| New feed, independently new part, or new domain | [Data Onboarding](../data-onboarding/SKILL.md) takes retained findings and [Data Modeling](../data-modeling/SKILL.md)'s approved meaning and identity decisions. A new field mapping for an existing part stays in Refining Rules. |
| Findings, delivery drift, and quality semantics | [Data Profiling](../data-profiling/SKILL.md) supplies the comparison. [Data Quality](../data-quality/SKILL.md#decisions-artifacts-and-handoffs) owns check meaning, measured defects and dispositions; Refining Rules applies the decided check or fix in the live configuration. |
| Source Record Key versus matching rule | Apply approved identity semantics through the Dataset Contract or matching policy, respectively. A changed Record Key requires a new Dataset Contract code; changed matching behavior requires a new rule version and its own proof. The operator owns the [switch-on](../data-onboarding/LOAD.md#a-new-matching-rule). |
| Missing reader, check or merge capability | Record the smallest case the configuration cannot express. Hand a Source Extract gap to [Data Platform's custom parsing route](../data-platform/SKILL.md#6-custom-parsing), a check gap to [Data Quality](../data-quality/SKILL.md#decisions-artifacts-and-handoffs), or a merge gap to [MDM Engineering](../mdm-engineering/SKILL.md). This refinement does not authorize code work. |
| Execution steps, run state and receipt evidence | [Bookkeeping](../bookkeeping/SKILL.md) owns execution configuration and completion semantics; [Change Journal](../change-journal/SKILL.md) owns exact receipts. Pass the declared target or relevant run and receipt references, not revised execution semantics disguised as source mappings. |
| Qualification load, recurring delivery or recovery | [Data Operations](../data-operations/SKILL.md) takes the checked configuration, exact Rules and reference pins, bounded capture and expected effects. It runs the applicable targets and verifies stored results. An unchanged delivery with no rule change stays with Data Operations and reuses applicable qualification. |
| Catalog meaning and publication | Give [Data Catalog](../data-catalog/SKILL.md) the affected authoritative definitions and verified execution evidence, when applicable. |

A failure, a surprise or two readings that disagree: find the root cause first, by the [five whys](../root-cause-analysis/SKILL.md), silently, and report the conclusion.

## Shared with Data Onboarding

- **Contract syntax or private readback:** open [REFERENCE.md](../data-onboarding/REFERENCE.md)
  when a change needs syntax or a current MDM/RDM lookup. Open
  [How to run commands](../data-onboarding/SKILL.md#how-to-run-commands)
  for checkout and CLI setup.
- **The log:** `.scratch/onboarding/<source>/refining-log.md` on your branch,
  or the existing task record if there is no source log. Use this same log
  for decisions, blockers, and handoffs from other phases.

## Resume a live revision

Use the [shared Data Platform Resume record](../data-platform/RESUME.md#the-record)
at the top of that log. Record references and hashes, not private values
or a copy of Bookkeeping or Journal state.

| Resume field | Refining Rules evidence |
| --- | --- |
| Source | Record the approved baseline and candidate Rules separately, with their version names, digests and artifact references. Pin the selected target, capture manifest, applicable findings and reference versions. |
| Phase | Record the measured delta and each changed obligation: the expected effect or non-effect, which inputs it uses, its checked artifact or proof reference, and any uncovered case. Name the earlier proof's exact version and covered cases for each result carried forward. |
| Owning skill and next action | Name the first unchecked or reopened action, its owner and any blocker. Keep the remaining affected cases unchecked. Refer to an existing load by run ID. |

- **Reuse** a checked result only while the inputs, artifact and scope it
  actually consumed still match. Hand off completed work without repeating
  it. Carry proof forward only under [MDM Engineering's proof rules](../mdm-engineering/SKILL.md#choose-the-cheapest-proof);
  prior proof is not evidence for a changed obligation or consent to switch on.
- **Reopen** the earliest dependent action when the intended baseline,
  candidate, capture, reference pin or required case changes. Keep the old
  evidence attached to its original version and scope. Preserve independent
  checks that did not consume the change; do not reuse a comparison whose
  baseline changed or a stored result from another Rules version or store
  generation as proof of the intended one.
- **Block** the affected action if a required artifact, digest, approval
  or run pin is missing, unreadable or damaged in place. Name its owner
  and leave the action unchecked. Do not substitute a new capture or a new
  run to reconstruct missing evidence.

Refining Rules resumes configuration and its checks. An independently new
part goes to Data Onboarding; execution or stored readback goes to
[Data Operations](../data-operations/OPERATIONALIZE.md#resume-from-the-source-log)
with the exact revision, affected cases and existing run ID if any. A changed
candidate does not replace an already frozen run.

## Two targets: MDM and silver

- **MDM:** a Dataset Contract, quality check or matching-rule change must
  show which source records or master results move.
- **Silver:** refine existing source-value mappings and table specs here;
  hand off execution-step changes to Bookkeeping. Silver does not store
  master data as facts; use the agreed field and link model.

## Modes

- [Change mapping](#change-mapping-a-steward-changed-a-mapping-document):
  a changed source field, transformation or source precedence.
- [Change quality](#change-quality-add-or-change-a-data-quality-check-or-fix):
  a supported check, fix or failure disposition.
- [Change matching](#change-matching-add-or-tune-a-matching-rule):
  a changed rule that joins, creates or reviews identities.
- [Retire](#retire-remove-a-field-or-mechanism-the-platform-no-longer-has):
  a field or rule that no reader should use.

**A new delivery comes first.** When a live feed's new delivery arrived, run
[data-profiling](../data-profiling/SKILL.md)'s **compare** against the feed's
approved findings before changing anything. Each drift item names the skill
that handles it; the ones for refining-rules are the proposed changes, taken
one at a time with the modes below. Keep the approved findings'
`fingerprints.json` beside them: from it, compare also reports, per part,
whether the feed sends every record or changes only, how many keys persisted,
and the time between deliveries (`deliveries` in `drift.yaml`); a change of
delivery kind is a proposed change too (a full-file feed turned into changes
only changes how records are retired). If required findings are missing,
profile the feed with Data Profiling and record the approved baseline.
A change to a source's steps keeps them the fewest that make its records (data-onboarding, "A source extract
has the fewest steps that make its records"); a step it finds that only reshapes another's rows is folded in the
same change, within its own path: a step to MDM and a step to silver stay two.

### change-mapping: a steward changed a Mapping Document

Start from the approved change to the existing mapping. If a steward
proposed it by editing a workbook in a PR, capture the changed cells first.

1. For an edited workbook, list the changes:
   ```bash
   bezalel rules mapdoc diff --only <source or kind>
   ```
   It prints each changed cell: the sheet, row and column, what the rules
   say, and what the workbook says. A spreadsheet does not show its changes
   in a PR, so paste this list into the PR.
2. Turn each change into the rules files:

   | Workbook change | Rules change |
   |---|---|
   | A row added to "Critical data elements" | Take the proposed `present@1` check and its measured counts through **change-quality**. If the decided disposition is `exception`, include its `quality_<id>` reason in `nonblocking_deferred_reasons`. |
   | "Preferred sources" reordered | `defaults.sources` in the entity type file |
   | One field's winner changed ("Who wins each field") | `fields.<name>.sources` in the entity type file, in the new order. Every other field keeps the default. A source left out is ignored for that field; say so. |
   | A source added to an entity type | Not the steward's decision: it needs the operator's ruling |
   | Source Record Key changed | A new Dataset Contract code; take new key semantics from [Data Modeling](../data-modeling/SKILL.md#decisions-artifacts-and-handoffs). |
   | A check or fix the engine cannot express | Record the capability gap and use the owning handoff above. |
   | A new MDM field or entity type | Use the approved field model for an existing entity type. Route a new model decision to Data Modeling; a new entity type requires an explicit operator decision. |

   Before a source order changes, measure it: data-profiling's
   `rank_sources.py` ("Rank several sources") gives each field's coverage,
   one-value rate and pairwise agreement per source, and an order. Put its
   numbers beside the change, and count the master records whose value moves.

   If you cannot make a change, say why in plain words and leave the rules
   as they are.
3. Continue with [check and load](#check-and-load) for regeneration,
   review and scoped proof.

### retire: remove a field or mechanism the platform no longer has

When a field, key, lookup or rule is retired, remove it from every place in the same change: the reader's column, the
contract's field and its input list, the matching and provenance containers that carried it, the tests that set it, and the
recorded answers (regenerate each once). A mapping left behind emits an explicit null for a value nobody supplies; an engine that
reads that container as an object refuses the record, and only a load of the whole capture
finds it. Search the retired name across `sources/`, `rules/`, `tests/` and the engine before closing the ticket, and prove it on
real captured records: count the records that still carry the key (none).

### change-quality: add or change a data quality check or fix

For when the operator asks about a live feed's data quality, a run's quality
counts look wrong, or **compare** lists drift handled by data-quality:
1. Read `sources/<source>/quality.yaml`.
   - The counts of the last runs are in each run's report, if the operator
     has them.
   - With no run to read, measure them (step 2).
2. **Measure on one pinned capture.**
   - **Pin it:** the capture's `receipts.jsonl` (one line per file: key,
     sha256, bytes) is its manifest. Its sha256 is the `batch_hash`. Check
     each file's sha256 against its line. For a file's path, replace the
     key's leading `warehouse/bronze/` with `<capture>/bronze/`. The
     manifest lists exactly the files the measurement read: add a joined file another source captured,
     and leave out a captured file the reading never opens.
   - **Build the records the checks read.** Run the candidate configured
     `read:` contract on the pinned files, then select the whole table rows or
     the explicit `mdm.prepare.record_column` objects. Preserve source types,
     unknown evidence and immutable input references. Use data-platform
     [READING.md](../data-platform/READING.md) for supported expressions.
     Where a live source's configured source extract does not yet cover its whole
     preparation (its ticket says what is open), the retained preparation
     stays an equivalence oracle until that part is qualified.
     Label diagnostic runs on retained preparation as such; they do not prove
     a configured replacement. Test grammar support before proposing custom
     code, and use data-platform Mode 6 only for a demonstrated grammar gap.
   - **Count two ways, and report both:**
     - **All filers:** `adapters.mapped_values(row, contract)` returns each
       record's `quality` block.
     - **What MDM receives:** `adapters.normalize(...)`. It sets aside records the classification
       rule rejects before the quality checks run, so its counts are
       smaller. For a capture with one file per record, pass
       `publication={"artifact_sha256": <that file's sha256>, "member":
       <its receipt key>, "publication_key": "dry-run", "revision": 0}`.
       Collect each `UnsupportedRecord` as `{"reason": exc.args[0]}` and
       pass that list to `quality.counts(records, deferred)`.
   - **Read the counts carefully:**
     - A fix counts every record it touched, even when a later fix puts the
       value back. Report the net change too: records whose final value
       differs.
     - A standardising fix (the address one) touches most records. That is
       expected, not a defect.
   - **Time:** measure a small pass first (a few hundred documents), then
     say how long the full pass will take before starting it. `rules mapdoc write` can take 10 minutes.
   - Use the planted control in Data Quality's measurement to show the check
     can fire. Report counts and invented examples, not source values.
3. **Decide and apply.** Follow Data Quality's [measure](../data-quality/SKILL.md#measure-counts-on-the-records)
   and [decide](../data-quality/SKILL.md#decide-the-table-decides-ask-only-what-it-cannot)
   for each `on_fail` and fix. Carry its evidence and decision into the
   versioned configuration. For a new defect start from approved findings.
   A measured check or agreed disposition grants no load or switch-on.

### change-matching: add or tune a matching rule

For example: a waterfall pass, a name rule, or records waiting for review.
1. Read `rules/merge/entity_types/<kind>.yaml` and `rules/merge/policy.yaml` (which
   rules are on: those listed under `automatic_rules`). A word list two entity types'
   rules read lives once in `rules/merge/lists.yaml`: an entity type takes each shared
   list its tests name, and the loader refuses an entity type's own copy of one.
2. Describe the change in plain words: what it would join, and what it
   must never join (parent and subsidiary, a registered agent's address,
   the same name in two places).
3. **Measure both what joins and what must not.** An issued-identifier
   rule uses its Identifier Contract; count on real records, read-only, before the rule is set.
4. A rule switched off, or a newer version, leaves the binds it already made
   standing. A correction batch revokes them and the active rules reconsider
   those records (`correction.correction_batch`: revoke, quarantine, lift),
   but it has no command yet: log the records it would move, and
   ask before coding the command.
5. Update what a rule change moves, in the same branch: the whole policy's
   digest pinned as `policy_digest` in the mastering-records fixture under
   `tests/integration/fixtures/` (the failing test prints the new one), the
   entity type's Mapping Document (`rules mapdoc write`), and the policy layers in
   `tests/support/policy_layers.py` when an entity type they peel changes. The
   installed-bundle test (`tests/engine/test_data_skill_bundle_postgres.py`)
   builds from the last commit, so it agrees only after the change is
   committed.
6. With passing proof for the exact rule version, follow
   [A new matching rule](../data-onboarding/LOAD.md#a-new-matching-rule).
   Without its required proof or explicit consent, leave the rule off;
   steward review is not switch-on.

**Name matching across two sources.** When two sources share no issued
identifier, a record joins the other source's master by name, and only
where the name is unique on both sides:
1. **Count every name over both whole sources first**: the Name Matching, one
   file built from the complete captures of both (never from what a Stage
   holds, so load order cannot change an answer), each name normalized the
   same way on both sides (legal form kept), the other source's other and
   transliterated names counted too. Rebuild it whenever a source's names or
   the matching rules change: it carries the passes' answers.
2. **A name rule** binds a pair whose name the Name Matching counts once on each
   side, plus one more agreeing value (a jurisdiction, a postal code);
   **a waterfall** runs passes strict to loose (name and address parts, then
   fewer parts), each pass binding one to one over what earlier passes left.
   A pass part given as a list agrees when any one of its parts does.
3. The preparation of the source whose records bind reads the Name Matching file,
   and the Merge Stage re-checks each pair on its own rows.
   **Which field holds each value is declared once, in the pair comparison**
   (`rules/mastering/engine-v1.<ark>.yaml`, `pair_comparisons`): the name, each side's
   addresses in the order tried, the jurisdictions and the table that reads the
   left one, the left country, the right side's identifier and last update, the
   eligibility test, the reading that counts the right source's names and the
   answer's version. The code names no source and no field, and a pass states
   its `left_normalizer` and `right_normalizer`. Each pass also calls
   `right_record_eligible@1` (the right record's category, status and
   registration status) and `holds_no_other_identifier@1` (the left master holds
   no other identifier of the comparison's namespace); neither names a source. A
   new pair of sources is a new pair comparison (a block of configuration), and
   a rule names it with `pair_comparison`; the catalog refuses one that leaves a
   field out.
   **What a pass compares is declared too** (`pair_passes` in the same file):
   the address (its street lines, postcode and country, and its key), each part
   a pass may name with its field and comparison (`overlap`, `equal`, `postal`,
   `place`), what an address more than `over_shared` records use keeps, and the
   flags with their tests. The engine pairs by it (`pair_passes`); a new part is
   one line there and one test.
4. Measure every new link a rule adds against the rules already on (**Measure it**,
   above): label each one, plus the risky arms (a match through another
   name, a conflict in place of incorporation, a name another candidate
   holds) as the adversarial fixture.

**Merging masters that already exist.** Before proposing or building a rule that merges two masters, measure it
read-only on the store, with the rule's exact tests:
1. **Compare the source records' own values, in the rule's normalizer**, never the names the masters show. Look
   identifiers up within the one entity type: another entity type may hold the same value.
2. **Count every outcome**: merged, already one, refused by each identifier that takes one value, name differs, no
   evidence. The outcomes add up to the records read.
3. **Read a random sample of names from each outcome** before giving the operator the choice. A count cannot show
   that two masters are two companies; their names can.
4. **An identifier a filer quotes is evidence, never enough to merge alone.** A trust files its sponsor's LEI, so the LEI finds the
   wrong company. Ask for a second, independent agreement such as the name.
5. **Check what else the other master holds.** The issuer's record may itself sit on the wrong master, by such a
   quoted value: a merge would then spread the error. Compare with the names of that master's other records too, and
   expect a harmless difference in spelling (`Ltd` and `Limited`, a state suffix).
6. **Send each pair of records that disagree to a data steward**, since the rule itself is the operator's choice, and never merge across two values of an identifier that takes one.
7. **Replay the real records before the rule is set**, when counting cannot show what it would merge. Copy, read-only, every record of the masters concerned; on a disposable
   store merge them source by source in the load's order without the rule, then with it, then once more. The masters that hold
   two values of an identifier that takes one stay at zero, the second reading changes nothing, and invented cases gain
   whatever the replay breaks. Show the operator these counts with the choice.

A rule that asks whether two records state the same time compares them as
instants, never as text: the Stage stores a record's `effective_at` in UTC
(`+00:00`), while a Name Matching or a source keeps the provider's spelling (`Z`, an
offset). A source's record-keeping date that only marks a new version is that
record's effective time, not a field of the master.

### check and load

Run `bezalel rules check --source <source>` for each affected source. A changed matching rule is also checked as
registration checks it (`bezalel.mdm.activation.check_policy` on the committed rules): the source check does not, and
a merge test that hands its policy straight to the merge skips it.
A refusal stops this revision; use [the scoped Rules check](../data-onboarding/LOAD.md#check-the-changed-rules-documents)
and the owning tests for a changed Source Extract.

For each affected source or entity type, run
`bezalel rules mapdoc write --only <source-or-kind>`, then
`bezalel rules mapdoc check` over every workbook (no `--only`): a source code, a source
priority or a field written in one document is shown in the workbooks of other sources of
the entity type. Commit the regenerated workbooks with the Rules.

An identifier that leaves a Dataset Contract needs a new source code, and a matching rule
whose text changes needs a new rule version. The commit guard refuses either without it, but only where it can run: with no
`.venv` and no `TEST_PYTHON` it says the rules were not checked and passes. Use the
[Mapping Document review](../data-onboarding/SKILL.md#metadata-the-mapping-document-and-the-data-catalog)
to record agreement after review. Refusals or mismatches stop before proof.

For the changed behavior, use
[the configured proof procedure](../data-onboarding/LOAD.md#prove-the-configured-path);
obtain the operator's agreement on Given–When–Then outcomes before writing
new scenario tests. A planted measurement control does not grant that approval.

Hand Data Operations the exact checked Rules version, affected Mapping
Documents, prior proof, capture manifest and reference pins, and expected
changes and non-changes. A set rule is shown right by
[its tests and review](../mdm-engineering/SKILL.md#choose-the-cheapest-proof): the
intended change, and the controls that must stay as they are. The next load
is read back against the expected changes. Record both in the refining log.

A test of a source prepares with the keys the source itself declares for its
`mdm.prepare` step, read from the rules file, never keys the test writes. A
test that dates its own records passes while a real load, using the declared
keys, builds nothing; make the test fail first without the fix.

A test that merges runs a policy with every entity type it loads: each entity type has its
`kinds` entry, with its field rules inside it, and the policy is registered
through `register_policy`, which checks it. A policy handed straight to the
merge skips that check and passes where the real load refuses.

A load under a revised rule takes new files only. Name in the ticket the targets
whose loaded files need the revision and what a forced load of them takes; until
it runs, those files keep what the earlier rules gave them. Keep earlier run pins and
proof with their original version. Before any separately authorized hosted
run, qualify the changed path on pinned captured records and count
refusals; route a failure that cannot be located without exposing values
to the owning engine.

Report the revision **checked** when the scoped Rules and Mapping Document
checks pass, **proved** only for the exact revision and bounded readback,
and **handed off** when Data Operations has that evidence. State what
remains blocked or unchecked. None of those states implies activation,
hosted execution or catalog publication.

## When a command is missing

Use Data Onboarding's [When a command is missing](../data-onboarding/SKILL.md#when-a-command-is-missing).

## Examples (this repo's sources)

- **A rename stops at what a store already holds.** A word that is only code,
  a rule's test name or a setting's key renames freely. A word written into a
  store renames only with a change that reloads it: a name-key role, a key in a
  record's provenance, a version string a record carries, a reason a set-aside
  record keeps, and a name inside a stored digest (a matching route's name is
  in each record's route digest). Renaming one of these alone leaves stored keys
  that nothing finds, or replays every record. Keep them, list them in the
  ticket, and rename them with the contract change that reloads the store.
- Issued identifiers: those with an Identifier Contract in an entity type file (today `cik`; GLEIF states `lei`).


## Keep business catalog meaning aligned

When a mapping, field, relationship or quality definition changes, refresh its
business meaning, domain/glossary associations, Mapping Documents and configured
quality-case metadata through [Business catalog](../data-onboarding/CATALOG.md).
Correct meaning in its authoritative configuration and regenerate affected
assets; do not maintain source-specific rename lists or edit the catalog as a
second rules authority. Retain the existing test, approval and activation gates.
