# The hosted load on AWS: the run state machine (one whole load: it starts and stops the task), the load state machine it
# runs, its activity, and one large ARM Fargate task that runs the loader image. Applied by infra/load-pipeline/aws-deploy.sh,
# which names the image. A load is one execution of the run state machine and needs nothing outside AWS.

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

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = "prod"
      ManagedBy   = "terraform"
      Project     = "edgartools"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "expected_aws_account_id" {
  type    = string
  default = "690839588395"
}

variable "image" {
  description = "The loader image in ECR, by its commit tag."
  type        = string
}

variable "cpu" {
  description = "Task CPU units (16384 is 16 vCPU, Fargate's largest)."
  type        = number
  default     = 16384
}

variable "memory" {
  description = "Task memory in MiB (32768 is 32 GB, the least a 16 vCPU task takes; a load's measured peak is 11,098 MiB)."
  type        = number
  default     = 32768
}

variable "max_hours" {
  description = "The task stops itself after this many hours, whatever started it: it is billed while it runs."
  type        = number
  default     = 24
}

variable "disk_gib" {
  description = "Task disk: the run documents and logs of one load, and each large capture file while it is read. A full load's measured peak is 23.6 GB."
  type        = number
  default     = 200
}

locals {
  name      = "edgartools-prod-load"
  bucket    = "edgartools-prod-bronze-${var.expected_aws_account_id}"
  s3        = "s3://${local.bucket}/load"
  aws_image = "public.ecr.aws/aws-cli/aws-cli:2.31.0"

  # The logins the gate and the load read, as the secret's keys and the file each becomes under the task's home.
  logins = {
    OWNER_ENV      = "hosted/owner.env"
    WORKER_ENV     = "hosted/worker.env"
    GOVERNANCE_ENV = "hosted/governance.env"
    READER_ENV     = "hosted/reader.env"
    MIRROR_ENV     = "mirror-operator/mirror-operator.env"
    MIRROR_KEY     = "mirror-operator/mirror-operator.p8"
  }

  home = "/data/home"

  # The load's one state machine definition, with every lane running at once.
  machine = jsondecode(templatefile("${path.module}/../../load-pipeline/state-machine.asl.json",
  { activity = aws_sfn_activity.load.id }))
  run_lanes = merge(local.machine.States["Run lanes"], { MaxConcurrency = 0 }) # every lane at once

  logs_dir = "/data/load-logs"
  errors   = "${local.home}/.config/edgartools/hosted/load-errors.log"

  run_arn = "arn:aws:states:${var.aws_region}:${var.expected_aws_account_id}:stateMachine:${local.name}-run"

  # What the task writes before its other containers start: its folders, and the logins from the secret.
  setup = join("\n", concat(
    [
      "set -eu",
      "umask 077",
      "config=${local.home}/.config/edgartools",
      "mkdir -p $config/hosted $config/mirror-operator ${local.logs_dir} /data/manifests",
    ],
    [for key, file in local.logins : "printf '%s' \"$${${key}}\" | base64 -d > $config/${file}"],
  ))

  exporter_port = 9108

  log = { for name in ["setup", "keep", "worker", "exporter"] : name => {
    logDriver = "awslogs"
    options = {
      awslogs-group         = aws_cloudwatch_log_group.load.name
      awslogs-region        = var.aws_region
      awslogs-stream-prefix = name
    }
  } }
}

data "aws_caller_identity" "current" {}

check "canonical_prod_account" {
  assert {
    condition     = data.aws_caller_identity.current.account_id == var.expected_aws_account_id
    error_message = "The load runs in AWS account ${var.expected_aws_account_id}."
  }
}

data "aws_vpc" "prod" {
  tags = { Name = "edgartools-prod-vpc" }
}

# The load exporter's port. Closed here: infra/load-pipeline/aws-monitor.sh opens it to the operator's Mac when asked. The
# task's other traffic goes through the cluster's own group.
resource "aws_security_group" "metrics" {
  name        = "${local.name}-metrics"
  description = "The load exporter, read by the operator Mac Prometheus"
  vpc_id      = data.aws_vpc.prod.id
}

resource "aws_cloudwatch_log_group" "load" {
  name              = "/edgartools/prod/load"
  retention_in_days = 30
}

# Its value is written by aws-publish.sh from the operator's private files, never by Terraform, so no login is in its state.
resource "aws_secretsmanager_secret" "logins" {
  name                    = "${local.name}/logins"
  recovery_window_in_days = 7
}

resource "aws_sfn_activity" "load" {
  name = local.name
}

data "aws_iam_policy_document" "assume" {
  for_each = toset(["ecs-tasks.amazonaws.com", "states.amazonaws.com"])

  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = [each.key]
    }
  }
}

resource "aws_iam_role" "machine" {
  name               = "${local.name}-machine"
  assume_role_policy = data.aws_iam_policy_document.assume["states.amazonaws.com"].json
}

resource "aws_sfn_state_machine" "load" {
  name       = local.name
  role_arn   = aws_iam_role.machine.arn
  definition = jsonencode(merge(local.machine, { States = merge(local.machine.States, { "Run lanes" = local.run_lanes }) }))
}

