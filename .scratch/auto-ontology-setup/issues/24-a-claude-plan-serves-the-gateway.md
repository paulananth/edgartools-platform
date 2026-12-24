# A Claude plan serves AutoOntology's model roles

Status: resolved

Operator, 2026-12-24: "yes, check what AutoOntology needs and build it, default use sonnet only"; "keep the sonnet reasoning
effort to medium".

A LiteLLM provider, `claude-plan`, answers each call with the signed-in `claude -p`, which draws from the operator's own plan.
The sign-in token is never read or stored. Anthropic's support article 15036540 and legal page (read 2026-12-24) set the bounds:
the plan owner's own use through `claude -p`; no token held by another program; an API key for an app serving others.

- [x] What AutoOntology sends: structured output as one tool for a Claude-named model, and a tool loop of five tools (read in the running container) (2026-12-24 14:22 ET)
- [x] Adapter and provider, with nine tests (`tests/contracts/test_claude_plan.py`); the tests failed first with `FileNotFoundError`, the file not yet written (2026-12-24 14:22 ET)
- [x] `init` serves it, allows `reasoning_effort` through and asks no call twice (`test_a_claude_plan_model_is_served_by_the_signed_in_command_and_never_asked_twice`) (2026-12-24 14:22 ET)
- [x] Through the proxy: a tool call, `--effort medium` recorded by a stand-in command, `check --container` PASS (2026-12-24 14:22 ET)
- [x] Declared questions holding "adviser": 7 of 8 right on Sonnet 5.6 at medium, 31 calls, 826K input and 13K output tokens (2026-12-24 14:22 ET)
- [x] Learning → skill: `skills/model-gateway/SKILL.md`, "A Claude plan" (2026-12-24 14:22 ET)
