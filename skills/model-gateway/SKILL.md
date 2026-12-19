---
name: model-gateway
description: Serve OpenAI (ChatGPT plan or API key) and Anthropic models to an app that speaks OpenAI chat, such as AutoOntology, through a local LiteLLM gateway. Use when choosing or changing the models AutoOntology or another app calls, signing in a ChatGPT plan, or when a model call is refused.
---

# Model gateway

AutoOntology calls each model role (`REASONING`, `NON_REASONING`, `EMBED`, `RERANK`) through `<ROLE>_ENDPOINT`, `<ROLE>_API_KEY`
and `<ROLE>_MODEL` in its `.env`, as an OpenAI chat request with structured output, and uses its OpenAI client only for a model
name that starts with `openai/`. A LiteLLM gateway on the machine takes those requests and sends each to its provider: a
ChatGPT plan by device login, Anthropic or OpenAI by API key. Every model it serves is named `openai/<model>`.

One script does every step: `scripts/gateway.py`, run as

```
uv run --no-project --with 'litellm[proxy]==1.114.2' python <this skill>/scripts/gateway.py <command>
```

Its folder is `~/.config/bezalel/model-gateway/` (owner-only): `gateway.env` holds the gateway's master key and the provider
keys, `litellm.yaml` the models. The ChatGPT login is LiteLLM's own file, `~/.config/litellm/chatgpt/auth.json`. No command
prints a key or a token, and none is ever read, printed or copied by hand.

## Set it up

1. **Pick the models.** A model's name is LiteLLM's: `chatgpt/<model>` for a ChatGPT plan, `anthropic/<model>` or
   `openai/<model>` for an API key. LiteLLM's model list (`model_prices_and_context_window_backup.json` in the installed
   package) names what each provider serves; use only a name it lists with structured output. Keep `EMBED` and `RERANK` on
   their current endpoint: Anthropic serves no embedding, and a changed embedding model means embedding every object again.
2. **Write the configuration and wire the app.**
   `init --role REASONING=<model> --role NON_REASONING=<model> --app-env <app>/.env` writes the folder, makes the master key
   once, and sets those roles' three settings in the app's `.env`, leaving every other line. The app reaches the gateway at
   `http://host.docker.internal:4000/v1` (`--endpoint` for another). A running gateway reads its models only when it
   starts: after `init` changes them, `stop` and `up`.
3. **The operator signs in, in their own terminal.** Hand over each step as a `!` command; never run one for them.
   - ChatGPT plan: run `gateway.py login`; the operator opens the address it prints and enters its code. It waits for
     them past the shell's two minutes and ends with `ChatGPT login saved`. A personal plan signs in with no setting; if the
     code is refused, turn on device code login under Settings → Security on chatgpt.com (the Mac app has no such switch;
     a workspace admin turns it on for a Business workspace).
   - API key: put the key in the `SET:` line `init` printed, in `gateway.env`.
4. **Start and prove it.** `up`, then `check`: a plain and a structured-output chat call per model, `PASS` only when all
   answer. After recreating the app so it reads its `.env`, `check --container <app container>` makes the same structured
   call through the app's own clients. AutoOntology calls models from two containers, `auto-ontology` and
   `auto-ontology-ingestion-service`: recreate them with the auto-ontology skill's sync (`catalog-services.sh
   sync-auto`, which loads the checkout's override; a restart keeps the old `.env`) and check each.
5. **Stop** with `stop`. The gateway runs only while the app needs its models. `up` records the process it starts in
   `gateway.pid`, and `check` and `stop` act only on that process while it listens on the port as this user: another
   service on the port is never signalled and never sent the master key, whatever its command line says.

Changing the models changes what the next compilation and the next questions use; the semantic layer already compiled
stays until it is compiled again, which rewrites it and needs the operator's word. The rows the app samples and the
questions go to the providers the roles name.

## When a call is refused

| `check` says | Cause | Fix |
| --- | --- | --- |
| `refused 401` | The provider key is empty or wrong | The operator sets it in `gateway.env`; `stop`, `up` |
| `refused 400` on a `chatgpt/` model | No login, or the login expired | The operator runs `login`; `stop`, `up` |
| `refused 429` | The plan's usage limit, or the gateway cooling a model after errors | Wait, or move the role to an API-key model; the gateway retries three times |
| plain `ok`, structured not | The model gives no structured output on the chat path | Choose another model for that role |
| `--container` fails, host `check` passes | The app has not read its `.env`, or cannot reach the gateway | Recreate the app's containers with `catalog-services.sh sync-auto` |
| structured `not the schema` or `empty answer` | The model answered outside the schema | Choose another model for that role |

The gateway's log is `proxy.log` in its folder: read the line for the refused model.

## Handshake

The app's setup and what it reads stay with its own skill ([auto-ontology](../auto-ontology/SKILL.md)); this skill owns
only which model answers each role and the gateway that serves it.
