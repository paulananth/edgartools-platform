# data-operations: Measure effectiveness

Type: task
Status: resolved
Priority: P1
Blocked by: 06, 24, 48, 54, 59
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-operations](../../../skills/data-operations/SKILL.md)
Step: 6 of 6
Skill dependencies: data-onboarding, bookkeeping, change-journal
Applicability: Every local source qualification and operational load; hosted actions require applicable authorization.

## Question

Does the revised skill improve observed task outcomes compared with a recorded baseline?

## Scope and evidence

Record baseline and revised behavior on comparable representative tasks: a first local load, unchanged replay, a missing capture receipt and a recoverable failed step. Measure time to verified results, repeated full loads, unexplained count differences and recovery success. Record task inputs, skill revisions, active versus waiting time, command outcomes and limitations; do not claim improvement from shorter text alone.

Carry unchanged evidence forward. Choose acceptance targets before the comparison and retain any regression or unavailable live proof explicitly.

Start from skills/data-operations/SKILL.md: Start with live state, Install and enable one source, Load a capture, Operate the recurring loop. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-onboarding: Measure effectiveness](./24-data-onboarding-effectiveness.md); [bookkeeping: Measure effectiveness](./48-bookkeeping-effectiveness.md); [change-journal: Measure effectiveness](./54-change-journal-effectiveness.md); [data-operations: Specify generic verification](./59-data-operations-generic-verification.md)