resource "aws_iam_role" "execution" {
  name               = "${local.name}-execution"
  assume_role_policy = data.aws_iam_policy_document.assume["ecs-tasks.amazonaws.com"].json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "execution" {
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.logins.arn]
  }
}

resource "aws_iam_role_policy" "execution" {
  name   = "logins"
  role   = aws_iam_role.execution.id
  policy = data.aws_iam_policy_document.execution.json
}

resource "aws_iam_role" "task" {
  name               = "${local.name}-task"
  assume_role_policy = data.aws_iam_policy_document.assume["ecs-tasks.amazonaws.com"].json
}

# The limits a running load follows (skills/data-operations/scripts/load_limits.py): database workers, a step's workers,
# paused lanes and drain. Its value belongs to whoever runs loads, so a deploy never writes it again.
resource "aws_ssm_parameter" "limits" {
  name        = "/${local.name}/limits"
  description = "The limits a running load follows, as JSON; {} is the load jobs file's own."
  type        = "String"
  value       = "{}"

  lifecycle {
    ignore_changes = [value]
  }
}

data "aws_iam_policy_document" "task" {
  statement {
    actions   = ["ssm:GetParameter"]
    resources = [aws_ssm_parameter.limits.arn]
  }
  statement {
    actions   = ["states:GetActivityTask"]
    resources = [aws_sfn_activity.load.id]
  }

  # A task token names its own execution: these actions take no narrower resource.
  statement {
    actions   = ["states:SendTaskSuccess", "states:SendTaskFailure", "states:SendTaskHeartbeat"]
    resources = ["*"]
  }

  # The captures, read where they are: a load reads the objects its receipts name and writes none.
  statement {
    actions   = ["s3:GetObject"]
    resources = ["arn:aws:s3:::${local.bucket}/load/captures/*"]
  }

  # The keeper puts the run's documents here when the task ends, so the Mac reads them after the task's disk is gone.
  statement {
    actions   = ["s3:PutObject"]
    resources = ["arn:aws:s3:::${local.bucket}/load/manifests/*"]
  }

  # The load jobs name dated capture folders by a pattern: the captures prefix is listed, and nothing else.
  statement {
    actions   = ["s3:ListBucket"]
    resources = ["arn:aws:s3:::${local.bucket}"]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["load/captures/*"]
    }
  }

  # The keeper ends the task once the run that started it is no longer running.
  statement {
    actions   = ["states:DescribeExecution"]
    resources = ["arn:aws:states:${var.aws_region}:${var.expected_aws_account_id}:execution:${local.name}-run:*"]
  }
}

resource "aws_iam_role_policy" "task" {
  name   = "load"
  role   = aws_iam_role.task.id
  policy = data.aws_iam_policy_document.task.json
}

resource "aws_ecs_task_definition" "load" {
  family                   = local.name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.cpu
  memory                   = var.memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn

  runtime_platform {
    cpu_architecture        = "ARM64"
    operating_system_family = "LINUX"
  }

  ephemeral_storage {
    size_in_gib = var.disk_gib
  }

  # The exporter reads the load's processes (each step's CPU and memory) as the local pipeline's exporter does.
  pid_mode = "task"

  volume {
    name = "data"
  }

  container_definitions = jsonencode([
    {
      name             = "setup"
      image            = local.aws_image
      essential        = false
      entryPoint       = ["/bin/sh", "-c"]
      command          = [local.setup]
      secrets          = [for key, file in local.logins : { name = key, valueFrom = "${aws_secretsmanager_secret.logins.arn}:${key}::" }]
      mountPoints      = [{ sourceVolume = "data", containerPath = "/data" }]
      logConfiguration = local.log["setup"]
    },
    {
      # This container bounds the task: when it ends (after `max_hours`, or once the run that started the task is over), the
      # task stops with it. It also sends the lines of the run's logs (its state file, each step's log, the loader's error
      # log) to the task's log, addresses and secrets hidden: the task's disk ends with the task, and puts the run's
      # documents in the bucket under load/manifests. It starts first and so stops last, with the last lines sent.
      name             = "keep"
      image            = var.image
      essential        = true
      entryPoint       = ["python", "/app/skills/data-operations/scripts/keep_logs.py"]
      command          = ["--logs", local.logs_dir, "--errors", local.errors, "--hours", tostring(var.max_hours), "--documents", "/data/manifests", "--documents-to", "${local.s3}/manifests"]
      dependsOn        = [{ containerName = "setup", condition = "SUCCESS" }]
      environment      = [{ name = "AWS_DEFAULT_REGION", value = var.aws_region }]
      stopTimeout      = 120
      mountPoints      = [{ sourceVolume = "data", containerPath = "/data", readOnly = true }]
      logConfiguration = local.log["keep"]
    },
    {
      name      = "worker"
      image     = var.image
      essential = true
      # The record's keeper starts first, so it stops last.
      dependsOn       = [{ containerName = "setup", condition = "SUCCESS" }, { containerName = "keep", condition = "START" }]
      linuxParameters = { initProcessEnabled = true }
      stopTimeout     = 120
      environment = [for name, value in {
        HOME               = local.home
        STORES             = "${local.home}/.config/edgartools/hosted"
        CAPTURES           = "${local.s3}/captures" # read where they are: the task copies none
        LOGS               = local.logs_dir
        LOAD_STORE         = "hosted"
        LOAD_LIMITS        = "ssm:${aws_ssm_parameter.limits.name}"
        ACTIVITY_ARN       = aws_sfn_activity.load.id
        AWS_DEFAULT_REGION = var.aws_region
      } : { name = name, value = value }]
      mountPoints      = [{ sourceVolume = "data", containerPath = "/data" }]
      logConfiguration = local.log["worker"]
    },
    {
      # The load monitor's exporter, as the local pipeline runs it: the reader login and the run's logs, read only.
      name         = "exporter"
      image        = var.image
      essential    = false
      entryPoint   = ["python", "/app/skills/load-monitoring/scripts/exporter.py", "serve"]
      dependsOn    = [{ containerName = "setup", condition = "SUCCESS" }]
      portMappings = [{ containerPort = local.exporter_port, protocol = "tcp" }]
      environment = [for name, value in {
        HOME       = local.home
        STORES     = "${local.home}/.config/edgartools/hosted"
        LOGS       = local.logs_dir
        CAPACITY   = "local"
        LOAD_STORE = "hosted"
        # It reads the load jobs as the worker does, dated folders included.
        CAPTURES           = "${local.s3}/captures"
        AWS_DEFAULT_REGION = var.aws_region
      } : { name = name, value = value }]
      mountPoints      = [{ sourceVolume = "data", containerPath = "/data", readOnly = true }]
      logConfiguration = local.log["exporter"]
    },
  ])
}

