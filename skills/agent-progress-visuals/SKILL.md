---
name: agent-progress-visuals
description: Design clear, logical, accessible visual feedback for AI-agent activity. Use when planning, building, or reviewing agent progress indicators, run states, tool activity, waiting/approval interactions, or execution traces.
---

# Agent progress visuals

Show what the system can prove is happening. The UI is a view of runtime events, not a transcript of hidden reasoning or a guessed percentage.

## Design the activity model

1. Name the user, task, and decision they need to make while work runs. Identify the actual runtime events available to the UI. Do not invent a web-ready stream, progress count, ETA, or cancellation capability the runtime does not provide.
2. Separate the overall run state from the current action and individual step state.
3. Model these run states explicitly:
   - `running`: agent or tool is doing work.
   - `waiting_for_user`: progress is blocked on a choice, approval, or missing input. Say what is needed and why; do not leave a generic spinner running.
   - `complete`: the runtime's actual success condition is satisfied, including required verification/finalization.
   - `failed`: the run cannot proceed or did not satisfy its success condition; show a safe explanation and recovery action.
   - `cancelled`: cancellation has taken effect. Clarify remaining side effects; a cancel request does not prove prior effects were rolled back.
4. Treat retries as explicit attempts. Keep prior failures and completed work understandable. A failed optional step need not fail the whole run if the runtime continues and reports its limitation.

## Choose the visual form from the evidence

| Visual | Use when | Avoid |
|---|---|---|
| Plain status text, optionally with a restrained spinner | Work is active but amount or duration is unknown, such as model inference or tool/network waiting. | A percentage, ETA, or spinner while actually waiting for the user. A spinner means activity, not progress. |
| Determinate progress bar | Runtime reports a trustworthy current value and total for one named metric. Label the unit, such as `12 of 40 records checked`. Keep the metric monotonic within the same attempt. | Percentages based on elapsed time, token count, or equally weighted phases when these do not measure task completion. Never silently reset or move a bar backward. |
| Stepper | Workflow is fixed, linear, and has meaningful known stages users benefit from seeing. Carbon recommends it for linear flows with three or more steps. | Branching, optional, reordered, or open-ended agent tool calls. |
| Expandable trace/activity feed | Agent work contains variable tools, retries, branches, subagents, or useful execution details. Keep one current summary primary and details secondary. | Printing every token, poll, or internal event as a new prominent row. |
| Timeline | User needs a chronological view of dated milestones or completed runs. | Implied percentage or causal dependencies that the data does not support. |

If new evidence makes progress measurable after an unknown wait, update the same named task with the measured quantity. If the task scope changes, label a new phase or attempt instead of quietly changing the denominator.

## Make microinteractions clear

- Acknowledge the user's action immediately; never leave a blank wait. Keep status near the affected task and in a consistent location.
- Use one concise, concrete, verb-led current action: `Searching documents`, `Checking 12 of 40 records`, `Waiting for your approval`. Keep overall state separate from action, for example `Running — Comparing 3 sources`.
- Change status on meaningful runtime events, not on every token or polling tick. Group repetitive retries/polls; show details only when useful.
- Keep unrelated controls usable. Disable only controls that conflict with the operation.
- Keep the final result and terminal status understandable after the activity indicator stops. A success can be brief when the result itself confirms completion; errors and cancellation details must remain available.
- Keep messages factual and user-facing. Do not label generated narration as the model's hidden chain-of-thought or expose private reasoning. Show observable actions and concise progress summaries instead.
- Never offer Stop/Cancel unless the runtime can honor it. Show `Cancel requested` while the runtime is still resolving cancellation; show `Cancelled` only after confirmation.

## Accessibility and motion

- Provide status changes in text, not color, shape, or animation alone. Pair color with a visible label and, where useful, a distinct icon.
- For web content, make non-focus-changing status messages programmatically available to assistive technology. WCAG 2.2 SC 4.1.3 covers status messages about waiting, process progress, results, and errors. Give determinate progress an accessible name and value range; a changing progressbar value alone may not announce useful context. Use a concise polite status/live region for meaningful changes, not every token or percentage tick.
- Keep focus where the user is during routine progress updates. Move focus only for an interaction that requires it, such as a user-confirmation dialog.
- Respect reduced-motion preferences. Do not depend on shimmer, pulsing, or continuous animation to communicate state. WCAG 2.3.3 is Level AAA; WCAG 2.2.2 applies to specified automatically moving/auto-updating content. Follow the product's required conformance level and let users pause or hide motion when required.
- Ensure state text, progress values, errors, and controls remain perceivable at zoom and narrow layouts. Meet text and non-text contrast requirements; do not use color as the only state cue.
- Test announcements and update cadence with a screen reader. A technically valid live region can still be too noisy.

## Errors and recovery

Place an error beside the affected run or step. State what failed in plain language, what completed, and a relevant next action: retry, correct input, choose another source, or stop. Keep diagnostic/raw tool details behind disclosure and follow the product's data-access policy. Do not retry invisibly. Preserve successful steps after a later failure and identify a retry as a new attempt.

For a stall, report only what runtime evidence supports. Use a timeout/stalled message when the runtime can establish that condition; otherwise describe the last known action without claiming the agent is stuck.

## Implementation and review sequence

1. Inspect the existing product surface, event contract, component system, and accessibility conventions before choosing components. Do not add a frontend or UI library solely to display activity without an approved workflow.
2. Map real events to the run/step state model. Define how waiting, resume, failure, cancellation, partial success, and retry appear.
3. Choose the visual form from the table above. In ReUI-based interfaces, Trace fits expandable/nested work, Marker fits compact flat updates, Progress fits measured work, and Timeline fits dated milestones; use the existing stack when it already has equivalents. ReUI components are a component source, not an agent runtime.
4. Specify copy, update triggers, persistence, actions, announcement behavior, and reduced-motion behavior before implementation.
5. Review at least these states: instant completion; unknown long wait; measurable work; waiting for user; repeated tool calls; partial failure; retry; cancellation requested and confirmed; success; screen-reader announcements; reduced motion. Confirm each displayed status is backed by runtime evidence.

## Source guidance

- [Apple Human Interface Guidelines: Feedback](https://developer.apple.com/design/human-interface-guidelines/feedback/) and [Progress indicators](https://developer.apple.com/design/human-interface-guidelines/progress-indicators/)
- [Carbon Design System: Progress bar](https://www.carbondesignsystem.com/building-blocks/core/components/progress-bar/guidelines/) and [Progress indicator](https://www.carbondesignsystem.com/building-blocks/core/components/progress-indicator/guidelines/)
- [W3C WCAG 2.2: Status Messages, SC 4.1.3](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html), [Animation from Interactions, SC 2.3.3](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html), [Pause, Stop, Hide, SC 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html), and [Use of Color, SC 1.4.1](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)
- [ReUI Progress](https://reui.io/components/progress), [Spinner](https://reui.io/components/spinner), [Trace](https://reui.io/components/trace), [Marker](https://reui.io/components/marker), and [Timeline](https://reui.io/components/timeline)
