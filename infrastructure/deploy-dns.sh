#!/usr/bin/env bash
# Stage an isolated Route 53 hosted zone, not registrar delegation.
set -euo pipefail
: "${PORTFOLIO_ACCOUNT_ID:?Specify the dedicated workload account}"
: "${PORTFOLIO_MANAGEMENT_ACCOUNT_ID:?Specify the management account (standalone only if independent)}"
: "${PORTFOLIO_DOMAIN:?Specify the exact domain}"
site_stack="${PORTFOLIO_STACK:-ckcameron-portfolio}"
dns_stack="${PORTFOLIO_DNS_STACK:-${site_stack}-dns}"
signing="${PORTFOLIO_DNSSEC_SIGNING:-false}"
region=us-east-1
account=$(aws sts get-caller-identity --query Account --output text)
[[ "$account" == "$PORTFOLIO_ACCOUNT_ID" && "$account" != "$PORTFOLIO_MANAGEMENT_ACCOUNT_ID" ]] || { echo 'Wrong account' >&2; exit 1; }
[[ "$signing" =~ ^(true|false)$ ]] || exit 1
if [[ "$signing" == true && "${PORTFOLIO_DNSSEC_MIGRATION_READY:-}" != true ]]; then
  echo 'Confirm old DS cache expiry, new authority, and verified zone inventory first.' >&2
  exit 1
fi
cd "$(dirname "$0")"
out() { aws cloudformation describe-stacks --region "$region" --stack-name "$site_stack" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text; }
domain=$(out CustomDomain); host=$(out DnsTarget); id=$(out CloudFrontId)
[[ "$domain" == "$PORTFOLIO_DOMAIN" && "$host" =~ ^d[a-z0-9]+\.cloudfront\.net$ ]] || { echo 'Validated custom domain required' >&2; exit 1; }
dist=$(aws cloudfront get-distribution --id "$id" --output json)
ipv6=$(python3 -c 'import json,sys; d=json.load(sys.stdin)["Distribution"]; assert d["Status"]=="Deployed"; print(str(d["DistributionConfig"]["IsIPV6Enabled"]).lower())' <<<"$dist")
# Never implicitly disable already-live signing; never create a duplicate public zone.
if status=$(aws cloudformation describe-stacks --region "$region" --stack-name "$dns_stack" --query "Stacks[0].Parameters[?ParameterKey=='EnableSigning'].ParameterValue | [0]" --output text 2>/dev/null); then
  [[ "$status" != true || "$signing" == true ]] || { echo 'Refusing to disable existing DNSSEC signing' >&2; exit 1; }
else
  zones=$(aws route53 list-hosted-zones-by-name --dns-name "$domain" --output json)
  python3 -c 'import json,sys; d=sys.argv[1].rstrip(".")+"."; assert not any(z["Name"]==d and not z["Config"]["PrivateZone"] for z in json.load(sys.stdin)["HostedZones"]), "Existing public zone: import/reconcile; do not duplicate"' "$domain" <<<"$zones"
fi
aws cloudformation validate-template --region "$region" --template-body file://dns.yaml >/dev/null
aws cloudformation deploy --region "$region" --stack-name "$dns_stack" --template-file dns.yaml --parameter-overrides "DomainName=$domain" "CloudFrontDomain=$host" "EnableIPv6=$ipv6" "EnableSigning=$signing" --no-fail-on-empty-changeset
aws cloudformation describe-stacks --region "$region" --stack-name "$dns_stack" --query 'Stacks[0].Outputs' --output table
echo 'Registrar unchanged. Import and compare the entire DNS zone; follow docs/route53-migration.md before updating NS or DS.'
