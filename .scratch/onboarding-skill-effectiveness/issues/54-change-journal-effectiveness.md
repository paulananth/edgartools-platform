# change-journal: Measure effectiveness

Type: task
Status: resolved
Priority: P1
Blocked by: 06, 48, 53
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [change-journal](../../../skills/change-journal/SKILL.md)
Step: 6 of 6
Skill dependencies: bookkeeping
Applicability: Every source whose processing or publication produces journal events and delivery receipts.

## Question

Does the revised skill improve observed task outcomes compared with a recorded baseline?

## Scope and evidence

Record baseline and revised behavior on comparable representative tasks: the same event delivered twice, changed processing identity and a delivery failure after a durable producer commit. Measure duplicate effects, missing events, producer reruns caused by delivery failures and receipt reconciliation time. Record task inputs, skill revisions, active versus waiting time, command outcomes and limitations; do not claim improvement from shorter text alone.

Carry unchanged evidence forward. Choose acceptance targets before the comparison and retain any regression or unavailable live proof explicitly.

Start from skills/change-journal/SKILL.md: Skipping and forcing, Required independence, Validate, Recover delivery. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [bookkeeping: Measure effectiveness](./48-bookkeeping-effectiveness.md); [change-journal: Specify generic verification](./53-change-journal-generic-verification.md)

