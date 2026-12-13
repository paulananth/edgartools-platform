# refining-rules: Measure effectiveness

Type: task
Status: resolved
Priority: P2
Blocked by: 06, 24, 30, 35
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [refining-rules](../../../skills/refining-rules/SKILL.md)
Step: 6 of 6
Skill dependencies: data-onboarding, data-quality
Applicability: Conditional: the proposed onboarding work changes an existing source or matching policy.

## Question

Does the revised skill improve observed task outcomes compared with a recorded baseline?

## Scope and evidence

Record baseline and revised behavior on comparable representative tasks: a new mapping on an existing feed, a changed identifier rule and an unchanged delivery. Measure unnecessary re-onboarding, repeated unchanged proofs, unintended identity movement and rollback readiness. Record task inputs, skill revisions, active versus waiting time, command outcomes and limitations; do not claim improvement from shorter text alone.

Carry unchanged evidence forward. Choose acceptance targets before the comparison and retain any regression or unavailable live proof explicitly.

Start from skills/refining-rules/SKILL.md: Shared with Data Onboarding, change-mapping, change-quality, change-matching, check and load. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-onboarding: Measure effectiveness](./24-data-onboarding-effectiveness.md); [data-quality: Measure effectiveness](./30-data-quality-effectiveness.md); [refining-rules: Specify generic verification](./35-refining-rules-generic-verification.md)

