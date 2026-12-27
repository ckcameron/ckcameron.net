variable "workload_account_id" {
  type        = string
  description = "Dedicated member AWS account; verify before apply."
  validation {
    condition     = can(regex("^[0-9]{12}$", var.workload_account_id))
    error_message = "A 12-digit AWS account ID is required."
  }
}
variable "management_account_id" {
  type        = string
  description = "AWS Organizations management account ID; standalone only for a truly independent account."
  validation {
    condition     = var.management_account_id == "standalone" || can(regex("^[0-9]{12}$", var.management_account_id))
    error_message = "Enter the management account ID or standalone."
  }
}
variable "stack_name" {
  type    = string
  default = "ckcameron-portfolio-preview"
}
variable "domain_name" {
  type    = string
  default = "example.com"
}
variable "certificate_arn" {
  type        = string
  description = "Validated us-east-1 ACM certificate for your domain and www, optional for preview."
  default     = ""
}
variable "environment" {
  type    = string
  default = "preview"
  validation {
    condition     = contains(["preview", "production"], var.environment)
    error_message = "Choose preview or production."
  }
}
variable "demo_api_domain_name" {
  type        = string
  description = "Regional execute-api hostname emitted by optional Kagi demo stack."
  default     = ""
}
variable "demo_origin_secret_arn" {
  type        = string
  description = "us-east-1 replica ARN of the regional broker secret, never its value."
  default     = ""
  validation {
    condition     = var.demo_origin_secret_arn == "" || can(regex("^arn:aws:secretsmanager:us-east-1:[0-9]{12}:secret:", var.demo_origin_secret_arn))
    error_message = "Use the us-east-1 replica ARN, or leave demo disabled."
  }
}

variable "region" {
  type        = string
  default     = "us-east-1"
  description = "Fixed CloudFront global control region (us-east-1); primary and backup providers are separately configured."
}

variable "anycast_ip_list_id" {
  type        = string
  description = "Pre-approved CloudFront dedicated Anycast IP list; charges apply. Empty uses CloudFront DNS alias."
  default     = ""
}
variable "enable_ipv6" {
  type        = bool
  description = "Disable only for a pre-approved IPv4-only Anycast list."
  default     = true
}

variable "hsts_mode" {
  type = string
  default = "host-only"
  description = "Only advance after all public/internal subdomains pass HTTPS audit; preload-ready does not submit to browser preload lists."
  validation {
    condition = contains(["host-only", "subdomains-5m", "subdomains-1w", "subdomains-1m", "preload-ready"], var.hsts_mode)
    error_message = "Choose a reviewed HSTS rollout stage."
  }
}
