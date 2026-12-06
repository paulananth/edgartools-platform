# The deployer is in the access Terraform state before an apply

Status: open
Priority: P2
Type: task

`EDGARTOOLS_PROD_DEPLOYER` is defined in `infra/terraform/access/snowflake/accounts/prod/deployer.tf:13` and was never applied.
The user exists in the account from an owner's SQL outside the state, and a plan run from the repo showed 56 creates and 10
destroys against the state it found (operator's measurement, not re-run here). The state does not hold the roles and users that
exist. ADR 0018 says the Access Administrator creates the deployer; the account has it from an owner's SQL. A future apply would
clash with the existing objects.

## Parts

- [ ] Read-only: a plan against the state the access root uses, with the state key confirmed, and its counts by resource type
  recorded here (no apply, no import).
- [ ] Decide the reconciliation with the operator: `terraform import` of the deployer, its role grants and the roles it uses, or a
  state key correction. Stop here for the operator's word; the recommendation goes in this ticket.
- [ ] After the decision: the import or state fix, a plan showing no change for the deployer, recorded with its counts.
- [ ] Learning → skill: aws-snowflake-operations "Provision and prove the Snowflake deployer" (the import step for an object made
  by owner SQL, and what a plan must show before the first apply).