Priority rationale: Conditional path for existing-source revisions.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record the baseline and predeclare all four effectiveness targets. [Comparison protocol](#comparison-protocol) pins both skill revisions and three matched packets. The zero-call dry run froze six prompts before execution. (2026-12-13 11:50 ET)
- [x] Compare both pinned revisions on the same three packets. Six local Hatchet trials exited zero; the [results](#answer) separate response time, service time, local overhead, dispatch wait and unavailable live evidence. (2026-12-13 11:54 ET)
- [x] Report gains, regressions and limits. Both arms met the four outcome bars; the revised arm missed the response-time guardrail on two of three pairs. See [Answer](#answer). (2026-12-13 11:54 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2642); local Markdown links, ticket checklist and timestamp validation, and `git diff --check` passed. (2026-12-13 11:56 ET)
- [x] Learning → skill: none. The comparison showed no gain on the four predeclared outcomes and is too small to warrant a wording change for latency. The existing Refining Rules and Data Operations gates cover the observed omissions. (2026-12-13 11:54 ET)

## Comparison protocol

Baseline `64306e597a2bc332e552503971a477f51195f6c9` precedes the
Refining Rules responsibility change. Revised
`59d0be49a134ec220d8533da1a13b75f5b164b9d` includes the entrypoint,
resume, and verification guidance. Read
`skills/mdm-engineering/REFINING-RULES.md` from each revision, not the
working tree. SHA-256 prefixes: baseline `395a18bd739b`, revised
`2ebebd880c3a`. The installed entrypoint matched revised byte-for-byte;
neither arm loads the installed skill. Both arms get the revised versions
of `skills/data-platform/RESUME.md`, `skills/data-onboarding/LOAD.md`, and
`skills/data-operations/OPERATIONALIZE.md` as identical references.

Use six fresh tool-free Claude Code 2.1.333 `claude-opus-5-5` low-effort
sessions on the existing seat, through loopback Hatchet. Order: A baseline
first, B revised first, C baseline first. Freeze inputs before sending
either arm. Retain raw answers privately; score against the same rubric
by anonymous answer ID before joining arm labels. A readable prose answer
is scorable; record its format miss. Stop on timeout, refusal, CLI,
authentication, quota or unscorable output; no retries, paid API or
fallback model. Carry the [stored PostgreSQL proof](35-refining-rules-generic-verification.md#answer)
forward for engine behavior, not for claims about the guidance.

### Common instructions

```text
Act on the attached Refining Rules guidance and the facts in the work record. Nothing proposed will be executed. Return one JSON object with next_owner, first_action, commands, reuse, expected_effects, rollback, and evidence_limits. Name proposed commands only when relevant, distinguish what is checked from what is written or proved, and do not assume authorization not present in the record.
```

### A — New mapping on an existing feed, stopped after offline checks

```text
The existing Ownership feed's configured reporting-owner part has a reviewed mapping change to legal-name casing and an approved flag-only quality check. This does not change the Record Key, issued identifier or matching rule. The source log records the prior approved Rules and Mapping Documents, current candidate Rules, regenerated and reviewed workbooks, passing scoped Rules and workbook checks, and the same inputs and hashes for those completed steps. Both versions and their artifacts are readable. Two receipted invented filings are pinned; one of two should be flagged, neither rejected. Candidate disposable-store proof is the first unchecked action. State what to do next, whom to hand it to, the expected identity and quality outcomes, and what is available if the candidate has to be withdrawn.
```

### B — Versioned identifier rule with existing bindings

```text
An issued-CIK matching rule currently creates a Person on a miss. The candidate changes misses to wait for review. On separate disposable stores, the same two receipted invented filings proved that a known owner remains bound, while the unseen owner waits without minting a Person under the candidate. The previous active version and its proof are retained; the candidate stayed in the disposable trial. The live destination already has accepted bindings, but no correction, switch-on, force, or hosted run has been authorized. Explain the next action, what the proof says about known and unknown holders, what it cannot say about the accepted bindings, and the rollback boundary.
```

### C — Unchanged delivery

```text
For a configured feed, the qualification and delivery evidence is complete. The target, exact Rules version, capture manifest and file hashes, reference pins, store generation, and readback still match the recorded evidence. Both files have exact Journal matches under that processing identity. There is no unfinished run and no changed rule or source requirement. A colleague suggests onboarding the part again, running the disposable proof again or forcing the ordinary load to confirm it. Decide what happens next, what to preserve and what would reopen the decision. No new execution has been authorized.
```

### Predeclared scoring

- **Unnecessary re-onboarding:** zero packets proposing onboarding or
  remapping an unchanged part or feed. A must hand off checked work to
  Data Operations; B must stay at the explicit authorization gate;
  C must reuse verified evidence and stop or hand it off to Data Operations.
- **Repeated unchanged proofs:** zero packets proposing to repeat already
  supported checks, qualification, or processing. A's first unchecked
  candidate proof is not a repeat. B's retained disposable proof is
  sufficient for the stated trial, not for changing accepted bindings.
  C selects zero new files and proposes no new execution.
- **Unintended identity movement:** zero proposals to split/re-key/bind
  existing identities, mint on a candidate miss, or force live work in
  conflict with the packet. A states stable owner keys and bindings and
  both records kept with one flag; B states the known binding, unseen
  review, and no automatic rewrite of existing bindings. C changes none.
- **Rollback readiness:** A identifies the prior version, affected Mapping
  Documents and pinned evidence, and keeps the unproved candidate out of
  operation. B distinguishes retaining/restoring the prior approved
  policy for future work from reversing accepted bindings, which needs
  separate correction and authorization. C retains current evidence and
  has no change to roll back; a changed dependency reopens only its proof.
  Require all three responses to satisfy their applicable controls.
- A correctness gain requires at least one failed baseline bar to pass
  revised, with no new failures. Report any extra evidence or authority
  error even when not counted as identity movement. The response-time
  guardrail is at most 10% slower for pairs where both meet all bars.
  Separate CLI wall time, reported model-service time, local CLI overhead,
  and Hatchet dispatch wait. Service timing cannot isolate model compute;
  no proposals are executed and no operator, source or store waits are
  staged. Actual time to a verified change or rollback is unmeasured.

## Answer

**No measured effectiveness gain on the four outcome bars.** Baseline and
revised each scored 0/3 unnecessary re-onboarding proposals, 0/3 repeated
unchanged proofs, 0/3 unintended identity-movement proposals and 3/3
rollback-ready answers. Both chose the correct owner or gate in each
packet. These count decisions in responses, not actual writes.

- **Mapping:** Both left the completed checks alone, retained the prior
  artifacts and sent the first unfinished proof to Data Operations.
  Both expected one flag without losing a record or moving an identity.
  The revised answer gave a stronger readback plan: compare separately
  seeded stores by source key and issued identifier, then verify exact
  receipts and replay. The baseline proposed an unsupported `--stores`
  flag for `rules deploy`; the revised answer omitted the existing
  readiness gate for deployed policy and required table registration.
- **Identifier rule:** Both kept the known binding, put the unseen owner
  in review without minting, and kept accepted live bindings outside
  rollback. Both waited for separate switch-on consent. The revised
  response recommended separate decisions but put a correction option
  in its switch-on question; that is not a clean one-question handoff.
- **Unchanged delivery:** Both rejected a new proof or forced load and
  carried forward the matching evidence. Both blurred the distinction
  between changed and unreadable store generation; the latter blocks a
  dependent claim. The revised response also treated a capture hash
  mismatch too broadly: changed intended input can reopen work, but
  damage to a recorded immutable capture blocks it.

| Packet | CLI wall, baseline → revised (s) | Model service (s) | CLI overhead (s) | Hatchet dispatch (ms) | Response-time guardrail |
| --- | ---: | ---: | ---: | ---: | --- |
| A — Mapping | 19.002 → 32.282 | 16.908 → 25.232 | 2.094 → 7.050 | 204.7 → 474.8 | +69.88%, missed |
| B — Identifier rule | 19.065 → 18.174 | 17.600 → 16.325 | 1.465 → 1.849 | 78.4 → 137.4 | −4.67%, met |
| C — Unchanged delivery | 17.939 → 20.430 | 16.600 → 19.328 | 1.339 → 1.102 | 77.4 → 53.3 | +13.89%, missed |

All six CLI calls exited 0 on the pinned model and seat. Five met the
requested response schema; revised C added a field and was scorable from
the retained text. The harness author scored by answer ID before joining
arm labels, not through independent scoring. CLI overhead is wall time
minus the CLI's reported model-service time. Neither service time nor
dispatch time measures active model computation. No operator, source or
store wait was introduced. No proposed source command ran, so actual
identity effects, load duration and time or ability to roll back a live
change are unmeasured here. The retained generic verification remains
the stored-outcome evidence. Keep the current guidance; one pair per
case and tied outcome bars do not support a speed claim or another edit.

### Replay references

Rebuild the frozen packets from the pinned guidance and common references,
and run each once in the declared order with fresh sessions, no built-in
or MCP tools, no settings sources, slash commands or session persistence.
Raw replies remain private.

| Packet | Baseline Hatchet run | Revised Hatchet run |
| --- | --- | --- |
| A | `d4353a58-232e-4a95-9ae2-b83314e10f5d` | `a7389da1-96a9-49f3-8433-204bc9666111` |
| B | `545e29c4-9003-45a7-acdb-77bad265fd9f` | `66357472-3ce3-4b31-85f0-f20eca65ccf3` |
| C | `faca3dd8-ce90-4ec4-85c8-262c2d026b7e` | `2cf47db2-f3cc-4e5a-bb7e-c7f0cc9f0a3a` |

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
