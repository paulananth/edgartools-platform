# Enforcing meaningful skill tool calls

Research date: 2026-12-06. Scope: official documentation and static inspection of the rebased worktree at `59ad6945a`; no API experiments, service startup, model changes, hook installation, or live-settings inspection.

## Conclusion

**Keep reasoning enabled; enforce required work in the harness, not by adding `MUST` to Markdown.** Anthropic's forced `tool_choice` is a request-level control, is rejected by several models, and skips thinking on models that accept it. `strict: true` constrains arguments, not whether a call occurs. A real execution receipt plus an independent completion gate is the recommended cross-runtime boundary. [Anthropic forcing tools][A1] [Strict tool use][A2]

For an adaptive-thinking Claude model, use supported thinking settings with `tool_choice: {"type":"auto"}` and require the relevant receipt before accepting task success. This allows reasoning before tool selection without pretending `auto` guarantees a call. This is a design recommendation derived from the documented distinction, not an implemented repo capability. [Thinking compatibility][A3] [Thinking steering][A4] [Anthropic forcing tools][A1]

## 1. Five different controls

| Layer | What it actually controls | What it does not prove |
| --- | --- | --- |
| API tool choice | Whether generation may, must, or must not emit a tool call; named selection where supported. | Tool execution, correct business arguments, authorization, or successful task completion. [A1][O1] |
| API strict schema | Shape and types of generated arguments within the supported schema subset. | That a call occurs, that a referenced file is the intended file, or that an operation succeeds. [A2][O1] |
| Skill Markdown | Instructions and discovery/invocation metadata interpreted by a host. | A portable API parameter or deterministic execution of each written step. [C1][O2] |
| Harness preflight | Host code can perform a specific operation before giving its result to the model; Claude Code supports injected shell commands with important policy and execution caveats. | That the model chose the tool, or that every runtime supports the same syntax. [C1] |
| Completion acceptance | Proposed host-owned gate verifies actual execution and its outputs before marking a task successful. | That a Stop hook alone cannot fail, be disabled, or reach a continuation limit. [C2][O3] |

A generated tool call is a request, not its result: OpenAI's documented flow explicitly separates receiving the call, executing application code, returning the output, and requesting the next model response. Record these stages separately. [O1]

## 2. Anthropic Messages API: forcing versus thinking

### Request controls

With tools supplied, `auto` lets Claude decide; `any` requires one of the available tools; `tool` selects a particular named tool; `none` prevents tool use. On models supporting forcing, the named fragment is:

```json
{"tool_choice":{"type":"tool","name":"profile_dataset"}}
```

This is an API request fragment, **not skill frontmatter**. `any` is insufficient when an unrelated tool would not satisfy the workflow. Even a named call still needs host-side argument and execution checks. [A1][O1]

### Compatibility findings in the documentation retrieved for this research

| Setting/model | Documented behavior | Consequence |
| --- | --- | --- |
| Manual extended thinking: `thinking: {"type":"enabled","budget_tokens":...}` | Forced `any` and `tool` are unsupported and return an error. | Use `auto`/`none`; do not combine manual thinking with forcing. [A1] |
| Adaptive thinking, on a model accepting forced tool choice | Adaptive mode itself does not prohibit forcing, but the forced response starts with `tool_use` and contains no `thinking` block. | An accepted forced call is not a thinking-before-calling solution. [A1][A3] |
| Claude Fable 5.2, Mythos 5.2, Opus 5.5, Sonnet 5.5, Fable 5.1, Mythos 5.1 | `any` and named `tool` return HTTP 400 regardless of thinking settings. | Use `auto` plus a host gate when execution is mandatory. Strict mode does not replace that gate. [A1] |
| Claude Opus 5 and Haiku 5.5 | Named as models with thinking on by default that accept forcing; forcing still skips thinking. | Do not infer forcing support from thinking support alone. [A1] |
| Claude 4.7 and later | Manual `enabled`/`budget_tokens` thinking is unsupported; requests using it return HTTP 400. | Choose a supported adaptive configuration rather than copying a legacy example. [A3][A5] |
| Claude Opus/Sonnet 4.6 | Adaptive and deprecated manual thinking are supported. | Mode selection matters to tool-choice compatibility. [A3] |
| Thinking-capable Claude 4.5 models | Extended thinking only; `adaptive` is rejected. | Do not apply an adaptive configuration universally. [A3] |

These are documentation findings, not account/model-availability checks. Keep a capability decision keyed to the exact selected model and platform; do not silently retry unsupported forcing by disabling thinking or switching models. That is the recommended operational policy, not a behavior established for every SDK or CLI. [A1][A3]

