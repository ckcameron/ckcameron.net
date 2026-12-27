#!/bin/sh
# Local artifact build only. Does not create AWS resources or push any image.
set -eu
revision=b8fb4f80b402bfe36dc30b27957579fb7c04dc17
if [ "$#" -ne 1 ]; then echo "Usage: $0 /new/output/directory" >&2; exit 2; fi
output=$1
mkdir -p "$output"
output="$(cd "$output" && pwd)"
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
echo "Fetching pinned Kagi source revision $revision into a temporary checkout..."
git init -q "$tmp/kagi"
git -C "$tmp/kagi" remote add origin https://github.com/ckcameron/kagi-object-store.git
git -C "$tmp/kagi" fetch --depth 1 origin "$revision"
git -C "$tmp/kagi" checkout --detach FETCH_HEAD
test "$(git -C "$tmp/kagi" rev-parse HEAD)" = "$revision"
# Debian Bookworm LTS receives patched expat/util-linux security releases
# for the identified Trixie findings. Recompile Kagi on the same older
# libc baseline (do not copy a newer Trixie binary into an older runtime).
# This reproducible, portfolio-only Dockerfile adaptation does not alter
# pinned upstream Rust source, Cargo.lock, feature set, topology or API.
upstream_dockerfile="$tmp/kagi/deploy/demo/Dockerfile"
bookworm_dockerfile="$tmp/kagi/deploy/demo/portfolio-bookworm.Dockerfile"
grep -q 'rust:1-trixie' "$upstream_dockerfile"
grep -q 'debian:trixie-slim' "$upstream_dockerfile"
sed -e 's|rust:1-trixie|rust:1-bookworm@sha256:ee8a3230f0354f37138a93947f3e75893448215e160623e125340aa2da114b1d|g' \
    -e 's|debian:trixie-slim|debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c|g' \
    "$upstream_dockerfile" > "$bookworm_dockerfile"
echo "Building the real portable Kagi release on Debian Bookworm LTS (same CPU features; no GPU SDKs)..."
docker build --platform linux/amd64 --build-arg KAGI_BUILD_PROFILE=portable \
  -f "$bookworm_dockerfile" -t "kagi-visitor-base:$revision" "$tmp/kagi"
mkdir "$tmp/context"
cp Dockerfile protocol.py broker.py runtime.py worker.py https_import.py python-wheels.lock sdk-smoke.py "$tmp/context/"
cp "$tmp/kagi/scripts/kagi-demo" "$tmp/context/upstream-kagi-demo"
cp "$tmp/kagi/deploy/demo/topology.json" "$tmp/context/"
echo "Building the visitor worker and generating a validated seven-node placement plan once..."
docker build --platform linux/amd64 --build-arg "KAGI_RUNTIME=kagi-visitor-base:$revision" \
  -t "kagi-visitor:$revision" "$tmp/context"
# Real seven-process smoke test, offline: no AWS credentials, socket mounts or network.
echo "Running real seven-process smoke test with no network or AWS credentials..."
docker run --rm --network none --cpus 2 --memory 4g --pids-limit 256 \
   "kagi-visitor:$revision" --local-smoke
echo "Packaging the broker code; no AWS deployment will occur..."
python3 - "$output" <<'PY'
import hashlib, pathlib, sys, zipfile
p=pathlib.Path(sys.argv[1])
with zipfile.ZipFile(p/'broker.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in ('broker.py','protocol.py'):
        z.write(f,f)
print('broker.zip SHA256:',hashlib.sha256((p/'broker.zip').read_bytes()).hexdigest())
PY
echo "Locally smoke-tested image: kagi-visitor:$revision"
echo "No AWS resources created. Deploy only in the dedicated approved account."
