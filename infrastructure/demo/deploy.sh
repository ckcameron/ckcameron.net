#!/bin/sh
# Explicit operator-only deployment gate: new dedicated account ONLY.
# Build artifacts with build.sh before using this script.
# Creates fresh stacks, never changes an existing deployment or shared DNS.
set -eu
case "$#" in
    3) account=$1 region=us-west-2 zip=$2 secretarn=$3 ;;
    4) account=$1 region=$2 zip=$3 secretarn=$4 ;;
    *) echo "Usage: $0 DEDICATED_ACCOUNT_ID [REGION, default us-west-2] PATH_TO_BROKER_ZIP ORIGIN_SECRET_ARN" >&2; exit 2 ;;
esac
case "$account" in ''|*[!0-9]*) exit 2;; esac
[ "${#account}" -eq 12 ] || exit 2
[ "$(aws sts get-caller-identity --query Account --output text --region "$region")" = "$account" ] || {
    echo "Selected AWS identity is not the dedicated account." >&2; exit 2; }
test -f "$zip"
zip="$(cd "$(dirname "$zip")" && pwd)/$(basename "$zip")"
cd "$(dirname "$0")"
# Reject the Organizations management account, even if accidentally supplied.
management="$(aws organizations describe-organization --region "$region" --query Organization.MasterAccountId --output text)"
[ "$account" != "$management" ] || { echo "Refusing Organizations management account." >&2; exit 2; }
case "$secretarn" in arn:aws:secretsmanager:"$region":"$account":secret:*) ;; *) echo "Origin secret must be in the dedicated account and Region." >&2; exit 2;; esac
aws secretsmanager describe-secret --region "$region" --secret-id "$secretarn" >/dev/null
umask 077
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
# Require two distinct standard available AZs before creating any stack;
# prefer three, never a Local/Wavelength Zone or unavailable AZ.
aws ec2 describe-availability-zones --region "$region" \
  --filters Name=state,Values=available Name=zone-type,Values=availability-zone \
  --query 'AvailabilityZones[].ZoneName' --output json > "$tmp/available-zones.json"
python3 - "$tmp/available-zones.json" "$tmp/selected-zones.json" <<'PYZ'
import json,pathlib,sys
source,dest=map(pathlib.Path,sys.argv[1:])
zones=sorted(set(json.loads(source.read_text())))
if len(zones)<2:
    raise SystemExit("At least two distinct available standard AZs are required; no stack created.")
selected=zones[:3]
dest.write_text(json.dumps(selected))
print("Eligible visitor-task AZs: "+", ".join(selected))
PYZ
aws cloudformation create-stack --region "$region" --stack-name ckcameron-kagi-artifacts --template-body file://artifacts.yaml >/dev/null
aws cloudformation wait stack-create-complete --region "$region" --stack-name ckcameron-kagi-artifacts
output() {
    aws cloudformation describe-stacks --region "$region" --stack-name "$1" \
        --query "Stacks[0].Outputs[?OutputKey=='$2'].OutputValue | [0]" --output text
}
bucket="$(output ckcameron-kagi-artifacts CodeBucket)"
repo="$(output ckcameron-kagi-artifacts ImageRepositoryUri)"
revision=b8fb4f80b402bfe36dc30b27957579fb7c04dc17
key="broker/$(sha256sum "$zip" | cut -d' ' -f1).zip"
aws s3 cp --region "$region" "$zip" "s3://$bucket/$key" --only-show-errors
aws ecr get-login-password --region "$region" | docker login --username AWS --password-stdin "${repo%%/*}" >/dev/null
docker tag "kagi-visitor:$revision" "$repo:$revision"
docker push "$repo:$revision"
docker logout "${repo%%/*}" >/dev/null
digest="$(aws ecr describe-images --region "$region" --repository-name "${repo#*/}" \
  --image-ids imageTag="$revision" --query 'imageDetails[0].imageDigest' --output text)"
python3 - "$bucket" "$key" "$repo@$digest" "$secretarn" "$tmp/selected-zones.json" "$tmp/parameters.json" <<'PY'
import json,pathlib,sys
bucket,key,image,secretarn,zones_file,dest=sys.argv[1:]
zones=json.loads(pathlib.Path(zones_file).read_text())
pathlib.Path(dest).write_text(json.dumps([{"ParameterKey":k,"ParameterValue":v} for k,v in
    {"CodeBucket":bucket,"CodeKey":key,"TaskImage":image,"DemoOriginSecretArn":secretarn,
     "AvailabilityZoneA":zones[0],"AvailabilityZoneB":zones[1],
     "AvailabilityZoneC":zones[2] if len(zones)>2 else ""}.items()]))
PY
aws cloudformation create-stack --region "$region" --stack-name ckcameron-kagi-demo \
  --template-body file://backend.yaml --capabilities CAPABILITY_IAM --parameters "file://$tmp/parameters.json" >/dev/null
aws cloudformation wait stack-create-complete --region "$region" --stack-name ckcameron-kagi-demo
echo "DemoApiDomainName: $(output ckcameron-kagi-demo DemoApiDomainName)"
echo "DemoApiOriginPath: $(output ckcameron-kagi-demo DemoApiOriginPath)"
echo "Backend DemoOriginSecretArn (regional primary): $secretarn"
echo "Site stack uses the us-east-1 replica ARN, not the regional primary. For Oregon, run sh infrastructure/demo/replicate-origin-secret.sh with the approved account and primary ARN from repository root."
echo "EligibleAvailabilityZones: $(output ckcameron-kagi-demo EligibleAvailabilityZones)"
echo "RegionalApiWebAclArn: $(output ckcameron-kagi-demo RegionalApiWebAclArn)"
