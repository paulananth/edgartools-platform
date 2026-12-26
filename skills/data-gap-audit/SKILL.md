---
name: data-gap-audit
description: Finds missing or doubtful data across every loaded table by asking AutoOntology questions made from the rules, checks each answer on the store, traces the cause and writes one ticket per cause. Use when asked what data is missing, whether a load left gaps, or to find and ticket data issues. A failed or stuck load is production-support.
---

# Data gap audit

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value. Every step here reads; a fix is its ticket's work.

A **gap** is a count lower than the rules say it should be. The questions are made from the rules, so a new table, parent, link or source is audited as soon as it is declared.

## 1. Measure and ask

The audit assumes no machine, address or login; each is given to it:

- `DATA_URL`: a read-only login to the data store ([connection setup](../data-platform/CONNECTIONS.md)).
- `--captures`, once for each place captures are held, a folder or `s3://bucket/prefix` ([where retained files are](../data-operations/SKILL.md#where-retained-files-are)). Naming every place is what shows a delivery one of them lacks.
- `--ask` with AutoOntology's address, and `AUTO_ONTOLOGY_TOKEN` ([auto-ontology](../auto-ontology/SKILL.md) makes it).

From a checkout with the rules assembled:

```sh
PYTHONPATH=. uv run python <this skill's folder>/scripts/data_gaps.py --captures <place> --captures <place> --ask <address> > <private folder>/gaps.json
```

| Kind | The rule it comes from |
|---|---|
| `empty table`, `empty columns` | Each silver spec's table and columns |
| `missing detail` | Each declared parent and child, on the join the data bears out; a detail the source makes optional is rightly absent for some parents |
| `no master` | Each Gold link with its declared share: a value no single master holds, none or more than one; `within_declared_share` is a gap the rules already allow |
| `date after it was recorded` | Each fact's business and recorded time |
| `input no load takes` | Each source's `inputs.yaml` against the load jobs |
| `no captured folder`, `folder not in every place` | Each source's `inputs.yaml` |
| `period not captured`: a due period a place lacks, with the ticket that holds it | The `coverage` of each captured family (`capture.yaml`), the reading a load stops on |

A check that timed out is [tuned](../performance-tuning/SKILL.md) and measured before the report. `not measured` names a question the store refused, or a declared join no one column bears out, with why: the count is unknown, not zero. Silver is read in the schema `--schema` gives, every other layer in its schema of the same name. An answer agrees when one of its numbers is the rows missing or their share in percent, never the rows right: a check of numbers, not of meaning, so a number that matches by chance agrees too.

Run it without `--ask` first: it is the quick measure, and shows how many questions `--ask` will put, since it asks only about gaps the rules do not allow. `differs` is itself a finding: read the SQL it kept. Either AutoOntology reads the data wrongly ([semantic-views](../semantic-views/SKILL.md) owns its instructions), or the question allows two meanings. A link through a trading venue is measured by Gold's own link test.

## 2. Ask what the rules cannot

A table can be whole by every rule and still hold a sample. For each business domain AutoOntology holds, ask these, and compute each answer on the store yourself before believing it:

- **Population:** how many things does the widest list name, and how many of them have rows here? Compare a list of filings with the parts read from them, or a list of companies with their figures.
- **Entity types:** which entity types, types or codes do the rules declare that no row here has? A whole entity type is missing when no load reads the file that holds it.
- **Trend:** how many per period? A period far below its neighbours is a question, not yet a gap: check it against the source's declared coverage and its captured folders.
- **Recency:** what is the newest date in each table? One table behind the others may be published less often, or was left out of a load: its source's cadence and last run say which.
- **Reasons:** where a value is absent and a reason is stored, which reasons lead, and does the leading one describe the data or our reading of it?
- **Range:** what are the earliest and latest dates, and do any lie outside what the column can mean?
- **Identity:** of the masters holding records of several sources, which hold records under different names? Read the names, not
  only a count: a master can hold another entity's records and every count of missing data stays right. A difference of script or
  word order needs a person; say the number as a floor.

Done when every domain has an answer to each, or the reason it does not apply.

## 3. Find the cause

Group the gaps by cause first: one uncaptured source shows up as missing detail, missing masters and a failing link at once. For each group, find the first step that drops the data, in order:

| The data is | Cause | Owner of the fix |
|---|---|---|
| In no captured folder | Never captured | [data-onboarding](../data-onboarding/LOAD.md); a provider request needs the operator's word |
| Captured in a place the load did not read | Not offered | [data-operations](../data-operations/SKILL.md) |
| In the load's documents and not in the store | Refused, set aside or misread | Read the stored reason; [refining-rules](../refining-rules/SKILL.md), or [mdm-engineering](../mdm-engineering/SKILL.md) for an engine fault |
| In the store as the source filed it, and wrong | The source's own error | [data-quality](../data-quality/SKILL.md): a check that flags it, never an edit |
| Rightly absent | Not a gap | Say why; [data-quality](../data-quality/SKILL.md) or the link's declared share records it |

That names each gap's cause. Then ask why that step could lose the data unseen, by the [five whys](../root-cause-analysis/SKILL.md), until one answer covers the groups: the first ticket is for that one, since the others return without it.

Prove the step by a count on each side of it. A cause you could not prove is written as a hypothesis, with the check that would settle it.

## 4. One ticket per cause

Search the issue tracker for the table, the source and the cause before writing: an open ticket gains the new count, and a resolved one that came back is named in the new ticket. Each ticket holds:

1. **What is missing**, in business words, with the count, the total, the store and the time it was read.
2. **The question asked**, and whether AutoOntology agreed.
3. **The cause** with its proof, or the hypothesis and its check: never captured, a loader fault, a rule, or the source's own error.
4. **A checklist:** the fix, the [quality check](../data-quality/SKILL.md#hard-stops) that catches it on every load, what needs the operator's word, and the same question giving the expected count.

Counts only, never a value from the data. Report the tickets in order of what a business answer loses.

## Completion

Every gap in `gaps.json` and every domain question is in a ticket, or is named as allowed by the rules with the reason. After a fix, the audit runs again and the gap is gone.

## Handshake

Takes the declared views from [semantic-views](../semantic-views/SKILL.md) and a running AutoOntology from [auto-ontology](../auto-ontology/SKILL.md); hands each cause to its owner by ticket. The table of who owns what is [OWNERSHIP.md](../data-platform/OWNERSHIP.md).
