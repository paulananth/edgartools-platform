# A deploy says what it recorded, and the build publishes the image

Type: task
Status: resolved
Blocked by: none

## Question

The operator, 2026-12-13: "Complete the Two follow-ups" (ticket 06's deferred parts).

1. `deploy-silver.sh` printed "unchanged" for the 6 specs it recorded over the held ones. `silver register` returned
   `created: false` both for an unchanged spec and for a recorded one, on PostgreSQL and on MySQL. How does a deploy
   tell them apart?
2. The Loader image workflow skipped its ECR step because the repository variable `ECR_PUSH_ROLE_ARN` was unset, so
   every deploy needed `publish_image.py` by hand. What does the build need to publish to ECR itself?

## Answer

1. `silver register` returns `same` beside `created`, as `silver created` does: `same` is true only when the store
   already held this spec. `deploy-silver.sh` prints `created`, `recorded` or `unchanged` from the two.
2. The prod access root's `github_actions_ecr` module (the GitHub OIDC provider, the role
   `edgartools-prod-github-actions-ecr` and its push policy on `edgartools-prod-images`) was never applied. It is
   applied, and the repository variable names the role from the root's output `github_actions_ecr_role_arn`.

## Parts

- [x] Tests that fail on the old code: `tests/silver_storage/test_delivery.py` asserts `same` on a new, a repeated and a
  recorded spec; on the old code it failed with `KeyError: 'same'` and `{'created': True} == {..., 'same': False}`,
  on PostgreSQL and MySQL (2026-12-13 15:13 ET)
- [x] `register` returns `same` on PostgreSQL (`database._register_postgres`) and MySQL (`mysql.register`);
  `deploy-silver.sh` prints `recorded`; `test_delivery.py` and `silver_mysql/test_recovery.py` pass on both stores,
  `test_silver_writer_postgres.py` and `test_deployment_login_postgres.py` pass (2026-12-13 15:13 ET)
- [x] The ECR push role applied with `-target=module.github_actions_ecr`: 3 added, 0 changed, 0 destroyed (2026-12-13 15:13 ET)
- [x] `ECR_PUSH_ROLE_ARN` set from the Terraform output; `gh variable list` names it (2026-12-13 15:13 ET)
- [x] The rest of the prod access root's plan applied on the operator's word, 2026-12-13 ("apply them"), with no load
  running (0 executions on both state machines): the Snowflake storage reader trusts the user Snowflake now names; the
  manifest topic's policy names the source account and lets that user subscribe; the loader task no longer reaches a
  Bookkeeping secret or the warehouse bucket. 4 changed, 0 added, 0 destroyed; a second plan shows no changes (2026-12-13 16:12 ET)
- [x] Learning → skill: `skills/data-onboarding/SKILL.md` says what `deploy-silver.sh` prints for each table (2026-12-13 15:13 ET)
