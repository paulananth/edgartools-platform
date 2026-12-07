# Local testing: independent copies

Routine loads, lookups and development use the one shared `local-test-server`
([Setup](SKILL.md#0-setup), step 6; `CLAUDE.md`, "Shared local data"). An
independent copy is for a test that could disrupt shared data, such as deleting
records, testing recovery or an experimental schema change. A baseline is a
known starting copy of test data; such a test gets its own writable copy.
Refresh the starting copy after checks pass; retain a backup so it can be
restored. This is local testing, not a production deployment.

## Agent rules

- Work automatically within the assigned task. The operator authorized no
  intermediate approval prompts for this local testing work.
  Ask only when agents would overlap or the requested scope is unclear.
- Use a dedicated worktree for code. The data-platform skill starts a test
  container or a production container. A production container stays. Do not
  remove it and do not remove its volume. `local-test-stores.py` is only for
  a worktree-owned test copy. Another agent's files and that copy are never
  an automatic cleanup target.
- Keep the six stores together for a test copy: MDM, RDM, silver, Rules,
  Bookkeeping and Change Journal. Reuse their existing migrations and
  restricted runtime roles. Use the Docker runtime already configured.
- Create and check a candidate baseline using the task's pinned captures
  and invented fixtures. Preserve exact source numbers under the project's
  BIGINT/64-bit rule. A failed check leaves the existing baseline in place.
- Use ordinary PostgreSQL backup/restore. Copy only while workers are idle;
  verify the restored copy, including MDM IDs and source links. Keep the
  identity registry and accepted decisions with the data.
- Make the verified baseline available to new environments automatically.
  Existing environments retain their own data and selected starting copy.
  Serialize baseline updates so two agents cannot replace it concurrently.
- Stopping an environment preserves its data. Keep recoverable backups
  outside Docker volumes. Reports contain counts, never source values,
  credentials or database addresses.

## Install on a host

The project needs the declared Python minor (see `.python-version`) and `uv`; `uv sync` with the extras a task needs builds the local Rust
extensions. Match the interpreter, `uv` and Rust toolchain to the host's own architecture: an x86_64 interpreter on an ARM64 machine
(under emulation) needs x86_64 packages throughout, and mixing the two in one environment fails. A stable-ABI wheel built for one Python minor works from that minor upward, never across operating systems or architectures, and
`UV_PYTHON_ARCH` selects the interpreter's architecture under emulation. A Linux wheel needs a new enough system C library. Only the Linux x86_64 path is exercised in continuous integration, so an
install on another host is unproven until it is run there.

## The local test server

One store holds every source's loads on a machine: the six databases above. It is the
`local-test-server`, and its name is configuration, never built into a command: set
`EDGARTOOLS_LOCAL_TEST_SERVER` to use another name; with it unset the name is `local-test-server`.
The setup step (data-platform, "0. Setup", step 4) initializes it:

```bash
uv run --extra mdm python infra/scripts/local-test-stores.py up
```

`stop`, `status`, `backup` and `copy` name it the same way. Its folder, holding `worker.env`
and `governance.env`, is what `edgar-warehouse load --stores` takes. A source's loads write here. A second store is for a test that could disrupt this one (a deletion, a
recovery, an experimental migration), named for what it tests.

## Containers

The [data-platform skill](SKILL.md) starts the container. It selects a test
instance or a production instance. This page does not start those containers.
A production container stays. Do not remove it here.

## Worktree-owned test copy

`infra/scripts/local-test-stores.py up <name>` attaches that environment to
the current worktree and refuses every other checkout. Use it only for a
private test copy, never for the shared engines above.

```bash
uv run --extra mdm python infra/scripts/local-test-stores.py up agent-test
uv run --extra mdm python infra/scripts/local-test-stores.py backup agent-test --baseline
```

`up` creates empty migrated stores for that copy. Load the assigned data
through qualified readers and workers before treating the backup as a
source-data baseline. `backup --baseline` checks a restore before selecting
it for future copies. From another worktree, `copy <new-name>` uses that
baseline; `stop <name>` preserves the copy. Source the reported private
environment file in your terminal; keep its contents out of reports.

A copy's container may publish a new port after Docker restarts; its private
environment files keep the old one, and a connection is refused. `up` from the
worktree that owns the copy rewrites them. Another worktree does not, while
that checkout exists. When the owner checkout is gone, `up` from the current
checkout adopts the copy and rewrites the files. Keep the owning checkout at
`origin/main`: a store migrated by newer code is refused by older code. `up`
prints how many commits its checkout is behind the last fetched `origin/main`,
and prints a `Blocked` refusal with its reason. Do not write a client, and
do not edit the files by hand. A read-only check may connect at the
container's published port in memory (`docker port <container>`), printing
no address.

Read `docs/local-agent-testing.md` in that checkout for recovery and backup
details. Verify startup and the task's data checks before claiming readiness.
This policy adds no provider access or production deployment and never
supplies invented operator approval words for another workflow.
