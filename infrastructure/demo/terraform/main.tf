# Terraform manages the same reviewed CloudFormation backend; does not create
# a second competing implementation. Build/upload artifacts first.
terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}
variable "expected_workload_account_id" {
  type = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_workload_account_id))
    error_message = "Supply the dedicated portfolio workload account ID."
  }
}
variable "management_account_id" {
  type = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.management_account_id))
    error_message = "Supply the Organizations management account ID."
  }
}
variable "region" {
  type    = string
  default = "us-west-2"
}
variable "code_bucket" { type = string }
variable "code_key" { type = string }
variable "task_image_digest_uri" { type = string }
variable "demo_origin_secret_arn" {
  type = string
}
provider "aws" {
  region              = var.region
  allowed_account_ids = [var.expected_workload_account_id]
}
data "aws_caller_identity" "current" {}
data "aws_availability_zones" "demo" {
  state = "available"
  filter {
    name   = "zone-type"
    values = ["availability-zone"]
  }
}
locals {
  demo_zones = sort(distinct(data.aws_availability_zones.demo.names))
}
resource "aws_cloudformation_stack" "demo" {
  name          = "ckcameron-kagi-demo"
  template_body = file("${path.module}/../backend.yaml")
  capabilities  = ["CAPABILITY_IAM"]
  parameters = {
    CodeBucket          = var.code_bucket
    CodeKey             = var.code_key
    TaskImage           = var.task_image_digest_uri
    DemoOriginSecretArn = var.demo_origin_secret_arn
    AvailabilityZoneA   = try(local.demo_zones[0], "")
    AvailabilityZoneB   = try(local.demo_zones[1], "")
    AvailabilityZoneC   = try(local.demo_zones[2], "")
  }
  lifecycle {
    precondition {
      condition     = length(local.demo_zones) >= 2
      error_message = "At least two available standard AZs are required; a third is preferred."
    }
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_workload_account_id
      error_message = "Refusing to deploy outside the dedicated portfolio account."
    }
    precondition {
      condition     = var.expected_workload_account_id != var.management_account_id
      error_message = "Do not deploy demo workloads in the Organizations management account."
    }
  }
  tags = { Project = "ckcameron.net", Component = "visitor-demo" }
}
output "demo_api_domain_name" {
  value = aws_cloudformation_stack.demo.outputs["DemoApiDomainName"]
}

output "demo_api_origin_path" {
  value = aws_cloudformation_stack.demo.outputs["DemoApiOriginPath"]
}

output "eligible_availability_zones" {
  value = aws_cloudformation_stack.demo.outputs["EligibleAvailabilityZones"]
}

output "regional_api_web_acl_arn" {
  value = aws_cloudformation_stack.demo.outputs["RegionalApiWebAclArn"]
}
