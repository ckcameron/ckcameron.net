# Terraform deployment of the portfolio

Terraform manages the same CloudFormation templates as the shell deployment rather than maintaining divergent definitions. Providers are pinned to the dedicated workload account: primary S3 in **us-west-2**, replica in **us-east-2**, CloudFront ACM and WAF control plane in **us-east-1**. Separate regional origin policies avoid circular stack dependencies.

```sh
terraform init
terraform plan -var="workload_account_id=YOUR_WORKLOAD_ACCOUNT_ID" -var="management_account_id=YOUR_MANAGEMENT_ACCOUNT_ID" -out=portfolio.tfplan
terraform apply portfolio.tfplan
```

Output includes the CloudFront preview and DNS target, two private bucket names, and edge ACL. Publish with `../publish.sh` using the same account and stack name; the script requires version replication and byte-matching before cache invalidation. Request/validate ACM using `../request-certificate.sh`, then supply `domain_name`, `certificate_arn`, and `environment=production`. `../dns-records.sh` prints the exact records for manual cutover. Never use a transient CloudFront IP answer as a permanent DNS record. For a pre-approved billable Anycast address list set `anycast_ip_list_id` and match `enable_ipv6` to its address family. No static-IP allocation or registrar changes are automatic. For authoritative Route 53 DNS, the separate [DNS Terraform wrapper](../dns-terraform/main.tf) deploys the same DNS template as the shell workflow. Reconcile the complete existing zone first; see [the migration runbook](../../docs/route53-migration.md).

For the real Kagi demo, follow `../demo/` (primary us-west-2); supply its regional API hostname and shared Secrets Manager secret ARN. API sessions are disposable and not replicated to the content backup. Both hostname and secret ARN must be supplied, raw secrets are not stored. Do not commit Terraform state, and do not manage these same stacks with both Terraform and direct CloudFormation. See [HA deployment and verification](../../docs/ha-deployment.md) for outage behavior, costs, and security limits.

Safari/WebKit compatibility: the portfolio stack consumes the exact path-specific worker CSP in `../site.yaml`; see [WebKit worker compatibility](../../docs/webkit-compatibility.md). No divergent Terraform-only policy is used.
