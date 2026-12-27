terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
provider "aws" {
  region              = "us-east-1"
  allowed_account_ids = [var.workload_account_id]
}
provider "aws" {
  alias               = "primary"
  region              = "us-west-2"
  allowed_account_ids = [var.workload_account_id]
}
provider "aws" {
  alias               = "backup"
  region              = "us-east-2"
  allowed_account_ids = [var.workload_account_id]
}
data "aws_caller_identity" "current" {}
locals {
  primary_bucket = "${var.stack_name}-${var.workload_account_id}-us-west-2"
  backup_bucket  = "${var.stack_name}-${var.workload_account_id}-us-east-2"
}
resource "aws_cloudformation_stack" "backup" {
  provider      = aws.backup
  name          = "${var.stack_name}-backup"
  template_body = file("${path.module}/../storage.yaml")
  capabilities  = ["CAPABILITY_IAM"]
  parameters = {
    BucketName     = local.backup_bucket
    NoncurrentDays = "365"
    Environment    = var.environment
  }
  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.workload_account_id && var.workload_account_id != var.management_account_id
      error_message = "Refusing to deploy outside the explicit non-management workload account."
    }
    precondition {
      condition     = can(regex("^[a-z][a-z0-9-]{0,35}$", var.stack_name))
      error_message = "The stack prefix must be lowercase and at most 36 characters."
    }
  }
}
resource "aws_cloudformation_stack" "primary" {
  provider      = aws.primary
  name          = "${var.stack_name}-primary"
  template_body = file("${path.module}/../storage.yaml")
  capabilities  = ["CAPABILITY_IAM"]
  parameters = {
    BucketName           = local.primary_bucket
    DestinationBucketArn = aws_cloudformation_stack.backup.outputs["BucketArn"]
    NoncurrentDays       = "90"
    Environment          = var.environment
  }
}
resource "aws_cloudformation_stack" "portfolio" {
  name          = var.stack_name
  template_body = file("${path.module}/../site.yaml")
  parameters = {
    PrimaryBucketName   = local.primary_bucket
    PrimaryBucketDomain = aws_cloudformation_stack.primary.outputs["BucketDomain"]
    BackupBucketName    = local.backup_bucket
    BackupBucketDomain  = aws_cloudformation_stack.backup.outputs["BucketDomain"]
    DomainName          = var.domain_name
    WwwAlias            = "www.${var.domain_name}"
    CertificateArn      = var.certificate_arn
    Environment         = var.environment
    DemoApiDomainName   = var.demo_api_domain_name
    DemoOriginSecretArn = var.demo_origin_secret_arn
    AnycastIpListId     = var.anycast_ip_list_id
    EnableIPv6          = tostring(var.enable_ipv6)
    HstsMode            = var.hsts_mode
  }
  lifecycle {
    precondition {
      condition     = (var.demo_api_domain_name == "") == (var.demo_origin_secret_arn == "")
      error_message = "Specify both demo API hostname and secret ARN, or leave both blank."
    }
    precondition {
      condition     = var.region == "us-east-1"
      error_message = "CloudFront-scope WAF and ACM require the edge stack in us-east-1."
    }
  }
  tags = { Project = "portfolio", Environment = var.environment }
}
resource "aws_cloudformation_stack" "primary_policy" {
  provider      = aws.primary
  name          = "${var.stack_name}-origin-policy"
  template_body = file("${path.module}/../storage-policy.yaml")
  parameters = {
    BucketName     = local.primary_bucket
    DistributionId = aws_cloudformation_stack.portfolio.outputs["CloudFrontId"]
  }
}
resource "aws_cloudformation_stack" "backup_policy" {
  provider      = aws.backup
  name          = "${var.stack_name}-origin-policy"
  template_body = file("${path.module}/../storage-policy.yaml")
  parameters = {
    BucketName     = local.backup_bucket
    DistributionId = aws_cloudformation_stack.portfolio.outputs["CloudFrontId"]
  }
}
output "preview_url" { value = aws_cloudformation_stack.portfolio.outputs["PreviewUrl"] }
output "content_bucket" { value = aws_cloudformation_stack.portfolio.outputs["ContentBucket"] }
output "backup_bucket" { value = aws_cloudformation_stack.portfolio.outputs["BackupContentBucket"] }
output "cloudfront_id" { value = aws_cloudformation_stack.portfolio.outputs["CloudFrontId"] }
output "dns_target" { value = aws_cloudformation_stack.portfolio.outputs["DnsTarget"] }
output "edge_web_acl_arn" { value = aws_cloudformation_stack.portfolio.outputs["EdgeWebAclArn"] }
output "anycast_ip_list_id" { value = aws_cloudformation_stack.portfolio.outputs["AnycastIpListId"] }
