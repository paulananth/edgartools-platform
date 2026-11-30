output "runner_execution_role_arn" {
  description = "Prod sec_platform_runner_execution role ARN for ECS task image pulls, logging, and runtime secret reads."
  value       = module.runtime_access.runner_execution_role_arn
}

output "runner_task_role_arn" {
  description = "Prod sec_platform_runner_task role ARN for warehouse application task permissions."
  value       = module.runtime_access.runner_task_role_arn
}

output "runner_step_functions_role_arn" {
  description = "Prod sec_platform_runner_step_functions role ARN assumed by Step Functions state machines."
  value       = module.runtime_access.runner_step_functions_role_arn
}

output "ecs_task_execution_role_arn" {
  description = "Prod compatibility output for the sec_platform_runner_execution role ARN."
  value       = module.runtime_access.ecs_task_execution_role_arn
}

output "ecs_task_role_arn" {
  description = "Prod compatibility output for the sec_platform_runner_task role ARN."
  value       = module.runtime_access.ecs_task_role_arn
}

output "step_functions_role_arn" {
  description = "Prod compatibility output for the sec_platform_runner_step_functions role ARN."
  value       = module.runtime_access.step_functions_role_arn
}

output "snowflake_storage_role_arn" {
  description = "Prod IAM role ARN that Snowflake assumes for native export reads."
  value       = module.runtime_access.snowflake_storage_role_arn
}

output "snowflake_manifest_sns_topic_arn" {
  description = "Prod SNS topic ARN for Snowflake export run-manifest notifications."
  value       = local.provisioning.snowflake_manifest_sns_topic_arn
}

output "snowflake_export_root_url" {
  description = "Prod S3 URL prefix for Snowflake export packages."
  value       = local.provisioning.snowflake_export_root_url
}

output "snowflake_storage_external_id" {
  description = "Prod external ID required by the Snowflake export reader role."
  value       = module.runtime_access.snowflake_storage_external_id
}

output "snowflake_manifest_subscriber_arn" {
  description = "Prod Snowflake-managed AWS principal ARN used by AWS access, if known."
  value       = local.subscriber_arn
}

output "daily_incremental_scheduler_role_arn" {
  description = "Prod IAM role ARN EventBridge assumes to start edgartools-prod-daily-incremental (release-readiness ticket 45/49). The rule/target that uses this role is created by deploy-aws-application.sh's off-by-default schedule controls, not Terraform."
  value       = aws_iam_role.daily_incremental_scheduler.arn
}

output "fence_monitor_scheduler_role_arn" {
  description = "Prod IAM role ARN EventBridge assumes to start edgartools-prod-mdm-utility in mdm_check_fence mode (Ticket 44, change-propagation map). The rule/target that uses this role is created by deploy-aws-application.sh's off-by-default --configure-fence-monitor-schedule control, not Terraform."
  value       = aws_iam_role.fence_monitor_scheduler.arn
}

output "identity_refresh_operator_alert_topic_arn" {
  description = "Existing operator SNS topic used for per-deferral notification and the 18-hour timeout alarm. It must have a confirmed subscription before alarm enablement."
  value       = local.identity_refresh_alert_topic_arn
}

output "github_actions_ecr_role_arn" {
  description = "The role the Loader image workflow assumes to push the image to ECR: set it as the repository variable ECR_PUSH_ROLE_ARN."
  value       = module.github_actions_ecr.role_arn
}
