data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  oidc_url          = "token.actions.githubusercontent.com"
  oidc_provider_arn = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:oidc-provider/${local.oidc_url}"
  role_name         = "${var.name_prefix}-github-actions-ecr"
  ecr_arns = var.ecr_repository_names != null ? [
    for name in var.ecr_repository_names : "arn:aws:ecr:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:repository/${name}"
  ] : ["arn:aws:ecr:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:repository/${var.ecr_name_prefix}*"]
  subjects = var.subject_patterns != null ? var.subject_patterns : ["repo:${var.github_org}/${var.github_repo}:*"]
}

# GitHub OIDC provider — one per AWS account, idempotent.
resource "aws_iam_openid_connect_provider" "github_actions" {
  url = "https://${local.oidc_url}"

  client_id_list = ["sts.amazonaws.com"]

  # AWS validates the cert chain; thumbprints are a secondary guard.
  thumbprint_list = [
    "6938fd4d98bab03faadb97b34396831e3780aea1",
    "1c58a3a8518e8759bf075b76b750d4f2df264fcd",
  ]

  tags = var.tags

  lifecycle {
    ignore_changes = [thumbprint_list]
  }
}

# IAM role assumed by GitHub Actions via OIDC.
resource "aws_iam_role" "github_actions_ecr" {
  name = local.role_name
  tags = var.tags

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Federated = local.oidc_provider_arn
        }
        Action = "sts:AssumeRoleWithWebIdentity"
        Condition = {
          StringEquals = {
            "${local.oidc_url}:aud" = "sts.amazonaws.com"
          }
          StringLike = {
            "${local.oidc_url}:sub" = local.subjects
          }
        }
      }
    ]
  })

  depends_on = [aws_iam_openid_connect_provider.github_actions]
}

# ECR authentication + push to the named repositories (else every repository with the name prefix). The role pushes the image
# and reads its tag back; it creates no repository (Terraform does) and reads no secret.
resource "aws_iam_role_policy" "ecr_push" {
  name = "ecr-push"
  role = aws_iam_role.github_actions_ecr.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ECRAuth"
        Effect   = "Allow"
        Action   = "ecr:GetAuthorizationToken"
        Resource = "*"
      },
      {
        Sid    = "ECRPush"
        Effect = "Allow"
        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:GetDownloadUrlForLayer",
          "ecr:BatchGetImage",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          "ecr:PutImage",
          "ecr:DescribeImages",
        ]
        Resource = local.ecr_arns
      }
    ]
  })
}
