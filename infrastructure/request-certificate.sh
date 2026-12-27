#!/usr/bin/env bash
# Request an ACM DNS-validated certificate in the workload account; output only the records the operator must publish.
set -euo pipefail
: "${PORTFOLIO_ACCOUNT_ID:?Set the isolated workload account ID}"
: "${PORTFOLIO_MANAGEMENT_ACCOUNT_ID:?Set the separate management account ID or standalone}"
: "${PORTFOLIO_DOMAIN:?Set the exact domain you control}"
account=$(aws sts get-caller-identity --query Account --output text)
[[ "$account" == "$PORTFOLIO_ACCOUNT_ID" && "$account" != "$PORTFOLIO_MANAGEMENT_ACCOUNT_ID" ]] || { echo "Wrong AWS account" >&2; exit 1; }
region=us-east-1
arn="${PORTFOLIO_CERT_ARN:-}"
if [[ -z "$arn" ]]; then
  # The idempotency token protects immediate retries; pass the printed ARN on later invocations.
  token=$(printf '%s' "$PORTFOLIO_DOMAIN" | sha256sum | cut -c1-32)
  arn=$(aws acm request-certificate --region "$region" --domain-name "$PORTFOLIO_DOMAIN" --subject-alternative-names "www.$PORTFOLIO_DOMAIN" --validation-method DNS --idempotency-token "$token" --query CertificateArn --output text)
fi
echo "Certificate ARN: $arn"
for _ in {1..12}; do
  certificate=$(aws acm describe-certificate --region "$region" --certificate-arn "$arn" --output json)
  if printf '%s' "$certificate" | python3 -c '
import json,sys
c=json.load(sys.stdin)["Certificate"]
domain=sys.argv[1]
expected={domain,"www."+domain}
if not expected.issubset(set(c.get("SubjectAlternativeNames",[]))): sys.exit("Certificate names do not cover apex and www")
records={ (x["ResourceRecord"]["Name"],x["ResourceRecord"]["Type"],x["ResourceRecord"]["Value"]) for x in c.get("DomainValidationOptions",[]) if x.get("ResourceRecord") }
if not records: sys.exit(1)
print("Status:",c["Status"])
for record in sorted(records): print("\t".join(record))
' "$PORTFOLIO_DOMAIN"; then exit 0; fi
  sleep 5
done
echo "Validation records not ready. Rerun with PORTFOLIO_CERT_ARN=$arn" >&2
exit 1
