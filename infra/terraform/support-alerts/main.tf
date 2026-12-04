terraform {
  required_version = ">= 1.14.7"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.39.0"
    }
  }

  backend "s3" {
    use_lockfile = true
  }
}

variable "enabled" {
  description = "Enable delivery from the production load run to the Support queue."
  type        = bool
  default     = false
}

variable "consumer_role_name" {
  description = "Existing dedicated role approved to consume Support alerts; not a loader or administrator."
  type        = string
}

locals {
  account = "690839588395"
  region  = "us-east-1"
  name    = "edgartools-prod-load-support-alerts"
}

provider "aws" {
  region              = local.region
  allowed_account_ids = [local.account]

  default_tags {
    tags = { Environment = "prod", ManagedBy = "terraform", Project = "edgartools" }
  }
}

data "aws_sfn_state_machine" "load_run" {
  name = "edgartools-prod-load-run"
}

resource "aws_cloudwatch_event_rule" "support_alerts" {
  name        = local.name
  state       = var.enabled ? "ENABLED" : "DISABLED"
  description = "Route terminal load failures to Production Support."
  event_pattern = jsonencode({
    source        = ["aws.states"]
    "detail-type" = ["Step Functions Execution Status Change"]
    account       = [local.account]
    region        = [local.region]
    detail = {
      stateMachineArn = [data.aws_sfn_state_machine.load_run.arn]
      status          = ["FAILED", "TIMED_OUT"]
    }
  })
}

# EventBridge cannot deliver to an SQS queue encrypted with an AWS-owned key.
data "aws_iam_policy_document" "support_alert_key" {
  statement {
    sid       = "EnableAccountIAMPolicies"
    actions   = ["kms:*"]
    resources = ["*"]

    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${local.account}:root"]
    }
  }

  statement {
    sid       = "AllowEventBridgeDelivery"
    actions   = ["kms:Decrypt", "kms:GenerateDataKey"]
    resources = ["*"]

    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }
  }
}

resource "aws_kms_key" "support_alerts" {
  description             = "Dedicated key for the Production Support alert queue."
  deletion_window_in_days = 30
  enable_key_rotation     = true
  policy                  = data.aws_iam_policy_document.support_alert_key.json
}

resource "aws_sqs_queue" "support_alerts" {
  name                       = local.name
  fifo_queue                 = false
  kms_master_key_id          = aws_kms_key.support_alerts.arn
  message_retention_seconds  = 345600 # Four days.
  visibility_timeout_seconds = 300    # Longer than the consumer's 180-second run limit.
}

data "aws_iam_policy_document" "support_alert_queue" {
  statement {
    actions   = ["sqs:SendMessage"]
    resources = [aws_sqs_queue.support_alerts.arn]

    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }

    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_cloudwatch_event_rule.support_alerts.arn]
    }
  }
}

resource "aws_sqs_queue_policy" "support_alerts" {
  queue_url = aws_sqs_queue.support_alerts.url
  policy    = data.aws_iam_policy_document.support_alert_queue.json
}

resource "aws_cloudwatch_event_target" "support_alerts" {
  rule      = aws_cloudwatch_event_rule.support_alerts.name
  target_id = "production-support-queue"
  arn       = aws_sqs_queue.support_alerts.arn

  input_transformer {
    input_paths = {
      stateMachineArn = "$.detail.stateMachineArn"
      executionArn    = "$.detail.executionArn"
      status          = "$.detail.status"
      stopDate        = "$.detail.stopDate"
    }
    input_template = <<-JSON
      {
        "state_machine_arn": "<stateMachineArn>",
        "execution_arn": "<executionArn>",
        "status": "<status>",
        "stopped_at_ms": <stopDate>
      }
    JSON
  }

  # Delivery can be duplicated; retries are bounded by both age and attempts.
  retry_policy {
    maximum_event_age_in_seconds = 300
    maximum_retry_attempts       = 3
  }

  depends_on = [aws_sqs_queue_policy.support_alerts]
}

data "aws_iam_policy_document" "support_alert_consumer" {
  statement {
    actions   = ["sqs:ReceiveMessage", "sqs:DeleteMessage"]
    resources = [aws_sqs_queue.support_alerts.arn]
  }

  statement {
    actions   = ["kms:Decrypt"]
    resources = [aws_kms_key.support_alerts.arn]

    condition {
      test     = "StringEquals"
      variable = "kms:ViaService"
      values   = ["sqs.${local.region}.amazonaws.com"]
    }
  }
}

resource "aws_iam_policy" "support_alert_consumer" {
  name        = "${local.name}-consumer"
  description = "Receive and acknowledge load alerts on the Production Support queue."
  policy      = data.aws_iam_policy_document.support_alert_consumer.json
}

resource "aws_iam_role_policy_attachment" "support_alert_consumer" {
  role       = var.consumer_role_name
  policy_arn = aws_iam_policy.support_alert_consumer.arn
}

output "state_machine_arn" {
  value = data.aws_sfn_state_machine.load_run.arn
}

output "support_alert_queue_url" {
  value = aws_sqs_queue.support_alerts.url
}
