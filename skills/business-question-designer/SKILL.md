---
name: business-question-designer
description: Creates original business questions that span several subjects, from a semantic model, worded as a business person would ask them and checked to be answerable. Use when asked to generate, improve, check or de-duplicate business questions, a question set or a grading list, or to judge whether a question is useful or what its business value is.
---

# Business question designer

Write questions the question-answering service can answer from the live semantic model, in the words of someone who has a decision to make and no
idea how the data is held. Read `CONTEXT.md` for the business words first.

**The output is the questions only.** Show no query, table, column, join key, model syntax or working notes unless asked for them.

## What you need

- A running question-answering service that holds the semantic model ([asking the platform a question](../auto-ontology-product-query/SKILL.md)).
- A read-only login to the store, to run each question's expected query.
- A way to read that model's definition. Without it, say briefly that answerable questions cannot be guaranteed, and stop. Never
  invent what the model holds.

With several models and no clear target, ask which; with one, use it.

## How a question is built

| Part of the model | In the question |
|---|---|
| Measure | A business verb: compare, rank, measure, assess, identify, explain, monitor, evaluate, trace |
| Dimension | A business noun: company, fund, security, adviser, industry, date |
| Declared relationship | The only way two subjects are connected |

## 1. Understand the request

Settle how many questions, for which audience or decision, on which subject, how complex, with named entities or generic
wording, and in what form. Ask only what the conversation does not already answer, all in one short message, at most: how many,
for which business area or audience, and real names or generic. Ask nothing the model itself can answer.

## 2. Read the live semantic model

Take its current definition: purpose; subjects and their measures and dimensions, dates included; how each measure may be added
up; relationships and keys; synonyms; verified questions and worked queries; instructions, required filters, units, rules
against counting twice, joins not allowed and performance limits. The model's own instructions win over any description.

## 3. Map it to the business

Give each usable measure its verbs, each dimension its noun, each relationship the two things it safely connects, and each
verified question its business aim, not just its wording. Combine subjects only where a decision needs both.

## 4. Write more than asked, keep the strongest

Every kept question:

- needs at least two subjects, joined by a declared relationship; a third or more only when each adds necessary meaning;
- serves a decision someone would act on. A check of the data itself ("how many are missing a value") is data quality work;
- says the measure, population, period, currency and how many answers are wanted;
- can be answered with what the model holds, with no calculation or definition it does not support;
- uses a real name or value only when the model or the service gives it;
- differs in substance from the verified questions and those already asked;
- reads naturally aloud.

## 5. Check each one, privately

