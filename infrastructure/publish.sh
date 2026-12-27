#!/usr/bin/env bash
set -euo pipefail
: "${PORTFOLIO_ACCOUNT_ID:?Set this to the account ID of the dedicated governed portfolio workload account}"
: "${PORTFOLIO_MANAGEMENT_ACCOUNT_ID:?Specify your separate Organizations management account ID (use standalone only for an independent account)}"
stack="${PORTFOLIO_STACK:-ckcameron-portfolio-preview}"
region=us-east-1
primary_region=us-west-2
actual=$(aws sts get-caller-identity --query Account --output text)
[[ "$actual" == "$PORTFOLIO_ACCOUNT_ID" ]] || { echo "Refusing to publish to the wrong AWS account." >&2; exit 1; }
[[ "$actual" != "${PORTFOLIO_MANAGEMENT_ACCOUNT_ID:-}" ]] || { echo "Refusing to publish in the management account." >&2; exit 1; }
cd "$(dirname "$0")/.."
# Release only with exact, complete corresponding source.
python3 scripts/verify_zsh_release.py
python3 scripts/build_site.py
python3 scripts/package_deployment.py
python3 -m unittest discover -s tests
bucket=$(aws cloudformation describe-stacks --region "$region" --stack-name "$stack" --query "Stacks[0].Outputs[?OutputKey=='ContentBucket'].OutputValue | [0]" --output text)
id=$(aws cloudformation describe-stacks --region "$region" --stack-name "$stack" --query "Stacks[0].Outputs[?OutputKey=='CloudFrontId'].OutputValue | [0]" --output text)
[[ -n "$bucket" && "$bucket" != "None" && -n "$id" && "$id" != "None" ]] || { echo 'Deploy and verify the isolated stack first.' >&2; exit 1; }
# No --delete; versioned content is retained and only the generated site/ tree is copied.
aws s3 sync site/ "s3://$bucket/" --region "$primary_region" --storage-class STANDARD --cache-control "public,max-age=300" --no-progress
# Do not invalidate cached old release until all new object versions are available in the replica.
PORTFOLIO_STACK="$stack" infrastructure/verify-replica.sh
aws cloudfront create-invalidation --distribution-id "$id" --paths '/*'
