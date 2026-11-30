variable "environment" {
  description = "Environment name (dev, prod)."
  type        = string
}

variable "name_prefix" {
  description = "Resource name prefix, e.g. edgartools-dev."
  type        = string
}

variable "github_org" {
  description = "GitHub organisation or user that owns the repository."
  type        = string
}

variable "github_repo" {
  description = "GitHub repository name (without org prefix)."
  type        = string
}

variable "ecr_name_prefix" {
  description = "ECR repository name prefix. Without ecr_repository_names, all repos matching '<prefix>*' receive push permission."
  type        = string
}

variable "ecr_repository_names" {
  description = "The repositories that receive push permission; null means every repository matching the name prefix."
  type        = list(string)
  default     = null
}

variable "subject_patterns" {
  description = "The GitHub OIDC subjects allowed to assume the role, e.g. repo:org/repo:ref:refs/heads/main; null means any workflow of the repository."
  type        = list(string)
  default     = null
}

variable "tags" {
  description = "Tags applied to all resources."
  type        = map(string)
  default     = {}
}
