terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
variable "workload_account_id" { type = string }
variable "management_account_id" { type = string }
variable "stack_name" {
  type    = string
  default = "ckcameron-portfolio-dns"
}
variable "domain_name" { type = string }
variable "cloudfront_domain" { type = string }
variable "enable_ipv6" {
  type    = bool
  default = true
}
variable "enable_signing" {
  type    = bool
  default = false
}
variable "migration_ready" {
  type    = bool
  default = false
}
provider "aws" {
  region              = "us-east-1"
  allowed_account_ids = [var.workload_account_id]
}
data "aws_caller_identity" "current" {}
resource "aws_cloudformation_stack" "dns" {
  name          = var.stack_name
  template_body = file("${path.module}/../dns.yaml")
  parameters = {
    DomainName       = var.domain_name
    CloudFrontDomain = var.cloudfront_domain
    EnableIPv6       = tostring(var.enable_ipv6)
    EnableSigning    = tostring(var.enable_signing)
  }
  lifecycle {
    prevent_destroy = true
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.workload_account_id && var.workload_account_id != var.management_account_id
      error_message = "Use only the approved dedicated workload account."
    }
    precondition {
      condition     = !var.enable_signing || var.migration_ready
      error_message = "Reconcile DNS records and previous DS/NS caches before enabling signing."
    }
  }
}
output "hosted_zone_id" { value = aws_cloudformation_stack.dns.outputs["HostedZoneId"] }
output "nameservers" { value = aws_cloudformation_stack.dns.outputs["NameServers"] }
