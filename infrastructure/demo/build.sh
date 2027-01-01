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
child=''
cleanup() {
    if [ -n "$child" ]; then kill "$child" 2>/dev/null || :; wait "$child" 2>/dev/null || :; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' HUP TERM
step=0
color='' reset=''
if [ -t 2 ] && [ -z "${NO_COLOR:-}" ] && [ "${TERM:-dumb}" != dumb ]; then
    color="$(printf '\033[1;36m')"; reset="$(printf '\033[0m')"
fi
stage() {
    step=$((step+1))
    printf '%s[%s/5]%s %s\n' "$color" "$step" "$reset" "$*" >&2
}
# TTY-only spinner; preserve actual command status and keep BuildKit output live.
quiet_wait() {
    if [ -z "$color" ]; then "$@"; return; fi
    "$@" >"$tmp/progress.log" 2>&1 &
    child=$!
    while kill -0 "$child" 2>/dev/null; do
        for glyph in '|' '/' '-' '\'; do
            printf '\r%s%s%s Working…' "$color" "$glyph" "$reset" >&2
            sleep .2
            kill -0 "$child" 2>/dev/null || break
        done
    done
    status=0
    wait "$child" || status=$?
    child=''
    printf '\r                      \r' >&2
    cat "$tmp/progress.log"
    return "$status"
}
stage "Fetch and verify pinned Kagi source $revision"
git init -q "$tmp/kagi"
git -C "$tmp/kagi" remote add origin https://github.com/ckcameron/kagi-object-store.git
quiet_wait git -C "$tmp/kagi" fetch --depth 1 origin "$revision"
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
stage "Build real portable Kagi release (Bookworm LTS; CPU-only, no GPU SDKs)"
docker build --platform linux/amd64 --build-arg KAGI_BUILD_PROFILE=portable \
  -f "$bookworm_dockerfile" -t "kagi-visitor-base:$revision" "$tmp/kagi"
mkdir "$tmp/context"
cp Dockerfile protocol.py broker.py runtime.py worker.py https_import.py console_view.py admin_gateway.py python-wheels.lock sdk-smoke.py "$tmp/context/"
cp "$tmp/kagi/scripts/kagi-demo" "$tmp/context/upstream-kagi-demo"
cp "$tmp/kagi/deploy/demo/topology.json" "$tmp/context/"
stage "Build visitor worker and generate validated seven-node placement plan"
docker build --platform linux/amd64 --build-arg "KAGI_RUNTIME=kagi-visitor-base:$revision" \
  -t "kagi-visitor:$revision" "$tmp/context"
# Real seven-process smoke test, offline: no AWS credentials, socket mounts or network.
stage "Run real seven-process smoke: quorum, PUT, GET, download, DELETE/404; network disabled"
docker run --rm --network none --cpus 2 --memory 4g --pids-limit 256 \
   "kagi-visitor:$revision" --local-smoke
stage "Package broker and record local build provenance (no AWS deployment)"
image_id="$(docker image inspect --format '{{.Id}}' "kagi-visitor:$revision")"
python3 - "$output" "$revision" "$image_id" <<'PY'
import datetime, hashlib, json, pathlib, re, sys, zipfile
p=pathlib.Path(sys.argv[1])
with zipfile.ZipFile(p/'broker.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in ('broker.py','protocol.py'):
        z.write(f,f)
sha=hashlib.sha256((p/'broker.zip').read_bytes()).hexdigest()
print('broker.zip SHA256:',sha)
assert re.fullmatch(r"sha256:[a-f0-9]{64}",sys.argv[3])
(p/'local-provenance.json').write_text(json.dumps({
    "sourceRevision":sys.argv[2], "localImageId":sys.argv[3],
    "brokerSha256":sha, "nativeSmoke":"passed",
    "builtAt":datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "registryDigest":None, "registryScan":None,
},indent=2)+"\n")
PY
echo "Locally smoke-tested image: kagi-visitor:$revision"
echo "No AWS resources created. Deploy only in the dedicated approved account."
