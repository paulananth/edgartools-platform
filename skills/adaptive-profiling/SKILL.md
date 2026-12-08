---
name: adaptive-profiling
description: Profile a data set only as deeply as the answer needs - decide what to read next, what to sample and when to stop from what is already measured, and report each number as measured, sampled or estimated. Use when a data set is large or unfamiliar, when a data science question or a pipeline check needs evidence about fields, keys, links, distributions or drift, or when asked to profile adaptively.
---

# Adaptive profiling

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

Read a little, decide from it what to read next, and stop when more reading cannot change the answer. Profiling reads
and never changes. Onboarding a data set (findings, silver fields, approval) is [data-profiling](../data-profiling/SKILL.md);
this is the method for choosing depth, which it and any analysis use.

## Start with the caller

| Caller | Unit of work | Done when |
|---|---|---|
| Data science: a question to answer | The question | The interval on the answer is narrow enough for the decision it feeds |
| Data engineering: a pipeline to trust | The load | Every exact check passes and each watched measure is inside its band, or the one that left it is explained |

State it first, with the tolerance, the read and time limit, the data scope and the snapshot read. With no tolerance
there is no stop rule.

## Passes

1. **What is already known**: metadata, the schema, an earlier profile of the same snapshot. Read nothing again that
   an earlier result answers.
2. **A cheap pass**: a seeded sample or approximate functions, per field: filled rows, distinct estimate, written
   shapes and lengths, range. Say the sample method and fraction. A block sample can be biased; use a row sample for
   a rate.
3. **Widen one field, only if it feeds** a key, a link, a classification, a rule or the question, **and** the cheap
   pass showed one of: two written shapes; a value no shape fits; distinct near the row count (a candidate key); a
   measure outside its earlier band; a total that reverses within groups.
4. **Verify in full** every claim about all rows (below).

## What a sample cannot prove

Uniqueness, that every link resolves, no nulls, only allowed values, and reconciliation totals need a full scan, or a
state kept exactly. A sample can show such a claim false, never true: one orphan row is missed by a 1% sample 99 times
in 100. When the full scan does not fit the limit, report the claim as unproven.

## Stop rules

- A distribution or quantile: the interval is narrower than the tolerance.
- Written shapes: one more pass adds no new shape.
- A candidate key or link: the full check confirms or refutes it.
- The limit is reached: stop, and say what is unresolved.

For a follow-up question inside an analysis (an explanation to disprove, a comparison that reverses), use
[choose follow-up probes](../data-scientist/SKILL.md#choose-follow-up-probes). Written shapes of dates, numbers and
identifiers follow [data-profiling's rule](../data-profiling/SKILL.md#every-date-number-and-identifier-has-one-written-shape).

## Repeated loads and drift

Keep each measure with its snapshot. On the next load compare with the history and widen only the fields whose
measure or shape moved, or whose schema changed. A merged approximate state (distinct or quantile sketch) saves
rereading history; check that merging keeps the error bound before relying on it.

## Report

Each number carries its tag, rows read and scan mode:

| Tag | Means | Say with it |
|---|---|---|
| measured | full scan, exact | rows, snapshot |
| sampled | part of the rows | method, fraction, seed |
| estimated | an approximate function or sketch | its stated error bound, or that none is stated |

Report counts, never a value from the data. Meaning, identity and approval stay with their owners: a measured pattern
is evidence, not a verdict. The sources behind this method, and what was not verified, are in
`docs/research/adaptive-profiling-methods-2026-12-08.md`.