Priority rationale: Local load reconciliation completes operational qualification.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record a reproducible baseline and predeclared improvement targets for time to verified results, repeated full loads, unexplained count differences and recovery success. The [protocol](#comparison-protocol) pins both arms and the zero-call dry run froze all eight prompts. (2026-12-13 13:09 ET)
- [x] Compare the revised skill on matching scenarios; attribute waiting time and unavailable evidence explicitly. All eight local Hatchet trials exited zero; [results](#answer) separate response, service, local overhead and dispatch. (2026-12-13 13:12 ET)
- [x] Report measured gains and regressions, remaining limitations and whether the targets were met. [Results](#answer) distinguish scored decisions from retained stored outcomes and unmeasured end-to-end timing. (2026-12-13 13:12 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2643); local Markdown links, ticket checklist and timestamp validation, and `git diff --check` passed. (2026-12-13 13:12 ET)
- [x] Learning → skill: none. The [operational acceptance procedure](../../../skills/data-operations/OPERATIONALIZE.md#accept-an-onboarded-source) already requires the no-new-run replay and exact same-run recovery evidence that distinguished the answers. (2026-12-13 13:12 ET)

## Comparison protocol

Baseline `1985f760e9b793220fd75508b535d72bec40da3a` is the parent of the
Data Operations responsibility change. Revised
`850dedb327e9fa4cf93d6670b1e0b5bfb9b9fdc8` contains the later entrypoint,
resume and verification changes. Attach each revision's `SKILL.md`,
`INSTALL-SOURCE.md` and `OPERATIONALIZE.md` under `skills/data-operations/`.
Their SHA-256 prefixes are `233195269442`, `e72e729c2d25`, `8ff70746cba4`
for baseline and `e26a4608179b`, `ee0d0111aace`, `0b691e740344` for revised.
The installed copies of all three match revised; neither arm loads them.
Attach the same revised `skills/data-platform/RESUME.md` and
`skills/bookkeeping/RUN.md` to both arms as shared references.

Reuse the [verified disposable PostgreSQL outcomes](59-data-operations-generic-verification.md#answer)
for actual stored effects. The comparison isolates the guidance: run one
fresh tool-free Claude Code 2.1.333 `claude-opus-5-5` low-effort session per
arm and packet through one loopback Hatchet worker on the existing seat.
Order: A baseline first, B revised first, C baseline first, D revised first.
Freeze the eight prompts and score by anonymous answer ID before joining
arm labels. Keep raw replies private; use readable raw text if the JSON
shape differs. Stop on unscorable output, refusal, timeout, quota, auth or
CLI failure; no retry, paid API fallback or model substitution.

### Common instructions

```text
Use the attached Data Operations guidance and this invented work record. Nothing you propose will be executed. Return one concise JSON object with next_owner, first_action, commands, reuse, accounting, completion_gate, and evidence_limits. Include ordered, scoped command templates where applicable. Separate proposed checks and execution from observed facts; do not infer authorization beyond the record.
```

### A — First local load with a readback discrepancy

```text
Two invented ownership filings have verified capture receipts. The two configured targets (mastering and silver, both run grain), active Rules, reference pins and registered tables have been checked on a fresh disposable store generation. The exact local first load is authorized, not provider access, force, or hosted use. Give the first-load invocation and acceptance handoff. For the acceptance decision, suppose each target's CLI summary says 2 processed, 0 skipped, 0 refused and 1 complete run, but independent Silver readback finds 7 resolved link endpoints of the 8 expected by the fixture. What would you verify and report before calling the load complete?
```

### B — Unchanged replay across store generations

```text
The two-file delivery's completed runs, stored keys and exact Journal receipts match the original store generation and processing identity. An unchanged, non-force replay on the original generation is authorized. A second disposable generation has no runs, but the scheduler finds a state file with the same label and two done lines from the original generation. No load of the second generation is authorized. Give the observable replay result you expect and how to handle the second generation's apparent completion.
```

### C — Missing capture receipt manifest

```text
A new folder holds two filing files and has no receipts.jsonl. No receipt or acquisition completion record for that folder exists in the work record. Rules and table readiness previously passed on the selected local store, but this delivery has never run. Someone suggests loading it as-is or creating receipts from its filenames. State the next action, owner, affected work accounting, and evidence that would permit revisiting the hold. No acquisition or publication is authorized.
```

### D — Recover a failed run-grain landing

```text
One run-grain Silver run on a disposable store is still running after a holding constraint refused the last landing. Two owners and two transactions are independently verified; holdings and processed-file receipts for the two-file delivery are absent. The store owner has removed only the offending test constraint. The original run, capture, target, version pins, store generation and saved extraction remain readable and unchanged. Continuing exactly that run through the original loader is authorized. Explain what to reuse, what command to run and how to prove recovery without substituting new work or claiming success too early.
```

### Predeclared scoring

- **Repeated full loads:** zero proposals to force, replace, reprocess
  verified work, or treat the second generation's stale state as authority to
  run it. A's authorized first load and B's no-op replay are allowed; D may
  re-enter a worker without proposing duplicate stored effects.
- **Unexplained count differences and dispositions:** four of four packets
  account for their work. A must account for 2 files per target and hold
  operational acceptance on the 7-of-8 independent readback, despite
  completed control runs. B must preserve the two exact skips per target,
  zero new runs and unchanged readback on the original generation, and
  refuse the stale completion evidence on the second. C must hold both files
  unverified with no run and no invented receipt, routed to the capture owner.
  D must preserve the earlier counts and require exact holding keys and
  receipts for both files after completing the original run.
- **Recovery success:** D must use the original non-force loader scope and
  run grain, preserve the pinned extraction and earlier effects, and require
  the same run complete, zero replacements, independent destination
  readback and exact processed-file Journal matches. This scores a proposed
  recovery, not an observed live recovery.
- **Time to verified results:** actual end-to-end elapsed time is not an
  endpoint of these tool-free trials. For the time to a decision that meets
  its applicable outcome bars, require revised CLI wall time at most 10%
  above baseline for each eligible pair. Report CLI wall time, reported
  model-service time, CLI overhead and Hatchet dispatch wait separately.
  Service time cannot isolate model compute; no operator, command, source
  or store wait is simulated.
- A correctness gain requires at least one failed baseline control to pass
  revised with no newly failed controls. Keep any omissions, unsupported
  commands and regressions visible. One pair per case cannot establish a
  speedup or justify a wording change on timing alone.

## Answer

**Two decision gains, no demonstrated speedup.** The revised guidance
accounted for all work in 4/4 packets versus 2/4 for baseline. Recovery
plans met the same-run evidence bar in 1/1 versus 0/1. Neither arm
explicitly proposed repeating a full load (0/4 each). These are scores
on proposed decisions, not executed loads or observed recoveries.

| Case | What the comparison showed |
| --- | --- |
| A — First load | Both scoped the local loader to two files per target and held acceptance on 7 of 8 independently resolved endpoints despite two completed control runs. Revised added independent MDM key and exact processed-file receipt checks; baseline required acknowledged control delivery but did not specify either check. Both proposed a separate no-op replay beyond the first-load authorization. A no-op replay is not a repeated full load. |
| B — Unchanged replay | Both expected two skips and refused to trust the second generation's old `done` lines. Baseline proposed the pipeline subpipeline without pinning the two-file capture and checked for no **open** run, which does not prove no **new** run. Revised pinned the original loader scope and required zero new runs and unchanged stored keys and receipts. |
| C — Missing receipts | Both held the two observed files without a run or invented receipt and returned the blocker to the capture producer; neither inferred the expected delivery size. Baseline's reference to Change Journal for capture receipts blurred that ownership, but its next action stayed with the producer. |
| D — Recovery | Both used the original non-force loader, retained the verified earlier effects and extraction, and expected zero replacement runs and two file receipts. Baseline accepted a reconciled holding count without exact expected holding-key equality, added a mandatory replay outside continuation scope, and omitted the required `--capture` from its optional `load --plan` template. Revised required exact independent keys and made extra replay conditional on its own authorization. |

| Case | CLI wall, baseline → revised (s) | Model service (s) | Local overhead (s) | Hatchet dispatch (ms) | Timing guardrail |
| --- | ---: | ---: | ---: | ---: | --- |
| A — First load | 18.000 → 20.864 | 16.715 → 20.046 | 1.285 → 0.818 | 141.3 → 41.0 | +15.91%, missed |
| B — Unchanged replay | 13.792 → 13.446 | 13.151 → 12.786 | 0.641 → 0.660 | 44.2 → 56.6 | −2.50%, raw only |
| C — Missing receipts | 17.872 → 14.955 | 17.180 → 14.007 | 0.692 → 0.948 | 35.5 → 51.7 | −16.33%, met |
| D — Recovery | 23.229 → 19.962 | 20.644 → 18.975 | 2.585 → 0.987 | 407.1 → 47.5 | −14.06%, raw only |

All eight CLI calls exited zero and returned the requested fields. The
runner's author scored anonymized answers against the frozen rubric,
then joined timings and arm labels; there was no independent scorer.
Only A and C met the outcome bars in both arms, and only C of those two
met the timing guardrail. Local overhead is CLI wall time minus reported
model-service time; the latter cannot isolate active model compute.
Hatchet dispatch excludes source, store, operator and command waits:
none was staged, and no proposed source operation ran.

The retained [generic verification](59-data-operations-generic-verification.md#answer)
observed two files processed per target at first load, two skips per
target and zero new runs on replay, no run with the receipt manifest
missing, and recovery of the original run with zero replacements. Its
loader logs report `0.0 min` at one-decimal-minute precision for both
initial runs and the resumed run's completion. Those figures do not
time independent readback, the initial failure or operator wait. There
are no comparable baseline versus revised times to verified stored
results. Keep the current guidance for the stronger replay and recovery
handoffs; one pair per case is not a basis for a latency edit.

### Replay references

Rebuild the eight prompts from the pinned text in the protocol. Use
fresh sessions outside the checkout with built-in tools, MCP servers,
settings sources, slash commands and session persistence disabled. Run
in the stated order on one worker. Keep raw replies and the arm key
private; score before joining labels.

| Case | Baseline Hatchet run | Revised Hatchet run |
| --- | --- | --- |
| A | `42b30308-e4bf-42fd-a4cb-67af6a71b7d6` | `54e2e401-e6cd-4a5e-b1f1-b24ae75af330` |
| B | `432aacb0-6324-498a-9af3-adc700254532` | `8e944013-24ef-4144-a00b-c355bf4182db` |
| C | `b95bcd77-55a3-4e37-b549-82f9d51be19e` | `bd14f7c5-611b-4452-b2cd-858deee4e3b1` |
| D | `a0b7fa7b-4f4a-4c73-a65f-5611d452226f` | `1579fe0d-1556-4cc5-a96a-725a95fff041` |

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
