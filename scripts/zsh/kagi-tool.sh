#!/bin/sh
# Native offline visitor CLI. The browser still validates and confirms every
# remote operation, and the broker's lease and limits are unchanged.
set -eu
tool=${0##*/}
usage() {
    /bin/cat <<'EOF'
Kagi visitor toolkit
  kagi-demo up | status | down | health | nodes
  kagi-put demo/key 'text' | kagi-get demo/key | kagi-delete demo/key
  kagi-scrub demo/key | kagi-repair demo/key | kagi-smoke
  kagi-import demo/key HTTPS_URL | kagi-download demo/key
  kagi-status | kagi-session | kagi-health | kagi-nodes
  kagi-sample list | kagi-sample put sample-1024.txt [demo/key]
  kagi-tools upstream | kagi-tools source kagi-config
Native curl: curl --unix-socket $KAGI_SOCKET $KAGI_URL/v1/raft/status
Use man kagi-tools or man kagi-curl. Full upstream host/build tools are source/manuals in
this offline 32-bit VM, not compiled or unrestricted remote executables.
EOF
}
case "$tool" in
    kagi-tools)
        case "${1:-help}" in
            help|-h|--help) [ "$#" -le 1 ] || exit 2; usage;;
            upstream) [ "$#" -eq 1 ] || exit 2; /bin/cat /opt/kagi/UPSTREAM-TOOLS.txt;;
            source)
                [ "$#" -eq 2 ] || exit 2
                case "$2" in ''|*[!a-zA-Z0-9._-]*) exit 2;; esac
                /bin/awk -v tool="$2" '$1 == tool {print $3; found=1} END {exit !found}' /opt/kagi/upstream-tools.tsv;;
            *) usage >&2; exit 2;;
        esac
        exit;;
    kagi-sample)
        case "${1:-list}" in
            list) [ "$#" -le 1 ] || exit 2; /bin/cat /opt/kagi/SAMPLES.txt; exit;;
            put)
                [ "$#" -ge 2 ] && [ "$#" -le 3 ] || exit 2
                case "$2" in
                    sample-64.txt|sample-256.txt|sample-512.txt|sample-1024.txt|sample-2048.txt) sample=$2;;
                    *) printf '%s\n' 'Choose a shipped sample from kagi-sample list.' >&2; exit 2;;
                esac
                # Import the published identical bytes, not guest-local edits.
                set -- "${3:-demo/$sample}" "https://www.ckcameron.net/assets/kagi-samples/$sample"; action=import;;
            *) printf '%s\n' 'Usage: kagi-sample list | put SAMPLE [demo/key]' >&2; exit 2;;
        esac;;
    kagi-put|kagi-get|kagi-delete|kagi-scrub|kagi-repair|kagi-import|kagi-download|kagi-status|kagi-session|kagi-health|kagi-nodes|kagi-smoke)
        action=${tool#kagi-};;
    *) usage >&2; exit 2;;
esac
case "${1-}" in --help|-h) usage; exit;; esac
case "$action:$#" in
    status:0|session:0|health:0|nodes:0|smoke:0|get:1|delete:1|scrub:1|repair:1|download:1|put:2|import:2) ;;
    *) usage >&2; exit 2;;
esac
if [ "$#" -ge 1 ]; then
    case "$1" in demo/*) key=${1#demo/};; *) key='';; esac
    case "$key" in ''|[!a-zA-Z0-9]*|*[!a-zA-Z0-9._-]*) printf '%s\n' 'Invalid demo/key.' >&2; exit 2;; esac
    [ "${#key}" -le 64 ] || exit 2
fi
if [ "$action" = put ]; then
    n=$(printf %s "$2" | /bin/wc -c)
    [ "$n" -gt 0 ] && [ "$n" -le 400 ] || { printf '%s\n' 'Use 1–400 bytes inline or kagi-sample/kagi-import.' >&2; exit 2; }
fi
payload=$(printf '%s\0' kagi live "$action" "$@" | /bin/base64 | /bin/tr -d '\n')
[ "${#payload}" -le 680 ] || exit 2
printf '\nPORTFOLIO_BRIDGE %s\n' "$payload"
