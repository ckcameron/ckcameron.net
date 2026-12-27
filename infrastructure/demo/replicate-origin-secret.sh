#!/bin/sh
# Explicitly authorized AWS Secrets Manager replica operation only.
# Never fetch the secret value, print plaintext, or overwrite a different secret.
set -eu
case "$#" in 2) account=$1 primary=$2 ;; *) echo "Usage: $0 DEDICATED_ACCOUNT_ID US_WEST_2_PRIMARY_SECRET_ARN" >&2; exit 2;; esac
case "$account" in ''|*[!0-9]*) exit 2;; esac
[ "${#account}" -eq 12 ] || exit 2
case "$primary" in arn:aws:secretsmanager:us-west-2:"$account":secret:*) ;; *) echo "Expected secret ARN in the dedicated us-west-2 account." >&2; exit 2;; esac
[ "$(aws sts get-caller-identity --query Account --output text --region us-west-2)" = "$account" ] || { echo "Wrong AWS identity." >&2; exit 2; }
management="$(aws organizations describe-organization --region us-west-2 --query Organization.MasterAccountId --output text)"
[ "$account" != "$management" ] || { echo "Refusing Organizations management account." >&2; exit 2; }
name="$(aws secretsmanager describe-secret --region us-west-2 --secret-id "$primary" --query Name --output text)"
[ -n "$name" ] && [ "$name" != None ]
status() {
  aws secretsmanager describe-secret --region us-west-2 --secret-id "$primary" \
    --query "ReplicationStatus[?Region=='us-east-1'].Status | [0]" --output text
}
case "$(status)" in
  InSync|InProgress) ;;
  None|'')
    aws secretsmanager replicate-secret-to-regions --region us-west-2 --secret-id "$primary" \
      --add-replica-regions Region=us-east-1 --no-force-overwrite-replica-secret >/dev/null
    ;;
  *) echo "Existing replication failed or has unknown state; inspect it manually." >&2; exit 1 ;;
esac
for attempt in $(seq 1 30); do
  case "$(status)" in
    InSync)
      source="$(aws secretsmanager describe-secret --region us-east-1 --secret-id "$name" --query PrimaryRegion --output text)"
      [ "$source" = us-west-2 ] || { echo "Replica primary mismatch." >&2; exit 1; }
      replica="$(aws secretsmanager describe-secret --region us-east-1 --secret-id "$name" --query ARN --output text)"
      case "$replica" in arn:aws:secretsmanager:us-east-1:"$account":secret:*) ;; *) echo "Replica ARN mismatch." >&2; exit 1;; esac
      printf '%s\n' "$replica"
      exit 0 ;;
    Failed) echo "Secret replication failed; no overwrite attempted." >&2; exit 1 ;;
  esac
  sleep 3
done
echo "Replication still pending; wait for InSync and rerun this helper." >&2
exit 1
