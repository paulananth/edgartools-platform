---
name: answer-accuracy
description: >-
  Raises the share of business questions a question-answering service answers correctly, by grading a fixed question set,
  tracing every miss to its cause and fixing the cause. Use when answers are wrong, missing or unstable, or an accuracy target
  is set.
---

# Answer accuracy

Grade and ask as [the platform does](../auto-ontology-product-query/SKILL.md#grade-it-on-declared-questions). Questions come
from [business-question-designer](../business-question-designer/SKILL.md); refusals and clarifications are tested by
[question-boundary-testing](../question-boundary-testing/SKILL.md).

## Set the measure first

- State the target as a count over one declared question set, such as 99 of 100 right.
- Compute each expected answer from the store when the run starts, by a query written apart from the service.
- The expected query keeps the rules the service is told: what one thing is, what counts, which report. Where they
  differ, one of the two is wrong; settle it on the store before grading.
- The score is one full run on one setup, reported with each answering model's name and the questions it answered. A setup
  that gives named questions to a stronger model is set before the run starts. Never add results of several runs together.
- From a run's first question to its last, change no data, rule, model or question, and run no heavy query on the store: a
  figure that moves or a query that times out reads as a wrong answer. Stop what shares the machine and is not needed.
- A question reworded or an expected query corrected since the last run is no gain of the model's: count those apart.

## Data first

A count the service gets from a gap in the store grades the gap, not the service. Fix the open data tickets the question set
reads before the next grading run ([data-gap-audit](../data-gap-audit/SKILL.md) finds and tickets them).

## Trace every miss

Set the expected rows, the answer's rows and its query side by side, read its words, which often say which reading it took, and
group the misses before changing anything. Name one cause for each run of a question (the same question can fail two ways), by [root-cause analysis](../root-cause-analysis/SKILL.md):

| Cause | Sign | Fix |
|---|---|---|
| The data is missing or wrong | The expected query also shows it | Fix the load or the source rule |
| The model lacks a lookup, join or attribute | A long or invented join, an identifier shown for a name | Add it to the semantic model |
| A business rule is stated nowhere | A sensible but different reading: a sign, "first time", "every year", a missing amount, an unnamed subject, a currency | One general rule in the instructions every question carries |
| Two rules collide, or one lacks the deciding condition or misleads | Following the rule as worded gives the wrong query | Say which wins, add the condition, or name the trap: an empty name, a masked value, rows a join repeats |
| A figure the query works out goes wrong one time in several | The same parts summed, required or picked differently between asks | Declare it once as a [metric](../semantic-views/SKILL.md#when-a-metric-raises-accuracy) |
| A stated rule was not followed | The instructions hold it, and the query ignores it | First prove the rule reaches the model whole ([saved is not shown](../auto-ontology/SKILL.md#lessons)); then sharpen its words, then a worked example, then a stronger model |
| The figure is one no reader would believe | The query is right and the row behind it is not | Fix the rule or load that made the figure |
| The expected answer is wrong | It breaks a rule the service follows, or the question does not settle what it demands | Fix the question or its expected query, after running both |
| The grader refuses a right answer | Same facts, other wording | Change the grader only after a test of it fails on the old code |
| A time limit or slowness | The query is stopped, or repeats after being stopped | Speed up the model or the store, from a measured query |
| The service failed | No answer and no query, a usage limit in its log | Ask again later; it grades nothing |

Two signs need a second look:

- An answer built from a few typed identifiers or a sample avoided a join or a time limit. Time the full query.
- A list that keeps only named rows can hide a data gap, in the answer and in the expected one. Count the nameless rows
  and ticket them.

Fix in that order: data, model, rules, then the answering model. A stronger model costs more, so use it for what the rest did
not fix, and say which questions it answered.

## Fix the cause, not the question

- A rule or definition is written by [context-audit](../context-audit/SKILL.md), which also holds that no fact is copied.
- Loosen nothing to raise the score: not the grader, not the expected answer, not the question.

## Repeat

1. Measure before setting a target: the first run of a setup is its baseline, and a target follows from it.
   Run the whole set to its end, without stopping at a miss, then group every miss by cause and fix the causes together. A run
   stopped early has no score and hides the causes in the questions it never asked.
2. Ask the missed questions again on the same setup, to check each fix. This tests a fix; it is not a score. Only a question
   missed again is a steady miss, and a steady miss is what a stronger model is for.
3. Run the whole set again. A fix can break a question that was right.
4. An answer can be right once and wrong the next time with no change. Count it, and treat a repeat as a rule not followed.
   Ask it five times before calling it fixed, and again before a full run: one pass, or three in a row, proves little.
   Before blaming an edit, compare the share of misses before and after it over every saved ask. Report with the score how
   many full runs were started on that final setup.
5. Stop when one full run meets the target. When two rounds bring no gain, report the misses by cause and what each would need.

Record each run's score, model and causes with the work's ticket, and put each general learning into the skill that owns it.
