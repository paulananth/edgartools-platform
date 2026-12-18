# AWS execution and lifecycle

Follow [AWS and Snowflake Operations](../../aws-snowflake-operations/SKILL.md)
before any AWS command. Match the approved account, action and deployed
revision. Plan and validation do not deploy a workflow or timer. Use the
platform owner's committed deployment path; route a missing builder to its
owner instead of rolling out manually.

## Efficient workflow shape

Use a native per-pipeline timer and a small workflow that launches qualified
workers in configured order. Pass immutable artifact references and identifiers,
not records or large intermediate payloads. Reuse existing control for admission,
coalescing, recovery and completion. Avoid a second dispatcher/state service.

For long-running containers, assess Standard Step Functions with the optimized
ECS `runTask.sync` integration. Express has different duration, delivery and
billing semantics and does not support the `.sync` integration pattern. Choose
from the actual worker duration and correctness requirements, rather than the
assumption that Express is cheaper. Container exit success still needs the normal
pipeline verifier. See [workflow types](https://docs.aws.amazon.com/step-functions/latest/dg/choosing-workflow-type.html)
and [ECS integration](https://docs.aws.amazon.com/step-functions/latest/dg/connect-ecs.html).

Keep transitions, payloads and history bounded; batch useful work inside existing
bounded work units rather than one orchestration transition per record. Configure
timeouts and error handling; account for service launch retries separately from
Bookkeeping work retries. An aborted `.sync` workflow only attempts to cancel its
underlying job: confirm actual compute termination and use the supported scoped
stop action if needed. See [integration patterns](https://docs.aws.amazon.com/step-functions/latest/dg/connect-to-resource.html)
and [best practices](https://docs.aws.amazon.com/step-functions/latest/dg/sfn-best-practices.html).

Check timer timezone, daylight-saving behavior, precision, flexible window,
retry/dead-letter handling and missed-trigger policy against the configured
business schedule. Do not promise second-level timing from a minute-precision
scheduler. See [schedule types](https://docs.aws.amazon.com/scheduler/latest/UserGuide/schedule-types.html).

## State machine rules

| Rule | Why |
|---|---|
| One generic state machine; the data's own configuration (the load jobs file) names the work, and the definition names no step, lane or source | Many machines, each built by hand, drift: shared stages copied into several machines change apart, and many machines never run |
| Every Task has `TimeoutSeconds` and `HeartbeatSeconds` | The language sets no timeout by default: a lost task waits forever |
| Retries live in one place: the worker's own attempts. The state machine retries nothing, or only a dead worker (`States.HeartbeatTimeout`), once | A state-machine `Retry` on `States.TaskFailed` around a command that retries multiplies the attempts |
| Reuse the worker contract across local and hosted definitions | Local qualification cannot prove AWS integration, permissions or cancellation |
| The image is pinned by commit, and the gate checks the running code is that commit | A machine left on a stale image gives a false positive |
| Parallel work stays bounded inside the worker (its bundles, its workers); the machine runs only independent units in parallel | Many concurrent copies of one stage collide on the same files |
| A failure in one parallel branch is caught there, so the others go on; the execution fails at the end | An inline `Map` stops every branch when one fails |

## Step Functions Local

AWS calls it unsupported, with no feature parity: a local pass proves the definition's shape on this machine, never AWS
behaviour (check that with the TestState API or on AWS). Measured on it:

- A `Map` with a concurrency of one still started the next item after a failed one: run steps that must stop at the first
  failure as a Choice loop, not a `Map`.
- boto3 reads its address from `AWS_ENDPOINT_URL_SFN` (the service's id), never `AWS_ENDPOINT_URL_STEPFUNCTIONS`; a
  wrong name sends the client to real AWS with the placeholder login. A test asserts the client's `endpoint_url`.
- A replaced worker's long poll can take the next task and lose it on heartbeat
  timeout. Use a fresh activity per execution; retire an older activity only
  after checking no run uses it and obtaining authorization for exact removal.
- `docker compose up` of one service reads every service's variables: set each the file requires before the first `up`.

## Evidence and release

Validate the rendered ASL with the supported definition validator before creating
resources; inspect diagnostics and the returned `result`, not just process exit.
[ASL validation](https://docs.aws.amazon.com/cli/latest/reference/stepfunctions/validate-state-machine-definition.html)
proves syntax, not IAM, data readiness, cancellation, idempotency or a real run.

Retain the rendered definition, selected image, approved scope and rollback
references. Use [AWS access identities](../../aws-snowflake-operations/SKILL.md#access-identities-read-only-first)
and configured secret references. Keep hosted readiness and completion with
the [Data Operations evidence](../../data-operations/SKILL.md#decisions-artifacts-and-handoffs).
