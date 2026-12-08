# data-onboarding: Reconcile shared rules

Type: task
Status: resolved
Priority: P0
Blocked by: 02, 14, 19, 26
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-onboarding](../../../skills/data-onboarding/SKILL.md)
Step: 2 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Every new source or new kind; live-source revisions route to refining-rules.

## Question

Which local instructions conflict with or duplicate the repository's authoritative rules, and what should this skill reference?

## Scope and evidence

Audit approval, activation, provider access, secrets, configuration-only work, local proof, test-scenario approval and completion wording against current CLAUDE.md and explicit operator instructions. Keep source-phase details here and shared rules at their existing authoritative home. Record genuine unresolved decisions; do not fabricate operator approval.

Apply the shared rule disposition from the data-platform ticket to this skill's inputs and outputs: checked source configuration, target registration, quality configuration, Mapping Documents and a handoff record.

Start from skills/data-onboarding/SKILL.md: Modes in order, The files are the rules, metadata, check and load; MAP.md and TARGETS.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

The prior split is recorded in [The data-onboarding skill is split behind pointers](../../rebuild-priorities/issues/215-split-the-data-onboarding-skill.md); inspect current references before repeating it.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-modeling: Reconcile shared rules](./14-data-modeling-consistent-rules.md); [data-onboarding: Define one responsibility](./19-data-onboarding-responsibility.md); [data-quality: Reconcile shared rules](./26-data-quality-consistent-rules.md)

