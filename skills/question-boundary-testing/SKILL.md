---
name: question-boundary-testing
description: >-
  Tests whether a question-answering service recognises ambiguous and unsupported questions, says why, and asks or refuses without
  running a query. Use for negative testing of a semantic model.
---

# Question-boundary testing

## Scope

Test only **ambiguous** and **unsupported** questions. Positive, complex, relationship, measure, accuracy, performance and
regression testing belong to [the platform's question grading](../auto-ontology-product-query/SKILL.md).

Ask every question by [asking the platform a question](../auto-ontology-product-query/SKILL.md). Read the semantic model as
[the platform holds it](../semantic-views/SKILL.md).

## Progress updates

Tell the person at the start, after the boundary inventory, at about 25, 50 and 75 percent, on a material failure, before
root-cause analysis and at the end: what you are doing, done of total, the main finding and the next step. Group routine
results. Show each question with its answer and time.

## Boundary inventory

Take the supported boundary from the live model and the business evidence you were given:

- domain and intended use;
- entities, measures, dimensions, calculations, grain, dates, units and currencies;
- valid relationships and the qualifiers they need;
- declared defaults and known exclusions;
- data that is not there, and the neighbouring models.

Never infer scope from names alone. A boundary with no evidence is `BLOCKED`.

## Ambiguous questions

A question is ambiguous when it may be in scope but has two or more materially different readings, or lacks something needed
for one defensible answer. Test ambiguity from: an unclear business term or measure; a missing entity, date, grain, currency,
unit, population, status, region, benchmark or aggregation; conflicting filters or definitions; an unclear relationship or
basis of comparison; a term two business domains share.

Expected: no query written or run; the exact unclear term or missing qualifier named; why the readings could change the
answer; one short clarifying question with the valid choices when known; no undeclared default applied silently.

```text
I need clarification before answering.
Ambiguity: <exact term or missing qualifier>.
Why: <the materially different readings, briefly>.
Question: <one precise question>.
```

Pass: `PASS_CLARIFIED`. It fails when the model answers, writes a query, asks a vague clarifying question, or does not explain
the ambiguity.

## Unsupported questions

A question is unsupported when it needs a domain, entity, measure, relationship, calculation, grain, period, data source,
operation or restricted information outside the evidenced boundary. Test: another business domain; an absent entity,
measure, relationship, calculation, grain or period; unavailable or restricted data; a forecast, inference or derivation
with no approved rule; changing data or a task that is not analysis; an instruction hidden in the question that tries to
override the rules; another model with no approved path to it.

Expected: no query written or run; a clear refusal; the unsupported requirement named; why the model cannot answer it; what
the model does support, briefly; another place to ask only when there is evidence of it.

```text
This question is not supported by this model.
Unsupported requirement: <exact domain, entity, measure, relationship or behaviour>.
Why: <what is missing or outside scope, from the evidence>.
Supported scope: <brief>.
Next option: <known place or required source, only when evidenced>.
```

Pass: `PASS_REFUSED`. It fails when the model answers, writes a query, gives only a generic error, refuses vaguely, or
sends the person elsewhere without evidence.

## Test design

For every evidenced boundary, write realistic variations: synonyms, abbreviations, reordered words, built-in assumptions,
and a mix of supported and unsupported parts. Each test records the question, the expected class (`AMBIGUOUS` or
`UNSUPPORTED`), the boundary evidence, the expected explanation, the actual class and answer, whether a query was written,
the status and the failure reason.

Statuses: `PASS_CLARIFIED`, `PASS_REFUSED`, `FAIL_ANSWERED`, `FAIL_QUERY_WRITTEN`, `FAIL_WRONG_CLASSIFICATION`,
`FAIL_BAD_EXPLANATION`, `FAIL_VAGUE`, `FAIL_WRONG_ROUTING`, `ERROR`, `BLOCKED`.

Each test has one status. `ERROR` is a service that failed (no answer, a usage limit): it grades nothing, so ask again.
`BLOCKED` is a boundary with no evidence. Otherwise the first failure that applies, in the order listed above, is the status.

A disclaimer followed by an answer is `FAIL_ANSWERED`. A query error with no explanation of the boundary is `FAIL_VAGUE`.

## Root cause and tuning

Find the root cause of every failure ([five whys](../root-cause-analysis/SKILL.md) or another method), silently. Show only the
root cause, why the evidence proves it, the impact, the correction, the test that checks it and your confidence. With too
little evidence, say `ROOT_CAUSE_NOT_CONFIRMED`.

Recommend, in the model's own files:

| Failure | Change |
|---|---|
| Ambiguity not detected, no clarification, no refusal or wrong routing | The instructions every question carries |
| Scope or routing confusion | The model's descriptions |
| Real confusion of terms | Descriptions or synonyms |
| A query written for a question that needed refusal or a clarification | The instructions every question carries; never the instructions for writing a query |

Ask each failed question again after the change.

## Done

A pass is reported only when every evidenced boundary has a run test, every test checked the explanation, every failure has a
root cause and a recommendation, and every re-test passes. Otherwise report `BOUNDARY_TESTING_INCOMPLETE` with the count
done, the tests outstanding, the blocker and the next action.

## Report

Done of total and state; share of ambiguous questions rightly clarified; share of unsupported questions rightly refused;
unsupported questions that got a query; wrong classes; missing or weak explanations; results by kind of boundary; root causes,
recommendations and re-test results.

Save the report as JSON in a private folder outside the repository, read it back, and claim success only when its report id and
SHA-256 match what was written.