data "aws_ecs_cluster" "prod" {
  cluster_name = "edgartools-prod-warehouse"
}

data "aws_subnets" "public" {
  filter {
    name   = "tag:Name"
    values = ["edgartools-prod-public-*"]
  }
}

data "aws_security_group" "tasks" {
  name   = "edgartools-prod-ecs-public"
  vpc_id = data.aws_vpc.prod.id
}

resource "aws_iam_role" "run" {
  name               = "${local.name}-run"
  assume_role_policy = data.aws_iam_policy_document.assume["states.amazonaws.com"].json
}

data "aws_iam_policy_document" "run" {
  statement {
    actions   = ["states:ListExecutions"]
    resources = [local.run_arn, aws_sfn_state_machine.load.arn]
  }

  statement {
    actions   = ["ecs:RunTask"]
    resources = ["${aws_ecs_task_definition.load.arn_without_revision}:*"]
  }

  # Listing tasks takes no resource: the condition holds it to the cluster.
  statement {
    actions   = ["ecs:ListTasks"]
    resources = ["*"]

    condition {
      test     = "ArnEquals"
      variable = "ecs:cluster"
      values   = [data.aws_ecs_cluster.prod.arn]
    }
  }

  statement {
    actions   = ["iam:PassRole"]
    resources = [aws_iam_role.execution.arn, aws_iam_role.task.arn]
  }

  statement {
    actions   = ["ecs:DescribeTasks", "ecs:StopTask"]
    resources = ["arn:aws:ecs:${var.aws_region}:${var.expected_aws_account_id}:task/${data.aws_ecs_cluster.prod.cluster_name}/*"]
  }

  statement {
    actions   = ["states:StartExecution"]
    resources = [aws_sfn_state_machine.load.arn]
  }

  statement {
    actions   = ["states:DescribeExecution", "states:StopExecution"]
    resources = ["arn:aws:states:${var.aws_region}:${var.expected_aws_account_id}:execution:${local.name}:*"]
  }

  # Step Functions learns that the load's execution ended through this managed rule.
  statement {
    actions   = ["events:PutTargets", "events:PutRule", "events:DescribeRule"]
    resources = ["arn:aws:events:${var.aws_region}:${var.expected_aws_account_id}:rule/StepFunctionsGetEventsForStepFunctionsExecutionRule"]
  }
}

resource "aws_iam_role_policy" "run" {
  name   = "run"
  role   = aws_iam_role.run.id
  policy = data.aws_iam_policy_document.run.json
}

resource "aws_sfn_state_machine" "run" {
  name     = "${local.name}-run"
  role_arn = aws_iam_role.run.arn
  definition = templatefile("${path.module}/../../load-pipeline/aws-run.asl.json", {
    cluster         = data.aws_ecs_cluster.prod.arn
    task_definition = aws_ecs_task_definition.load.arn
    subnets         = join("\",\"", sort(data.aws_subnets.public.ids))
    security_groups = join("\",\"", [data.aws_security_group.tasks.id, aws_security_group.metrics.id])
    load_machine    = aws_sfn_state_machine.load.arn
    family          = aws_ecs_task_definition.load.family
  })

  depends_on = [aws_iam_role_policy.run]
}

output "run_state_machine_arn" {
  value = aws_sfn_state_machine.run.arn
}

