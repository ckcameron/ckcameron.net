#!/bin/sh
# Warm the guest-local, unprivileged transport only when the visitor explores
# Kagi. Nothing here starts a remote session.
set -eu
[ -d /run/kagi ] && [ -c /dev/ttyS1 ] || exit 1
[ -S /run/kagi/demo.sock ] && exit 0
# The directory acts as a single-process lock; a failed server releases it.
if /bin/mkdir /run/kagi/starting 2>/dev/null; then
    (
        trap '/bin/rm -f /run/kagi/demo.sock; /bin/rmdir /run/kagi/starting' EXIT
        /usr/bin/python3 -S /opt/kagi/curl-bridge.py
    ) </dev/null >/run/kagi/service.log 2>&1 &
fi
