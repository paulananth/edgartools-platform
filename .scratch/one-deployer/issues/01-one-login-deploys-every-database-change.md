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
- [x] The administrator runs no function of a store: the worker grant spells the role name itself (the test failed first: the rewritten function ran, giving its own name) (2026-12-08 15:34 ET)
- [x] Every store's setup (silver init and register, mdm, rdm, bookkeeping, journal, rules) refuses a role-making login on a schema a group owns, so the administrator neither makes objects the group lacks nor runs its triggers there (seven tests failed first) (2026-12-08 15:34 ET)
- [x] A first listing names the hand over; database-wide default privileges are copied; an ownership change waits at most 10 s for a lock (tests failed first for the first two) (2026-12-08 15:34 ET)
- [x] Guides and reset steps say who deploys, and that a reset ends with the hand over; the group is listed once; two assertions test behaviour. Deployment, store, provisioning and architecture tests pass (2026-12-08 15:34 ET)
- [x] Second safety review found two more ways in (a look-alike function on the administrator's search path; the deployer taking a schema for its own login). Root fix: the group may create no schema; every administrator session of the provision, guard, reset and worker-grant steps resolves in the catalog alone; a role-making login sets a store up only when the schema and everything in it is its own. Five attack tests failed first; a booby-trap test (a trigger on every table the deployer can reach) passes (2026-12-08 15:45 ET)
- [ ] A new store schema is now the administrator's to make, then hand over
- [ ] ~~Sign in with a Snowflake token~~ deferred: operator, 2026-12-08: "fix the safety findings without introducing token"
- [ ] Hosted bootstrap: the operator runs the provision once with the administrator service, with no load running (ownership changes lock the tables)
- [ ] After it, checked on hosted: the mirror still reads every table and takes a new one (not provable locally), the loader can create nothing, the access audit
- [ ] Retire `rules-deployer.env` once `rules deploy` has run with the deployment login
- [ ] Worker grants (`bookkeeping` profile roles) still need the administrator: they make roles
- [ ] Learning → skill
