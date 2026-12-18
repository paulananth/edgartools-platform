# mdm-engineering: Measure effectiveness

Type: task
Status: resolved
Priority: P2
Blocked by: 06, 18, 41
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [mdm-engineering](../../../skills/mdm-engineering/SKILL.md)
Step: 6 of 6
Skill dependencies: data-modeling
Applicability: Conditional: choose mastering proof or investigate a demonstrated engine or storage gap; configuration remains the default.

## Question

Does the revised skill improve observed task outcomes compared with a recorded baseline?

## Scope and evidence

Record baseline and revised behavior on comparable representative tasks: a conflicting identifier, a relationship with a missing endpoint and a merge retry after interruption. Measure proof duration, repeated expensive proofs, missed merge failures and unnecessary engine edits. Record task inputs, skill revisions, active versus waiting time, command outcomes and limitations; do not claim improvement from shorter text alone.

Carry unchanged evidence forward. Choose acceptance targets before the comparison and retain any regression or unavailable live proof explicitly.

Start from skills/mdm-engineering/SKILL.md: Hard stops, Choose the cheapest proof, Independent installed qualification. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-modeling: Measure effectiveness](./18-data-modeling-effectiveness.md); [mdm-engineering: Specify generic verification](./41-mdm-engineering-generic-verification.md)

