# Make source-onboarding skills effective

Type: map
Status: open
Labels: wayfinder:map

## Destination

Improve the listed source-onboarding and conditional qualification skills through six outcomes: one responsibility, consistent shared rules, a short executable entrypoint, resumable progress, generic behavioral verification and measured effectiveness. Completion means each applicable phase has evidence of a clearer, reliable handoff and measured task outcomes.

## Notes

The operator requested six improvement tickets per skill. The scope covers **20 skills and 120 improvement tickets**, plus separate capability gaps. It follows the repository's [local Markdown tracker](../../docs/agents/issue-tracker.md); child ticket statuses, not this count, define the frontier.

Execution override: the operator explicitly requested the six improvement steps as tickets. These are implementation and investigation tasks, not a request to resolve the whole map now. Resolve one ticket per session, on its own fresh branch and PR. Creating this map does not authorize source activation, provider acquisition, access changes or deployment.

Consult the invoked Wayfinder skill, [CLAUDE.md](../../CLAUDE.md), the [skills index](../../skills/README.md), and the child ticket's own skill at execution time. Installed and repository skill copies have already shown different content; identify the actual entrypoint being exercised before judging effectiveness.

### Scope

| Skill | Priority | Depends on skills | When it participates |
| --- | --- | --- | --- |
| [data-platform](../../skills/data-platform/SKILL.md) | P0 | None | Every source: route the work and discover configured connections. |
| [data-profiling](../../skills/data-profiling/SKILL.md) | P0 | [data-platform](../../skills/data-platform/SKILL.md) | Every new captured dataset; compare mode only when an approved delivery changes. |
| [data-modeling](../../skills/data-modeling/SKILL.md) | P0 | [data-profiling](../../skills/data-profiling/SKILL.md) | Every new part whose class, identity, relationship or destination needs mapping. |
| [data-onboarding](../../skills/data-onboarding/SKILL.md) | P0 | [data-modeling](../../skills/data-modeling/SKILL.md), [data-quality](../../skills/data-quality/SKILL.md) | Every new source or new kind; live-source revisions route to refining-rules. |
| [data-quality](../../skills/data-quality/SKILL.md) | P0 | [data-profiling](../../skills/data-profiling/SKILL.md), [data-modeling](../../skills/data-modeling/SKILL.md) | Every source with field constraints, defects or downstream quality obligations. |
| [refining-rules](../../skills/refining-rules/SKILL.md) | P2 | [data-onboarding](../../skills/data-onboarding/SKILL.md), [data-quality](../../skills/data-quality/SKILL.md) | Conditional: the proposed onboarding work changes an existing source or matching policy. |
| [mdm-engineering](../../skills/mdm-engineering/SKILL.md) | P2 | [data-modeling](../../skills/data-modeling/SKILL.md) | Conditional: choose mastering proof or investigate a demonstrated engine or storage gap; configuration remains the default. |
| [bookkeeping](../../skills/bookkeeping/SKILL.md) | P1 | [data-onboarding](../../skills/data-onboarding/SKILL.md) | Every source's declared execution targets; honor the target's configured grain. |
| [change-journal](../../skills/change-journal/SKILL.md) | P1 | [bookkeeping](../../skills/bookkeeping/SKILL.md) | Every source whose processing or publication produces journal events and delivery receipts. |
| [data-operations](../../skills/data-operations/SKILL.md) | P1 | [data-onboarding](../../skills/data-onboarding/SKILL.md), [bookkeeping](../../skills/bookkeeping/SKILL.md), [change-journal](../../skills/change-journal/SKILL.md) | Every local source qualification and operational load; hosted actions require applicable authorization. |
| [data-governance](../../skills/data-governance/SKILL.md) | P1 | [data-modeling](../../skills/data-modeling/SKILL.md) | Every source's governed outputs and lineage claims. |
| [data-catalog](../../skills/data-catalog/SKILL.md) | P1 | [data-governance](../../skills/data-governance/SKILL.md), [data-onboarding](../../skills/data-onboarding/SKILL.md), [data-quality](../../skills/data-quality/SKILL.md) | Every source's business metadata and steward-facing publication. |
| [openmetadata](../../skills/openmetadata/SKILL.md) | P2 | [data-catalog](../../skills/data-catalog/SKILL.md) | Conditional: OpenMetadata is the configured catalog destination. |
| [access-audit](../../skills/access-audit/SKILL.md) | P1 | [data-platform](../../skills/data-platform/SKILL.md) | Review the skill or access changes being finalized; run only applicable read-only platform checks. |
| [pipeline-orchestration](../../skills/pipeline-orchestration/SKILL.md) | P3 | [data-operations](../../skills/data-operations/SKILL.md), [bookkeeping](../../skills/bookkeeping/SKILL.md), [change-journal](../../skills/change-journal/SKILL.md) | Conditional: onboarding includes a recurring timer, dependency sequence or start/stop deployment. |
| [aws-snowflake-operations](../../skills/aws-snowflake-operations/SKILL.md) | P3 | [data-operations](../../skills/data-operations/SKILL.md), [access-audit](../../skills/access-audit/SKILL.md) | Conditional: onboarding touches AWS, Snowflake, hosted connections, images or deployment. |
| [database-administration](../../skills/database-administration/SKILL.md) | P2 | [data-governance](../../skills/data-governance/SKILL.md), [access-audit](../../skills/access-audit/SKILL.md) | Conditional: a store change needs a standards, security, recovery or maintenance decision. |
| [universal-codes](../../skills/universal-codes/SKILL.md) | P2 | [data-modeling](../../skills/data-modeling/SKILL.md), [data-quality](../../skills/data-quality/SKILL.md) | Conditional: a rule needs an authority-maintained code set or a different published pin. |
| [data-gap-audit](../../skills/data-gap-audit/SKILL.md) | P2 | [data-quality](../../skills/data-quality/SKILL.md), [data-operations](../../skills/data-operations/SKILL.md) | Conditional: a loaded target needs a read-only completeness audit and an owner for each verified or suspected cause. |
| [model-gateway](../../skills/model-gateway/SKILL.md) | P3 | [access-audit](../../skills/access-audit/SKILL.md) | Conditional: an approved AutoOntology qualification depends on a model role or embedding path. |