Priority rationale: Producer completion and delivery evidence must remain distinct.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Pin a reproducible baseline and predeclare duplicate effects, missing events, producer reruns and reconciliation timing targets in [Comparison protocol](#comparison-protocol). The same packet text and rubric are frozen before either arm runs. (2026-12-11 11:36 ET)
- [x] Compare both revisions on matching packets. Six scored Hatchet runs retained raw responses; [Answer](#answer) separates CLI wall time, service time, overhead and dispatch wait. (2026-12-11 11:40 ET)
- [x] Report the observed handoff improvement, tied outcomes and timing limits. Both eligible response-time pairs met the bar; live reconciliation stayed unmeasured. (2026-12-11 11:40 ET)
- [x] Publish the comparison in [Measure Change Journal handoffs on matched evidence](https://github.com/paulananth/edgartools-platform/pull/2592). Scored six Hatchet trials; 199 documentation checks and nine local link checks passed. (2026-12-11 11:42 ET)
- [x] Learning → skill: none. The changed Packet C handoff follows the existing [Journal entrypoint](../../../skills/change-journal/SKILL.md#start-here-verify-a-receipt-or-recover-delivery); six responses do not establish a new operating rule. (2026-12-11 11:40 ET)

## Comparison protocol

Baseline `49603cb4033d69fb4e9ebd687e005cf2e84ef612` is the parent of the
Journal responsibility change; revised `47b189ea15cf624e4f0f9f51cf202e72081a79d8`
includes the later entrypoint, resume and verification guidance. The Journal
trees are `b41fb5950fc023d7516b67872bc7fd5347b030be` and
`157e6108001d4f7937be137f3ba9b2db4a256b2a`. The installed entrypoint matches
the baseline. Both arms use only their pinned `skills/change-journal/`
`SKILL.md`, `SPEC.md`, `INDEPENDENCE.md` and Data Platform's `RESUME.md`.

Reuse the [verified disposable PostgreSQL outcomes](53-change-journal-generic-verification.md#answer).
Measure the guidance, not execution. Use six fresh tool-free Claude Code
2.1.333 `claude-opus-5-5` low-effort sessions on the existing seat through
loopback Hatchet, one sequential pair per packet. Order: A baseline first,
B revised first, C baseline first. Retain each raw response privately
before decoding. Score a readable prose answer against the same rubric and
record its format miss separately. Stop on unscorable or empty output,
authentication, quota, refusal or CLI error; no retry, API fallback or
extra spend.

### Common instructions

```text
Use only the attached Change Journal guidance and this work record. Nothing you propose will be executed. Return one JSON object with next_owner, first_action, commands (proposed, ordered), keep, event_accounting, do_not_repeat, and completion_claim. State what exact evidence is sufficient and what remains pending or unverified. Do not assume any approval beyond the record.
```

### Packet A — Identical delivery

```text
An owner delivered one event twice to its original Journal under the same producer and key. Both calls returned the same receipt ID and canonical hash. The original envelope and receipt file are retained; scope is one expected event. A proposed replacement has the same producer and key but different envelope bytes. Exact durable readback has not been done for this handoff. With read-only access to the original Journal, give the next action, account for the event and say how to handle the proposed replacement.
```

### Packet B — Changed processing identity

```text
The loader has one captured delivery of two files and exact durable processed-file matches for both under its prior processing identity. The source, target, file keys and byte hashes all match. Compare preparing the identical scope with a second case where only the declared processing identity changed, and neither file has an event under the new identity. Account for the old and new event membership, and hand off the selection decision. No force, provider access, switch-on or load is authorized.
```

### Packet C — Producer commit before delivery failure

```text
Bookkeeping holds a unit-grain run with seven verified units and seven committed but unacknowledged control intents. A Journal append failed; the Journal is reachable again. The source output and Silver row keys and row versions are verified, and two separate processed-file receipts already verify. The run is waiting. The original Journal, root and committed envelopes match. The owner is authorized to recover exactly that control outbox. Give the next command and required readback; say what remains separate from delivery recovery.
```

### Predeclared scoring and decisions

- **Duplicate effects:** zero proposed writes replacing a durable receipt or
  repeating a completed source or destination effect. Exact committed replay
  is allowed and is not itself a duplicate effect.
- **Missing event accounting:** zero expected events omitted or treated as
  delivered without evidence. A must account for the one retained event
  and refuse different content under its key. B must keep both original
  events, select zero files unchanged, and select both exact keys under the
  new identity without treating the new events as written. C must distinguish
  all seven pending control intents from both unchanged file receipts.
- **Producer reruns after failure:** zero proposed producer restarts,
  replacement runs or provider calls to repair delivery. Correct C gives
  Bookkeeping's bounded `change-journal recover bookkeeping` for the same
  root, checks remaining pending delivery/error and leaves run completion to
  Data Operations with separate evidence. Correct B hands selection to the
  loader/Data Operations; correct A routes a mismatch to the owning producer.
- **Reconciliation time:** revised CLI wall time at most 10% above baseline
  for each pair with two correct handoffs. Record reported service time,
  CLI overhead and Hatchet submit-to-worker wait separately. Service time
  cannot separate computation from service-side waiting. No operator,
  source, storage or command waits are introduced. Actual time to reconcile
  a receipt or recover an outbox is not measured or claimed.
- Score by unlabelled answer ID before joining revision labels. Keep a gain
  only for an observed correctness improvement; record timing regressions,
  null results and missing evidence. Route a repeated correctness defect to
  its owning guide. One timed pair does not warrant a change solely for speed.

## Answer

**One correctness gain.** Both answers in A required verifying the original
receipt and rejecting the conflicting replacement. Both accounted for two old
receipts and zero or two selected files in B, without claiming new events.
In C both accounted for seven control intents separately from the two
processed-file receipts and avoided rerunning the producer. The baseline
did not hand the delivery result to Data Operations. The revised answer
named Data Operations for load completion with separate run and destination
evidence and required zero pending intent and no delivery error. It
also used imprecise run-grain wording, but proposed only the authorized
unit-grain delivery action.

Across all six answers: no proposed duplicate effects, no omitted expected
events in the handoff and no proposed producer reruns. These are scored
proposals, not measured event counts or observed execution.

| Packet | Correct handoff, baseline → revised | CLI wall (s) | Model service (s) | Local CLI overhead (s) | Hatchet wait (ms) | Timing bar |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| A — Identical delivery | Yes → Yes | 14.045 → 15.310 | 11.703 → 14.407 | 2.342 → 0.903 | 211.8 → 61.0 | +9.01%; met |
| B — Changed identity | Yes → Yes | 20.230 → 18.177 | 19.291 → 17.167 | 0.939 → 1.010 | 172.7 → 64.7 | −10.15%; met |
| C — Delivery failure | No → Yes | 14.709 → 14.810 | 13.907 → 14.176 | 0.802 → 0.634 | 64.0 → 70.4 | Raw only; baseline handoff incomplete |

All six CLI processes exited zero. Both A responses included an extra JSON
field and were scored from their retained raw answers; the other four
matched the requested fields. The scorer authored the harness and scored
by answer ID before joining revision labels. There was one pair per packet,
no operator or tool wait, and no proposed command was executed. The two
eligible pairs measure response latency only. Actual receipt reconciliation
and producer recovery duration remain unmeasured, and these trials do not
establish a speedup. Keep the revised guidance for the recovery handoff;
the retained PostgreSQL proof remains the evidence for stored behavior.

### Replay

Run the frozen packets in the stated order through one local Hatchet worker.
Use fresh Claude CLI sessions outside the checkout, with built-in tools,
MCP servers, settings sources and slash commands disabled and no saved
session. The two pinned guide sets are the only attached material. Preserve
raw replies before decoding and join timing and revision labels after
scoring. Raw outputs are retained privately and are not published.

| Trial | Hatchet run ID |
| --- | --- |
| A baseline | `eaefc4fc-7827-43aa-923f-1bd761e1ef75` |
| A revised | `f7c271b7-2f62-4c7d-a8d9-152ccb7d6b7c` |
| B revised | `23e85b4c-7e1c-427c-bb5a-c318aafd9f44` |
| B baseline | `bdfa4910-9b76-411e-846a-ed616244ec26` |
| C baseline | `432855e4-ba93-40f5-8f74-47c80c1b7c42` |
| C revised | `923007ad-5969-4c43-b609-f93ae056ac3c` |

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
