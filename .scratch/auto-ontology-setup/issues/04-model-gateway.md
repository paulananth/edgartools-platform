# 04. AutoOntology reads OpenAI models on the ChatGPT plan through a local gateway

Status: resolved

The operator asked to run AutoOntology on OpenAI models through their ChatGPT Plus plan (2026-12-19: "guide me step by
step and create a skill"; "dont want to use sonnet only openai"): `REASONING` on `chatgpt/gpt-6.2-sol`, `NON_REASONING`
on `chatgpt/gpt-6-luna` ("use gpt luna-6 for non reasoning"). AutoOntology sends every model call as an OpenAI chat
request, and only for a model name that starts with `openai/`. A LiteLLM gateway on the machine takes those requests
and sends them to ChatGPT by device login; the skill serves API-key providers the same way. Sampled store rows and the
questions go to OpenAI instead of NVIDIA. The operator's request covers that.

- [x] The skill `model-gateway`: `SKILL.md` and `scripts/gateway.py` (`init`, `login`, `up`, `check`, `stop`), LiteLLM pinned to 1.114.2; a dry run with no login or key started, refused each model and stopped (2026-12-19 09:18 ET)
- [x] `auto-ontology` SKILL.md: the models line names the gateway as the way to use a non-NVIDIA model (2026-12-19 09:18 ET)
- [x] `skills/README.md` lists the skill (2026-12-19 09:18 ET)
- [x] `init` wired AutoOntology's two roles (6 settings; the earlier file kept beside it, owner-only) (2026-12-19 09:18 ET)
- [x] The operator signed in with `gateway.py login` on a personal Plus plan; no device-code setting was needed, and the Mac app has none (2026-12-19 09:18 ET)
- [x] `check` passes a plain and a structured-output chat call for both models through the gateway (2026-12-19 09:18 ET)
- [x] AutoOntology's own clients get structured output from both roles in `auto-ontology` and `auto-ontology-ingestion-service` after both were recreated, through `host.docker.internal` to the gateway on 127.0.0.1 (`check --container`, PASS each) (2026-12-19 09:18 ET)
- [x] Review: Standards, Spec and GoF (risky-reviewer: the script handles credentials). GoF: leave it. Standards and Spec, all fixed: an error body that is not JSON is a refusal, not a crash; a role with no provider is refused with a usage line; two providers' models sharing one name are refused; `init` keeps every key it holds; `wire` keeps the app file's mode and its first copy; `up` and `stop` find the gateway by its port and `up` stops when it exits; `check` with no model fails. Re-proved: stop, init, up, a second up refused, `check --container` PASS in both containers (2026-12-19 09:18 ET)
- [x] Learning → skill: model-gateway SKILL.md step 3 (a personal plan signs in with no setting; the Mac app has no switch) and step 4 (both containers recreated, a restart keeps the old `.env`) (2026-12-19 09:18 ET)