Conditional skills receive the same six improvement tickets, but an individual source uses them only when the applicability condition holds. This prevents a local onboarding from requiring deployment or scheduling solely to finish a checklist.

### Six outcomes

1. Define one responsibility: establish ownership, inputs, outputs and handoffs.
2. Reconcile shared rules: resolve duplicate or contradictory instructions against the authoritative policy, preserving operator decisions.
3. Make the entrypoint executable: keep required actions and stop conditions close; route optional detail to discoverable references.
4. Make progress resumable: reuse one common onboarding record with artifact, version and invalidation evidence.
5. Specify generic verification: reuse configured engines and shared harnesses, with source-provided invented fixtures and observable expected outcomes.
6. Measure effectiveness: compare representative task outcomes with a baseline, including repeated work, questions, failures and elapsed time.

### Priority and dependency policy

- **P0 — source-building foundation:** data-platform, data-profiling, data-modeling, data-quality and data-onboarding. Establish reusable evidence and a configured source first.
- **P1 — operational and governed completion:** bookkeeping, change-journal, data-operations, data-governance, data-catalog and access-audit. These are required completion concerns where applicable, not optional polish.
- **P2 — conditional specialist paths:** refining-rules, mdm-engineering, openmetadata, database-administration, universal-codes and data-gap-audit. Promote an applicable ticket when it blocks the selected source.
- **P3 — recurring, hosted and model-service expansion:** pipeline-orchestration, aws-snowflake-operations and model-gateway. Promote them when the selected source explicitly requires the capability; this rank does not make an applicable safety or access check optional.

Among open, unblocked, unclaimed tickets, take the highest priority first (P0 before P1 before P2 before P3), then the lowest ticket number. Dependencies always override priority; a promoted downstream ticket brings its unresolved prerequisites with it. Rank is backlog urgency, not runtime source sequence or permission.

Each ticket depends on its preceding step, the matching data-platform step and the matching step of the upstream skills in the table. For example, the onboarding entrypoint waits for the modeling and quality entrypoints; it does not wait for all six upstream improvements to finish. The first frontier remains the ownership ticket for data-platform. Independent unblocked branches can advance separately.