Adaptive thinking allocates reasoning per request. Effort is soft steering, and no effort level guarantees a thinking block on every turn. Requiring visible thinking text is therefore not an execution or success check. Preserve returned thinking blocks unmodified when round-tripping tool-use history. [A3][A4]

### Strict input does not mean required occurrence

Anthropic's `strict: true` constrains token sampling to schema-valid tool inputs. The docs recommend combining strict tools with `tool_choice: {"type":"any"}` **on models supporting forcing** to obtain both occurrence and input conformance. With `auto`, strict tools can still be unused. Business checks such as matching the authorized capture, approved output directory, or current task are additional application requirements. [A1][A2]

## 3. Claude Code: instructions, preflight, and hooks

- A skill is a `SKILL.md` instruction package. Claude can choose it by relevance or the user can invoke `/name`; these are invocation routes, not Messages API `tool_choice`. [C1]
- `disable-model-invocation: true` prevents automatic invocation; `user-invocable: false` removes user invocation. Neither forces the skill's operational tools to run. [C1]
- `allowed-tools` temporarily pre-approves tools subject to documented limits; `disallowed-tools` removes tools while active. Pre-approval and availability are not mandatory occurrence. Do not widen permissions merely to improve compliance. [C1]
- Claude-specific frontmatter is not automatically portable. The docs distinguish standard metadata from Claude Code extensions such as hooks, model selection, subagent context, and dynamic context injection. [C1]

### Deterministic preflight is different from a model-generated call

Claude Code's `` !`command` `` syntax runs a shell command while rendering a skill and substitutes its output before the skill content reaches Claude. This is a useful preflight for a bounded, already-authorized operation. It is host-initiated execution, not proof that the model elected to call a tool. [C1]

Important limits:

1. Commands use the session working directory; resolve bundled paths explicitly. A failed command normally aborts invocation, with documented exit-code exceptions for searches/comparisons. Do not append `|| true` to a required check. [C1]
2. Shell execution can be disabled by policy. A command can also be backgrounded by the shell tool timeout while the skill still renders; background launch is not successful completion. [C1]
3. Injected commands undergo permission checks and never prompt while rendering. In auto mode an unmatched command can instead become an instruction for Claude to run later. Thus injection syntax alone is not an unconditional execution guarantee. Preserve the approval boundary. [C1]
4. **`PreToolUse` does not fire for injected skill commands.** The documented interception event is `PreSkillShellCommand`. A receipt adapter must explicitly account for this path rather than assuming ordinary pre-tool hooks observed it. [C1][C2]

### Hooks help, but must not be the only success boundary

`PreToolUse` can reject a matching requested call; it cannot observe the absence of all calls. `PostToolUse` receives tool inputs/results and call identity and can support receipt collection. `Stop` can return `{"decision":"block","reason":"..."}` to continue an incomplete turn. Skill-scoped hooks only register after invocation, so they cannot catch a skill that was never loaded. [C2]

Coverage and failure behavior matter: Claude documents disabled hooks, managed restrictions, skill hook limits, non-blocking handler failures, Stop not firing on user interruption, API errors using `StopFailure`, and an eight-consecutive-continuation cap for Stop hooks. A bounded recovery prompt is useful; it is not fail-closed task acceptance. The outer controller must independently reject missing receipts after an interrupt, crash, timeout, or exhausted recovery. [C2]

Prefer deterministic command handlers for objective receipt checks rather than asking another model whether the prose seems compliant. This is a recommendation; hook registration, trust, and event behavior still need qualification in the installed host version. [C2]

## 4. OpenAI Responses API and Codex

### Responses API

OpenAI documents `tool_choice: "auto"` for zero or more functions, `"required"` for one or more, and a named function choice for exactly one specific function. `parallel_tool_calls: false` restricts a turn to zero or one call. For a supported function-calling model, a named request fragment is:

```json
{
  "tool_choice":{"type":"function","name":"profile_dataset"},
  "parallel_tool_calls":false
}
```

As with Anthropic, this belongs to the API integration, not Codex skill Markdown. The host still executes and verifies the function. [O1]

Set `strict: true` explicitly rather than relying on defaults. Strict function schemas require `additionalProperties: false` on each object and every declared property to be required; nullable types represent optional values. The retrieved guide says Responses may normalize an omitted-strict schema or fall back to non-strict, while explicitly incompatible strict schemas are rejected. These are schema controls, not file authorization or operation-success checks. [O1]

