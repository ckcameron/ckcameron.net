#!/usr/bin/env bash
# Print authoritative deployment outputs; never write to DNS or allocate static IPs.
set -euo pipefail
: "${PORTFOLIO_ACCOUNT_ID:?Set the isolated workload account ID}"
: "${PORTFOLIO_MANAGEMENT_ACCOUNT_ID:?Set the distinct management account ID or standalone}"
stack="${PORTFOLIO_STACK:-ckcameron-portfolio-preview}"
account=$(aws sts get-caller-identity --query Account --output text)
[[ "$account" == "$PORTFOLIO_ACCOUNT_ID" && "$account" != "$PORTFOLIO_MANAGEMENT_ACCOUNT_ID" ]] || { echo "Wrong AWS account" >&2; exit 1; }
out() { aws cloudformation describe-stacks --region us-east-1 --stack-name "$stack" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text; }
id=$(out CloudFrontId)
target=$(out DnsTarget)
domain=$(out CustomDomain)
www=$(out WwwDomain)
[[ "$target" == *.cloudfront.net && "$domain" != not-configured && "$domain" != None && -n "$domain" ]] || { echo "Preview target: $target. Validate ACM and deploy the custom-domain aliases before DNS cutover."; exit 1; }
status=$(aws cloudfront get-distribution --id "$id" --query 'Distribution.Status' --output text)
[[ "$status" == Deployed ]] || { echo "Distribution is $status; wait for Deployed before changing DNS." >&2; exit 1; }
list=$(out AnycastIpListId)
echo "CloudFront DNS target: $target"
printf '%s\tCNAME\t%s.\n' "$www" "$target"
if [[ -z "$list" || "$list" == None ]]; then
  printf '%s\tALIAS/ANAME/flattened CNAME\t%s.\n' "$domain" "$target"
  echo "If your DNS provider does not support apex alias records, request an approved CloudFront Anycast IP list or use a provider supporting apex flattening. Never copy the rotating shared CloudFront A/AAAA answers."
else
  aws cloudfront get-anycast-ip-list --id "$list" --output json | python3 -c '
import ipaddress,json,sys
j=json.load(sys.stdin)["AnycastIpList"]
if j["Status"] != "Deployed" or not j["AnycastIps"]: sys.exit("Anycast list not deployed; do not cut over.")
domain=sys.argv[1]
for addr in j["AnycastIps"]:
    ip=ipaddress.ip_address(addr)
    print(f"{domain}\t{chr(65) if ip.version==4 else chr(65)*4}\t{ip}")
' "$domain"
fi
echo "Do not modify any existing MX, TXT, NS, or unrelated records. Preserve ACM validation CNAMEs for renewal."
