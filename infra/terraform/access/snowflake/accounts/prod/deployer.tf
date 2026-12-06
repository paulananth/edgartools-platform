variable "deployer_public_key" {
  type        = string
  description = "RSA public key for the Snowflake deployer, without PEM headers"
}

variable "retire_gold_writer_login" {
  type        = bool
  default     = false
  description = "Disable the previous Gold login after validating the deployer with dbt build"
}

resource "snowflake_service_user" "deployer" {
  name                           = "EDGARTOOLS_PROD_DEPLOYER"
  default_role                   = snowflake_account_role.owner.name
  default_warehouse              = var.warehouse
  default_secondary_roles_option = "NONE"
  rsa_public_key                 = var.deployer_public_key
  statement_timeout_in_seconds   = var.service_statement_timeout_seconds
  comment                        = "Agent-run Snowflake deployments"
}

resource "snowflake_grant_account_role" "deployer" {
  for_each = {
    ddl    = snowflake_account_role.owner.name
    mirror = snowflake_account_role.mirror_operator.name
    gold   = snowflake_account_role.gold_writer.name
  }
  role_name = each.value
  user_name = snowflake_service_user.deployer.name
}

resource "snowflake_grant_privileges_to_account_role" "platform_ddl" {
  account_role_name = snowflake_account_role.owner.name
  privileges        = ["CREATE DATABASE", "CREATE WAREHOUSE"]
  on_account        = true
}

resource "snowflake_grant_privileges_to_account_role" "platform_ddl_warehouse" {
  account_role_name = snowflake_account_role.owner.name
  privileges        = ["USAGE"]
  on_account_object {
    object_type = "WAREHOUSE"
    object_name = var.warehouse
  }
}
