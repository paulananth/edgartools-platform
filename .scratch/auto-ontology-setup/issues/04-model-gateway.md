# 04. AutoOntology reads OpenAI (ChatGPT plan) and Anthropic models through a local gateway

Status: open

The operator asked to run AutoOntology on OpenAI models through their ChatGPT Plus plan (2026-12-19: "guide me step by
step and create a skill"; "dont want to use sonnet only openai"): `REASONING` on `chatgpt/gpt-6.2-sol`, `NON_REASONING`
on `chatgpt/gpt-5.6-luna` (the plan serves `gpt-5.6` only as `-sol`, `-luna` and `-terra`). AutoOntology sends every
model call as an OpenAI chat request, and only for a model name that starts with `openai/`. A LiteLLM gateway on the
machine takes those requests and sends them to ChatGPT by device login; the skill serves API-key providers the same
way. Sampled store rows and the questions go to OpenAI instead of NVIDIA. The operator's request covers that.

- [ ] The skill `model-gateway`: `SKILL.md` and `scripts/gateway.py` (`init`, `login`, `up`, `check`, `stop`), LiteLLM pinned
- [ ] `auto-ontology` SKILL.md: the models line names the gateway as the way to use a non-NVIDIA model
- [ ] `skills/README.md` lists the skill
- [ ] The operator enables device-code login in ChatGPT and runs `gateway.py login` in their own terminal
- [ ] `check` passes a plain and a structured-output chat call for each model through the gateway
- [ ] AutoOntology's own client reaches the gateway from its container and gets structured output
- [ ] Review: Standards, Spec and GoF
- [ ] Learning → skill
