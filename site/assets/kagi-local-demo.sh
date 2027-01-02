#!/bin/sh
# CK Cameron Media, LLC — all rights reserved for this launcher.
# Fetches the separate Kagi repository under its own upstream license.
set -eu
umask 077

revision=be0a412b4f8c5b033594da42cd8551f1e248b2cc
repo=https://github.com/ckcameron/kagi-object-store.git
root=${XDG_DATA_HOME:-"$HOME/.local/share"}/kagi-demo-v0.0.2
source_dir="$root/source"
state="$root/state"
action=${1:-up}
case "$action" in
  up|status|smoke|down) ;;
  help|-h|--help)
    printf '%s\n' 'Usage: sh kagi-local-demo.sh [up|status|smoke|down]' \
      'Requires Python 3.9+, git, curl with AWS SigV4, local Docker Compose v2 or native Podman.' \
      'Builds the CPU-only portable release; seven test containers, local loopback ports.' \
      'The first build downloads dependencies and may take time, disk and memory.' \
      'Run down to destroy only this demo and its objects.'
    exit 0;;
  *) echo 'Unknown action; use --help.' >&2; exit 2;;
esac
[ "$#" -le 1 ] || { echo 'Only one action is accepted.' >&2; exit 2; }
[ "$(id -u)" -ne 0 ] || { echo 'Run as your normal local user, not root or sudo.' >&2; exit 2; }
for tool in git python3 curl; do
  command -v "$tool" >/dev/null || { printf 'Missing prerequisite: %s\n' "$tool" >&2; exit 2; }
done
python3 -c 'import sys; raise SystemExit(sys.version_info < (3, 9))' || { echo 'Python 3.9+ required.' >&2; exit 2; }
if ! command -v docker >/dev/null && ! command -v podman >/dev/null; then
  echo 'Install a local Docker Engine with Compose v2 or native Podman first.' >&2; exit 2
fi
[ ! -L "$root" ] && [ ! -L "$source_dir" ] && [ ! -L "$state" ] || { echo 'Refusing symlinked demo paths.' >&2; exit 2; }
if [ ! -d "$source_dir" ]; then
  [ "$action" = up ] || { echo 'Use up first to create the pinned local demo.' >&2; exit 2; }
  printf '\033[36m[1/3]\033[0m Fetching Kagi v0.0.2 (%s) from GitHub…\n' "$revision"
  mkdir -p "$root"
  # Fetch exactly the reviewed commit; never follow a mutable branch or run
  # curl-to-shell. No global Git configuration or existing repo is changed.
  # Stage privately on the same filesystem. An interrupted or failed fetch
  # must not leave a directory that subsequent starts mistake for a checkout.
  staging=$(mktemp -d "$root/.source.XXXXXXXX")
  trap 'rm -rf -- "$staging"' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap 'exit 129' HUP
  git -C "$staging" init -q
  git -C "$staging" fetch --depth=1 "$repo" "$revision"
  [ "$(git -C "$staging" rev-parse FETCH_HEAD)" = "$revision" ] || { echo 'Source revision mismatch.' >&2; exit 1; }
  git -C "$staging" -c core.hooksPath=/dev/null checkout -q --detach "$revision"
  [ "$(git -C "$staging" rev-parse HEAD)" = "$revision" ] || { echo 'Source revision mismatch.' >&2; exit 1; }
  # A rename publishes a complete checkout, rather than merging it into a
  # directory created by another invocation. Never replace an existing repo.
  python3 - "$staging" "$source_dir" <<'PYTHON'
import os
import sys

staging, destination = sys.argv[1:]
if os.path.lexists(destination):
    raise SystemExit("Another checkout exists; rerun the launcher.")
try:
    os.rename(staging, destination)
except OSError as error:
    raise SystemExit(f"Could not publish the checkout: {error}") from error
PYTHON
  trap - EXIT INT TERM HUP
fi
[ "$(git -C "$source_dir" rev-parse HEAD 2>/dev/null)" = "$revision" ] || {
  echo 'Refusing an incomplete or unexpected source revision. Move the source directory aside and retry up.' >&2
  exit 1
}
[ -z "$(git -C "$source_dir" status --porcelain --untracked-files=no)" ] || { echo 'Refusing modified tracked source.' >&2; exit 1; }
if [ "$action" = up ]; then
  printf '\033[36m[2/3]\033[0m Building the portable CPU image and creating the disposable local cluster…\n'
  printf '%s\n' 'The first build needs Internet access and adequate disk and memory. No AWS resources are created.'
  python3 "$source_dir/scripts/kagi-demo" --state-dir "$state" --build-profile portable up
  printf '\033[32m[3/3]\033[0m Ready. Use the printed localhost console links and generated credentials.\n'
  printf '%s\n' 'Run this launcher with status, smoke or down; down removes the demo objects.'
else
  # Upstream owns the state marker, selected engine, resource labels, and
  # cleanup: never prune or stop any unrelated workloads.
  exec python3 "$source_dir/scripts/kagi-demo" --state-dir "$state" "$action"
fi
