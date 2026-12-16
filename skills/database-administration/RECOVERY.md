# Backup and recovery policy

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

Every store states these four answers. The numbers belong to the operator: this file holds the rule and the provider's
own limits, and the store's runbook holds the chosen figures.

| Answer | Meaning | Rule |
|---|---|---|
| Recovery point | The most data a store may lose | Chosen by the operator for each store; a provider's recovery window is its ceiling, never the target |
| Recovery time | How long a restore may take | Chosen by the operator; measured by a restore test, never assumed |
| Retention | How long a backup is kept | Never shorter than the recovery window; stated beside the figure it serves |
| Restore test | Proof that a backup returns the data | A restore into a new instance or a disposable store, then a count check; run when the policy changes and on a schedule the operator sets |

## What a backup is for each kind of store

| Store | Backup | Point-in-time |
|---|---|---|
| Local PostgreSQL | A dump, restored with the restore tool of the same family, checked with its list mode ([data-platform LOCAL-TESTING](../data-platform/LOCAL-TESTING.md)) | None: the last dump |
| Snowflake Postgres | The provider's point-in-time recovery, which makes a new instance (a fork) from a time inside its window; the fork is separate from the original | Inside the provider's window |
| Databricks Lakebase | The provider's point-in-time restore, which makes a new branch; existing connections are not affected | Inside the provider's window |
| MySQL | A full backup plus the binary logs after it | From the full backup to the end of the logs kept |
| SQL Server | Full, differential and log backups; a log backup needs the full recovery model | Only under the full recovery model |

The provider's current window is read from its documentation on the day the policy is written, because it changes.
A window that is not read is not stated.

## Before any step that destroys data

A reset, a drop or a restore over a store first has a backup that was restored once, or the operator's written waiver
([data-operations HOSTED-RESET](../data-operations/HOSTED-RESET.md)). A dropped hosted store has no way back unless
a backup exists.

## A restore

1. Restore into a new instance, fork or branch, never over the store in use.
2. Check row counts of each table against the last known figures; read the figures from the store, never from memory.
3. Point the loaders at the restored store only when the operator says so.
4. Record the elapsed time: it is the recovery time the policy states.
