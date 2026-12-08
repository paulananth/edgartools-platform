# One login deploys every database change

Status: open
Type: feature

Operator, 2026-12-08: "Fix the deployment account", "One deployment login for both silver and Gold for all database
deployment". A request to use the Snowflake administrator account for it was declined: it is never used by an agent.

Problem: Snowflake has a deployer; the hosted PostgreSQL stores had none, so only the administrator login could change a
table. The two are separate systems: one identity, one credential each.

Design: the group `store_owner` owns every store schema and object, with the administrator and the login `deployer` in
it; every `deployer` session acts as the group. `deployer` makes no role and no database. It can change or drop any store
table: that is what deploying means here.

## Parts

- [x] The provision script makes the group and the login (`deployer.env` in the stores folder), hands the group every store schema, object and the administrator's default privileges, and runs again with no change; role guards audit the login's writes and schema changes (2026-12-08 15:21 ET)
- [x] `test_deployment_login_postgres.py` failed first (`read_everything() got an unexpected keyword argument 'group'`): with an administrator that is no superuser, the deployer changes a table the administrator made, adds one, the reader reads it, and it can make no role or database. 31 provisioning and guard tests pass (2026-12-08 15:21 ET)
- [x] Reviews, `risky-reviewer` (Sonnet): GoF nothing; Standards and Spec findings below. No hosted run until the open ones are closed (2026-12-08 15:25 ET)
- [ ] The administrator calls `bookkeeping.profile_role()`, which the group owns: the deployment login could rewrite it and gain the administrator's rights (shown on a disposable store). Same kind of path: triggers on tables the administrator writes
- [ ] A first listing shows nothing of the hand-over (the duty file does not exist yet)
- [ ] Administrator deploy paths (reset, runbooks, CONNECTIONS) make objects the group does not own
- [ ] Database-wide default privileges are not copied; ownership changes run with no lock timeout
- [ ] Standards: stale owner-only wording; the group made twice in a listing; two weak test assertions
- [ ] Sign in with a Snowflake token (operator, 2026-12-08: both can use the same login): no stored password; needs the instance's authentication setting changed, which waits for the operator's go-ahead
- [ ] Hosted bootstrap: the operator runs the provision once with the administrator service, with no load running (ownership changes lock the tables)
- [ ] After it, checked on hosted: the mirror still reads every table and takes a new one (not provable locally), the loader can create nothing, the access audit
- [ ] Retire `rules-deployer.env` once `rules deploy` has run with the deployment login
- [ ] Worker grants (`bookkeeping` profile roles) still need the administrator: they make roles
- [ ] Learning → skill
