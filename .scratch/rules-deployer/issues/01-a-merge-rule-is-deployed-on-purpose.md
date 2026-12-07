# A merge rule reaches a run only when it is deployed on purpose, by a login that can write the policy table alone

Status: open
Priority: P2
Type: feature

Operator, 2026-12-07: "deployer must be able to deploy a rule", "only to that table", "no rule change should happen automatically it should
be controled and must be deployed". Before this, a load ran `rules register` as the governance login and registered the rules files'
merge policy itself, so a rule in a new image reached the next load unasked. Now a load registers the Dataset Contracts only and stops
when the files' policy is not in the policy table; `rules deploy` adds it, as a login that holds `SELECT` and `INSERT` on that table and
nothing else.

## Parts

- [x] The `rules_deployer` duty: one login on the config database alone, in the group `rules_policy_deployer` (`provision_hosted_store.py`; unit test of the steps, 24 passed). (2026-12-07 07:58 ET)
- [x] The group's grants, `SELECT, INSERT` on `rules.policy` only (`rules init --deployer-role`): on real PG16 the deployer adds a policy, adding it again changes nothing, and `dataset_reading`, `rules_used`, update, delete and create are refused (8 passed). (2026-12-07 07:58 ET)
- [x] `rules deploy` adds the files' policy and writes nothing else; `rules deploy --check` reads whether it is deployed; `rules register --no-policy` leaves the policy out (unit tests on a real engine, including the command and its check; the loader passes `--no-policy`, which the loader test does not assert: the register test does). (2026-12-07 07:58 ET)
- [x] A load registers no merge rule and stops, before it reads a document, when the files' policy is not deployed (loader unit test, which failed before: the load registered with no `--no-policy`); the mastering merge stops on an undeployed manifest policy (unit test). (2026-12-07 07:58 ET)
- [x] The runbooks and skills say it: `CONNECTIONS.md`, `init.md` steps 5 and 6, `ci-cd.md`, `LOAD.md`, `INSTALL-SOURCE.md`, `data-platform/SKILL.md`. (2026-12-07 07:58 ET)
- [x] The hosted instance (2026-12-07 08:56 ET, operator: "Can you deploy the rules"): `provision_hosted_store.py --confirm` made `rules_deployer`, its group and `rules-deployer.env`; `rules init --deployer-role rules_policy_deployer` with `owner.env` granted the table (`rules migrate` is not a handled command; `init` is the one that grants). As the deployer on the hosted stores: `rules deploy` added the policy (check: not deployed before, deployed after, 2 policies held), and the insert into `dataset_reading`, a read of it, update and delete of `policy` and a create were refused. The image carrying `rules deploy` is not needed to deploy: the command ran from a checkout of `main`.
- [ ] The readiness gate reads whether the image's policy digest is deployed, so a load is refused at the gate, not at its first step.
- [ ] Learning → skill: `skills/data-platform/CONNECTIONS.md` (the duty) and `skills/data-onboarding/LOAD.md` (a load deploys no rule); confirm after the first deployed rule.
