---
name: auto-ontology-product-query
description: Answers any question about the data (companies, funds, holdings, insiders, offerings, families) by asking AutoOntology, and grades it on declared questions. Use whenever a question needs a figure, a list or a comparison from the platform's data, or when creating a product-scoped query experience or question set.
---

# AutoOntology product query interface

## Ask it a question

Every question about the data goes to AutoOntology, whoever asks it. From a checkout, with `AUTO_ONTOLOGY_URL` set:

```sh
PYTHONPATH=. uv run --extra mdm python <this skill's folder>/scripts/ask_questions.py --ask "<question>" [--ask "<another>"]
```

1. **Ask a whole question.** Name the measure, the population, the period and the currency, and how many rows are wanted: "Which ten
   companies ... in fiscal year ...". Put independent questions in one command; it asks them side by side.
2. **Read the query before the answer.** Check that its filters, period, joins and grain are the question's. A figure whose query asks
   something else is not an answer: ask again with the missing word.
3. **Report the answer with what it rests on**: the figure, the period, and what the data lacks. The script masks a CUSIP; never show one from elsewhere.
4. **When it is not answered or its query is wrong**, say so, then answer from the store as the read-only login, name that as the
   source, and fix the cause: a view, a definition or a join in [semantic-views](../semantic-views/SKILL.md), or a declared question here.
   "Not answered" with a 429 in AutoOntology's log is a usage limit of its model: wait, or ask later.

SQL written by hand checks an answer or replaces a failed one; it never comes first.

**The person sees every question and answer** (operator, 2026-12-23: "i need to see the question and output in the chat"). The repo's
hook `scripts/show_answers.py` shows what `--ask` printed; run it in the foreground, unpiped, so there is something to show.
Where no hook runs, put the question, the answer and its rows in your reply. A graded run saves its answers to its folder:
report each question with its verdict when it ends.

Whenever you ask on someone's behalf, a timing or a test included, show them each question with its answer.

## Interface contract

