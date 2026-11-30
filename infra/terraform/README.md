# Terraform Layout

This directory contains passive cloud-infrastructure Terraform roots for AWS, and one workload root, `load-machine/`.

AWS account roots are infra-only. They may create networks, storage,
registries, databases, logs, and empty secret containers. They
must not create runnable application jobs/services, schedules, workflow engines,
SQL procedures/tasks, access-control bindings, or runtime secret values.

## Structure

```text
bootstrap-state/
load-machine/             # the hosted load: its state machines, activity, task definition, roles, empty secret, exporter port
access/
  aws/accounts/{dev,prod}/        # IAM, SNS trust policies, ECS task roles
accounts/
  dev/
  prod/
modules/
  network_runtime/
  storage_buckets/
  storage_buckets_destroyable/
  warehouse_runtime/     # ECR, ECS cluster/logs, SNS topic, empty secrets only
```

## The load machine

`load-machine/` holds the one workload: the run state machine (one whole load), the load state machine and activity it
runs, the Fargate task that runs the loader image, their roles and the empty secret its logins go in. It uses the passive roots'
network, cluster, registry and bronze bucket by name and changes none of them.
`infra/load-pipeline/aws-deploy.sh` applies it with an AWS admin profile; `aws-publish.sh` writes the secret's value; a load
is an execution of the run state machine ([hosted loads](../../skills/data-operations/HOSTED-LOADS.md#where-a-load-runs)). Applying it runs nothing.

## AWS Principal Model

- Apply `bootstrap-state`, `accounts/<env>`, and `access/aws/accounts/<env>`
  with an AWS admin profile in the target account.
- Deploy images, task definitions, state machines, and executions with
  `sec_platform_deployer`, preferably an IAM Identity Center permission set or
  CI OIDC role. The IAM user helper in `infra/scripts/create-deployer.sh` is a
  fallback for environments that cannot federate yet.
- Runtime does not use a runner IAM user. It uses service-assumed roles named
  `sec_platform_runner_execution`, `sec_platform_runner_task`, and
  `sec_platform_runner_step_functions`.

## AWS Infra Apply

1. Run `bootstrap-state` with an admin profile in the target account to create
   the Terraform state bucket.
2. Copy `backend.hcl.example` to `backend.hcl` in the target account root.
3. Run `terraform init -backend-config=backend.hcl`.
4. Run `terraform plan` and `terraform apply`.
5. Apply the AWS access root:
   `cd infra/terraform/access/aws/accounts/<env>`, copy `backend.hcl.example`
   and `terraform.tfvars.example`, then run `terraform init`, `terraform plan`,
   and `terraform apply` with the same admin profile.
6. Populate runtime secrets out-of-band if an operator workflow needs them:
   - `edgartools-<env>-edgar-identity`
   - `edgartools-<env>/mdm/postgres_dsn` for the operational store
7. The one image is built and published to ECR by CI (`.github/workflows/loader-image.yml`), assuming the role the prod access root outputs as `github_actions_ecr_role_arn` (set it as the repository variable `ECR_PUSH_ROLE_ARN`).

AWS Terraform no longer accepts warehouse image, workflow schedule, app command,
Snowflake trust principal, IAM role, or EDGAR identity value inputs.
The former runner-credentials, MDM Neo4j, and MDM API-key empty containers are
removed from Terraform state without destroying them. Schedule their recoverable
deletion only with `scripts/ops/delete_unused_aws_secrets.py` after applying this
root and its matching access root.

## Post-Infra Operators

Run workload actions explicitly after infra has been applied:

- The one image reaches ECR through the Loader image workflow, never from a load.
- Run MDM migrations/pipelines only from operator-owned jobs or local operator
  commands, not from Terraform.

## Notes

- Terraform CLI `1.14.7` or newer is required for AWS roots.
- AWS provider is pinned to `6.39.0`.
- State bootstrap derives the bucket suffix from the authenticated AWS account and refuses retired accounts or stale account-ID overrides.
- S3 backend state locking uses `use_lockfile = true`.
- Bronze and Snowflake export data use separate buckets.
