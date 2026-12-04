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