| Check | The question passes when |
|---|---|
| Business value | It passes [the usefulness test](#is-the-question-worth-asking) |
| Semantic support | The model supports every measure, noun, filter, time idea and calculation asked for |
| Connection | A declared relationship path joins every subject it needs, with no forbidden join, direct or indirect |
| Execution safety | Grain, adding up, double counting, dates, required filters, units and balances follow the model's instructions |
| Originality | Its business aim differs in substance from every verified question and every question already written |
| One reading | No clause can be taken to limit either who is counted or what is measured, and no earlier condition reads as "in every period" |

Wording that has been read two ways:

| Wording | Second reading | Write instead |
|---|---|---|
| "for the first time this year, of those that reported one in an earlier year" | first compared with that earlier year alone | the history test and the population in two sentences |
| "those that made a loss, in each year" | a loss in every year | "for each year, those with a loss that year" |
| "as a foreign company" | by where it is incorporated | the business fact meant: how it registered |
| "reports, whether or not they list holdings" | notices count as reports | the report named for what it is |

Replace a question that fails one. Wording that sounds plausible proves nothing: write the query for its expected answer, run
it as the reader, and keep the question only when it returns a sensible result inside the service's time limit.

## Is the question worth asking

Run this on every question, new or already declared, before anything else about it. Write one line:
**who asks, what they decide, and what they do differently for a high answer than for a low one.** No line, no question.

Then ask **why does it matter?**, ask it again of that answer, and go on until it ends at money, a risk or a choice someone
makes. A chain that ends at "it is interesting" or "good to know" is a cut. Write the chain for a kept question too: a
question is never kept by default.

**Does the answer lead somewhere?** A kept question also passes one of these:

- **Trend:** it reads two or more periods, so the answer can show what is rising, falling or turning.
- **Story:** it sets groups side by side, or a part against its whole, so the answer can surprise and raise the next question
  ([data-storytelling](../data-storytelling/SKILL.md)).

One date and one list of names does neither: rework it, usually by asking how the list or the figure changed since an earlier period.

| Verdict | When |
|---|---|
| Keep | The line is written, and the answer names what to act on (which company, fund or adviser) or shows a change that calls for action |
| Rework | The subject matters but the answer only describes a crowd: a count, a median, a share |
| Cut | The same action follows whatever the answer is, or it checks the data itself |

- A figure about a crowd is useful as a **benchmark** only when the question also says what is compared with it: a named
  company, fund or adviser, or an earlier period.
- Hard to compute is not useful to know.
- Judge the value, not the result: never cut a declared question because the service answers it wrongly. Report each cut with
  its line, and let the operator decide before a graded set changes, since its count is the target.

## Size of a set, and stretch questions

- A graded set holds 150 to 200 questions (operator). Cutting never takes it below: rewrite instead.
- Add a few **stretch questions**: one big question across several subjects whose answer would change what someone believes
  ("how few service firms would have to fail to touch half of all private fund assets?"). Each still passes the tests above.
  Keep them a set apart, outside the accuracy target, and say what could stop each: a link too thin, a what-if assumption.

## 6. Check originality by business aim

Compare each candidate with the verified questions by: the decision it serves, its main measure, its main dimensions, which
entities it covers, its time comparison, its relationship path, and its ranking, grouping or exception logic.

It is a duplicate when the business aim and the shape of the analysis are substantially the same, even with other wording,
names or dates. One more attribute, another sort order or another number of rows makes nothing new. Keep a new combination only
when it brings a different decision, comparison, relationship path or outcome.

## 7. Write the final questions

In friendly business language, each question:

- begins with a clear analytical verb;
- names the business subjects naturally;
- states the comparison, time frame, scenario, ranking or exception it needs to be complete;
- gives the context the decision needs;
- stands on its own.

Leave out: query, table, column or join words ("group by", "deduplicate", "primary key", "relationship path"); instructions on
how to compute; abbreviations nobody explained; long lists of output fields that nothing needs; vague asks such as "show
insights" or "analyze the data".

| A data word | What the person says |
|---|---|
| A table, column or schema name | The thing it holds: "revenue", "holdings report" |
| "has a series identifier" | "each fund series once, leaving out funds that are not set up as a series" |
| A form code | "quarterly holdings report", "leave out amended reports" |
| "one row for each date" | "show each date separately" |
| An identifier | The thing's name |

## 8. Return only the format asked for

By default, a numbered list of the questions. Asked for questions only, give at most one short framing line and no notes on
checking.

Asked whether a question already exists, answer **exact duplicate**, **near duplicate** or **original**, with a short reason in
business words. Asked how a question was checked, give a short list: what the model supports, the subjects involved, whether
their relationships hold, and originality.

To declare questions with their expected answers and grade them, follow
[the platform's grading procedure](../auto-ontology-product-query/SKILL.md#grade-it-on-declared-questions).

## Quality rules

- Depth over number, and as few clarifying questions as possible.
- Use the live model, never what you remember of it.
- Never invent a measure, dimension, relationship, name, value or calculation.
- Never add a relationship only to reach two subjects.
- Never show a sensitive value or a restricted dimension, and respect each reader's access. A real name or value goes in chat
  only, never in a committed file.
- Ask the service for a question's answer only when the answer is wanted.
- Show a query only when asked for it, after the questions are accepted. Give conclusions, never private reasoning.

## When no good question can be made

1. Say briefly what blocks it: a missing relationship, too few measures, a definition you cannot read, or a verified question
   that already asks it.
2. Ask one clarification, or offer another business area the model supports.
3. Never lower the bar for answerable or original without saying so.

Replace an unsupported idea only when the person's aim stays the same; otherwise say the limit and ask one question. Claude asks it through the built-in AskUserQuestion tool.

## Done

Every returned question is business-focused and friendly, original in its aim, meaningfully about more than one subject,
supported by the live model, connected through declared relationships, in line with the model's instructions, short enough for a
business reader, and free of query or implementation words.
