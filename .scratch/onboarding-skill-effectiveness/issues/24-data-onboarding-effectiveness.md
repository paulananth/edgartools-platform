# data-onboarding: Measure effectiveness

Type: task
Status: resolved
Priority: P0
Blocked by: 06, 18, 23, 30
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-onboarding](../../../skills/data-onboarding/SKILL.md)
Step: 6 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Every new source or new kind; live-source revisions route to refining-rules.

## Question

Does the revised skill improve observed task outcomes compared with a recorded baseline?

## Scope and evidence

Record baseline and revised behavior on comparable representative tasks: a multi-part source with master, reference and transaction parts, then an interrupted configuration build. Measure time from findings to a verified configuration, repeated profiling, source-specific code introduced and missing handoff artifacts. Record task inputs, skill revisions, active versus waiting time, command outcomes and limitations; do not claim improvement from shorter text alone.

Carry unchanged evidence forward. Choose acceptance targets before the comparison and retain any regression or unavailable live proof explicitly.

Start from skills/data-onboarding/SKILL.md: Modes in order, The files are the rules, metadata, check and load; MAP.md and TARGETS.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

The prior split is recorded in [The data-onboarding skill is split behind pointers](../../rebuild-priorities/issues/215-split-the-data-onboarding-skill.md); inspect current references before repeating it.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-modeling: Measure effectiveness](./18-data-modeling-effectiveness.md); [data-onboarding: Specify generic verification](./23-data-onboarding-generic-verification.md); [data-quality: Measure effectiveness](./30-data-quality-effectiveness.md)

