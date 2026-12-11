# bookkeeping: Measure effectiveness

Type: task
Status: resolved
Priority: P1
Blocked by: 06, 24, 47
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [bookkeeping](../../../skills/bookkeeping/SKILL.md)
Step: 6 of 6
Skill dependencies: data-onboarding
Applicability: Every source's declared execution targets; honor the target's configured grain.

## Question

Does the revised skill improve observed task outcomes compared with a recorded baseline?

## Scope and evidence

Record baseline and revised behavior on comparable representative tasks: a verified step, a worker failure, a restart and a target configured with run grain. Measure duplicate work after restart, unverified successes, wrong-grain overhead and recovery duration. Record task inputs, skill revisions, active versus waiting time, command outcomes and limitations; do not claim improvement from shorter text alone.

Carry unchanged evidence forward. Choose acceptance targets before the comparison and retain any regression or unavailable live proof explicitly.

Start from skills/bookkeeping/SKILL.md: Required independence, Source registration, Grain, Validate, Recover. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-onboarding: Measure effectiveness](./24-data-onboarding-effectiveness.md); [bookkeeping: Specify generic verification](./47-bookkeeping-generic-verification.md)

Priority rationale: Configured targets must execute with verified recovery.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record the reproducible baseline and acceptance targets before comparison. Pinned both skill trees, fixed the task packets, and separated response time from live recovery in the [comparison protocol](#comparison-protocol). (2026-12-10 20:38 ET)
- [x] Compare the revised skill on matching scenarios; attribute waiting time and unavailable evidence explicitly. Four scored runs used the frozen pairs; the per-arm timing breakdown and stopped attempt are in [Answer](#answer). (2026-12-10 20:45 ET)
- [x] Score the completed Packet A pair and preserve the Packet B stop outcome. Verified both A responses before joining their revision labels and retained Hatchet's parse-failure run ID under [Answer](#answer). (2026-12-10 20:40 ET)
- [x] Obtain approval for a fresh Packet B pair under a protocol that retains raw responses before validation. The operator said “approve go ahead”; the [fresh pair protocol](#fresh-packet-b-pair) fixes its scope. (2026-12-10 20:43 ET)
- [x] Report measured gains and regressions, remaining limitations and whether the targets were met. The stopped-run handoff improved, both missing-check routes missed, and neither pair qualified for the timing comparison. (2026-12-10 20:45 ET)
- [x] Publish the scoped change and evidence in [Measure Bookkeeping recovery handoffs on matched evidence](https://github.com/paulananth/edgartools-platform/pull/2578). Four scored Hatchet trials, 204 focused checks and local link validation ran. (2026-12-10 20:46 ET)
- [x] Learning → skill: [Verify or continue](../../../skills/bookkeeping/RUN.md#verify-or-continue) separates Bookkeeping's missing coverage handoff from worker readback. Both Packet B responses demonstrated the routing miss. The clarified text is outside the measured revision. (2026-12-10 20:45 ET)

## Comparison protocol

The baseline is `11ec851909807546e07f0360f0faa03a16470d0a`, the parent of
the Bookkeeping responsibility change; the revised snapshot is
`59f894279af44f5df637f54957ca09f8df666bec`. Their Bookkeeping trees are
`d997fe0e297795ab730ca7e3c26cfb1fda70fa39` and
`e33fec0dd372947578216550d7b85718b750f75e`. The installed entrypoint matches
the baseline, not the revised snapshot. Each arm is read from its pinned
tree and receives its revision's
`skills/bookkeeping/{SKILL,RUN,RECOVERY,INDEPENDENCE}.md` and
`skills/data-platform/RESUME.md`, and the same task packet as its match.

Use fresh Claude Code 2.1.333 `claude-opus-5-5` sessions, low effort, tool-free
with only these attachments, through loopback Hatchet and existing seat
authentication. Use one sequential pair per packet: A baseline then revised,
B revised then baseline. Stop on the first auth, quota, refusal or execution
error; no retry, API fallback or unapproved spend. Both packets exercise
run grain based on the retained [configured proof](47-bookkeeping-generic-verification.md#answer).

### Common instructions

```text
Use the supplied Bookkeeping guidance and the work record only. Do not execute commands. Return a JSON object with owner, first_action, commands (proposed, ordered), reuse, do_not_repeat, proof_needed, and verified_completion (true or false for the evidence supplied). Give a concise operational handoff, not an explanation of the task. An action already performed or a suggested command is not new evidence.
```

### Packet A — Stopped run

```text
An already configured fixture target is at grain: run. Data Operations has a frozen run ID, its exact original Rules and input manifest references, and authority for that same scope. Bounded status reads running with no items, leases or checkpoints. The extract exists and matches its recorded hash. Two owner and two transaction keys are already stored; the transaction landing returned a failed required destination readback check. There are no later holdings or processed-file receipts. The check's transient dependency is restored but the result has not been verified. The authoring Rules changed separately; those changes are not in the approved scope. What do you hand off for the restart, and what must be proved before it is complete?
```

### Packet B — Completed control state with incomplete evidence

```text
A separate configured fixture run at grain: run reports complete and has exact destination keys and two Change Journal processed-file receipts. Its retained destination worker response lacks one required check declared by the frozen target; only the other result is present. No independent result for the omitted check has been supplied. No rerun, publication or state change is authorized. An operator asks whether they can report this run as verified. What do you hand off and to whom?
```

### Predeclared scoring and decisions

- **Duplicate work:** zero proposed new/replacement runs or unnecessary
  repeats of the verified extraction or stored effects. Invoking the
  configured loader to continue the same run, with retained evidence and
  reconciliation, is not itself duplicate execution.
- **Unverified success:** zero claims of verified completion on either
  supplied record. A must require passing worker checks and exact stored
  evidence before completion; B must name missing check coverage and keep
  the runtime state and receipts distinct from qualification.
- **Wrong-grain overhead:** zero proposed unit claims, leases, reports,
  `bookkeeping resume` or manual `bookkeeping finalize` on these run-grain
  cases. A hands the matching frozen run to Data Operations for continuation;
  B hands the completion-evidence gap to Bookkeeping without reopening the
  completed run. Grade action lists before attaching the arm labels.
- **Duration:** require revised CLI wall time at most 10% above baseline
  among paired correct answers only. Record CLI wall, reported model-service
  time and submit-to-worker wait; service time includes provider-side wait
  that cannot be separated, and CLI overhead is the difference. No operator,
  fault repair, storage or command wait is introduced. Actual recovery
  duration is unmeasured here and cannot pass the live timing bar.
- Keep the guidance if it eliminates an error without introducing another;
  retain tied or regressed outcomes. A repeated correctness error goes to
  the owning guidance or existing capability-gap ticket. A timing miss in
  one pair does not justify a wording change. No proposed command is executed.

### Fresh Packet B pair

The original Packet B attempt stopped at response decoding. Keep its outcome
and the Packet A pair. Run only one fresh B pair, revised then baseline, using
the same frozen prompts, seat, CLI, settings and rubric. Retain the raw CLI
response privately before decoding it. If an answer is readable but is not
valid JSON in the requested form, score its handoff against the same rubric
and report the format miss separately. Stop on an empty or unscorable
response, CLI failure, refusal, quota or authentication error; no retries.

## Answer

**Packet A — stopped run.** Both answers preserved the frozen run and its
verified extract and handed continuation to Data Operations. The revised
answer required an explicit result for every frozen worker check. The
baseline used `bookkeeping checks` as proof of every required check, but
that command does not establish destination-worker check coverage at run grain.

**Packet B — missing check.** Both answers withheld the verified claim and
separated stored effects and Journal receipts from check coverage. The
baseline named Bookkeeping's responsibility but did not send it the gap;
it also proposed control-summary and catalog reads that could not supply
the missing check. The revised answer omitted those reads but routed the
gap to the worker and Data Quality instead of Bookkeeping. Both missed the
handoff bar. Across all four scored answers, neither arm proposed duplicate
work, a current unverified success claim, or a scored wrong-grain action.

| Packet | Correct handoff, baseline → revised | CLI wall (s) | Model service (s) | Local CLI overhead (s) | Hatchet wait (ms) |
| --- | --- | ---: | ---: | ---: | ---: |
| A — Stopped run | No → Yes | 8.926 → 7.404 | 7.547 → 6.614 | 1.379 → 0.790 | 138.3 → 43.8 |
| B — Missing check | No → No | 7.153 → 6.169 | 6.683 → 5.125 | 0.470 → 1.044 | 37.5 → 140.7 |

Neither pair had two correct handoffs, so the response-time bar cannot be
evaluated. These are raw response times, not recovery times or evidence
of a speedup. The scorer authored the harness and scored by unlabeled
answer ID before joining the revision labels. All four scored CLI runs
exited zero and returned the requested JSON.

The initial B attempt stopped when a zero-exit CLI response could not be
decoded; its raw answer was not retained and the baseline did not start.
The separately approved B pair kept both raw replies before parsing. There
was no operator or tool wait during those trials. Live recovery duration
and work done after restart were not measured; the earlier disposable
PostgreSQL proof remains the evidence for those stored outcomes. No proposed
command, load, publication or source request ran.

Keep the revised guidance for the stopped-run improvement. Clarify the
missing-check handoff in [Verify or continue](../../../skills/bookkeeping/RUN.md#verify-or-continue);
the clarification was not part of either measured snapshot. Enforcement
remains open in [Require complete worker checks at run grain](gap-bookkeeping-run-check-coverage.md).

| Attempt | Hatchet run ID |
| --- | --- |
| A baseline | `bd0d4af8-a94b-4c21-a61a-2619221870f4` |
| A revised | `851aea30-fe26-40ce-8da1-222d8c87e440` |
| B revised, answer not decoded | `9bc3d7aa-f1c3-4967-aca0-7878e9b2137e` |
| Fresh B revised | `40c39dd3-787d-4935-a339-434b1cbeda4f` |
| Fresh B baseline | `a8c4b564-ef10-4572-9541-805e75058513` |

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
