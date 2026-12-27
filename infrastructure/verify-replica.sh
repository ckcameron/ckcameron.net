#!/usr/bin/env bash
# A read-only release gate: every published local object must be present and current in both regions.
set -euo pipefail
: "${PORTFOLIO_ACCOUNT_ID:?Set isolated workload account ID}"
: "${PORTFOLIO_MANAGEMENT_ACCOUNT_ID:?Set management account ID or standalone}"
account=$(aws sts get-caller-identity --query Account --output text)
[[ "$account" == "$PORTFOLIO_ACCOUNT_ID" && "$account" != "$PORTFOLIO_MANAGEMENT_ACCOUNT_ID" ]] || { echo "Wrong account" >&2; exit 1; }
stack="${PORTFOLIO_STACK:-ckcameron-portfolio-preview}"
cd "$(dirname "$0")/.."
out() { aws cloudformation describe-stacks --region us-east-1 --stack-name "$stack" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text; }
if [[ -n "${PORTFOLIO_PRIMARY_BUCKET:-}" || -n "${PORTFOLIO_REPLICA_BUCKET:-}" ]]; then
  src="${PORTFOLIO_PRIMARY_BUCKET:?Set both explicit buckets}"; dst="${PORTFOLIO_REPLICA_BUCKET:?Set both explicit buckets}"
else
  src=$(out ContentBucket); dst=$(out BackupContentBucket)
fi
[[ -n "$src" && "$src" != None && -n "$dst" && "$dst" != None ]] || exit 1
# No assumed fixed replication SLA; poll for a bounded duration, fail closed.
python3 - "$src" "$dst" <<'PY'
import concurrent.futures, hashlib, json, os, pathlib, subprocess, sys, time
source, dest=sys.argv[1:]
files=[(p.relative_to('site').as_posix(),p.stat().st_size,hashlib.md5(p.read_bytes(),usedforsecurity=False).hexdigest()) for p in pathlib.Path('site').rglob('*') if p.is_file()]
def head(bucket, region, key):
    r=subprocess.run(['aws','s3api','head-object','--bucket',bucket,'--region',region,'--key',key,'--output','json'],capture_output=True,text=True)
    return json.loads(r.stdout) if r.returncode==0 else {}
def check(file):
    key,size,digest=file
    a=head(source,'us-west-2',key); b=head(dest,'us-east-2',key)
    # All portfolio objects fit single-part uploads. SSE-S3 ETag is the MD5 for this upload path; reject any mismatch.
    return (key, a.get('ContentLength')==b.get('ContentLength')==size and a.get('ETag','').strip('"')==b.get('ETag','').strip('"')==digest and a.get('ReplicationStatus') in ('COMPLETE','COMPLETED') and b.get('ReplicationStatus')=='REPLICA')
deadline=time.monotonic()+900
pending=files
while pending and time.monotonic()<deadline:
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results=dict(pool.map(check,pending))
    pending=[f for f in pending if not results[f[0]]]
    print(f"Replica ready: {len(files)-len(pending)}/{len(files)}",flush=True)
    if pending: time.sleep(15)
if pending: sys.exit("Replication incomplete; do not change DNS or invalidate. Re-run verify-replica.sh when ready: "+", ".join(x[0] for x in pending[:8]))
PY
