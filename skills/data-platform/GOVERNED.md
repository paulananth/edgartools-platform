# From a captured source to a Governed Dataset: what each phase supplies

Work lean: check each step against [the seven wastes](SKILL.md#the-seven-wastes) and drop what adds no value.

A Governed Dataset (`CONTEXT.md`) holds five things. Each has one system of record in the repository rules or in the
load's evidence. The inventory, derived from the rules and versioned by the rules digest, feeds every destination (a
catalog, a semantic layer, a renderer) through one adapter each ([the adapter contract](../data-catalog/references/PORTABILITY.md#what-a-destination-adapter-does)).
A destination never authors a definition.

| Part | Phase that supplies it | System of record | Supplied today? |
|---|---|---|---|
| Business description: definition, grain, domain, glossary term | [Data Profiling](../data-profiling/SKILL.md) proposes from the data; [Data Onboarding](../data-onboarding/SKILL.md) writes the definitions in the silver spec and the Dataset Contract; [Data Catalog](../data-catalog/SKILL.md) owns the glossary and the domain; [Refining Rules](../refining-rules/SKILL.md) changes them | the silver spec and the Dataset Contract; the catalog products file for the domain | yes |
| Owner | the rules: an `owner` team at the top of the source's `source.yaml` | the catalog's owner of the source's and silver schemas, read back | **no.** A source with no entry shows no owner |
| Sensitivity label on each field | Profiling proposes (none, personal, sensitive personal); Onboarding writes it; the steward decides | the silver spec | yes |
| Lineage from the source | Onboarding, through the source and target declarations | the source and pipeline rules | yes |
| Quality rules | Profiling proposes each rule with its failing-row count; [Data Quality](../data-quality/SKILL.md) chooses the checks ([from a profile](../data-quality/GENERATE.md)); Onboarding applies them | `dq_checks:` in `quality.yaml` for mastered records and source contracts, and in the silver spec for silver tables | partly: some parts have none |
| Quality results | the load, in its land and merge steps; the publish after the load posts them ([Data Operations](../data-operations/SKILL.md)) | the Bookkeeping receipts | **no.** The publish is a step to run, and a rule with no result does not fail any proof |
| Certified | the rules: a `certified` entry at the top of the source's `source.yaml` (approver, date, approval words, the silver tables) | the `governance.Certified` tag on those tables, read back | **no.** The Gold or Silver store mark is a different field and stays |

**A table AutoOntology reads must state a DQ Check, or a review of its profile** (`dq_review`: the day it was profiled, its rows, `findings: 0` and the steward's words; operator, 2026-12-16: a table whose profile found no defect states a review, with no expiry, and AutoOntology or a skill starts the next profile) (operator, 2026-12-14: "Anything table exposed to auto ontology must have a test"; "Hold the tested ones, list the rest"): the exposure manifest counts the `dq_checks` each table's requirement spec states, AutoOntology's connection holds only the tables with one, and its configure report lists the tables it left out (`left_out`); a manifest with no tested table is refused. **Only a Certified dataset reaches the semantic layer.** The exposure list (`destination/authorised_data_sharing.yaml`) stays
the ceiling on what may leave the stores. A failing rule on a Certified dataset is reported after each load; a steward
withdraws certification by changing the rules file, and the semantic layer's reads stop.

**Definitions are written once, in the rules.** A semantic layer that writes its own descriptions with a model keeps them
as proposals until the inventory's definition replaces them. A change to a definition goes through Refining Rules and
reaches every destination from the inventory.
