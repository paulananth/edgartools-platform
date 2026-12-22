---
name: database-administration
description: The one owner of how this platform's databases are set up and kept - standards, security design, backup and recovery, and store maintenance and performance - for every store on every database it runs on. Use before changing a store's schema, logins or roles, before setting or changing a backup, retention or restore rule, when asking how much data a store may lose or how fast it must return, and when a store needs statistics, vacuum or index upkeep.
---

# Database administration

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

This skill sets the policy for every store and names who does the work. It holds no list of tables or stores and no
SQL: the store skills hold the mechanics, [sql-writer](../sql-writer/SKILL.md) renders the statements, and
[access-audit](../access-audit/SKILL.md) checks the result. The administrator never audits its own design.

## Who does what

| Duty | Decides here | Does the work |
|---|---|---|
| Standards | Which rule governs a change to a store | [data-platform](../data-platform/SKILL.md) (store DDL), [data-modeling](../data-modeling/SKILL.md) (names) |
| Security design | Which logins and roles exist, their attributes, grants and secret rotation; which personal data is shown masked | [data-platform](../data-platform/CONNECTIONS.md) (provisioning), [aws-snowflake-operations](../aws-snowflake-operations/SKILL.md) (the deployer, hosted identities), [data-modeling GOLD](../data-modeling/GOLD.md) (the masks in Gold) |
| Backup and recovery | Recovery point, recovery time, retention, restore test | [data-operations](../data-operations/HOSTED-RESET.md) (reset dump), [aws-snowflake-operations](../aws-snowflake-operations/SKILL.md) (hosted store) |
| Maintenance and performance | Statistics, vacuum or its equivalent, index upkeep, statement statistics | [performance-tuning](../performance-tuning/SKILL.md) (measure and tune), [database-monitoring](../database-monitoring/SKILL.md) (read only) |

A duty with no row here has no owner: add it here first.

## Standards

- The rules for versions, database neutrality and number types are in the repository's CLAUDE.md; this skill never restates them.
- A change to a store's schema is applied by the owner [data-platform STORES](../data-platform/STORES.md) names, through
  the store's own code. A load creates no table; a skill, a ticket or a prompt holds no hand-written DDL.
- A new store, login or setting is written so every supported database serves it, or it is refused.
- On the hosted Snowflake account the deployer is the only identity that applies DDL, roles and masks; the
  [deployer rules](../aws-snowflake-operations/SKILL.md) say how it connects. No other login, agent or person applies them.

## Security design

- One login for one duty, with the fewest rights that do the job. An owner login never runs a load; a runtime login
  never owns an object.
- A role's attributes (login, connection limit, timeouts) are decided here and applied by the provisioning script,
  never by hand on a store.
- A secret is read from the environment or the secret store, never printed, never typed into the chat, and has a
  rotation rule stated here before it exists.
- [access-audit](../access-audit/SKILL.md) checks each change independently and reports to the operator, not to this skill.

## Personal data masking

- [Data governance](../data-governance/SKILL.md#what-is-masked) decides which data is masked; this skill applies it. A column that holds personal data is marked `personal` or `sensitive_personal` in its silver spec, and an identifier
  that must not be shown is listed as masked in the Gold configuration. Marking is the whole change a new column needs
  ([data-modeling GOLD](../data-modeling/GOLD.md)).
- Every place a person can read data shows the mask, not the value: Gold views, the catalog, the AutoOntology reader
  and a profiler's samples. The mask is decided here once, so a reader never has to choose it.
- Implementing the mask is this skill's duty: it chooses the mechanism each database offers (a view that shows the mask, or a
  native masking rule where the database has one) and the deployer applies it when it builds the views. A reader login never gets the unmasked table behind a
  masked view; [access-audit](../access-audit/SKILL.md) checks that a masked column cannot be read around.
- A masked value is processed and stored in full and never shown to a user.

## Backup and recovery

The policy is in [RECOVERY](RECOVERY.md). Every store states a recovery point, a recovery time, a retention and a
restore test before it holds data worth keeping. A backup that was never restored is not a backup.

## Maintenance and performance

- Every store has a statistics and clean-up policy: what keeps table statistics current and dead rows reclaimed on
  each database, and who looks at it. Monitoring only reads it; this skill decides it.
- `scripts/physical_design_audit.py` audits the stores' keys, indexes and column types as the reader
  ([how to read it](../performance-tuning/SKILL.md#find-missing-indexes-and-wrong-column-types)).
- A silver table's index is declared in its spec (`indexes`), and registering the spec creates it. An index is added or
  dropped only with a before and after measurement on the same data, by the
  [performance-tuning](../performance-tuning/SKILL.md) method. Merge-query indexes are designed in
  [mdm-engineering](../mdm-engineering/SKILL.md).
- A plan is read with the statement's side effects in mind: a plan check that runs the statement runs inside a
  transaction that is rolled back, or on a disposable store.
