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
- [x] Second safety review found two more ways in (a look-alike function on the administrator's search path; the deployer taking a schema for its own login). Root fix: the group may create no schema; every administrator session of the provision, role-guard, database-reset and worker-grant steps resolves in the catalog alone (the table reset and the `init` commands keep the default search path); a role-making login is refused a store whose objects someone else can act as the owner of. Five attack tests failed first; a booby-trap test (a trigger on every table the deployer can reach) passes (2026-12-08 15:45 ET)
- [x] Third safety review found no way for the deployer to gain an administrator right. It found two broken paths: a local superuser was refused its own stores (fixed in the guard; `test_a_superuser_sets_up_stores_whose_owner_nobody_can_act_as` failed first with `Blocked`), and the RDM drop-then-init runbook step (fixed in init.md) (2026-12-08 20:56 ET)
- [x] Narrow review of the guard change: the deployer cannot get past it; an administrator's REVOKE of the deployer opened it. A group with any member stays refused (`test_a_group_whose_deployer_was_removed...` failed first, DID NOT RAISE) (2026-12-08 21:08 ET)
- [ ] After the hosted hand over, check read-only on each database: the deployer has CREATE on no schema it does not own, `public` included (the table reset and `init` rest on that)
- [ ] A new store schema is now the administrator's to make, then hand over
- [ ] ~~Sign in with a Snowflake token~~ deferred: operator, 2026-12-08: "fix the safety findings without introducing token"
- [x] Hosted bootstrap: the provision ran once with the administrator service (operator, 2026-12-09: "I am not doing anything you do it"), no load running; its own check said the loader can create nothing in any of the 3 databases; `deploy-silver.sh` then registered `company_split` as the deployer (2026-12-09 14:59 ET)
- [ ] After it, checked on hosted: the mirror still reads every table and takes a new one (not provable locally), the loader can create nothing, the access audit
- [ ] Retire `rules-deployer.env` once `rules deploy` has run with the deployment login
- [ ] Worker grants (`bookkeeping` profile roles) still need the administrator: they make roles
- [ ] Learning → skill: `aws-snowflake-operations` says which deployer file is the PostgreSQL one; `data-operations/HOSTED-LOADS.md` says a changed silver spec is registered before the load
