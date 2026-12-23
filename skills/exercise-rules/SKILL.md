---
name: exercise-rules
description: Runs every active rule on invented cases with hand-written answers and reports which work, do not work, change nothing, have no case or are not active. Use when asked whether the rules work, after adding or changing a rule, before a load that follows a rules change, or when a loaded record was joined, refused or flagged wrongly.
---

# Exercise the rules

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

A rule **works** when, on a small invented record, the code a load runs gives the answer a person wrote from the rule's stated reason.
Reading the rule, or seeing that it loads, shows neither.

## 1. Run them

From a checkout with the rules assembled (`bezalel ark assemble`):

```sh
PYTHONPATH=. .venv/bin/python <this skill's folder>/scripts/exercise_rules.py --cases <the ark's cases>   # no store: seconds
bash scripts/dev/adapter_test.sh tests/storage_adapters/test_rules_exercised.py                            # matching: a disposable store per engine
```

The finance ark's cases are `tests/fixtures/rule-cases/finance.yaml`. CI runs both. Nothing is saved: the output is the report.

| Rules | A case gives |
|---|---|
| Identifier types | Values kept and refused, each with its reason; two values that are the same, and two that are not |
| Value fixes, record checks | A value it acts on, and one it leaves |
| Silver checks | A row that fails and a near miss that passes |
| What a record is | One record for each step, which no earlier step decides |
| Records set aside, links | A source record, and the reason or the links it gives: one for each reason the contract, its checks and its links name |
| Matching rules | Masters already held, a record, and what becomes of it: joins, creates, merges or waits |
| Which source wins | The sources in order; each in turn is the first to state the field |
| Sources together | Several sources' records of the same things, the masters they end in and the value each shows |

## 2. Read the result

| Result | Meaning | Do |
|---|---|---|
| does not work | The answer given is not the one written, or a matching rule can be switched off and every answer stays | Find which is wrong (step 3) |
| no case | An active rule nobody has shown to work | Write its case |
| changes nothing | A condition can be taken out, the engine still takes the rule, and every answer stays | Write the case it is there for; if none exists, propose removing it |
| not active | Declared, and never switched on | Report it: the operator switches it on or it goes |

The run fails on the first two.

## 3. Decide whether the case or the rule is wrong

Read, in this order: the rule's stated reason, the outside standard or operator ruling it cites, then the code. Change the written answer
only for one of the first two, and never because the code gives another. A record in a case is what the reading hands on, so check that
the reading can produce it: a value the reading never lets through proves nothing about the rule. State every identifier a real record
carries, one its source issues under `identifiers` and one it only quotes under `references`: leaving one out hides what the record does.

- **A holder is found only by the compared form of an identifier.** A type whose compared form differs from its stored form joins nothing,
  without an error. The reading stores the compared form, or the type compares values as filed.
- **Then count the harm on the store** as the reader, counts only: identifier values that two masters of one entity type hold, once each is put
  in its compared form.

A rule that does not work is fixed by its owner: [refining-rules](../refining-rules/SKILL.md) for configuration,
[mdm-engineering](../mdm-engineering/SKILL.md) for the engine. Records already loaded need their own repair, as a part of the same ticket.

## 4. Write a case

1. Invent every name and number; an identifier passes its own check digit, worked out from the standard and not by the engine.
2. Write the answer before running it.
3. Give each condition a pair of records that differ in that condition alone.
4. One case serves every check that says the same thing: silver cases are found by the check's id, with `*` for the column. Checks with
   different lists have a case each, holding every word of the list: a shared case hides the check that lacks one.

5. **Exercise each entity type with its sources together** (`together`), since a rule that works alone can fail beside the others. Cover:
   - every source of the entity type naming one thing, some records carrying two identifiers and some one;
   - two things that must stay two: two classes of one issuer, one number in two identifier types, an identifier filed beside a stronger one;
   - each ruling on a record that names two masters already held: joins one, merges them, or goes to review.

   The exerciser merges the records in every order they can arrive. Where a rule's stated reason makes the order decide, write one case for
   each order (`as_listed`) and quote the reason above it. An order that matters with no reason stated is a finding: count it on the store
   within one entity type, since two entity types may hold one identifier. Read the names behind the count
   ([merging masters](../refining-rules/SKILL.md#change-matching-add-or-tune-a-matching-rule)), then take the choice to the operator. These cases join by identifier; a name
   match is a matching-rule case with `paired`.

## Completion

Every active rule works, or is named with its ticket. Each `changes nothing` and `not active` rule is reported to the operator.
