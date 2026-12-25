# Skills: which one to open

Each skill's own description says when it applies; this page shows how they fit
together. Start at **data-platform** when the task is data work and you do not
yet know which step you are on.

Who owns what, what each takes in and gives out, and how skills hand off (the SIPOC of a load and its regular touch points) is
[OWNERSHIP.md](data-platform/OWNERSHIP.md); a test holds it.

Install every skill for Claude, Codex and Grok from this checkout with
`bash skills/link.sh`, or name the skills to link. An installed command line
copies them instead: `bezalel skill install`. On Windows, `skills\install.ps1` installs the
prerequisites, the command line and the skills in one run.

**A skill hardcodes nothing** (operator, 2026-12-23): it names no table, schema, list or count. Its text points at the
file or command that holds the name, and its scripts call the platform for what they read. A check
(`data-platform/scripts/names_in_skills.py`) finds, on one line:
- a declared table with an underscore in its name, alone or with its schema; a view, or a table whose name is also a
  column, only with its schema;
- three or more, then at most one word, then schemas, stores, databases, line items or code sets;
- a source's dotted name, outside an ark's own skills.

A store's name (mdm, silver) and a provider's (GLEIF) are business words. Lists, other counts and anything else the
check does not find are for the review to catch.

## Lifecycle role map

Role names organize existing skills; they do not add authority. Follow each skill's trigger and handoff. Start at [data-platform](data-platform/SKILL.md) when the platform phase is unclear. This repository's exact store boundaries override generic Medallion labels: captured files are Bronze; MDM owns masters; RDM owns code sets; Silver holds source facts; consumers use the configured mirror and, when required, Gold transformations. See [aws-snowflake-operations](aws-snowflake-operations/SKILL.md).

The source order is capture, profile, model, approved configuration, then MDM/Silver load. Raw data is not loaded into MDM for discovery. The CDO role adds no new approval path; existing operators and skill owners retain their decisions.

### Stages 1–2: ingestion, storage, cleaning and modeling

**Data Architect — design and discovery**
- [data-platform](data-platform/SKILL.md) routes architecture, readiness and the next step.
- [universal-codes](universal-codes/SKILL.md) brings a universal code or standard (a country, a currency, a telephone calling code) in as a published RDM code set that rules read by pin.
- [data-profiling](data-profiling/SKILL.md) measures captured structure and can add portable NER mention evidence from local text; it does not resolve identities.
- [data-modeling](data-modeling/SKILL.md) decides approved domains, classes, master entity types, reference code sets and hierarchies, entity resolution and identity, relationships and time.
- [data-governance](data-governance/SKILL.md) and [data-catalog](data-catalog/SKILL.md) govern definitions, lineage and catalog meaning.
- [mdm-data-publication](mdm-data-publication/SKILL.md) selects and verifies exact governed MDM outputs for operational and analytical consumers, while keeping hub and reference-data administration internals private.

**Data Engineer — engineering and production**
- Source configuration and checks: [data-onboarding](data-onboarding/SKILL.md) for a new feed or part; [refining-rules](refining-rules/SKILL.md) for a measured revision to an existing part; [data-quality](data-quality/SKILL.md) for check meaning, measured defects and dispositions; [exercise-rules](exercise-rules/SKILL.md) to show that each rule does what it says.
- Runtime and stores: [mdm-engineering](mdm-engineering/SKILL.md), [sql-writer](sql-writer/SKILL.md), [bookkeeping](bookkeeping/SKILL.md), [change-journal](change-journal/SKILL.md), [data-operations](data-operations/SKILL.md), [pipeline-orchestration](pipeline-orchestration/SKILL.md), [database-monitoring](database-monitoring/SKILL.md), [production-support](production-support/SKILL.md), [performance-tuning](performance-tuning/SKILL.md), [database-administration](database-administration/SKILL.md), [aws-snowflake-operations](aws-snowflake-operations/SKILL.md), [access-audit](access-audit/SKILL.md), [openmetadata](openmetadata/SKILL.md) and [openmetadata-deploy](openmetadata-deploy/SKILL.md) and [load-monitoring](load-monitoring/SKILL.md) and [testing](testing/SKILL.md).

