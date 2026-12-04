# Support agent setup

The [support](../agents/production-support.toml),
[architecture](../agents/pipeline-architecture-expert.toml) and
[security](../agents/pipeline-security-expert.toml) TOML definitions are real
Codex custom-agent templates, separate from the skill's UI-only `openai.yaml`.
They use `gpt-6-luna` with low reasoning for bounded cost. Escalate a difficult
unresolved question explicitly rather than silently increasing model cost.

In this repository, `.codex/agents/` exposes these canonical definitions for
project-scoped discovery. A skill-wheel installation copies the templates with
the skill, but does not register global agents. To use them elsewhere, copy the
three templates into that trusted project's `.codex/agents/` or the operator's
`~/.codex/agents/`, preserving unrelated definitions. Start a new session in
that trusted project. Use the installed `production-support` skill or its
checked-out `skills/production-support/SKILL.md`; a role entry does not itself
install the skill.
See [custom agent configuration](https://developers.openai.com/codex/multi-agent/).

The diagnostic roles inherit the parent's permissions; their prompts are not a
sandbox. Give them redacted artifacts or restricted, bounded read interfaces.
Do not pass a store connection file or expose a general table reader to
collectors for stats and logs. Put approved mutations in a separate owner context.

On a reported failure, unexplained stall or scheduled review, the parent gives
`production-support` the incident question, run/version, evidence references,
time window and budget. The coordinator sends the same minimized packet to
`pipeline-architecture-expert` and `pipeline-security-expert` and waits for both
findings. If the host cannot nest, the parent launches both reviewers and gives
their results to the coordinator. Hosts without named roles may use approved
equivalents, with the same independence and scope. If either result is missing,
return an incomplete report and identify who must obtain the missing review.

Prove role discovery and nesting on the selected host with an invented incident
packet and a read-only session. Require evidence that the named roles launched
and both expert results returned; file presence or a final answer claiming that
they ran is not enough. Separately qualify any automatic alert dispatch. The
AWS watcher can wake the parent on exit; the Prometheus relay only displays
progress.

## Automatic AWS alert dispatch

EventBridge accepts `FAILED` and `TIMED_OUT` only for `edgartools-prod-load-run`.
It projects execution identity, status and stop time to a private SQS queue.
It does not send errors, workflow input/output or logs to the agent. Successful,
aborted and still-running executions do not trigger it. Grafana and the
Prometheus relay remain display-only.

**Provision and switch on separately.** AWS and Snowflake Operations owns
`infra/terraform/support-alerts` and its separate backend; loader releases
never apply this root. Initialize it with `backend.hcl.example` as backend
configuration; review a saved plan for the exact account and the operator's
named dedicated `consumer_role_name`, including its queue-only policy and
the billable key dedicated to that queue. That role must have no loader,
recovery or admin access. A disabled rule is the default. After isolated
qualification and the operator's switch-on approval, apply a reviewed plan with
`enabled=true`. Use the same role and set `enabled=false` to stop new alerts
without deleting the queue. Read back the rule, exact machine, queue policy
and consumer identity. Do not use SNS email or a real failed load as a test.

**Run the consumer** on the operator-approved host. Use one scheduler job
(for example a supervised timer every five minutes), one private state
directory and a dedicated authenticated Codex home. Its `config.toml` only
selects the authentication storage and trusts the single absolute checkout
path. The checkout exposes the three named roles and contains no private
work or local credentials. The dispatcher uses Codex CLI 0.174.0 native
session records, disables shell, plugins and web search, runs read-only, and
passes no AWS credentials to Codex.

```bash
uv run --no-project --with boto3 -- \
  python <this skill>/scripts/dispatch_alerts.py \
  --queue-url "$SUPPORT_ALERT_QUEUE_URL" \
  --state-machine-arn "$SUPPORT_ALERT_STATE_MACHINE_ARN" \
  --state "$SUPPORT_ALERT_STATE" --agent-project "$SUPPORT_ALERT_PROJECT" \
  --codex-home "$SUPPORT_ALERT_CODEX_HOME" --profile "$SUPPORT_ALERT_AWS_PROFILE" \
  --seconds 240 --max-incidents 1
```

Use the Terraform outputs `support_alert_queue_url` and `state_machine_arn`.
Authorize the cadence and model request budget before starting the timer. Each
invocation has a deadline; an individual review uses at most 180 seconds, three
named subagents, and no external telemetry query. A queue message is acknowledged
after a private outcome is retained. One persistent claim per execution stops
redelivery from purchasing another review on the same host. Keep one consumer
and its state on durable storage; a crash leaves an incomplete claim to inspect,
not permission to replay automatically.

Read the private execution-keyed result under `--state`. `reviewed` means the
coordinator received both named reviewers' findings before completing in the
native trace; it does not establish root cause or destination correctness. A failed launch,
timeout or missing review remains incomplete; send the record to Data Operations
for the missing evidence. To stop: disable the scheduler and the EventBridge
rule, preserving existing queue messages and private results.
