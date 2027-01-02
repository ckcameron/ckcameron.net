#!/bin/sh
# Fixed-action native wrapper. The browser bridge still owns all authorization,
# session confirmation, network capability and actual remote cluster lifecycle.
set -eu
case "${1:-up}" in
  up|start) action=start ;;
  status) action=status ;;
  down|stop) action=stop ;;
  health) action=health ;;
  nodes) action=nodes ;;
  help|-h|--help) exec man kagi-demo ;;
  *) printf '%s\n' 'Usage: kagi-demo [up|status|down|health|nodes|help]' >&2; exit 2 ;;
esac
[ "$#" -le 1 ] || { printf '%s\n' 'kagi-demo: extra arguments are not accepted' >&2; exit 2; }
if [ "$action" = start ] && [ -x /opt/kagi/bin/kagi-curl-start ]; then /opt/kagi/bin/kagi-curl-start || :; fi
payload=$(printf '%s\0' kagi live "$action" | /bin/base64 | /bin/tr -d '\n')
printf '\nPORTFOLIO_BRIDGE %s\n' "$payload"