The table describes dependencies between **improvement tracks**, not a literal operational command sequence. Quality checks consume mapped fields during real onboarding; the table's quality-to-onboarding edge makes the quality skill contract clear before the onboarding skill integrates it. Change Journal remains independent even though its improvement examples consume Bookkeeping's producer evidence. Hosted work consumes data-operations' local qualification guidance, not a completed hosted load. Access audit remains a cross-cutting finalization gate for applicable changes and is not postponed until P3.

`Priority:`, `Skill dependencies:` and `Blocked by:` in the child files record urgency, upstream ownership and concrete blockers respectively. The child blockers are authoritative; do not infer readiness from priority or maintain another open-ticket list.

No scenario or test code is approved by creating these tickets. Proposed Given–When–Then scenarios must receive the operator's required approval before implementation. Local checks remain bounded and affected-only; CI runs the full suite. Longer user journeys and failure transitions take priority over trivial or repeated tests.

### Existing work to preserve

- [The data-onboarding skill is split behind pointers](../rebuild-priorities/issues/215-split-the-data-onboarding-skill.md) already records a completed split. Review the current entrypoint and installed copy before proposing more moves.
- [Move the business-meaning passages out of the openmetadata skill](../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md) already owns specific catalog responsibility moves. Consume that work or link the overlap; do not implement it twice.
- The private-fund onboarding and its pending local proof remain in their existing worktree and ticket. This map does not claim that source is onboarded.

## Decisions so far