The guide explicitly supports tool workflows with reasoning models and requires returning reasoning items alongside tool outputs. It does not establish an Anthropic-style blanket incompatibility between reasoning and named tool choice. Do not transfer Anthropic's manual-thinking restriction to OpenAI, or assume every OpenAI model/tool combination is supported without its own capability check. [O1]

### Codex skills and hooks

Codex skills use progressive disclosure; users can explicitly mention a skill with `$name`, or Codex can select it implicitly. `agents/openai.yaml` supports `policy.allow_implicit_invocation` and tool dependency metadata. The skill documentation does not describe these as a requirement that a particular function execute. It recommends scripts when deterministic behavior is needed. [O2]

The current official Codex hooks page documents local command and MCP handlers, including `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, and `Stop`; therefore **“Codex has no hooks” is not supported by the current evidence**. Non-managed hooks require review and trust of the exact definition, and changed hooks are skipped until trusted. Do not bypass that review for this rollout. [O3]

Do not promise universal coverage:

- Shell/unified exec, `apply_patch`, MCP, and other local function tools have documented pre/post coverage. Hosted tools such as `WebSearch` do not, specialized paths can opt out, and `write_stdin` does not rerun pre-tool checks. [O3]
- Codex MCP hooks use existing connections, do not request tool approval or trigger other hooks, and missing servers/tools or errors do not block the action. Keep operational execution in the normal approved tool path; use hooks for checking/collection rather than approval-free side effects. [O3]
- `PreModelRequest`/`PostModelRequest` are diagnostic only and cannot mutate requests or block them; they are not a documented way to inject Responses `tool_choice`. [O3]
- `Stop` blocking creates a continuation prompt, not a rejected task. `PostToolUse` cannot undo completed side effects. Cloud orchestration has different scope and supported handlers from local Codex. An external acceptance gate remains necessary. [O3]

These facts describe the current official documentation, not verification of the locally installed Codex version, enabled hook feature, trust state, or this omp session's adapters. [O3]

## 5. Evidence in the rebased repository

Static inspection only; links below are relative to this findings file.

| Local evidence | Finding and boundary |
| --- | --- |
| [Shared skill linker](../../skills/link.sh#L17-L48) | Validates each skill and links `.agents/skills/<name>` to the repository and `.claude/skills/<name>` through that shared directory. This is shared source distribution, not equal host semantics or proof the installer ran. |
| [Profiling skill](../../skills/data-profiling/SKILL.md#L1-L34) | Declares a workflow that reads captures and writes findings, with an explicit separation from store/rule/source changes and operator approval. A suitable bounded pilot, not a reason to require tooling for unrelated conceptual questions. |
| [Profiling metadata](../../skills/data-profiling/agents/openai.yaml#L1-L4) | Contains interface text/default prompt; it does not contain a tool-execution gate. |
| [Profiling command](../../skills/data-profiling/scripts/profile_data.py#L82-L125) and [input/code identity](../../skills/data-profiling/scripts/profile_data.py#L52-L74) | `run` accepts named inputs, name and output; input hashes, profiler hash and settings identify reusable file-backed findings. Unchanged evidence can return success by reuse, so a correct gate must not force wasteful reprocessing. |
| [Load operator](../../.claude/agents/load-operator.md#L4-L11) | Scoped `PostToolUse` Bash hook invokes a monitoring script. This is evidence of a specific hook declaration, not proof of global registration or active coverage. |
| [Hatchet model config](../../scripts/dev/skills_refinement_hatchet/models.json#L1-L13) and [runner](../../scripts/dev/skills_refinement_hatchet/runner.py#L58-L114) | Runner reads JSON and passes Claude Haiku 5.5 for implementation and `gpt-6-luna` for testing/fallback. [README model names](../../scripts/dev/skills_refinement_hatchet/README.md#L3-L7) differ; use executable config, not README prose, for configured selection. This does not establish local model availability or service activity. |
| [Runner result capture](../../scripts/dev/skills_refinement_hatchet/runner.py#L13-L25), [test prompt](../../scripts/dev/skills_refinement_hatchet/runner.py#L87-L94), [workflow gates](../../scripts/dev/skills_refinement_hatchet/workflows.py#L20-L49) | Runner returns CLI exit status and a bounded output suffix. Test prompt requests `VERDICT: READY`/`NOT_READY`, but workflow checks only return codes: it does not parse the verdict, require particular tool events/arguments, or validate an artifact receipt. **A zero-exit NOT_READY report can pass this orchestration gate.** This is static control-flow evidence, not an executed experiment. |

The installed `skill://research` resolved outside the repository, while the rebased worktree has no `skills/research/SKILL.md`. This research therefore does not assume every available skill is maintained by this repository or covered by its linker.