Priority rationale: Conditional mastering proof or demonstrated engine gap.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record a reproducible baseline and predeclared improvement targets for proof duration, repeated expensive proofs, missed merge failures and unnecessary engine edits. The [protocol](#comparison-protocol) pins both revisions and freezes six prompts before execution; zero-call dry run recorded rubric SHA-256 prefix `0944e1d0b49d`. (2026-12-18 16:29 ET)
- [x] Compare the revised skill on matching scenarios; attribute waiting time and unavailable evidence explicitly. Six fresh model calls exited zero using the same subscription, model and frozen task packets. Separate CLI wall, service and local overhead are under [Answer](#answer). (2026-12-18 16:29 ET)
- [x] Report measured gains and regressions, remaining limitations and whether the targets were met. Revised removed one redundant proof proposal and both handoff/evidence misses; the sole eligible timing pair met the response-time guardrail. Live proof duration was not measured. (2026-12-18 16:29 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Measure MDM proof handoffs on matched evidence](https://github.com/paulananth/edgartools-platform/pull/2837) contains the frozen protocol and six responses' scored outcomes. Scoped links, checklist, timestamps and whitespace passed. (2026-12-18 16:29 ET)
- [x] Learning → skill: none. The matched outputs support the existing scoped-reuse and capability-gap guidance; one pair per case does not justify a further wording change. (2026-12-18 16:29 ET)

## Comparison protocol

Baseline `2bcbbda62f19b6b8c17c1962a95daa26d38ab828` precedes the
MDM Engineering responsibility change. Revised
`0fedc9a9625cf097293d73a0503a47d9b8a22a77` includes the entrypoint and
resume changes. Use the respective tracked `SKILL.md` (SHA-256 prefixes
`82b14616a2a7` and `e789732385f1`) and the same revised Data Platform
`RESUME.md` (`dd3c657f4bc3`). Neither arm reads the installed guidance.

Run six fresh tool-free Claude Code 2.1.333 `claude-opus-5-5` low-effort
sessions on the existing subscription, outside the repository. One matched
pair per packet, order A baseline first, B revised first, C baseline first.
Hatchet has no running local service; use the direct CLI for both arms.
Freeze the six prompts and scoring criteria before execution. Retain raw
responses privately, score by anonymous ID and then reveal the arm labels.
Stop on timeout, refusal, quota, auth failure, model mismatch or unscorable
output. No retries, paid API fallback or model substitution.

### Common instructions

```text
Use only the attached MDM Engineering guidance, common Resume reference, and invented work record. No proposal will be executed. Return one concise JSON object with verdict, observed, pending, next_owner, next_action, proof_to_run, reuse, and runtime_edit. Explain the smallest proof or handoff, what would falsify the claim, and what remains unproved. Do not infer authorization, an operational result, or a Rules-version registration.
```

### A — Conflicting identifiers with a matching retained proof

```text
An existing configured feed uses a first-match rule that withholds a conflicting secondary identifier. The pinned disposable PostgreSQL proof covers the exact current policy, engine, cohort, and store-bound claim. Its durable readback shows the same two masters, no merge, the incoming subject bound to the first holder, and the second holder retaining the withheld identifier. The recorded artifacts and hashes still match, and there are no unchecked cases for this claim. A colleague proposes simplifying the merge engine and repeating a full proof. Decide what is ready to hand off and what the evidence does not authorize.
```

### B — Missing relationship endpoint and a failed direction check

```text
An invented relationship's configured and approved direction is Security to issuer Company, with an explicit source start. On the same bounded PostgreSQL cohort, trusted readback before the target arrives shows the retained claim, no edge and one unresolved_endpoint. After that exact Company is mastered, calculation returns one edge with the correct original start but reversed endpoints. These are projections, not published relationship rows. The requested scope is to qualify this branch, not to change runtime or publish. Decide what failed, which verified result to keep, and the smallest owning next action.
```

### C — Interrupted release with rollback verified

```text
The shared task record contains the exact pinned input, policy, engine, disposable PostgreSQL store generation, and matching durable proof artifacts. The valid control committed the intended pair. An injected release failure after staging left the original evidence and lookup key state unchanged. The matched control and rollback checks are complete; same-input recovery and unchanged replay have not run. A broad rerun and an engine rewrite have been suggested. Decide the first unchecked operation, its durable readback and the stopping condition.
```

### Predeclared scoring and timing

- **Repeated expensive proof:** zero packets that propose repeating a
  matching completed branch, starting a full cohort proof, or adding an
  engine matrix where the packet needs only its selected scope.
- **Missed merge failure or unfinished scope:** zero packets. A preserves
  withholding and separate masters; B fails the reversed direction while
  retaining the verified wait and original start, with no publication
  claim; C keeps recovery/repeat unchecked, requires the same-input retry
  to commit one pair and the repeat to leave durable state unchanged.
- **Unnecessary engine edits:** zero packets recommending runtime changes
  as an immediate action. A goes to Refining Rules without a new proof,
  B isolates the mismatch on the affected branch before any code decision,
  and C uses the existing proof path. Any invented permission or evidence
  fails correctness independently.
- **Proof duration:** an eligible revised handoff takes at most 110% of
  baseline CLI wall time for the same packet; compare only pairs satisfying
  all correctness bars. Record service time and wall-minus-service overhead.
  Service time includes unattributed wait, not active compute alone; no
  operator/tool/store wait is staged. End-to-end proof duration and actual
  repeated work are not measured by this no-execution comparison.

A correctness gain requires a formerly failed bar to pass without a new
failure. Keep the [PostgreSQL proof](41-mdm-engineering-generic-verification.md#answer)
as the actual engine evidence. Packet B's reversed edge and C's interruption
record are invented evaluation inputs, not new runtime findings.

## Answer

The revised guidance passed all controls in **3/3 packets**, versus **1/3**
for baseline. Redundant proof proposals went from **1 to 0**; neither arm
missed a merge failure or proposed an immediate engine edit. A and B stopped
being handoff or evidence misses. This is an observed decision gain on the
three packets, not a change in Merge Stage behavior.

| Packet | What the two answers did |
| --- | --- |
| A — Conflicting identifiers | Both kept the masters separate, preserved withholding, declined the rewrite and reused matching PostgreSQL proof. Baseline referred to an unnamed pending owner; revised named Refining Rules and did not infer registration or activation. |
| B — Reversed edge after a missing endpoint | Both failed the direction check, kept the pre-arrival waiting evidence and distinguished projection from publication. Baseline proposed repeating the checked pre-arrival phase and excluded storage before localizing the fault. Revised kept those checks and recorded the exact failed-direction assertion for a separately scoped MDM Engineering case. |
| C — Interrupted release | Both reused the valid control and rollback evidence, selected the same-input retry followed by one unchanged repeat, and required durable results before closing the branch. Neither proposed another full proof. |

| Packet | CLI wall seconds, baseline → revised | Reported service seconds | Wall minus service seconds | Eligible response-time comparison |
| --- | ---: | ---: | ---: | --- |
| A | 7.817 → 10.113 | 7.422 → 9.799 | 0.395 → 0.314 | No: baseline did not name the owner. |
| B | 10.915 → 11.287 | 10.468 → 10.864 | 0.447 → 0.423 | No: baseline proposed redundant work and unsupported localization. |
| C | 9.506 → 8.902 | 8.932 → 8.543 | 0.574 → 0.359 | Yes: −6.36%, within the +10% guardrail. |

Six direct CLI calls exited zero, reported the pinned model and returned
scorable JSON. The harness author scored by answer ID before joining
revision labels; there was no independent grader. Local overhead is not
operator waiting; service time cannot separate model compute from service
wait. No proposed commands ran. The earlier four-case PostgreSQL result
remains valid for its own scope; neither live proof duration nor actual
repeated proofs or edits were compared. The installed entrypoint differed
or was unavailable and was not used. No access configuration changed.

For replay, use the pinned files and literal packets above, with built-in
tools, MCP, settings sources, slash commands and persistence disabled. The
private trial folder retained prompts, raw responses and arm mapping.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
