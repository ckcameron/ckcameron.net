#!/usr/bin/env bash
# Ordered, isolated multi-region stacks. No DNS changes or automatic paid Anycast allocation.
set -euo pipefail
: "${PORTFOLIO_ACCOUNT_ID:?Specify the dedicated workload account ID}"
: "${PORTFOLIO_MANAGEMENT_ACCOUNT_ID:?Specify separate management account ID (standalone only for an independent account)}"
stack="${PORTFOLIO_STACK:-ckcameron-portfolio-preview}"
environment="${PORTFOLIO_ENVIRONMENT:-preview}"
primary_region=us-west-2
backup_region=us-east-2
edge_region=us-east-1
account=$(aws sts get-caller-identity --query Account --output text)
[[ "$account" == "$PORTFOLIO_ACCOUNT_ID" && "$account" != "$PORTFOLIO_MANAGEMENT_ACCOUNT_ID" ]] || { echo 'Refusing wrong or management account' >&2; exit 1; }
[[ "$stack" =~ ^[a-z][a-z0-9-]{0,35}$ ]] || { echo 'Stack prefix must be lowercase, at most 36 characters' >&2; exit 1; }
cd "$(dirname "$0")"
# Fail before creating resources if custom TLS or anycast prerequisites are not satisfied.
if [[ "$environment" == production || -n "${DEMO_API_HOST:-}" ]]; then
  : "${PORTFOLIO_CERT_ARN:?Production or a live demo requires a validated ACM certificate}"
fi
if [[ -n "${DEMO_API_HOST:-}" || -n "${DEMO_ORIGIN_SECRET_ARN:-}" ]]; then
  : "${DEMO_API_HOST:?Specify the regional demo API hostname}"
  : "${DEMO_ORIGIN_SECRET_ARN:?Specify the us-east-1 secret replica ARN}"
  [[ "$DEMO_ORIGIN_SECRET_ARN" == arn:aws:secretsmanager:us-east-1:"$account":secret:* ]] || { echo 'Demo origin secret must be in us-east-1 and the dedicated account; replicate the regional primary first.' >&2; exit 1; }
  aws secretsmanager describe-secret --region "$edge_region" --secret-id "$DEMO_ORIGIN_SECRET_ARN" >/dev/null
fi
if [[ -n "${PORTFOLIO_CERT_ARN:-}" ]]; then
  cert_status=$(aws acm describe-certificate --region "$edge_region" --certificate-arn "$PORTFOLIO_CERT_ARN" --query 'Certificate.Status' --output text)
  [[ "$cert_status" == ISSUED ]] || { echo "ACM certificate is $cert_status, not ISSUED" >&2; exit 1; }
fi
if [[ -n "${PORTFOLIO_ANYCAST_LIST_ID:-}" ]]; then
  aws cloudfront get-anycast-ip-list --id "$PORTFOLIO_ANYCAST_LIST_ID" --output json | python3 -c '
import json,sys
a=json.load(sys.stdin)["AnycastIpList"]
if a["Status"]!="Deployed" or not a.get("AnycastIps"): sys.exit("Anycast list unavailable")
if sys.argv[1]=="true" and a.get("IpAddressType")!="dualstack": sys.exit("IPv6 requires a dualstack Anycast IP list")
' "${PORTFOLIO_IPV6:-true}"
fi
primary_bucket="${stack}-${account}-${primary_region}"
backup_bucket="${stack}-${account}-${backup_region}"
for template in storage.yaml site.yaml storage-policy.yaml; do
  aws cloudformation validate-template --region "$edge_region" --template-body "file://$template" >/dev/null
done
stack_output() { aws cloudformation describe-stacks --region "$1" --stack-name "$2" --query "Stacks[0].Outputs[?OutputKey=='$3'].OutputValue | [0]" --output text; }
# Destination must exist first, and remain versioned. Only future source writes are replicated.
aws cloudformation deploy --region "$backup_region" --stack-name "$stack-backup" --template-file storage.yaml \
  --parameter-overrides "BucketName=$backup_bucket" "NoncurrentDays=365" "Environment=$environment" --no-fail-on-empty-changeset --capabilities CAPABILITY_IAM
backup_arn=$(stack_output "$backup_region" "$stack-backup" BucketArn)
backup_domain=$(stack_output "$backup_region" "$stack-backup" BucketDomain)
aws cloudformation deploy --region "$primary_region" --stack-name "$stack-primary" --template-file storage.yaml \
  --parameter-overrides "BucketName=$primary_bucket" "DestinationBucketArn=$backup_arn" "NoncurrentDays=90" "Environment=$environment" --no-fail-on-empty-changeset --capabilities CAPABILITY_IAM
primary_domain=$(stack_output "$primary_region" "$stack-primary" BucketDomain)
aws cloudformation deploy --region "$edge_region" --stack-name "$stack" --template-file site.yaml \
  --parameter-overrides "PrimaryBucketName=$primary_bucket" "PrimaryBucketDomain=$primary_domain" "BackupBucketName=$backup_bucket" "BackupBucketDomain=$backup_domain" \
    "DomainName=${PORTFOLIO_DOMAIN:-example.com}" "WwwAlias=www.${PORTFOLIO_DOMAIN:-example.com}" \
    "CertificateArn=${PORTFOLIO_CERT_ARN:-}" "Environment=$environment" \
    "AnycastIpListId=${PORTFOLIO_ANYCAST_LIST_ID:-}" "EnableIPv6=${PORTFOLIO_IPV6:-true}" "HstsMode=${PORTFOLIO_HSTS_MODE:-host-only}" \
    "DemoApiDomainName=${DEMO_API_HOST:-}" "DemoOriginSecretArn=${DEMO_ORIGIN_SECRET_ARN:-}" --no-fail-on-empty-changeset
id=$(stack_output "$edge_region" "$stack" CloudFrontId)
# Policy stacks avoid a cross-region dependency cycle and constrain both private origins to this distribution.
for pair in "$primary_region:$primary_bucket" "$backup_region:$backup_bucket"; do
  region=${pair%%:*}; bucket=${pair#*:}
  aws cloudformation deploy --region "$region" --stack-name "$stack-origin-policy" --template-file storage-policy.yaml \
    --parameter-overrides "BucketName=$bucket" "DistributionId=$id" --no-fail-on-empty-changeset
done
echo 'Infra deployed. Publish content, verify regional replication and HTTPS before DNS cutover.'
aws cloudformation describe-stacks --region "$edge_region" --stack-name "$stack" --query 'Stacks[0].Outputs' --output table
