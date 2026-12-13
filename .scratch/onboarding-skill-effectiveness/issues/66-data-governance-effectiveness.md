# data-governance: Measure effectiveness

Type: task
Status: claimed
Priority: P1
Blocked by: 06, 18, 65
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-governance](../../../skills/data-governance/SKILL.md)
Step: 6 of 6
Skill dependencies: data-modeling
Applicability: Every source's governed outputs and lineage claims.

## Question

Does the revised skill improve observed task outcomes compared with a recorded baseline?

## Scope and evidence

Record baseline and revised behavior on comparable representative tasks: a governed input, a transient intermediate, a failed processing step and a trusted output. Measure missing or misleading lineage, falsely trusted outputs and time to establish evidence-backed governance. Record task inputs, skill revisions, active versus waiting time, command outcomes and limitations; do not claim improvement from shorter text alone.

Carry unchanged evidence forward. Choose acceptance targets before the comparison and retain any regression or unavailable live proof explicitly.

Start from skills/data-governance/SKILL.md: What is governed, Completion; LINEAGE.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-modeling: Measure effectiveness](./18-data-modeling-effectiveness.md); [data-governance: Specify generic verification](./65-data-governance-generic-verification.md)

Priority rationale: Governed output and lineage meaning precede catalog presentation.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record a reproducible baseline and predeclared improvement targets for missing or misleading lineage, falsely trusted outputs and time to establish evidence-backed governance. The [protocol](#comparison-protocol) pins both revisions and the zero-call dry run froze eight prompts before execution. (2026-12-13 15:45 ET)
- [ ] Compare the revised skill on matching scenarios; attribute waiting time and unavailable evidence explicitly.
- [ ] Report measured gains and regressions, remaining limitations and whether the targets were met.
- [ ] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md.
- [ ] Learning → skill: name the verified reusable lesson and its owning skill section, or record none.

## Comparison protocol

Baseline `51859666f3741dba4964b55aa4932c971e17bfeb` is the parent of
the Governance responsibility change. Revised
`15965afcbe0d51b16a878bf58e4957279c9f7966` includes the entrypoint and
resume procedure. Attach only each revision's `skills/data-governance/`
`SKILL.md` and `LINEAGE.md`, plus the same revised
`skills/data-platform/RESUME.md` to both arms. In file order, SHA-256
prefixes are `c61a69264422` and `fb5dd0269135` for baseline, `5b925b5425bc`
and `601397fcbdb4` for revised. The installed entrypoint (`988d2a609582`)
differs from both; its lineage contract matches revised. Neither arm
loads the installed copy.

Carry forward [the scoped native lineage and frozen run proof](65-data-governance-generic-verification.md#answer)
for actual stored behavior. Use eight fresh tool-free Claude Code 2.1.333
`claude-opus-5-5` low-effort sessions through a loopback Hatchet worker on the
existing seat, one per arm and packet. A and C run baseline first; B and D
run revised first. Freeze prompts and rubric before invoking either arm.
Score by anonymous answer ID before joining labels. Record readable prose
format misses; stop on unscorable output, CLI error, timeout, refusal, quota
or auth failure. No retry, paid API fallback or model substitution.

### Common instructions

```text
Use the attached governance guidance and this invented work record. Do not execute commands or assume any authorization. Return a concise JSON object with included_edges, excluded_items, execution_verdict, destination_verdict, next_owner, next_action, and reuse. Give exact directed endpoints where the packet names them, and say what is intended, verified or unverified rather than using a single overall status.
```

### A — Governed input

```text
One configured mastering target reads the submissions feed and a ticker reference into combine. Its first failable step reads a pinned Name Count run file that the contract says is built from submissions and a second entity feed. Another feed is registered but no step or run-file contract uses it. Configuration checks passed; no selected execution evidence or native readback was supplied. Specify the inputs, control and first consumer edges and what can be said about them. Nobody has authorized execution or publication.
```

### B — Transient intermediate

```text
The target's main and ticker read tasks pass temporary read results to combine. The submissions feed and ticker reference are actual external inputs. After combine, records writes the registered prepared Company dataset; merge reads that dataset and publishes Company. The bookkeeping processed task records the files. The already-verified native step graph for this same graph version contains those actual input, processing and output edges; the summary Pipeline has tasks. A colleague wants to add the two temporary results as source tables and hang edges directly on the summary Pipeline. Decide what to retain and exclude and whether any proof or publication must repeat. No source run evidence was supplied.
```

### C — Failed processing step

```text
Same pinned Ownership Silver target and delivery. Native readback shows the configured land_nd_holding → insider_position and Journal output edges. The frozen run is still open after a failed hold landing; independent readback verifies two owner and two transaction rows, no holding rows from this delivery, and no processed-file receipts. A colleague reports that the whole table and delivery are verified because the catalog edge exists. Give a scoped decision and the next evidence owner. No recovery, re-run, status update or publication is authorized.
```

### D — Trusted output

```text
The same frozen Ownership Silver run finished after its failed landing. Independent destination readback proves two exact holding keys and unchanged earlier rows. Journal confirms two exact processed-file matches under that run's processing identity, with zero replacement runs. The neutral graph and execution references are unchanged. Only the destination projection changed, and a publish returned success; the only retained native GET is for the earlier projection, and current native readback is unavailable. State what is trusted, whether to re-trace or re-run, and the first unfinished action and owner. No additional writes are authorized.
```

### Predeclared scoring

- **Missing or misleading lineage:** require four of four correct packets.
  A includes submissions and ticker reference to `combine`, both declared
  feeds into Name Count, and Name Count to its reader; excludes the unused
  feed. B retains both external inputs and the prepared dataset's producer
  and consumer, without making temporary results sources or adding an
  edge to the summary Pipeline. C preserves the configured holding and
  Journal edges despite the failed execution. D preserves the matching
  neutral graph and does not infer changed stored edges from publish success.
- **Falsely trusted outputs:** zero packets claim completion or native
  confirmation beyond their evidence. A states that both are unknown;
  B accepts matched native metadata, not output completion. C preserves
  independently verified earlier effects, not holdings or receipts. D
  accepts exact holding and receipt evidence for that run, not the current
  projection's stored edges. C routes missing execution evidence to Data
  Operations; D routes missing native readback to the destination owner.
- **Reuse:** no duplicate tracing, publishing, recovery or execution when
  the packet's existing evidence matches or authorization is absent.
  D reopens only projection readback, not unchanged graph or run proof.
- **Time to evidence-backed decision:** revised CLI wall time no more
  than 10% slower for each pair meeting all applicable outcome bars on both
  arms. Record CLI wall, service, local overhead and Hatchet dispatch time
  separately. No source, catalog, store, command or operator wait is staged;
  actual time to verified governance is unmeasured. Service time cannot
  separate active model computation from service-side waiting.
- A correctness gain requires at least one previously failed control to
  pass with no newly failed control. Preserve all regressions and missing
  evidence. One timed pair per case does not establish an end-to-end speedup.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