Use AutoOntology's existing Chat UI and read-only MCP tools; this skill does not create a new web UI, CLI, or query service. The product list and table membership come from the side-effect-free `bezalel rules catalog plan`, not live OpenMetadata state or manually copied names. OpenMetadata remains the Rules-derived catalog. Read [AutoOntology setup](../auto-ontology/SKILL.md), [data catalog](../data-catalog/SKILL.md), and NVIDIA's [query skill](https://github.com/NVIDIA/auto-ontology/blob/main/skills/nvidia-ontology-query/SKILL.md) first.

Each business fact has one authority: MDM owns mastered identities and relationships, RDM owns approved code sets, Silver owns transaction facts, and repository Rules/`CONTEXT.md` own definitions and processing policy. AutoOntology is a derived query layer. Do not write source data, rules, or OpenMetadata from this workflow.

## Assemble product scope

1. Ask which configured data product(s), user audience, and business questions are in scope. If the user said “all”, use all products in the Rules plan. Resolve names against the plan; never invent product IDs or table names. Claude asks which products, audience and questions through the built-in AskUserQuestion tool.
2. For each selected `products[]` entry, treat `tables` as the product's asset list and `inputs` as its declared input ports. They are distinct associations. Preserve both roles in the scope record; deduplicate a physical table that belongs to multiple products, but keep every product membership.
3. Map each logical table to its configured MDM, RDM, or Silver database/schema/table. Do not infer a store by string splitting or connect raw source/capture tables merely because they appear as product inputs; include those only with separate authorization.
4. AutoOntology Chat/MCP has no documented `data_product_id` query filter. A product name in a prompt is context, not an access-control boundary. If product-level confidentiality is required, enforce it through database credentials and proven source-table allowlists (or a separately approved isolated deployment); if the selected release cannot prove the scope, use invented data and stop before connecting real stores.
5. For multiple products, qualify cross-product questions separately. Require an approved relationship or join path and matching grain; do not join on similar names or let an inferred relationship become business truth.

## Define and qualify questions

For every requested question, capture the product scope, business concept, measure, population, grain, time basis, filters, dimensions, allowed relationship path, and expected answer shape. Resolve definitions from Rules/`CONTEXT.md` and approved store contracts. Treat missing definitions, ambiguous measures, or unsupported joins as questions for the user, not guesses.

Use the selected release's setup and management skills for source connections and semantic edits. Require separate SELECT-only MDM/RDM/Silver credentials, inspect the release's sampling/embedding behavior, and obtain approval before external model inference. The local `auto-ontology` setup skill records the table-scope limitation; do not use production data until the exact release proves the required boundaries.

With invented or specifically approved test data, qualify each product and each cross-product path:

1. MCP `check_readiness` confirms a compiled layer and live source connection.
2. `search_terms` and `check_answerable` establish that the requested concepts are represented.
3. `ask_question` returns the answer, SQL, and rows. Inspect query intent, joins, filters, grain, `row_count`, and `truncated` before presenting the answer.
4. Include one unsupported question and require an explicit gap/refusal. A successful request is not proof that the result is correct.

## Grade it on declared questions

The questions AutoOntology must answer are declared in `destination/ontology/questions.<ark>.yaml`, each with the view it tests and
the SQL whose rows are the right answer, computed from the store at run time. A question that names a subject takes it from the store
with `pick`, so no record value is written down; `says` lists words of which the answer must hold one (what its data lacks, or why a
`declines` question has no answer); a refusal that says in the usual ways that the data holds none is right without them.
Write each question by [business-question-designer](../business-question-designer/SKILL.md). Grade a running AutoOntology with
`scripts/ask_questions.py --out <private folder>` (`AUTO_ONTOLOGY_URL`, the saved token, and the reader login sourced), before and after
a change to the semantic views, and report the two counts side by side. A row's figures must be in the query's order, and so must its names, so two swapped are wrong; a query names each figure's subject in a column or by its place. A count must be exact; a measure may be rounded, to two places and two digits or more. An expected query counts a thing by its master, never
by an identifier that one master can hold several of. A question that asks which things rank highest expects their names, not the
figures alone, or wrong names grade right. Read an expected query's rows before it grades anything:
`scripts/ask_questions.py --expected [--only "<words>"]` prints them and asks nothing. The verdicts:

| Verdict | Meaning |
|---|---|
| right | Each expected row is one of the answer's rows, read from the same columns in every row (an empty figure in its place), it holds no other, and it says what its data lacks |
| wrong | A row differs, is lacking or is extra; or a declining question was given a value |
| silent on coverage | The rows are right and the answer does not say the data is partial |
| no answer | A question the data can answer got no query, or a declining one gave no reason: AutoOntology gives the same words when its model fails (its log shows a 429 at a usage limit) as when it finds nothing, so it grades nothing |

**Declare a question that can be graded.** A wrong verdict is as often the question's fault as the model's:

- **One reading.** Name the unit ("in percent"), the sign (ask for "the net income" of a loss, not "the loss"), what a ranking is
  by, the first and last period of a run of years, and what a missing value does ("of those that reported both in all three years").
- **One row for each thing.** Say "each fund once, from its latest filed report" where a report can be amended or filed twice, and
  write the SQL so: an amendment holds its fund again at the same date.
- **Read the right rows as a person in that business would** before declaring them. A total a small company cannot have, or a
  margin near zero at a large one, is wrong data: trace it to its filing first, since a question is never graded on a wrong figure.
- **Each date means what its column holds**: read the column's lowest and highest beside a neighbouring date before naming it in a question. A
  period can be the quarter a report was filed in, not the one it covers.
- **No tie at the cut-off, and an answer in seconds:** run the SQL with one row more, and rewrite it when it is slow.

Keep a run fair, and trace and fix each miss, by [answer-accuracy](../answer-accuracy/SKILL.md). `--missed <the run's
answers file>` asks the misses, and any question worded since, alone: move `REASONING` to the larger model only for those left.

## See the runs

Every graded run, declared or probe, is its own dated file under the private folder, so keep one folder for all of them.
`scripts/question_dashboard.py <private folder> [--auto-env <AutoOntology's .env>]` makes one page of the business questions'
runs, `dashboard.html` in that folder: each run's verdicts, and each question with its answer, the expected rows, its query, times and
cost. It leaves out probe runs. Grade with
`--dashboard <that folder>` to watch a run live: the page is rebuilt after each answer and reloads itself while any question waits.
Run it again with `--auto-env` for the costs. The page holds data: open it on this machine and never publish or commit it. A question has a price only when it was
asked alone, so grade with `--at-once 1` when the cost matters.

## Enrich the context with probe questions

Declared questions grade what matters; probe questions find where AutoOntology's context is thin, by the hundred, from names
alone. `scripts/ask_questions.py --out <private folder> --probe [--start N] [--limit N] [--skip <words>]` makes them at run time
from the tables of the stores it is given (`--stores`), never written down: a table's rows, each column's empty rows and its
different values, the rows a foreign key finds no parent for. With `--joins` they ask about the data model instead: each one-column join of
the [semantic views](../semantic-views/SKILL.md) the data bears out, from both sides (a child with no parent, a parent with no child),
whether or not the store declares a key. The right answer is the same question's SQL run as the reader,
read again once when it differs, since a load may be writing. Each answer keeps its query's own time on the store. A question
quotes a column's name: a column named `row` or `position` reads as a plain word otherwise.
In a text column, empty text is empty as much as no value is: a key that counts only missing values marks a right answer wrong
and hides a column filled with empty text.

1. **Probe only the context layer.** Ask about what AutoOntology should hold ([the context layer is reality](../auto-ontology/SKILL.md#source-scope-and-repeatable-sync));
   leave out, with `--skip`, a table a running load writes.
2. **Simple first, in batches.** The first questions are each table's rows, a table at a time; a batch of 50 covers 50 tables.
   Grade a batch, read every miss and its query, fix the cause, ask the same batch again (`--start` with the same number), and
   report the two counts side by side before the next batch.
3. **A miss names the gap; the fix goes where the context lives:** a wrong table means its description or name does not say
   what it holds (its definition, in AutoOntology); a wrong filter or join means an instruction or a worked query
   ([semantic-views](../semantic-views/SKILL.md)); an engine table chosen means it should not be in the context layer at all.
   One fix for a pattern, never one per question.
4. **Then performance:** pass the answer files to the physical design audit
   ([performance-tuning](../performance-tuning/SKILL.md#find-missing-indexes-and-wrong-column-types)).

"No answer" with no 429 in AutoOntology's log is a question its model could not place: ask it once more before reading it as a gap.

**A data problem is not a failure of accuracy** (operator: "data issue is not a failure"). A miss counts apart from the score
only when a named fault in the store makes the expected rows themselves wrong or unreliable, shown by the figures and filed as
a ticket; a model that chose wrong filters, joins or words on sound data failed. Report both: right of all, and right of those
with sound data.

## Publish the interface

Hand users the AutoOntology Chat/MCP entry point, supported product names, example business questions, and validated limitations. MCP signs in each caller and is read-only; use the current handshake/tool list. Keep connection management, semantic edits, model import, and compilation reset out of ordinary query access. Model import defaults to replacement and compilation reset is destructive; use neither as an automatic product sync.

Completion: every selected product resolves to Rules-defined assets and inputs; source scope is enforced or explicitly limited to test data; all supported questions pass SQL/row review; unsupported questions remain unanswerable; and no MDM, RDM, Silver, Rules, or OpenMetadata authority was changed.