- [universal-codes: Define one responsibility](issues/106-universal-codes-responsibility.md): Resolve an authority's standard to one published set and pin; source modeling and consuming rules keep their own owners.
- [universal-codes: Reconcile shared rules](issues/107-universal-codes-consistent-rules.md): Keep provider permission, RDM publication, configuration and Rules activation as separate decisions.
- [data-platform: Define one responsibility](issues/01-data-platform-responsibility.md): Data Platform owns the next-phase decision, shared source-readiness acceptance, and connection discovery/setup. Downstream procedures stay with their owning skill. PR #1956, merged 2026-11-20 17:07 ET.
- [data-platform: Reconcile shared rules](issues/02-data-platform-consistent-rules.md): a rule list names each rule's home and grants no permission. The findings-approval conflict is carried by tickets 08 and 20. PR #1966, merged 2026-11-20 17:46 ET.
- [data-profiling: Define one responsibility](issues/07-data-profiling-responsibility.md): profiling owns measurement and the evidence files. Decisions made from them belong to their named owners. PR #1969, merged 2026-11-20 18:02 ET.
- [access-audit: Define one responsibility](issues/79-access-audit-responsibility.md): the auditor owns the grade and the re-run. The fix belongs to the platform's operations skill. PR #1968, merged 2026-11-20 18:08 ET.
- [access-audit: Make progress resumable](issues/82-access-audit-resume.md): Reuse matching in-window evidence from the shared record; the operations owner remediates and Access Audit performs the pending read-only recheck.
- [access-audit: Specify generic verification](issues/83-access-audit-generic-verification.md): The disposable PostgreSQL audit distinguishes `PASS`, unavailable evidence (`NOT_TESTED`) and excess privilege (`FAIL`) without changing the audited state.
- [access-audit: Measure effectiveness](issues/84-access-audit-effectiveness.md): Revised guidance corrected two coverage omissions and one unsupported PASS across three matched cases. No live audit duration was measured.
- [data-profiling: Resume a source's work](issues/10-data-profiling-resume.md): reuse only matching source, profiler, settings and artifact identities; record the first unfinished action in the shared source log. PR #1986, merged 2026-11-21 06:51 ET.
- [data-modeling: Decide one part](issues/15-data-modeling-entrypoint.md): make one model decision from approved findings, then hand configuration to its owner. PR #1985, merged 2026-11-20 20:04 ET.
- [data-modeling: Make progress resumable](issues/16-data-modeling-resume.md): keep part decisions and supporting findings in the shared source log; reuse only matching evidence, reopen affected downstream handoffs, and block missing approvals. PR #2027.
- [mdm-engineering: Define one responsibility](issues/37-mdm-engineering-responsibility.md): MDM Engineering owns reusable merge, storage, adapter and migration behavior. PR #1981, merged 2026-11-20 19:44 ET.
- [mdm-engineering: Reconcile shared rules](issues/38-mdm-engineering-consistent-rules.md): shared rules name their authoritative home; MDM Engineering keeps engine qualification and proof. PR #1987, merged 2026-11-21 06:57 ET.
- [mdm-engineering: Make progress resumable](issues/40-mdm-engineering-resume.md): Keep matching proof per branch, reopen only changed inputs or store-bound evidence, and hand off the first unchecked action without treating a retained PR as Rules registration.
- [mdm-engineering: Specify generic verification](issues/41-mdm-engineering-generic-verification.md): Disposable PostgreSQL kept conflicting masters separate, deferred the link until its target existed, and verified an atomic retry with no change on replay.
- [mdm-engineering: Measure effectiveness](issues/42-mdm-engineering-effectiveness.md): Revised passed all controls in three matched packets versus one at baseline and removed one redundant proof proposal; live proof duration was not measured.
- [data-governance: Define one responsibility](issues/61-data-governance-responsibility.md): Governance owns the evidence-backed neutral lineage path; catalog meaning and destination mechanics stay with their owners. PR #1982, merged 2026-11-20 19:49 ET.
- [data-governance: Reconcile shared rules](issues/62-data-governance-consistent-rules.md): unsupported lineage edges and missing evidence remain explicit gaps, not claims. PR #1988, merged 2026-11-21 07:02 ET.
- [data-platform: Specify generic verification](issues/05-data-platform-generic-verification.md): the three approved scenarios revealed no executable generic route; the capability gap is tracked separately and no behavior is claimed. PR #1983, merged 2026-11-21 07:33 ET.

- [data-profiling: Make the entrypoint executable](issues/09-data-profiling-entrypoint.md): the repository skill now has a supported profiling entrypoint; its implementation and evidence are captured in [Ticket 09: add the data-profiling entrypoint](https://github.com/paulananth/edgartools-platform/pull/1980).
- [Capability gap: the profiler reads some numbers through floating point](issues/gap-data-profiling-exact-numbers.md): exact decimal scale and long integer identifiers now survive through the generic reader; invented regression tests and the affected checks pass, in [fix(data-profiling): preserve exact numeric values](https://github.com/paulananth/edgartools-platform/pull/2015).
- [Capability gap: the data-platform route is not executable](issues/gap-data-platform-route.md): Added a source-neutral route command over configuration and retained resume evidence; conflicting change signals stop for operator clarification.
- [data-quality: Reconcile shared rules](issues/26-data-quality-consistent-rules.md): Shared approval and access gates stay with their authoritative owners; Data Quality owns check/fix meaning, measured counts and row dispositions.
- [data-quality: Make the entrypoint executable](issues/27-data-quality-entrypoint.md): A concise Start here route covers new/live MDM checks, silver specs, audits, supported commands, owners and stops.
- [data-profiling: Measure effectiveness](issues/12-data-profiling-effectiveness.md): The revised CLI improved exact inference and protected approved findings; the matched comparison does not isolate skill wording.
- [data-modeling: Specify generic verification](issues/17-data-modeling-generic-verification.md): Invented fixtures proved shared identity, ambiguous-name review, lookup-only separation, stated relationship periods and Silver fact ownership.
- [data-modeling: Measure effectiveness](issues/18-data-modeling-effectiveness.md): Revised guidance prompted fewer unsupported assumptions and proposed remaps, but final handoffs tied and the timing bar was missed.
- [data-modeling: Distinguish Silver source keys from resolved master IDs](issues/97-data-modeling-silver-link.md): Source-key facts store the key; readers resolve the master ID through `silver.master_binding`.
- [data-quality: Make progress resumable](issues/28-data-quality-resume.md): Shared source logs resume draft TestGen checks and reuse measurements only when the rule and corpus evidence matches.
- [data-quality: Specify generic verification](issues/29-data-quality-generic-verification.md): One configured check accounts for valid, flagged and identity-deferred rows and preserves the admitted evidence on replay.
- [data-quality: Measure effectiveness](issues/30-data-quality-effectiveness.md): Both pinned workflows account for all records and preserve admitted evidence; both re-evaluate the check on lost-report replay.
- [Decide when a lost-report replay can reuse MDM quality evidence](issues/gap-mdm-quality-replay-repeats-evaluation.md): Keep recomputing without authenticated evidence of the whole original unit; any future reuse still needs fresh MDM readback and admission under the live attempt.
- [data-onboarding: Define one responsibility](issues/19-data-onboarding-responsibility.md): Data Onboarding owns source configuration (readers, Dataset Contracts, quality mappings, target declarations, Silver specs, steward artifacts); every neighbouring decision has one named owner and handoff in the skill's owner table. PR #2395.
- [data-onboarding: Reconcile shared rules](issues/20-data-onboarding-consistent-rules.md): Provider requests need permission per request, secrets are read from configuration and never shown, listing a matching rule is the operator's switch-on, and onboarding is reported complete on its handoff, with "run on AWS" only after Data Operations records the readback. The operator ruled that a Mapping Document's agreement is recorded as given once reviewed (ask again only for a new kind or a matching-rule switch-on) and that "onboarded" does not require the first hosted load. PR #2507.
- [data-onboarding: Make the entrypoint executable](issues/21-data-onboarding-entrypoint.md): Five stages route approved inputs to checked source configuration, registration and the Data Operations handoff; optional guides open only for the applicable phase or target.
- [data-onboarding: Make progress resumable](issues/22-data-onboarding-resume.md): Resume each part from its first unchecked or reopened action in the shared log. Reuse matching evidence, reopen only dependent work, and route execution setup to Bookkeeping and local proof to Data Operations.
- [data-onboarding: Specify generic verification](issues/23-data-onboarding-generic-verification.md): Verify actual configured loads with exact stored keys and links, prove zero-work replay separately, and distinguish a staged resume from worker recovery.
- [data-onboarding: Measure effectiveness](issues/24-data-onboarding-effectiveness.md): The revised guidance corrected the interrupted workbook handoff; both arms completed the multi-part handoff. Time to verified configuration was not measured.
- [bookkeeping: Define one responsibility](issues/43-bookkeeping-responsibility.md): Bookkeeping owns execution configuration and control evidence; workers verify effects, Change Journal owns durable receipts, and Data Operations drives and recovers loads at the configured grain.
- [bookkeeping: Reconcile shared rules](issues/44-bookkeeping-consistent-rules.md): Execution evidence does not grant permission to run, acquire, deploy or switch on rules. Completion and recovery evidence follow the configured grain.
- [change-journal: Define one responsibility](issues/49-change-journal-responsibility.md): The Journal verifies exact receipts and processed-file matches; loaders compute processing identity, producers recover committed intent, and Operations reports run completion separately.
- [bookkeeping: Make the entrypoint executable](issues/45-bookkeeping-entrypoint.md): Resolve the declared target, worker profiles and frozen inputs first; verify and recover at its grain, then hand the run evidence to Data Operations.
- [data-governance: Make progress resumable](issues/64-data-governance-resume.md): Resume the governed graph from the shared source log. Compare configured lineage, verified execution and native readback separately; reopen only claims and handoffs that used changed evidence.
- [data-governance: Specify generic verification](issues/65-data-governance-generic-verification.md): Native readback matched 17 governed edges without plumbing; retained failure and recovery evidence verified the run outcomes separately from the graph.
- [data-governance: Measure effectiveness](issues/66-data-governance-effectiveness.md): Revised guidance improved lineage decisions and identified both evidence owners, but missed full lineage correctness; no pair qualified for the timing guardrail.
- [data-catalog: Define one responsibility](issues/67-data-catalog-responsibility.md): Data Catalog owns the business publication contract; the destination owns native mapping, publication and readback. Ownership metadata confirmed the boundary.
- [data-catalog: Reconcile shared rules](issues/68-data-catalog-consistent-rules.md): Reuse matching proof, keep unverified dimensions open, and never treat a plan, proof, merge or readback as authorization to publish, reset or switch on.
- [data-catalog: Make the entrypoint executable](issues/69-data-catalog-entrypoint.md): Define expected metadata from approved inputs, compare the scoped inventory with the offline plan, and pass gaps and confirmation criteria to the destination owner.
- [data-catalog: Make progress resumable](issues/70-data-catalog-resume.md): Resume from the shared log, reconcile a sent scope without resending, and reopen only evidence that used changed business inputs or destination mappings.
- [data-catalog: Specify generic verification](issues/71-data-catalog-generic-verification.md): Native reads confirmed two memberships, the relationship glossary annotation, the linked quality definition and two directed outputs; a wrong expected failure action failed the comparison.
- [data-catalog: Measure effectiveness](issues/72-data-catalog-effectiveness.md): Both revisions met all four outcome bars in three matched cases; no correctness gain or end-to-end speedup was measured.
- [openmetadata: Define one responsibility](issues/73-openmetadata-responsibility.md): OpenMetadata owns native mapping and readback of its authorized scope; Data Catalog judges semantic completeness and Data Operations owns execution.
- [openmetadata: Reconcile shared rules](issues/74-openmetadata-consistent-rules.md): Readback grants no write authority; initialization, policy changes and publication need their own scope, with separate outcomes for metadata, run status and results.
- [openmetadata: Make the entrypoint executable](issues/75-openmetadata-entrypoint.md): Plan offline, bind the intended instance, reconcile only authorized scope, and hand each confirmed or unchecked family back to its owner.
- [openmetadata: Make progress resumable](issues/76-openmetadata-resume.md): Resume from the shared record, read back the attempted publication family before any retry, and reopen only evidence whose inputs changed.
- [bookkeeping: Make progress resumable](issues/46-bookkeeping-resume.md): Match the frozen run and keep its verified work; the source log records the next owning action, while checkpoints and receipts stay with their owners.
- [bookkeeping: Specify generic verification](issues/47-bookkeeping-generic-verification.md): A failed destination check stopped the run; retry reused its extract and finished without duplicate effects. An omitted result exposed a [check coverage gap](issues/gap-bookkeeping-run-check-coverage.md).
- [bookkeeping: Measure effectiveness](issues/48-bookkeeping-effectiveness.md): Explicit check coverage improved the stopped-run handoff; both missing-check routes missed Bookkeeping. Neither pair qualified for a response-time comparison.
- [change-journal: Reconcile shared rules](issues/50-change-journal-consistent-rules.md): The producer retries only authorized committed intent. Exact receipts prove delivery, not permission, worker-check coverage or producer completion.
- [change-journal: Make the entrypoint executable](issues/51-change-journal-entrypoint.md): Match the original event and destination, choose bounded inspection or exact receipt verification, and hand recovery only to the owner of committed intent.
- [change-journal: Make progress resumable](issues/52-change-journal-resume.md): Use the source log's references to match expected events and receipts, resume committed pending delivery, and reopen only file matches whose inputs changed.
- [change-journal: Specify generic verification](issues/53-change-journal-generic-verification.md): Exact retries kept the original receipt, a changed processing identity selected new work, and unit-grain delivery recovery acknowledged committed intent without rerunning source work.
- [change-journal: Measure effectiveness](issues/54-change-journal-effectiveness.md): The revised answer added the Data Operations handoff after delivery recovery; exact retry and file-selection decisions tied. No live reconciliation speedup was measured.
- [data-operations: Define one responsibility](issues/55-data-operations-responsibility.md): Data Operations owns readiness, supported execution and recovery, and independent stored-result reconciliation. Control, receipts, and catalog publication stay with their owners.
- [data-operations: Reconcile shared rules](issues/56-data-operations-consistent-rules.md): Carry only the authorized load scope, distinguish local proof from hosted use, and reconcile stored outcomes and delivery before reporting completion.
- [data-operations: Make the entrypoint executable](issues/57-data-operations-entrypoint.md): Separate source wiring from live readiness, use the authorized load path, and hand off reconciled store and Journal evidence or a named blocker.
- [data-operations: Make progress resumable](issues/58-data-operations-resume.md): Resume the first unchecked operation from the shared log; a new store generation reopens destination proof even if the address and run label are unchanged.
- [data-operations: Specify generic verification](issues/59-data-operations-generic-verification.md): A bounded configured load verified first-load outcomes, zero-work replay with a store-generation control, missing-receipt refusal and recovery of the same frozen run.
- [data-operations: Measure effectiveness](issues/60-data-operations-effectiveness.md): Revised guidance closed the replay and recovery evidence gaps in four matched cases; one of two comparable pairs missed the response-time guardrail, and end-to-end load time was not measured.
- [pipeline-orchestration: Define one responsibility](issues/85-pipeline-orchestration-responsibility.md): Orchestration owns dispatch policy and verified dependency gates, not execution or recovery; the timer stays disabled until its exact switch-on is authorized.
- [pipeline-orchestration: Reconcile shared rules](issues/86-pipeline-orchestration-consistent-rules.md): Keep local proof, hosted authorization, timer switch-on and verified run completion separate; rollback goes to the platform owner with exact scope.
- [pipeline-orchestration: Make the entrypoint executable](issues/87-pipeline-orchestration-entrypoint.md): Compute and review dependency order offline, then hand off a disabled plan with explicit lifecycle evidence and rollback scope.
- [pipeline-orchestration: Make progress resumable](issues/88-pipeline-orchestration-resume.md): Read back uncertain deployment and timer state before retrying; reuse matching proof and preserve frozen runs when dispatch inputs change.
- [refining-rules: Define one responsibility](issues/31-refining-rules-responsibility.md): Version measured revisions to configured parts and retain prior proof; route new parts to Data Onboarding and unchanged deliveries to Data Operations.
- [refining-rules: Reconcile shared rules](issues/32-refining-rules-consistent-rules.md): Keep provider access, exact-version switch-on and local proof separate from workbook review; hand the checked revision and pinned evidence to Data Operations.
- [refining-rules: Make the entrypoint executable](issues/33-refining-rules-entrypoint.md): Route one configured part from pinned evidence through a scoped Rules and workbook check to Data Operations' exact-version proof.
- [refining-rules: Make progress resumable](issues/34-refining-rules-resume.md): Keep baseline and candidate proof separate in the shared source log; reopen the first affected action and route unchanged checked work to its next owner.
- [refining-rules: Specify generic verification](issues/35-refining-rules-generic-verification.md): One pinned capture proved the mapping and quality delta, issued-identifier review on a miss, and zero-work replay of both candidates on their original stores.
- [refining-rules: Measure effectiveness](issues/36-refining-rules-effectiveness.md): Both guidance revisions met the four decision bars; revised responses missed the timing guardrail on two of three matched cases. Live execution and rollback were not measured.

## Not yet specified

- Exact numerical effectiveness targets, after each skill's baseline is measured.
- Capability gaps that generic verification exposes; each becomes a separate implementation ticket only when demonstrated.
- Additional domain or catalog adapters if a concrete source requires them.

## Out of scope

- Running tests or resolving child tickets as part of charting the list.
- Changing source rules, running data loads or completing the separate private-fund onboarding.
- Domain-specific overlays such as security-master and company-financials without a source requirement.
- Building or rolling out AutoOntology, Gold, dashboards or consumer products. The data-gap-audit and model-gateway tracks cover only their scoped qualification and handoffs; they do not authorize provider calls, account changes, deployment, or live data reads.
- General software design and SQL implementation skills unless an actual capability gap requires separate code work.
- Production-support and database-monitoring incident workflows unless onboarding encounters such an incident.

## Priority and dependency update

- [x] Add a priority and upstream skill dependencies to all 96 tickets and the 16-skill scope table (2026-11-20 06:48 ET).
- [x] Verify all priorities and 308 dependency edges; 564 links resolve, no cycles or priority inversions, and the documentation genericity check passes 144 tests (2026-11-20 06:48 ET).
- [x] Learning → skill: none; this update orders planned improvements without changing an operating skill (2026-11-20 06:48 ET).

## Charting record

- [x] Create six individually scoped tickets for each of the 16 skills, with applicability, dependencies and acceptance evidence; verified 96 open children (2026-11-20 06:44 ET).
- [x] Verify ticket counts, references, checklist structure and an acyclic dependency graph; 401 links resolve and the initial frontier contains one ticket (2026-11-20 06:44 ET).
- [x] Run the documentation-only genericity check; 144 passed (2026-11-20 06:44 ET).
- [x] Learning → skill: none; this session charts existing improvement proposals and does not validate a new operating practice (2026-11-20 06:44 ET).
