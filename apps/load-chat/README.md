# Load chat

A loopback operator chat for following a load launched locally or on AWS. It uses Vercel AI SDK UI to stream updates into one assistant message and the ReUI Trace pattern to show recent milestones. It does not run a model, start or stop a load, or change a store.

1. Start the [load monitor](../../skills/load-monitoring/SKILL.md#where-the-exporter-runs) on the operator machine. Use the same machine for the chat and Grafana. During an AWS load, `infra/load-pipeline/aws-monitor.sh` points Prometheus at the hosted task.
2. In `apps/load-chat`, run `bun install --frozen-lockfile` and `bun run start`. Open `http://127.0.0.1:3038`. Keep AWS CLI and the repository's `uv` environment available to the chat server. For hosted status, use an AWS identity with `states:DescribeExecution` on the platform load executions; the chat needs no AWS write grants.
3. Copy the load's execution ARN into the chat and select **Follow load**: on AWS the `executionArn` that `start-execution` printed, on this machine the ARN after `Load chat execution:`. An ARN is required so terminal status is tied to one execution rather than a `RUN` label. Plans are not loads. A fresh load takes a new label.

The relay checks the run fingerprint and freshness before supplying progress. Those updates depend on the current Prometheus target, including the hosted task's configured network access. If telemetry disappears, chat reports that separately and continues checking the execution. Step Functions confirms completion, failure, timeout, or abort; a mirror refresh that fails leaves a load complete. An abort does not prove workers have stopped. **Stop watching** stops the stream, not the execution. Reattach using the same ARN after a disconnected stream; the chat shows current evidence, not a replay of missed events. The conversation lives in the current tab.

## Verification

Install Chromium with `bunx playwright install chromium`. Run `bun run test` to exercise the browser and streaming response with controlled local and AWS CLI/relay readings. The tests do not launch a load or use AWS credentials.
