#!/usr/bin/env bash
# Static-only release from a validated artifact. No infrastructure changes, deletions,
# guest provisioning, or writes to licensed/owner-supplied assets.
set -euo pipefail
cd "$(dirname "$0")/.."
account=995122970269
primary=ckcameron-portfolio-995122970269-us-west-2
replica=ckcameron-portfolio-995122970269-us-east-2
distribution=E31FG4P414IUMA
[[ "$(aws sts get-caller-identity --query Account --output text)" == "$account" ]]
archive=downloads/portfolio-zsh-corresponding-source.tar
# Check existing source in both regions; hash the primary bytes before release.
# The source archive remains independently owned and is never copied back to S3.
mkdir -p site/downloads
trap 'rm -f "site/$archive"' EXIT
aws s3api get-object --bucket "$primary" --key "$archive" "site/$archive" --region us-west-2 >/dev/null
python3 scripts/verify_zsh_release.py
python3 - "$primary" "$replica" "$archive" <<'PY'
import json, subprocess, sys
primary, replica, key = sys.argv[1:]
def head(bucket, region):
    return json.loads(subprocess.check_output(['aws','s3api','head-object','--bucket',bucket,'--key',key,'--region',region]))
a, b = head(primary,'us-west-2'), head(replica,'us-east-2')
assert a['ContentLength'] == b['ContentLength'] and a['ETag'] == b['ETag']
assert a['ReplicationStatus'] in ('COMPLETE','COMPLETED') and b['ReplicationStatus'] == 'REPLICA'
PY
rm -f "site/$archive"
python3 - <<'PY'
from pathlib import Path
root=Path('site')
for p in root.rglob('*'):
    if p.is_symlink(): raise SystemExit('Unexpected symlink: '+str(p))
    if not p.is_file(): continue
    rel=p.relative_to(root)
    allowed=(len(rel.parts)==1 and p.suffix=='.html') or (
        rel.parts[0]=='assets' and rel.parts[:2] not in [('assets','cats'),('assets','media')]) or (
        rel.as_posix()=='downloads/portfolio-deployment.zip')
    if not allowed: raise SystemExit('Unexpected static release file: '+str(rel))
PY
# No --delete; protected categories excluded defensively even though absent.
aws s3 sync site/ "s3://$primary/" --region us-west-2 --storage-class STANDARD --cache-control "public,max-age=300" --no-progress --no-follow-symlinks \
  --exclude 'assets/cats/*' --exclude 'assets/media/*' --exclude "$archive"
PORTFOLIO_ACCOUNT_ID="$account" PORTFOLIO_MANAGEMENT_ACCOUNT_ID=standalone \
  PORTFOLIO_PRIMARY_BUCKET="$primary" PORTFOLIO_REPLICA_BUCKET="$replica" infrastructure/verify-replica.sh
id=$(aws cloudfront create-invalidation --distribution-id "$distribution" --paths '/*' --query Invalidation.Id --output text)
aws cloudfront wait invalidation-completed --distribution-id "$distribution" --id "$id"
for host in ckcameron.net www.ckcameron.net; do
  curl --fail --silent --show-error --max-time 20 "https://$host/" | grep -F 'CK Cameron' >/dev/null
  curl --fail --silent --show-error --max-time 20 "https://$host/terminal.html" | grep -F 'portfolio-terminal' >/dev/null
done
