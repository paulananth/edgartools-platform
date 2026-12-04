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
- [ ] Hosted stores initialized on the new instance (data-operations "Initialize a hosted store"), AWS secrets updated, mirror re-created
- [ ] Mirror operator and Gold writer connections re-proved on the new account
- [x] Learning → skill: aws-snowflake-operations "Moving to a new, empty Snowflake account"; data-operations init note; testing: a recorded answer holds no rules fingerprint (2026-12-04 07:23 ET)