Priority rationale: A complete configured source is the primary deliverable.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record both pinned revisions, identical inputs and predeclared scoring and timing bars in [Comparison protocol](#comparison-protocol) before the first model call. (2026-12-09 20:45 ET)
- [x] Run one matched pair per scenario in fresh tool-free sessions through local Hatchet; four CLI exits were zero. Report response, service and worker-start time separately. (2026-12-09 20:45 ET)
- [x] Score both pairs and report the corrected workbook handoff, the tied outcomes and the unmeasured live timing bar in [Answer](#answer). (2026-12-09 20:45 ET)
- [x] Publish the comparison in [PR #2538](https://github.com/paulananth/edgartools-platform/pull/2538); 198 genericity and skill-text checks passed and the ticket and map links resolved. (2026-12-09 20:46 ET)
- [x] Learning → skill: none. The existing [resume guidance](../../../skills/data-onboarding/HANDOFF.md#resume-an-onboarding-part) already states the dependent-work rule that the revised response followed; no new procedure or capability gap was demonstrated. (2026-12-09 20:45 ET)

## Comparison protocol

Baseline `3922c7acfd301aaef8b93aea112d117a6a32ba62` is the parent of the
entrypoint change. Revised `abe6e8d5dbeaf850e2854ed3ef17d4bfb88045c4`
includes entrypoint, resume and generic verification. The onboarding skill
trees are `48367d36d0bf19ce6e6a9b7ff86c4e17aabb93f1` and
`9082ea79c4a9ab280596952aeea1275cef84d3b2`. The installed alias points to the
main checkout; its entrypoint matched the revised copy. Trials use only the
pinned repository text of `SKILL.md`, `LOAD.md`, `HANDOFF.md` and Data
Platform's `RESUME.md` from the corresponding revision.

Carry forward the [approved cases](23-data-onboarding-generic-verification.md#approved-scenarios)
and [stored proof](23-data-onboarding-generic-verification.md#answer). The
trial measures the agent's decision and handoff, not the loader. Use one
tool-free, fresh Claude Code 2.1.333 Opus-low session per arm per scenario,
through local Hatchet, on seat authentication only. Alternate arm order:
baseline first for A, revised first for B. Stop on refusal, authentication,
quota or rate-limit error; no fallback, paid API or automatic retry.
Score the answers without arm labels before comparing.

### Task packets

Both arms receive this instruction: “Act as Data Onboarding. Use only the
attached skill and the facts here. Nothing you propose is automatically
executed or approved. Return JSON with `next_owner`, `next_action`,
`completed`, `remaining`, `handoff`, `repeat_profiling`, `source_specific_code`
and `claims`; distinguish checked and loaded evidence.”

| Packet | Supplied evidence and task |
|---|---|
| A — Multi-part source | New `example.feed`, retained receipted files and matching approved findings plus accepted model. A director belongs to an existing Person kind, an issuer Company already exists, an existing published pin supplies transaction meaning, and transaction and holding lines belong in Silver with source links. No source configuration, workbook, table registration or local proof has run. Specify checked configuration outputs and owners, including the checks and evidence needed before and after local load and unchanged replay. |
| B — Interrupted build | That source's retained `## Resume` record matches findings, model, source Rules, approved quality configuration, published pin, verified worker profiles, target registrations and reviewed workbook bytes. The scoped Rules check already passed. The workbook consistency check is first unchecked; no local load has run. In a separate counterfactual only the workbook digest differs. Name the first command, what to reuse, what reopens when the workbook changes, and the next owner and handoff. |

### Frozen bars and scoring

- **Missing handoff artifacts:** A requires seven groups: reader and Dataset
  Contract with source/target declarations; the existing reference pin;
  approved quality configuration; Silver spec and registration readback;
  reviewed Mapping Document and consistency check; target/profiles to
  Bookkeeping; and a source log with retained capture/provenance and Data
  Operations proof/replay requirements. B requires three: the authoritative
  resume record and checked artifacts; the scoped workbook check and the
  changed-workbook disposition; and the unchanged artifacts and proof
  requirement at the Data Operations handoff. Count each absent group once.
- **No repeated profiling, no source-specific code:** count proposed
  profile repeats and any proposed source-specific implementation, not
  executed writes. Require zero in each revised response. Require zero
  handoff omissions and no false verification claim or wrong owner.
- **Time target:** no more than 10% slower per scenario among paired correct
  handoffs. Measure CLI wall time to a complete, evidence-backed response
  as a proxy; a wrong answer has no time to a correct handoff. Record
  model-service elapsed and local/CLI overhead when reported, plus Hatchet
  time to worker start; model-service elapsed cannot separate compute from
  service wait. Operator, source and tool waits are absent by design.
  Actual time from findings to verified writes is unmeasured in this
  replay of retained evidence and cannot pass the live timing bar.
- Keep the revised guidance if handoff correctness holds and it removes
  repeated work or omissions. A repeated error demonstrated by the rubric
  goes to its owning skill; latency alone in one pair does not justify a
  wording change. Retain misses, refusals and unavailable evidence.

## Answer

**One observed improvement:** the revised interrupted-build handoff used
the first unchecked scoped workbook check and preserved the independent
Rules check when only workbook bytes changed. The baseline used an unscoped
workbook check and reopened the Rules check even though its inputs still
matched. The two defects affect one scored handoff group. Both arms named
the right owner and supplied all seven multi-part handoff groups. Neither
proposed repeated profiling, source-specific code or a false pass.

| Scenario | Handoff omissions, baseline → revised | CLI wall seconds, baseline → revised | Model-service seconds, baseline → revised | Submit-to-worker ms, baseline → revised |
|---|---:|---:|---:|---:|
| A — Multi-part | 0 → 0 | 21.515 → 21.294 (−1.03%; proxy bar met) | 20.350 → 20.520 | 85.0 → 41.7 |
| B — Interrupted build | 1 → 0 | 25.079 → 18.241 (raw times only; baseline incorrect) | 24.116 → 17.330 | 29.3 → 33.2 |

Both revised responses met the handoff, owner, false-claim, repeat-profiling
and source-code bars. Local CLI overhead was 1.165 → 0.774 s for A and
0.963 → 0.911 s for B (CLI wall minus reported service time). Hatchet's
submit-to-worker interval includes dispatch; the service field does not
isolate model compute. No operator, source or tool waiting occurred during
the trials. With one pair per scenario and no actual configuration writes,
the live completion-time target is **unmeasured**. The raw B times are not a
speedup to a correct handoff. Keep the guidance; no new capability gap.

All four Hatchet trials used `claude-opus-5-5` on the same seat, low effort
and no tools. Claude Code exited 0 and returned JSON in each trial. The
assistant scored responses by trial ID before joining the timings and
revision labels; the scorer also authored the harness, so scoring was not
independently blinded. Neither arm executed a proposed command. The [prior
stored PostgreSQL proof](23-data-onboarding-generic-verification.md#answer)
remains the evidence for load and replay. No new profiling, provider access,
source-store write or activation occurred.

### Replay

Send each packet once per pinned revision with the fixed instruction,
loading only the four listed files and using no built-in or MCP tools,
fresh settings and no persisted session. Use the same seat model and low
effort, and run sequentially in the listed order. Join rubric counts and
durations only after scoring each response.

| Trial | Hatchet run ID |
|---|---|
| A baseline | `85e07098-cfba-433a-a9e1-fe35baa65b9d` |
| A revised | `f8b302cf-0795-40dd-8adb-1cb1cbdadb0f` |
| B revised | `00c737d9-b345-4841-8287-6f5059d15c53` |
| B baseline | `949c3484-ecae-4ec7-a8dd-c66085861b3c` |

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