### Stage 3: BI and consumption

**Data Analyst — discovery and business questions**
- [data-availability](data-availability/SKILL.md) says whether MDM, RDM or Silver holds the data someone asks about.
- [data-gap-audit](data-gap-audit/SKILL.md) finds missing or doubtful data by asking AutoOntology questions made from the rules, and tickets each cause.
- [auto-ontology-product-query](auto-ontology-product-query/SKILL.md) answers any question about the data by asking AutoOntology, and grades it.
- [data-storytelling](data-storytelling/SKILL.md) turns findings into a story that leads a reader to a decision.
- No general analyst workflow skill is maintained here.
- [business-question-designer](business-question-designer/SKILL.md) creates checked business questions from a semantic model.
- [question-boundary-testing](question-boundary-testing/SKILL.md) tests that ambiguous and unsupported questions are asked back or refused.
- [context-audit](context-audit/SKILL.md) holds the rules for building a question service's context, and audits it: one fact, one copy.
- [answer-accuracy](answer-accuracy/SKILL.md) raises the share of questions answered correctly, cause by cause.
- [root-cause-analysis](root-cause-analysis/SKILL.md) finds why something failed or surprised, from evidence, before it is fixed.

**BI Developer — production reporting**
- [mdm-data-publication](mdm-data-publication/SKILL.md), [semantic-views](semantic-views/SKILL.md), [auto-ontology](auto-ontology/SKILL.md) and [aws-snowflake-operations](aws-snowflake-operations/SKILL.md) cover governed product exposure, scoped semantic/query and Snowflake/dbt work; [data-catalog](data-catalog/SKILL.md) and [openmetadata](openmetadata/SKILL.md) cover catalog publication and readback. No generic dashboard-builder skill is maintained in this repository.

### Stage 4: advanced analytics and AI

**Data Scientist — exploratory and predictive modeling**
- [data-scientist](data-scientist/SKILL.md) teaches general exploration and prediction concepts; platform NER belongs to Data Profiling, not this stage.

**AI/ML Engineer — production AI**
- [model-gateway](model-gateway/SKILL.md) serves ChatGPT-plan, OpenAI and Anthropic models to AutoOntology's model roles, and its embedding model on this machine.
- No end-to-end production ML/AI skill is maintained in this repository; production NER deployment is not covered. Semantic and query skills are not model-training, RAG or agent-deployment workflows.

### Domain and teaching routes

- A domain's own rules are skills in its ark, `arks/<name>/skills/`; `link.sh` links them beside these.
- [agent-progress-visuals](agent-progress-visuals/SKILL.md) designs clear, evidence-backed, accessible progress feedback for AI-agent activity.
- [data-engineering-fundamentals](data-engineering-fundamentals/SKILL.md) teaches general concepts; platform rules stay with their owner skills.
- [adaptive-profiling](adaptive-profiling/SKILL.md) chooses how deeply to profile and when to stop; data science, data engineering and data profiling call it.
- [agent-progress](agent-progress/SKILL.md) reports verified milestones and results in the current conversation for any workflow.

The role map is an entry point, not a substitute for a skill's own boundaries.

## What a skill holds

- The rule and the method, written for any reader. A ticket number, a pull
  request number, the date of a ruling or a run, and one run's counts or
  timings belong in the ticket. A limit the engine enforces is a rule and stays.
- A `SKILL.md` under 500 lines. A section only some tasks need moves whole to
  a sibling file, and its heading stays with one line saying when to read it:
  `python3 scripts/dev/move_skill_section.py`.
- A source, entity type or identifier is named only under a heading that contains
  "Examples", except in the skills whose purpose is one domain or deployment.
- A new skill is a folder with a `SKILL.md`. Add its route under the lifecycle role map or Domain and teaching routes above, and a row in [OWNERSHIP.md](data-platform/OWNERSHIP.md): the ownership test fails for any skill without one.
