# Ticket: the platform moves to a new, empty Snowflake account

Status: open

The owner's connection now reaches a new account with nothing in it. Operator, 2026-12-04 06:49 ET: "snowflake connection edgartools-prod is changed change all related accounts and update the skills"; "Yes, treat it as an empty account"; "yes, proceed on that basis"; "fix the skill with learning and generic scripts".

## Parts

- [x] Service connections (logs, audit) point at the new account; both connect with their keys (2026-12-04 06:49 ET)
- [x] Warehouse, access-admin role and user made by the owner's one-time SQL; key-pair login checked (2026-12-04 06:49 ET)
- [x] Access stack applied (`plan` shows no change after the apply); the two owner-only guards imported (2026-12-04 06:49 ET)
- [x] Gold and operations databases (one schema each), ingress network rule and policy, Postgres instance made (2026-12-04 06:49 ET)
- [x] `access_remediate.py` reads its account, keys and per-account state key itself and prints the owner-only SQL; skill section for a new account (2026-12-04 06:49 ET)
- [ ] Access audit re-run on the new account: PASS
- [x] A load started before the stores moved was stopped: the worker file and logins secret still named the former instance, so it wrote to the former store; secret deletion scheduled again (2026-12-04 10:31 ET)
- [x] No store code requires one PostgreSQL major version; the store listing of a fresh instance no longer fails; tests `tests/unit/test_provision_hosted_store.py`, `test_reset_hosted_tables.py` (2026-12-04 10:31 ET)
- [x] New instance: databases, logins, role guards, six store schemas, RDM codes, registration, Silver tables and worker grants (init runbook steps 2 to 7, each command exit 0) (2026-12-04 10:31 ET)
- [x] Instance resized from `BURST_S` to `STANDARD_L` as the mirror operator on the operator's "yes" (approved resize run 2026-12-04 10:36 ET; read back READY `STANDARD_L` 10:41 ET); the mirror operator signs in to the new account and owns the instance (2026-12-04 10:50 ET)
- [x] Gold writer made by the access Terraform root on the new account (operator: "yes, fix the skill that creates gold"; plan 6 to create, applied); its key login creates and drops a Gold view and is refused a table, a view elsewhere and account usage (2026-12-04 11:01 ET)
- [x] Mirror `edgartools_mirror` created on the new instance (PostgreSQL 18) on the operator's "yes"; readback exact at 2026-12-04 11:24 ET: 98 tables, all REPLICATING (2026-12-04 11:26 ET)
- [x] Gold writer granted the new mirror target's admin database role; its key login reads the mirrored masters and published codes (2026-12-04 11:26 ET)
- [ ] Hosted stores initialized on the new instance (data-operations "Initialize a hosted store"), AWS secrets updated, mirror re-created
- [x] Mirror operator and Gold writer connections re-proved on the new account: mirror operator made and read back the mirror; Gold writer proved by its key (2026-12-04 11:26 ET)
- [x] Learning → skill: aws-snowflake-operations "A new, empty Snowflake account"; data-operations init note; testing: a recorded answer holds no rules fingerprint (2026-12-04 07:23 ET)
