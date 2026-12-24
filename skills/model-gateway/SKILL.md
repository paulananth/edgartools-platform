---
name: model-gateway
description: Serve Claude (the operator's Claude plan or an API key) and OpenAI (ChatGPT plan or API key) models to an app that speaks OpenAI chat, such as AutoOntology, through a local LiteLLM gateway, and serve AutoOntology's embedding model on this machine. Use when choosing or changing the models AutoOntology or another app calls, signing in a ChatGPT plan, when a model call is refused, or when an embedding call fails or the hosted embedding service is down.
---

# Model gateway

AutoOntology calls each model role (`REASONING`, `NON_REASONING`, `EMBED`, `RERANK`) through `<ROLE>_ENDPOINT`, `<ROLE>_API_KEY`
and `<ROLE>_MODEL` in its `.env`, as an OpenAI chat request with structured output, and uses its OpenAI client only for a model
name that starts with `openai/`. A LiteLLM gateway on the machine takes those requests and sends each to its provider: a
Claude plan through the signed-in `claude` command, a ChatGPT plan by device login, Anthropic or OpenAI by API key. Every model it serves is named `openai/<model>`.

One script does every step: `scripts/gateway.py`, run as

```
uv run --no-project --with 'litellm[proxy]==1.114.2' python <this skill>/scripts/gateway.py <command>
```

Its folder is `~/.config/bezalel/model-gateway/` (owner-only): `gateway.env` holds the gateway's master key and the provider
keys, `litellm.yaml` the models. The ChatGPT login is LiteLLM's own file, `~/.config/litellm/chatgpt/auth.json`. No command
prints a key or a token, and none is ever read, printed or copied by hand.

## Set it up

1. **Pick the models.** A model's name is LiteLLM's: `claude-plan/<model>` for a Claude plan, `chatgpt/<model>` for a ChatGPT plan, `anthropic/<model>` or
   `openai/<model>` for an API key. LiteLLM's model list (`model_prices_and_context_window_backup.json` in the installed
   package) names what each provider serves; use only a name it lists with structured output. Keep `EMBED` and `RERANK` on
   their current endpoint; on an Apple silicon Mac, `EMBED` can be served [on that machine](#serve-the-embedding-model-on-this-machine).
2. **Write the configuration and wire the app.**
   `init --role REASONING=<model> --role NON_REASONING=<model> --app-env <app>/.env` writes the folder, makes the master key
   once, and sets those roles' three settings in the app's `.env`, leaving every other line. The app reaches the gateway at
   `http://host.docker.internal:4000/v1` (`--endpoint` for another). A running gateway reads its models only when it
   starts: after `init` changes them, `stop` and `up`.
   `--effort <low|medium|high|xhigh>` says how hard every served model reasons; `init` writes what it is given, so give it
   again with each change of model. A higher effort answers more slowly and uses more of the plan.
3. **The operator signs in, in their own terminal.** Hand over each step as a `!` command; never run one for them.
   - Claude plan: the operator is signed in to Claude Code on this machine (`claude`, `/login`). Nothing else is set.
   - ChatGPT plan: run `gateway.py login`; the operator opens the address it prints and enters its code. It waits for
     them past the shell's two minutes and ends with `ChatGPT login saved`. A personal plan signs in with no setting; if the
     code is refused, turn on device code login under Settings → Security on chatgpt.com (the Mac app has no such switch;
     a workspace admin turns it on for a Business workspace).
   - API key: put the key in the `SET:` line `init` printed, in `gateway.env`.
4. **Start and prove it.** `up`, then `check`: a plain and a structured-output chat call per model, `PASS` only when all
   answer. After recreating the app so it reads its `.env`, `check --container <app container>` makes the same structured
   call through the app's own clients. AutoOntology calls models from two containers, `auto-ontology` and
   `auto-ontology-ingestion-service`: recreate them with the auto-ontology skill's sync (`catalog-services.sh
   sync-auto`, which loads the checkout's override; a restart keeps the old `.env`) and check each. For a change of model alone,
   `catalog-services.sh reload-app` recreates the app and leaves the ingestion service, which imports again whenever it starts and
   keeps its models until the next sync.
5. **Stop** with `stop`. The gateway runs only while the app needs its models. `up` records the process it starts in
   `gateway.pid`, and `check` and `stop` act only on that process while it listens on the port as this user: another
   service on the port is never signalled and never sent the master key, whatever its command line says.

**Both roles run `claude-plan/claude-sonnet-5-6` at `--effort medium`** (for AutoOntology; operator ruling). The app has two
roles and cannot pick a model per task, and nearly all its tasks ask for `REASONING`, so that role's model carries nearly every
call.

Changing the models changes what the next compilation and the next questions use; the semantic layer already compiled
stays until it is compiled again, which rewrites it and needs the operator's word. The rows the app samples and the
questions go to the providers the roles name.

## A Claude plan

`claude-plan/<model>` is served by `scripts/claude_plan.py`, which runs `claude -p` once for each call: no tool, no project
file, none of the gateway's keys, and no longer than AutoOntology waits. A tool the app offers is a shape of the reply, which
the app runs itself.

- **For the operator's own use alone.** Anthropic lets a plan serve its owner through `claude -p`; it forbids storing or passing
  on the sign-in token, and offering a plan sign-in to others. Never put the token in `gateway.env`. An app that serves other
  people takes an API key (`anthropic/<model>`).
- **It spends the plan that Claude Code spends.** A used-up plan is `refused` in `usage.jsonl` and stops both until it resets.
  Grade a few questions first (`ask_questions.py --only <words>`) and count their tokens before a run of every question.
- **LiteLLM drops a setting it does not know** for this provider: `init` allows `reasoning_effort` through by name.

## Answer a model usage question

The gateway keeps every call it passes, success or failure, as one line in `usage.jsonl` (`scripts/usage_record.py`, a LiteLLM
callback): each attempt's time, the model asked for and the one that answered, how it ended, input and output tokens, seconds, the
provider's charge, the same tokens at the model's own API price, the input the model takes, and the call it belongs to. No prompt, answer
or error text is kept.

```
gateway.py usage --since <ET day> --by hour|day
```

prints, for each ET hour or day and model: calls and their attempts (the gateway asks a failed call again), how each call ended (`ok`,
`refused`: 429, the plan's usage limit, `failed <code>`), tokens in and out over all attempts,
`cost` (a ChatGPT plan charges no call, so 0), `at API price` (what the same tokens cost on the API; `n/a` where LiteLLM lists no
price), the median and slowest seconds of an attempt, and the largest share of the model's input window one attempt used. A line that
cannot be read is counted, not summed.

- **What each question cost.** AutoOntology keeps each question's ask and answer times; `scripts/question_cost.py --auto-env <its .env>
  [--since <ET day>]` (`--with sqlalchemy --with 'psycopg[binary]'`) reads them read-only and gives each question the calls (all their
  attempts) its window alone holds: seconds, calls, tokens, cost and API price, the price only when every attempt has one. A call two
  windows hold, an unanswered question's included, is shared and counted apart, never split, so
  questions asked side by side show only their own calls: ask one at a time (`ask_questions.py --at-once 1`) for an exact cost. A
  question asked before the gateway's first kept call went to its models another way, and one with no call kept is counted, never costed at nothing. Attempts in no
  question are the app's other work (an import, a compilation, a feed).
- **A refusal for the usage limit is final until the plan resets.** The gateway asks none again (`RateLimitErrorRetries: 0`);
  AutoOntology still asks up to six times, so each refusal it reports is several lines here.
- **After a refusal, stop asking** until the reset: every question spends the same plan.
- `proxy.log` also lists each call's status (`POST /v1/chat/completions`), with no model, time or tokens.

## Serve the embedding model on this machine

AutoOntology embeds every imported table, column and term, every edited description and every question. `scripts/embedding.py`
serves NVIDIA's open embedding model with llama.cpp on `127.0.0.1:4001`, so none of those texts leaves the machine for it.
It is the same model as the hosted one, so the vectors already stored stay valid, in both directions.

```
run() { uv run --no-project python <this skill>/scripts/embedding.py "$@"; }
run init                          # downloads the program and the model, each only as its recorded checksum
run up                            # starts it; needs about 2.5 GB of memory, so stop what is not in use first
run wire --app-env <app>/.env     # points EMBED at it, keeping the settings it replaces
bash infra/scripts/catalog-services.sh sync-auto      # recreates the containers: a restart keeps the old settings
run check --container auto-ontology --container auto-ontology-ingestion-service
```

- **Start it before AutoOntology is used, and after the machine restarts.** The containers come back by themselves and this
  does not. While it is stopped, imports, edits and questions fail.
- **Only `check` proves the search.** It embeds a sample of 32 stored texts again through each container's own client and compares
  them with their stored vectors. AutoOntology marks a text as stored text or question only for a model name that holds
  `nemotron-3.5-embed-1b-nvfp4`, and the service answers to any name: another name gives meaningless matches with no error.
- **A text over the service's limit is refused, and the app's edit fails with it.** AutoOntology embeds a table's whole text again,
  every column's description included, for each edit of one of its columns. `check` sends a text near the limit (`LONGEST`); when
  `embedding.log` says `too large`, raise it, then `stop`, `up`, `check`, and measure the
  memory: a running service keeps the limit it started with.
- **Go back to the hosted model** with `unwire --app-env <app>/.env`, then `sync-auto`, then `stop`.
- **Another embedding model is another vector space.** Its vectors cannot be compared with the stored ones, so every object is
  embedded again, and AutoOntology's tables hold 2,048 numbers a vector. OpenAI's embedding models need an API key (a
  ChatGPT plan serves none) and a gateway entry that sets that size; the texts then go to OpenAI.

## When a call is refused

| `check` says | Cause | Fix |
| --- | --- | --- |
| `refused 401` | The provider key is empty or wrong | The operator sets it in `gateway.env`; `stop`, `up` |
| `refused 400` on a `chatgpt/` model | No login, or the login expired | The operator runs `login`; `stop`, `up` |
| `refused 500` or `refused 408` on a `claude-plan/` model | `claude` is not signed in, or gave no answer in time | The operator runs `claude` and `/login`; read `proxy.log` |
| `refused 429` | The plan's usage limit, or the gateway cooling a model after errors | Wait, or move the role to an API-key model; the gateway retries three times, except on a `claude-plan/` model, asked once |
| plain `ok`, structured not | The model gives no structured output on the chat path | Choose another model for that role |
| `--container` fails, host `check` passes | The app has not read its `.env`, or cannot reach the gateway | Recreate the app's containers with `catalog-services.sh sync-auto` |
| structured `not the schema` or `empty answer` | The model answered outside the schema | Choose another model for that role |
| embedding `check`: `stored vectors came from another model` | The app's vectors were made by another model | `unwire`, or embed every object again |
| embedding `check` names the model, or fails in a container only | The container still has its earlier settings | `wire`, then `catalog-services.sh sync-auto` |

The embedding model's log is `embedding.log`, and the gateway's log is `proxy.log` in its folder: read the line for the refused model.

## Handshake

The app's setup and what it reads stay with its own skill ([auto-ontology](../auto-ontology/SKILL.md)); this skill owns
only which model answers each role and what serves it.
