---
name: data-quality
description: Analyze data quality defects, including tracing a mastered entity through every downstream field, and turn approved findings into checks the engine runs on every load. Use when profiling a feed, changing live quality rules, or auditing existing entity data across connected stores.
---

# Data Quality

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

> Part of the **data-platform** skill set. Data Onboarding and Refining Rules
> call it for a new feed and a live feed respectively.

It answers: **which rules does this part need, which defects does it have,
which check or fix carries each, and what does each one do on the records?**
Profiling proposes every rule the part needs, each with the rows that fail it
(the `quality` items in `findings.yaml`; `rows` above 0 is a defect, 0 a rule
the clean data passes, which still runs on every load), and marks invalid
hierarchy rows (`invalid_rows.jsonl` beside it). The Data Catalog shows the
same rules beside each silver field (data-profiling `catalog`).
This skill turns them into the engine's checks and fixes, measures them, and
writes them once the operator decides. For an existing-data audit, it can also
produce a read-only analysis of a mastered entity and its downstream fields;
that analysis does not itself change quality configuration.

## Start here: route a quality phase

For an interrupted phase or when asked to add draft checks with TestGen, use
[Resume Data Quality](RESUME.md); every part is swept as [GENERATE.md](GENERATE.md#the-sweep-testgens-practice-for-every-part) says.

1. **Choose the owner.** With no approved `findings.yaml`, return to [Data Profiling](../data-profiling/SKILL.md). For a new feed, [Data Onboarding](../data-onboarding/SKILL.md) owns the quality step; for a live feed, [Refining Rules](../refining-rules/SKILL.md) owns change-quality. Existing mastered-entity audits use [Trace a mastered entity through downstream data](#trace-a-mastered-entity-through-downstream-data).
2. **Read [Hard stops](#hard-stops).** New-feed planning needs approved findings and a Dataset Contract field map; live-feed measurement starts from its current `quality.yaml` and one pinned capture.
   MDM checks/fixes use `quality.yaml` ([MDM-CHECKS](MDM-CHECKS.md): where to measure, what a change carries); silver checks belong in the contract/spec, written by the configuration owner. Stop if required evidence is missing or a check is unsupported; ticket new evaluator behavior.
3. **Draft a new-feed MDM plan** with:
   ```sh
   uv run python <this skill's folder>/scripts/quality_plan.py draft \
     --findings <folder>/findings.yaml --part <part> --map <map.yaml> \
     --version <name>-quality-v1 --source-code <code> --out <folder>
   ```
   This proposes `quality.yaml`, `expected.yaml` and `QUALITY.md`; it does not approve or activate rules.
4. **Measure.** Build JSON Lines records with `fields` and `matching` using [Data Onboarding](../data-onboarding/SKILL.md)'s test procedure for new feeds or [Refining Rules](../refining-rules/SKILL.md)' change-quality procedure on one pinned capture:
   ```sh
   uv run python <this skill's folder>/scripts/quality_plan.py measure \
     --quality <folder>/quality.yaml --source-code <code> --records <records.jsonl> \
     [--expected <folder>/expected.yaml]
   ```
   It reports fix/check counts, compares expected profiling counts when supplied, and fires one planted record per check. A mismatch or non-firing planted record is a stop, not a pass.
5. **Decide and hand off.** Use the `decide` table for `on_fail`; ask only when it cannot settle the decision. Keep every invalid hierarchy row in `invalid_rows.jsonl` with an evidence-backed fix or `needs_steward`. Hand new-feed artifacts to [Data Onboarding](../data-onboarding/SKILL.md) or live-feed artifacts to [Refining Rules](../refining-rules/SKILL.md). Open [Existing master projections](#existing-master-projections), [Cross-store pointers](#cross-store-pointers) or [Publish quality meaning to the business catalog](#publish-quality-meaning-to-the-business-catalog) only for those cases.

## Decisions, artifacts and handoffs

Data Quality translates measured defects and governed requirements into
supported checks, fixes, dispositions and quality evidence. It decides what a
check means and what its failure action does; the operator decides whether to
keep a proposed check or fix and approves each disposition. It does not decide
the part's model, rewrite source mappings, define business meaning for the
catalog, or claim results without execution evidence.

| Decision or artifact | Authoritative owner | Handoff |
|---|---|---|
| Captured-data measurements, `quality` proposals and invalid hierarchy rows in approved `findings.yaml` and `invalid_rows.jsonl` | [Data Profiling](../data-profiling/SKILL.md) | Data Quality reads these retained inputs; it does not re-profile to decide a check |
| Part class, identity, relationship and time semantics | [Data Modeling](../data-modeling/SKILL.md#decisions-artifacts-and-handoffs) | Data Quality reads the accepted decision when it affects a check or disposition |
| Which supported check or fix addresses a measured defect, how it is measured, and the `on_fail` disposition | Data Quality: `quality.yaml` for MDM checks/fixes; `QUALITY.md` for measured counts and operator decisions; dispositions in `invalid_rows.jsonl` | Data Onboarding applies this in its **quality** step for a new feed; Refining Rules applies it in **change-quality** for a live feed |
| Silver field transformations and the Dataset Contract or silver spec that carries checks | [Data Onboarding](../data-onboarding/SKILL.md) for a new feed; [Refining Rules](../refining-rules/SKILL.md) for a live feed | Data Quality supplies supported check meaning and measured evidence; the configuration owner writes the contract/spec |
| Catalog meaning and coverage of configured quality definitions | [Data Catalog](../data-catalog/SKILL.md#decisions-artifacts-and-handoffs) | Carry the configured check, inputs, failure action and reference through the [onboarding catalog handoff](../data-onboarding/CATALOG.md). The destination skill maps and reads the native cases. |
| Executed result evidence and its durable run/work-unit receipt | The configured evaluator emits it; [Bookkeeping recovery](../bookkeeping/RECOVERY.md) governs admission and recovery | Publish only verified counts through the Business Catalog; incomplete evidence stays unknown/Aborted and is never reported as a pass or fail |
| New test types, cross-store comparisons or other missing evaluator capability | Platform implementation, tracked by a ticket | Data Quality names the required behavior and evidence; it does not invent a test type, source-specific adapter or SQL substitute |

The skills index (`skills/README.md` in a checkout) routes profiling, modeling,
onboarding, quality and live-feed changes to these owners. Keep those entries
as routing links; this table is the authority for the decisions and artifacts.

## Shared rules and gates

Use `CLAUDE.md` for repository-wide approval, provider access,
secrets, local stores, testing, completion claims and publication rules. Use the
owning phase skill for its local decisions; this skill does not grant authority
to cross a phase boundary.

| Concern | Authority and application here |
|---|---|
| Approval and activation | `CLAUDE.md`, "Talking with the operator", and the [Data Onboarding hard stops](../data-onboarding/SKILL.md#hard-stops). A measured disposition is a recommendation under the standing rule; it does not approve a source change, a new entity type, a load or a switch-on. Preserve the exact approval gate the owner phase requires. |
| Provider access and secrets | `CLAUDE.md`, "Commits, PRs and secrets", and [Data Platform hard stops](../data-platform/SKILL.md#hard-stops). Work from retained local evidence; a provider request needs permission for that request. Read secrets from configuration and never print them. |
| Configuration and local proof | [Data Onboarding](../data-onboarding/SKILL.md) owns new-feed configuration and [Refining Rules](../refining-rules/SKILL.md) owns live-feed changes. Use their scoped checks and authorized local proof; this plan only measures records and does not run a source load. |
| Test scenarios | Follow `CLAUDE.md`, "How to work in this repo", and the owner phase's check/load gate. A planted record required by the measurement helper verifies that check; it does not authorize a new scenario suite or a production-like load. |
| Completion wording | Follow `CLAUDE.md`, "Task checklists" and "Talking with the operator": claim only verified work, distinguish measured inputs from execution evidence, and leave unresolved items open. A successful configuration check is not proof of a completed load or catalog publication. |

**A part that goes to silver** (transaction or event data, published
reference data) has no `quality.yaml`: those checks read MDM records only.
Fix what the reading can fix there (a date written with a time-zone offset
read as a calendar date, the spellings of one flag looked up to a boolean,
codes read against their full list from its authority, not one sample's) and
type it in its silver spec. Every other rule goes in the spec's `dq_checks`
(`docs/specs/profiling/findings.md`, section 6): `identifier` (a declared
identifier type; `refused_as` counts a wrong shape and a wrong check digit apart, `stand_ins` passes listed words), `stand_in` (a column holds none of the words a filer writes for no value), `in_set`, `one_value` (one value per group, which carries
a reference hierarchy's rule), `not_after` (a start is not after its end),
`reason_if_empty` (a value is empty exactly when its reason column is filled),
`parts_sum` (number columns add up to a total, give or take a tolerance for a filer's rounding; a row of empty or
all-zero parts passes), `at_least` and `at_most` (a number column is not below a minimum or above a maximum), `out_of_scale` (a number is not many times larger, or smaller, than the values beside it in its series: a figure filed in the wrong unit, K or KK), `not_null` (a column that may be empty is filled), `unique` (columns never repeat a combination within a delivery), `pattern` (a text column matches a regular expression in full), `row_count` (the delivery holds a number of rows within a range) and `newest` (the newest date of a column is recent; both fail every row of the delivery and take `flag` only). A row failing a `flag` check lands and the
landing report counts it (a DQ check adds no column to the table); `exception` keeps it out. Measure each check on the delivery first,
with the writer's own code (`bezalel.silver_writer.checks.run`), and
write each count in the check's comment; a check that flags rows the source
gives on purpose is no check. A rule none of the three carries is new code:
log it for a ticket.

## Trace a mastered entity through downstream data

Use this mode when the operator asks to follow a known entity from its master
record through all downstream fields, then repeat that review for a population.
Treat the previously reviewed entity as a method example, not as proof that
other entities have the same values or defects.

1. Start from the authoritative master key and a fixed, read-only snapshot.
   Follow only declared identifiers, foreign keys, contracts, and configured
   transformations; record the exact key used at each join.
2. Discover every in-scope downstream table from the live schema, contracts,
   rules, and reader/writer paths. Include every field carried for the entity,
   including nested fields, derived values, typed relationship edges, and
   identifier cross-references. Verify relationship direction and both
   endpoint entity types, and trace cross-references through their configured
   identifier path. Follow the operator's layer boundary; do not add analytics
   or other destinations that were not requested.
3. For every entity and downstream field, measure whether it is present,
   absent by design, unresolved, duplicated, stale, malformed, or in conflict.
   Compare values only with the configured source, mapping, survivorship, or
   derivation rule that governs that field. A difference is not a defect until
   the governing meaning is established.
4. Cover the full named population. A single entity can prove the trace path,
   but cannot establish population-wide coverage or quality. Report a count and
   denominator for each result, including zero counts; identify any record or
   field the available stores could not trace.
5. Group issue candidates by one evidenced failure pattern. For each, state
   the affected layer, table and field; population count and denominator; the
   expected and observed behavior; impact; the evidence snapshot and rule
   version; and the evidenced cause or an explicitly unresolved hypothesis.
   When distinct explanations are still plausible, [choose follow-up probes](#choose-follow-up-probes).
   Keep examples masked and separate measured facts from interpretation.
6. Deliver issue-ready analysis only. Do not alter stores, mappings, rules,
   quality configuration, catalogs, or create tickets as part of this audit.
   Convert an agreed finding into a ticket only when the operator asks.

A failure, a surprise or two readings that disagree: find the root cause first, by the [five whys](../root-cause-analysis/SKILL.md), silently, and report the conclusion.

### Choose follow-up probes

Use the grouped observations, not a checklist of stores. Within the authorized
scope, set a read and time bound. Prefer the cheapest read-only probe that
could change the cause or handoff; name the observation that would rule each
explanation out before reading again.

1. **Check what can be joined.** Match the snapshot, pinned generations, rule
   version, join keys and time basis. If they disagree, isolate the stale
   evidence and reconcile provenance before using it. Keep unknowns out of
   current-policy defect counts and visible in trace coverage.
2. **Split only when evidence changes the next probe.** Share one probe for
   groups that use the same mapping path and evidence; keep their counts
   separate. For [cross-store pointers](#cross-store-pointers), compare
   preparation with verified landing only for required pointers whose
   authoritative target and source binding exist but whose landing is wrong.
   Expected no-key, ambiguous and missing-binding groups keep their own dispositions.
3. **Replan after each result.** Add or split a probe only for a new,
   evidenced distinction. Close disproved explanations without dropping their
   observations. Stop at an evidenced actionable cause, a missing prerequisite,
   or the bound; report the unresolved group and next owner. A bounded probe
   can identify a cause, not replace a population count. Reconcile all trace
   outcomes with their own denominators and [resume from matching evidence](RESUME.md#resume-an-entity-trace).

## A gap is planned without being asked

Every gap a data quality run finds (missing or partial data, a wrong or empty answer, a check that could not run, a table or column
nothing explains) gets its plan in the same turn, without anyone asking (operator, 2026-12-23: "when DQ identifies a gap plan to fix
the issue without being prompted"):

1. Find its root cause ([five whys](../root-cause-analysis/SKILL.md)), or name what would settle it as the first part.
2. Write it as parts of a ticket, one checklist line each, naming the owner and how the fix will be seen to work.
3. Do each part that needs no permission. A provider request, a switch-on or a new kind of decision waits, and the ticket says which.
4. Report the gaps with their plans, never the gaps alone.

## Hard stops

| Never | Instead |
|---|---|
| Decide a check's `on_fail`, or keep a fix, outside the table | The table in **decide** settles it under the standing rule approval, with its count; ask one question, with two or three examples, only where the table does not |
| Write a check or fix the engine does not have | List it as new code, for a ticket (the plan does this for you) |
| Trust a zero count | A planted record must make each check fire first |
| Fix a data gap with no check that catches it again | Every fix writes its checks in the same change: each field the fix reads gets one, measured with the load's own check code (not a pattern of yours). A defect no test type can say is a ticket for the test type |
| Drop or change an invalid row | Mark it; a fix needs evidence and a steward's approval, otherwise it "needs steward" |
| Print a raw personal value | Examples and marked rows of a personal column are masked to their shape |
| Write `quality` inside `source.yaml` | `quality.yaml` holds it; the loader refuses it in `source.yaml` |

### Approved provisional dates

When the operator permits a file date while a true business start is unknown,
keep the true start unknown. Name the exact source date field, preserve its
provenance and use an **observed** start in the existing temporal model. Check
required endpoint registrations cover that interval. Never substitute today's
date for a missing or invalid source date.

Write no check for the missing authoritative start: every row carries the
observed start, so a check fails every row on every load and tells a steward
nothing (operator, 2026-12-16: "i dont want this kind of noise"). The data keeps
the fact: the period's `valid_from_basis` is `observed` and its provisional
property is set. When authoritative evidence arrives, replace the observed
fallback under the correction workflow, update affected registration periods
and retain the earlier evidence.

## Setup

The helper runs where the platform is installed, because it uses the
engine's own checks:

```
uv run python <this skill's folder>/scripts/quality_plan.py --help
```

## Existing master projections

Use this procedure for source-backed winner fields in an existing MDM
projection.

When an audit examines fields already selected into master records, first pin
the projection generation and compare each stored field-authority fingerprint
and entity type version with the policy configured for that generation. For a
full-population comparison, use one repeatable-read snapshot and bounded
primary-key pages. Keep raw rows traversed separate from canonical, non-alias
masters, and report the accepted field denominator and mismatch count by entity type
and mismatch class. Do not combine denominators or policy shares from different
snapshots.

For each accepted, source-backed field projection, follow its winner to the
retained assertion and compare source code, record key, effective time, claim
presence, operation, winner value, projected value, and clear state. Aggregate
mismatches without emitting record keys or field values. Zero mismatches prove
that the selected projection agrees with its retained claim; they do not prove
that the business value or selected winner is correct. If the stored authority
differs from the policy being assessed, report stale projection provenance and
keep those fields out of current-policy defect counts until source identity,
effective time, and the intended generation are reconciled. A source name or
field-presence count alone is not a quality failure.

## Cross-store pointers

Before assessing a nullable downstream pointer, read its declared source key,
source binding, target entity type, null policy, and time basis. Pin the Silver landing
and MDM generations. Classify the key as absent, unmatched, uniquely resolved,
ambiguous or held, or uniquely resolved without a source binding. An identifier
match alone does not prove the configured source route exists. Count a pointer
as a defect only when the pinned contract requires it, one authoritative target
and source binding exist for that generation and time, and the verified landing
is null or points elsewhere. Keep expected no-key, unmapped, ambiguous, deferred,
and review-held cases separate; never turn them into a blanket nonnull check.
Trace any declared source time through the reading and preparation stages to the
stored assertion or relationship. A contract description does not prove that
the loader materialized the time. Keep a publication's effective time separate
from a relationship's own start date, and preserve date-only, timezone, and
observed-file-date semantics without inventing a conversion.
If the available quality primitive cannot express this comparison, document
the required cross-store capability and prove it with a planted invalid pointer
before proposing activation.

## Modes, in order

**plan → measure → decide → mark → write.** For a live feed, start at
**measure** with the feed's current `quality.yaml`.

### plan: findings into checks

You need the part's approved `findings.yaml` and a map from each source
column the items name to the record path a check reads (`fields.<name>`,
`fields.address.<part>` or `matching.<name>`). The map comes from the part's
Dataset Contract: the field each column fills, as its reading's `fields` and
`matching` columns state it.

The exact `draft` command is in [Start here](#start-here-route-a-quality-phase); this section explains its inputs and outputs.
It writes `quality.yaml` (checked by the engine's own `check_quality`),
`expected.yaml` (profiling's count per check) and `QUALITY.md`:

| Profiling item | Engine check | Proposed `on_fail` |
|---|---|---|
| `missing`: an empty record key column | `present@1` | exception |
| `placeholder`: a stand-in for no value | `placeholder@1` | withhold |
| `shape_outlier`: a value off the column's one shape | `pattern@1` | flag |
| `code_list`: a small code list | `in_set@1` (a code not seen is flagged) | flag |
| any item proposed as `blank`, with the values to blank | `blank_values@1` (a fix) | — |
| `check_digit` whose family and length a declared identifier type has (`rules/identifiers/<name>.yaml`) | none: the Dataset Contract that formats the column with the type sets the record aside as `invalid_<name>_checksum`; list that reason in `nonblocking_deferred_reasons` | — |
| any other `check_digit`, `link_not_found`, `hierarchy_invalid`, `no_natural_key` | none: new code, with what its check would test (for `hierarchy_invalid`, see below) | — |

An item whose column has no field in the map is listed as "no field mapped":
map the column, or leave the item out and say why in the log.

### measure: counts on the records

Build the records the checks read, one JSON object per line with its
`fields` and `matching`:
- a new feed: as in data-onboarding **test**;
- a live feed: as in refining-rules **change-quality**, "Build the records
  the checks read", on one pinned capture.

The exact `measure` command is in [Start here](#start-here-route-a-quality-phase); this section explains how to interpret its counts.

It checks the file as the rules loader and registration do (and names the
`exception` reasons the contract must list as non-blocking), prints how many
records each fix changed and each check fired on, compares them with
profiling's, and fires a planted record per check (exit 1 if a count differs
or a planted record does not fire). Read the counts carefully:
- Each check is counted on its own, as profiling counts it. In a run, an
  `exception` sets its record aside, so later checks do not see that record:
  a run's counts can be smaller.
- A count over records from the contract can be smaller than profiling's
  over the raw rows: the classification rule rejects some records first.
  Report both.
- A fix counts every record it touched, even when a later fix puts the value
  back. Report the net change too: records whose final value differs.
- Profiling's examples (up to three per item, masked for a personal
  column) are in the findings; show two or three when you ask.

### decide: the table decides; ask only what it cannot

Pick each `on_fail` from the table below, with its count and examples.
Where the table decides, record it under the operator's standing rule
approval with those counts; ask one question only where it does not, or where a count disagrees
with profiling's: Claude asks that `on_fail` or fix question through the built-in AskUserQuestion tool.

| Problem | Check or fix |
|---|---|
| A code the source writes wrongly, or writes for "none" | A fix that blanks it (`blank_values@1`) |
| A value that must not match, but stays on the record (a placeholder, an agent's address) | A check with `on_fail: withhold` |
| A critical data element missing | A check with `on_fail: exception`. The record never merges and never stops the run; it waits as an open exception until fixed or ignored. Keep these few. |
| Anything worth watching | A check with `on_fail: flag` (only counted) |

- **A check:** ask about its `on_fail`. **A fix:** there is no `on_fail`;
  ask whether to keep it, change it or remove it.
- Every check reads the record after the mapping, never the raw file.
- What a check tests exactly: `present@1` on an address part also fires when
  there is no address at all. Say so, with both counts.
- A check limited to some records (a conditional check) is new code: log it
  for a ticket.
- Judging an existing fix: remove it in memory only, measure again, and
  compare record by record; then say whether a check would still catch those
  values without it.
- What is "right" (a code, a place) comes from the reference tables under
  `rules/reference/` and the contract's comments. When they cannot settle it, say so.

### mark: invalid hierarchy rows

`invalid_rows.jsonl`, beside `findings.yaml`, holds one line per row that
breaks a hierarchy's rule: its record key, the value, the reason (parent not
found, names itself as its parent, on a cycle, several parents, parent
differs), and a fix with its evidence, or `needs_steward: true`.
- A fix is proposed only with evidence: the one key equal to the value once
  case, spaces and leading zeros are folded; or the parent most rows with the
  same code have. Show the steward each fix with its evidence; they approve
  or reject it.
- A value meant to be a code of a published code set: look it up, or search
  the code set's labels and synonyms, with
  `bezalel context <code set> <code>` or
  `bezalel context <code set> --search "<words>"`. A unique match is
  evidence for a fix; several matches, or none, go to the steward.
- Rows with no evidence go to the steward as they are.
- The rows stay marked, never dropped. The plan does not write a hierarchy
  check itself. Once the hierarchy's code set is published and pinned in RDM
  and the record carries both the code and its parent, write `in_hierarchy@1`
  by hand (`field`: the parent's path; with `present@1` on the parent when a
  missing parent matters): it checks each record's parent code on every load,
  a quality version for the operator's approval, as any check.

### write: the feed's quality.yaml

- `sources/<source>/quality.yaml`: `version`, then `quality`, one
  entry per source code; the format is in data-onboarding
  [REFERENCE.md](../data-onboarding/REFERENCE.md), "Data quality".
- A change is a new `version` name, so it is a new source version.
- Each record names the quality version it was read under, so a new
  version gives every re-read record a new record id. Say so when asking
  for approval. A test that pins record ids keeps comparing under the old
  version, and shows that the version name is the only change.
- List each `exception` check's reason `quality_<id>` in the contract's
  `nonblocking_deferred_reasons`, or registration refuses the contract.
- `files.write_source(body, folder)` writes `quality.yaml` without its
  comments. For a small change to a live file, edit it as text, keeping the
  comments.
- `files.source('<source>')` must load with `quality` inside each contract.
- **No checks, no file.** When the plan drafts no check and no fix (each
  item set aside by an identifier type, or a disagreement between source rows
  that one record cannot show), write no `quality.yaml`: an empty one adds a
  quality version and changes every record id for nothing. Say why in the
  log, and give a row-level disagreement its own ticket.

**Output:** `quality.yaml`, `QUALITY.md` with the operator's decisions, and
the measured counts, in the log.

### read: the run's checks

Every MDM run keeps `checks` in its report, per source. They never block:
- `records` and `set_aside`: a set-aside share that jumps from the last run
  is a delivery or mapping problem; look at its reasons first.
- `empty_rate` per field, over the records that merge (a field left out,
  unknown or blank counts as empty): a field that used to be filled and is
  now empty points at a renamed or moved source field.
- `newest` and `newest_age_days` on the run's `as_of`: `None` means the
  records state no time (map `effective_at`, data-onboarding), not that the
  data is fresh.
A change worth a check becomes a check here (**plan**), not a note.

## Test types: what outside standards add (DataKitchen TestGen)

Research notes: `docs/research/datakitchen-testgen-test-types-2026-11-02.md` (the
open-source TestGen repository, 89 test types, each one declarative file) and
`docs/research/datakitchen-testgen-generation-2026-12-14.md` (how a profile selects them).
Use these ideas for platform checks. Every check passes [the worth gate](WORTH.md) first, and no trivial check is written. To choose checks from a profile, follow
[Choose checks from a profile](GENERATE.md). To add native TestGen drafts in an approved
test suite, follow [the TestGen workflow](RESUME.md#add-draft-rules-with-testgen).

- **A check is a rule, never code.** Each check is a row in the rules file
  (`id`, `check` test type, the columns, the test type's parameters, `on_fail`, `why`).
  TestGen does the same: a type is a file naming its description, parameters,
  default severity, scope (column, table, referential) and a threshold that
  counts the bad rows tolerated. The engine holds only generic test types; a column
  or a table name in engine code is a defect. A rule no test type carries is a new
  test type ([how to make one](TEST-TYPES.md)), then declared in the rules.
- **Read the column's type first.** A test type has a column type it accepts
  (`in_set` reads a text column with text values, a `BOOLEAN` column with true or false, or a `BIGINT` column with
  whole-number values, as every integer is `BIGINT`; the catalog refuses anything
  else). A numeric closed list on a decimal column needs its own test type, not a text copy of the column.
- **The table's key already checks the key.** A silver table's `PRIMARY KEY`
  refuses a repeated or empty key column, so TestGen's unique-key and required
  types need no test type for the key; add a test type only for a rule the table
  cannot state.
- **Values come from rules, not from a sample.** TestGen's baseline types fill
  their lists from a profile of the data; here a closed list comes from the
  rules file or its code list in the reference store, and a count measured on
  the delivery goes in the comment (see above), never into the list.
- **Order by what a defect costs.** After the test types this engine has
  (`identifier`, `stand_in`, `in_set`, `one_value`, `not_after`, `reason_if_empty`, `parts_sum`, `at_least`, `at_most`, `out_of_scale`, `not_null`, `unique`, `pattern`, `row_count`, `newest`), the test types that find most
  and are not built are: a date bound (a date in the future; a date order is `not_after`),
  a row condition over columns, and a second-table match. Statistical drift types need a baseline run
  this platform does not keep; leave them out of a first set.
- **`one_value` has no TestGen twin.** "Within a group one value, flag the
  minority" is this engine's own test type; it carries rules such as the rows of one
  document agreeing on what the document is. Keep it for group consistency.
- **`identifier` has no outside twin either.** A word search of the standard's check types finds none that checks a registered
  shape with a check digit (its pattern type is a regex only); keep `identifier` for identifiers.
- **A closed list passes nulls.** An `in_set` check leaves a null alone, so pair it with a required check when a missing value is
  a defect.
- **A column that must never hold a stand-in** (the filers' own text for none, all zeros) is the inverse of `in_set`: the
  placeholder list must not appear and the value is not null. The cure is nulling the stand-in in the source rule; the check
  proves none reached the table. The inverse of `in_set` is a new test type, declared once a rule needs it.
- **A check's name says the rule that should hold, in the concrete facts of this column, and its `why` begins with the
  reason the check is needed.** A steward reads the id in the catalog before anything else. Name what is true when the row
  is right: a count, a character class, a named standard, a comparison (`period_start_not_after_end`,
  `lei_is_18_letters_or_digits_then_2_digits`). Never name the test type (`stand_in`, `check_digit`) and never use a word that
  fits every column: shape, format, valid, type, kind, check, data, value, correct. If the id would still read the same on
  another column, it says nothing; measure the delivery, read the standard, and write what you found. The `why` opens with
  the harm a failing row does (what it cannot join, what it misleads), then the dimension. The catalog shows the `why` first.
- **A check's dimension is its test type's** (completeness, validity, consistency, uniqueness, timeliness, or accuracy),
  declared once with the type in the engine, never on a rule; the `why` still names it for the reader; a `why` that names another is reworded when its spec next changes, since new words are a new spec. Accuracy requires a
  declared authoritative reference or governed cross-source comparison; no test type measures it, so it reads "not
  measured". A load's finish runs the audit by dimension (`bezalel rules quality-audit --bookkeeping-run <id>`) over
  the runs Bookkeeping completed since the load's last start: row checks failed per table and dimension, "not measured" where no result was kept, "results not
  kept" for a table built after its rows land, and the filled share of each silver table's columns, each table counted
  within a time limit.
  Read it after a load, and write the missing check for a "not measured" that matters ([WORTH.md](WORTH.md)).
- **Start with the checks that run today**, measure each on the delivery, and
  list the others as the work for a new test type.

## Examples

- A register's identifier column with a mod 97-10 check digit on 20
  characters is a declared identifier type's: the contract formats the column
  with it, and a failing value's record is set aside with the type's checksum
  reason (no quality check of its own).
- A filer register writes `DC` as a state of incorporation and `000000000`
  for a missing tax number: the first is blanked (`blank_values@1`), the
  second is a placeholder (`placeholder@1`, withhold).
- A sales sample's customer state column, where three of 41 rows for one
  area code name another state: each row is marked with the fix "the state
  38 of 41 rows have", for the steward.


## Publish quality meaning to the business catalog

Hand approved definitions through the [onboarding catalog handoff](../data-onboarding/CATALOG.md).
Keep checks, corrections and profiling proposals distinct. The destination
skill owns native case publication and readback; a column description does
not establish native case coverage. Executed results require matched run
evidence, not an inferred result or a substitute SQL check.

### MDM execution evidence

MDM checks remain in each source's registered quality contract. All source
adapters use the shared quality evaluator and emit the same versioned evidence
shape; do not add source-specific result adapters or entity branches. Counts
identify checks by the configured check id and test type, and distinguish
`flag`, `withhold`, and `exception`. An exception ends evaluation for that
record at the failed check; later checks are unknown for that record. Missing
or incomplete evidence is never a pass or fail.

MDM evidence is recorded by every load ([Bookkeeping recovery](../bookkeeping/RECOVERY.md)). Bookkeeping admits immutable unit receipts. OpenMetadata is the
single user-facing results surface; it receives only counts from verified
work, and incomplete evidence is recorded as `Aborted` with explicit
incomplete/unknown detail and exact readback.

### Who runs the checks, and where the results go

The load runs every check: silver checks in the lane's land step, MDM checks in the merge path, one work unit at a time. The
finish runs the derived tables and the links and no check. Each result is in the unit's Bookkeeping receipt. A publish after the load
(`rules catalog publish --bookkeeping-run`) posts the results to OpenMetadata, which runs none of them, and a load never
depends on it. A source with no rule has nothing to post: a Governed Dataset needs a rule and its result.

## Gold link rules

Gold shows no link turned empty in silence. The Gold generator writes dbt tests, each returning rows only on a defect:

- **Every link resolves:** the share of filled keys that find a master is at least the silver link's declared `inclusion` (1.0 when
  none is declared). A small unresolved tail is measured by period and by what sets it apart (counts only), and its reason is read
  from the mastering store's held-back records before a share is declared; a tail that is not set aside and has no reason read is
  a finding, not a share. The unscoped share (held-back keys counted) is read beside the scoped one, since the test leaves those out.
- **One master per identifier:** for a link by identifier, no value the table reads is held by two masters of the entity type. Such a value
  is a mastering defect, shown to a steward; Gold leaves the row unresolved rather than guess.
- **One master per source key:** the master binding binds each source code and source key to one master, so no join doubles a
  fact row.