## 6. Proposed small cross-runtime rollout — not implemented

### Pilot one real workflow, not every response

**Skill:** `data-profiling`. **Named tool:** `profile_dataset`. **Trigger:** an explicit registered task requesting initial profiling of already captured, authorized local files into a designated private output folder. Exclude advice-only questions, research, approval recording, provider fetches, loads and database inputs from this first contract. The local profiler supports file identity and reuse and has separate approval/compare operations, which makes this a bounded existing operation rather than a dummy compliance call. [Profiling contract](../../skills/data-profiling/SKILL.md#L10-L34) [Command and reuse](../../skills/data-profiling/scripts/profile_data.py#L82-L176)

Proposed architecture:

1. **Register intent before generation.** Controller creates a task manifest with skill/operation, authorized input identities, output scope, required evidence and run nonce. Explicit workflow entry is the deterministic trigger; natural-language implicit matching stays best effort. Do not require a call on every conversational turn.
2. **Expose one adapter over the existing command.** `profile_dataset` accepts `task_id`, dataset name, a non-empty list of named capture references, and an output reference. Resolve them through the controller manifest, not arbitrary model-supplied shell commands. Execute `profile_data.py run` using an argument vector, without shell interpolation. Preserve existing matching-evidence reuse; omit `--again` and prohibit `approve`.
3. **Check semantics before execution.** Reject unknown/extra fields, duplicates, wrong task identity, unauthorized paths, traversal/symlink escapes, mismatched capture identities, an output outside the allowed private root, and attempts to overwrite approved findings. Validate exact intended name/input/output/settings against the manifest; schema-valid strings alone are insufficient. Preserve ordinary tool permissions and any required human approvals.
4. **Record actual execution.** The trusted adapter/controller stores the receipt after completion, not the model and not an arbitrary writable receipt file. It returns a compact receipt identifier and relevant measured results to the model. Hooks may collect additional observed events, but are not the source of truth for injected commands or unobserved paths.
5. **Reason with verified results.** Keep the chosen reasoning-capable model and supported settings. Claude/Codex skills instruct use of the tool; a controlled API harness may additionally force the named function where compatible. If inputs are already known and authorized, a controller preflight may call the adapter directly instead. Label that receipt `origin: preflight`, not `origin: model_tool`.
6. **Fail closed at task acceptance.** Accept success only when the controller validates the receipt and current output artifacts. CLI exit zero, a READY line, a hook completion, a call request without a result, or prose saying “done” is insufficient. On missing evidence, one bounded recovery can request the exact missing operation; otherwise finish as blocked/incomplete, never as successful. Cancellation, timeout, policy denial and unsupported configuration are explicit non-success outcomes; do not loop, alter models, waive approval or run an unrelated tool to satisfy a counter.

The proposal addresses the concrete return-code-only gap in [the Hatchet workflow](../../scripts/dev/skills_refinement_hatchet/workflows.py#L20-L49) and the host-specific limitations documented above; it is not a claim that the adapter or receipt store already exists. [C1][C2][O3]

### Proposed real-tool receipt contract

A receipt must bind:

- **Identity:** schema version, controller-issued task/run/attempt identity, origin (`model_tool` or `preflight`), canonical tool name, tool/adapter version, and actual host call ID when present. A preflight has its own execution ID; do not invent an API call ID.
- **Validated scope:** normalized arguments, permitted input manifest and content identities, selected output scope, profiler identity/settings, and the approval/policy decision reference where needed. Keep sensitive paths and data private; public reports contain only sanitized evidence.
- **Execution:** start/end, completed process outcome, and result status (`executed`, `reused_verified`, `failed`, `denied`, or `cancelled`). Background startup is pending, not success.
- **Result:** actual findings/report locations and hashes plus parser-checked dataset/input/profiler identities and the required outputs for this operation. For reuse, verify the existing artifacts and their matching basis before issuing `reused_verified`; do not count “no files changed” as failure or “reused” text alone as proof.
- **Authenticity/freshness:** controller-owned receipt record, tied to the active task and scope; reject an old/different-task receipt, altered artifacts or self-authored JSON in an assistant message. An artifact hash identifies bytes; by itself it does not prove provenance or correctness.

This is a proposed contract, grounded in the existing profiler's [identity basis](../../skills/data-profiling/scripts/profile_data.py#L52-L74) and [reuse/write behavior](../../skills/data-profiling/scripts/profile_data.py#L110-L125). It intentionally distinguishes successful real execution from a model merely emitting schema-valid arguments. [A2][O1]

### Qualification cases before enabling the pilot

These are proposed acceptance cases, **not tests run during this research**.

| Case | Required result |
| --- | --- |
| Authorized small captured fixture; correct arguments and completed profiling | Accept only a trusted receipt with parsed, matching outputs. |
| Identical captured inputs/profiler/settings with valid retained artifacts | Accept verified reuse; no forced full rescan. |
| Advice-only profiling question or unrelated skill | No operational tool requirement; no dummy invocation. |
| Named call with valid JSON but another input/name/output or missing required settings | Reject before execution; explain the semantic mismatch. |
| Unrelated tool, `--help`, shell echo, or fabricated receipt/prose | Does not satisfy the registered operation. |
| Process exits nonzero, times out, is denied, or only launches in background | No success receipt; retain explicit failed/pending state. |
| Exit zero but missing/unparseable/mismatched output; test agent says NOT_READY | Reject task completion. |
| Same arguments but old task receipt, changed capture, changed profiler or modified artifact | Reject stale evidence; use the normal intended operation, not a blanket forced replay. |
| Approved findings would be replaced, scope escapes, or provider access is requested | Stop at the existing safety/approval boundary; no auto-approval. |
| Hook disabled/untrusted/missing, handler crashes, host tool path uncovered, user interrupts | Outer gate rejects success without valid evidence; hook failure must not become acceptance. |
| Anthropic manual thinking plus forced choice, or a model rejecting forcing | Explicit configuration failure; preserve the model/settings decision rather than silently degrading. |
| Claude injected-command path or controller preflight | Require adapter-owned completed receipt; do not depend on `PreToolUse` observing it or mislabel it a model-generated call. |

### Rollout order

Start with the adapter and receipt verifier in one explicit workflow; qualify the cases above on small synthetic captures in both runtimes. Add host-specific hooks only after confirming their actual registration, trust and coverage; retain the outer gate. Extend to another skill only when its meaningful trigger, operation, arguments and successful evidence can be specified. Instruction-only skills need no arbitrary execution requirement. This is a recommendation, not an authorization to install hooks or execute this pilot.

## 7. Remaining gaps

- No paid calls or CLI skill executions were performed, so model/provider compatibility and the proposed acceptance cases are documented/design evidence, not runtime qualification. [A1][A3][O1]
- Installed Claude/Codex versions, effective permissions, hook enablement/trust and omp-specific event coverage were not inspected. Official Claude Code/Codex behavior must not be assumed to describe an unrelated host adapter. [C1][C2][O3]
- Static Hatchet code establishes configured commands and return-code gates, not that Hatchet is running or has executed any ticket. [Runner](../../scripts/dev/skills_refinement_hatchet/runner.py#L13-L25) [Workflow](../../scripts/dev/skills_refinement_hatchet/workflows.py#L20-L49)
- A general solution for arbitrary implicit-language triggers, hosted-tool coverage and every installed skill is not established. Explicit registered operations and an external receipt gate are the bounded starting point. [C1][O2][O3]
- The proposed trusted receipt store, artifact verifier, runtime adapters and authoritative acceptance decision are not implemented. Their negative cases must pass before claiming enforcement.

## Official sources

[A1]: https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools#forcing-tool-use
[A2]: https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use
[A3]: https://platform.claude.com/docs/en/build-with-claude/thinking-troubleshooting
[A4]: https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost
[A5]: https://platform.claude.com/docs/en/build-with-claude/extended-thinking
[C1]: https://code.claude.com/docs/en/skills
[C2]: https://code.claude.com/docs/en/hooks
[O1]: https://developers.openai.com/api/docs/guides/function-calling
[O2]: https://learn.chatgpt.com/docs/build-skills
[O3]: https://learn.chatgpt.com/docs/hooks

- [Anthropic: Define tools / forcing tool use][A1]
- [Anthropic: Strict tool use][A2]
- [Anthropic: Thinking support and rejected configurations][A3]
- [Anthropic: Steering thinking][A4]
- [Anthropic: Extended thinking][A5]
- [Claude Code: Skills, frontmatter, injected commands and permissions][C1]
- [Claude Code: Hooks, lifecycle and failure behavior][C2]
- [OpenAI: Function calling with Responses][O1]
- [OpenAI: Build skills for ChatGPT and Codex][O2]
- [OpenAI: Codex lifecycle hooks][O3]