Priority rationale: A complete configured source is the primary deliverable.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Inventory each duplicated or conflicting instruction with its authoritative source and proposed disposition; verified by reading `CLAUDE.md`, `CONTEXT.md`, the Data Platform, Data Profiling, Data Modeling and Data Quality rule dispositions and every file of `skills/data-onboarding/`, recorded under [Inventory](#inventory). (2026-12-08 06:58 ET)
- [x] Align the local phase with the shared rule decision while preserving explicit operator boundaries; verified by document review of the diff to `SKILL.md`, `MAP.md`, `LOAD.md`, `TARGETS.md` and `HANDOFF.md` against the inventory, and by the skill checks under [Validation](#validation). (2026-12-08 06:58 ET)
- [x] Trace a routine path and a blocked path; confirm no new approval, provider access or switch-on authority was inferred; document traces under [Traces](#traces). No source operation was run. (2026-12-08 06:58 ET)
- [x] Open decisions B and C below are carried to the operator; decision A is already ruled (tickets 08 and 14) and the text follows it. (2026-12-08 06:58 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. Published as [PR #2507](https://github.com/paulananth/edgartools-platform/pull/2507) (`codex/onboarding-consistent-rules`), with the skill checks under [Validation](#validation) run before the push; its merge waits on all CI checks. (2026-12-08 06:59 ET)
- [x] Learning → skill: a skill that restates a shared rule says where the rule lives and what it does not authorize, and states completion only as far as the evidence reaches; recorded in [Data Onboarding hard stops](../../../skills/data-onboarding/SKILL.md#hard-stops) and [Operational handoff](../../../skills/data-onboarding/HANDOFF.md). (2026-12-08 06:58 ET)

## Answer

Data Onboarding's hard stops now name where each shared rule lives and grant no permission. Its provider, secret,
approval, switch-on and completion wording follows `CLAUDE.md`, `CONTEXT.md` and the operator's ruling on decision A:

- a provider request (site, API or documentation) needs the operator's permission for that request, not a ruling out;
- a secret is read from configuration and never shown;
- approval of findings and of a designed key is the operator's exact words;
- listing a matching rule under `automatic_rules` is the operator's switch-on;
- onboarding is complete on its handoff and CI, and a source is reported as run on AWS only once Data Operations
  records that readback.

Provenance: `origin/main` was `16e200af3` (ticket 19 closed in PR #2505). Prerequisite tickets 02, 14, 19 and 26 are
resolved there. The installed `~/.agents/skills/data-onboarding` is a symlink to the main checkout's folder, and its
`SKILL.md` is byte-identical to `origin/main`'s (499 lines); the repository copy is the one changed.

## Inventory

Authority order: explicit operator instruction, then `CLAUDE.md`, then `CONTEXT.md` definitions, then the owning
skill (ticket 02).

| # | Local instruction | Authoritative source | Finding | Disposition |
|---|---|---|---|---|
| 1 | Hard stops: "a provider the operator has ruled out"; Examples "A provider ruled out"; MAP research "When the provider is ruled out" | `CLAUDE.md` "Commits, PRs and secrets": no request to a provider (site, API or documentation) without permission for that request; Data Platform hard stops | Conflict: "ruled out" allowed any provider not listed; `discover` already asked for permission, so the skill disagreed with itself; MAP listed provider documentation as routine reading | Rewritten as permission per request in all three places; the repo's own files are the default source |
| 2 | Hard stops: "Read, print or paste a secret" | `CLAUDE.md`: read secrets from environment variables, never print, the operator sets a missing one; `CONNECTIONS.md` | Conflict: "never read" contradicts reading from configuration | "Print or paste"; read from configuration; the operator sets a missing one in their own terminal |
| 3 | `discover`: "Its questions and its approval are the operator's, one at a time" | `CLAUDE.md` "Do not ask for approval"; ticket 08's ruling (decision A): findings and designed keys keep explicit approval | Conflict, now ruled | Findings and designed keys: the operator's exact words (`approve`), cited to the data-profiling hard stops |
| 4 | Hard stops list: no statement of what the list is | Ticket 02's disposition (a rule list names each rule's home and grants no permission) | Gap | One sentence: rows 1 to 3 restate `CLAUDE.md`; the rest are this skill's; no permission is granted |
| 5 | `LOAD.md`: "Listed is on" (an `automatic_rules` entry makes a matching rule act alone) | `CONTEXT.md` "Rule Activation Approval"; Data Platform hard stops (switch-on is the operator's) | Gap: the instruction could read as leave to list a rule | Listing is the operator's switch-on, given only when asked; never for them |
| 6 | `LOAD.md`: "then load it into the shared store" | The data-onboarding ownership table: Data Operations owns loads; data-operations `OPERATIONALIZE.md` accepts the initial load as handoff evidence | Conflict on owner | Onboarding proves on a disposable store; Data Operations loads into the shared store after the handoff |
| 7 | `LOAD.md`: "`rules deploy`, below" | Data Platform `SKILL.md` "Master" (the deploy step; the loader login cannot add to the policy table) | Dangling reference: no later section | Points to Data Platform "Master" |
| 8 | `LOAD.md` Live acquisition restated the provider rule without a home | `CLAUDE.md` | Duplicate | Cited to `CLAUDE.md`; wording kept |
| 9 | `HANDOFF.md`: "Onboarding completes when [the first AWS load's] evidence, full-tree CI and this handoff are complete" vs `SKILL.md`: complete on the initial local capture-load, repeat check, CI and handoff | `CLAUDE.md` "Task checklists" and "Stay close to reality" (report only what was verified); the map's note that onboarding does not require deployment solely to finish a checklist; hosted actions need their own authorization | Conflict inside the skill; implied authority to run on AWS | Complete on handoff and CI; the first AWS load runs once authorized; until its readback exists the source is "onboarded locally", never "run on AWS". Whether "onboarded" should require it is decision C |
| 10 | `TARGETS.md`: "`append` is retired" | `CLAUDE.md` "Say what is, never what was" | History wording | "`append` is not used: it refuses a changed row" |
| 11 | Configuration only; edit no code while onboarding | data-onboarding hard stop (home); Data Platform Mode 6 | Consistent | No change |
| 12 | Never write a data value to a public repo; one question at a time; guess no identifier; invent no command | `CLAUDE.md` public-repository rule and "Talking with the operator"; Data Platform hard stops name this table as their home | Consistent | No change |
| 13 | Local proof: disposable store, `stop` the container after, shared store only for the loader | `CLAUDE.md` "Shared local data" | Consistent | No change |
| 14 | Test-scenario approval | The map's execution note: proposed scenarios need approval | The skill holds no scenario rule; it names tests to update (`tests/unit/test_entity_types.py`, pinned digests), not new scenarios | No change; no scenario or test code added |
| 15 | MAP: `verification` filled in when the operator approves the contract on its proving corpus | `CONTEXT.md` "Rule Activation Approval" | Consistent: identity-affecting contract approval is the operator's | No change |
| 16 | `metadata` step 2: "repeat until they agree it. Only an agreed mapping goes on to load"; `quality`: decide each `on_fail` with the operator | `CLAUDE.md` "Do not ask for approval"; decision A covers findings, designed keys and code-set versions only | Unresolved: mapping agreement is a routine approval the ruling does not name | Text left as is; decision B |
| 17 | `REFERENCE.md` `cross_references` "Decided, not built (one kind first)" | `CLAUDE.md` "Stay close to reality" | Status claim without evidence; not a rule conflict | Not changed; belongs to the entrypoint ticket's reference review |
| 18 | `skills/mdm-engineering/REFINING-RULES.md` repeats the "ruled out" provider row and example | `CLAUDE.md` | Same conflict outside this skill | Not edited here; for the refining-rules and MDM Engineering rule tickets |

## Open decisions

- **A. Findings and designed-key approval: ruled** (tickets 08 and 14): explicit approval remains; each new relationship-type or capacity code-set version needs exact operator words. This skill's text now says so.
- **B. Mapping agreement and quality dispositions.** `metadata` step 2 holds the load until the stewards and the operator "agree" the Mapping Document, and `quality` decides each `on_fail` and fix with the operator. `CLAUDE.md` says do not ask for approval and record it as given, stopping only for a switch-on or a new kind of decision. Is the Mapping Document agreement a routine approval to record as given, or does it keep the operator's explicit words? The text is unchanged until the operator rules. Recommendation: record the agreement as given when the operator or steward has reviewed the workbook, and keep an explicit ask for a new kind or a matching rule.
- **C. What "onboarded" requires.** The text now reports completion on the handoff and CI and keeps "run on AWS" a separate, evidenced state. Should "onboarded" require the first hosted load? Recommendation: no; the first hosted load needs its own authorization (hosted actions and `aws-snowflake-operations`), and a local onboarding should not depend on it.

## Traces

These are readings of the current text, not runs.

- **Routine path:** a new feed arrives with approved findings (the operator's exact words recorded). The skill reads the repo and captured files, writes configuration on its branch, checks it with `rules check`, proves it on a disposable store, and hands over per `HANDOFF.md`. It requests nothing from the provider, prints no credential, lists no rule under `automatic_rules`, loads nothing into the shared store itself, and reports "onboarded locally".
- **Blocked path:** the research step wants the provider's field definitions. With no permission for that request the skill uses the existing contract, `docs/specs/` and published code sets, and asks the operator once, with its recommendation, for that one request. It never infers permission from the provider not being listed, and it neither approves findings nor lists a matching rule on the operator's behalf.

## Validation

- `uv run --no-project --with pytest -- pytest -q -p no:cacheprovider tests/unit/test_profiling_genericity.py tests/unit/test_skills_cite_no_ticket.py tests/unit/test_guides_name_existing_paths.py`: **198 passed** (wording, genericity, the 500-line limit on `SKILL.md`, guide paths).
- `tests/unit/test_skill_bundle_portability.py` and `tests/unit/test_skill_ownership.py`, with the AWS environment stubbed: **5 passed**.
- A script resolved every `#anchor` link in `skills/data-onboarding/*.md`; none is broken. `git diff --check` is clean.
- These check wording and links, not agent behaviour; no routing, load or approval was exercised.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
