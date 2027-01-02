#!/bin/busybox sh
# PID1 in the guest ONLY.
set -e
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sysfs /sys
/bin/busybox mount -t devtmpfs devtmpfs /dev
/bin/busybox hostname portfolio
# Browser-local time metadata only; no external service or network request.
visitor_zone=none
visitor_offset=0
visitor_language=en
for arg in $(/bin/busybox cat /proc/cmdline); do
  case "$arg" in
    portfolio.tz=*) visitor_zone=${arg#portfolio.tz=};;
    portfolio.tzoffset=*) visitor_offset=${arg#portfolio.tzoffset=};;
    portfolio.language=*) visitor_language=${arg#portfolio.language=};;
  esac
done
case "$visitor_zone" in ''|/*|*..*|*[!A-Za-z0-9_+/-]*) visitor_zone=none;; esac
if [ -f "/usr/share/zoneinfo/$visitor_zone" ]; then
  TZ=$visitor_zone
else
  case "$visitor_offset" in -*) sign=-; minutes=${visitor_offset#-};; *) sign=+; minutes=$visitor_offset;; esac
  case "$minutes" in ''|*[!0-9]*) minutes=0; sign=+;; esac
  if [ "${#minutes}" -gt 3 ] || [ "$minutes" -gt 840 ]; then minutes=0; sign=+; fi
  # POSIX TZ offsets and JS getTimezoneOffset both describe minutes west of UTC.
  TZ=$(/bin/busybox printf 'LOC%s%02d:%02d' "$sign" "$((minutes / 60))" "$((minutes % 60))")
fi
export TZ
# Language is a fixed public-content choice, not host locale or visitor input.
case "$visitor_language" in en|de|ja|es) ;; *) visitor_language=en;; esac
/bin/busybox printf '%s\n' "$visitor_language" > /run/portfolio-language
/bin/busybox printf '%s\n' "$TZ" > /run/portfolio-timezone
export HOME=/home/ckguest USER=ckguest LOGNAME=ckguest TERM=xterm-256color PATH=/bin:/usr/bin ZDOTDIR=/home/ckguest
# A separate serial pipe carries only bounded, approved Kagi requests.
# There is no NIC or host socket; the HTTP facade binds a guest-local Unix socket.
if [ -c /dev/ttyS1 ] && [ -x /usr/bin/curl ]; then
  /bin/busybox mkdir -p /run/kagi
  /bin/busybox chown 1000:1000 /run/kagi /dev/ttyS1
  /bin/busybox chmod 0700 /run/kagi
  /bin/busybox chmod 0600 /dev/ttyS1
  /bin/busybox su -s /bin/sh ckguest -c 'exec /usr/bin/python3 /opt/kagi/curl-bridge.py' </dev/null >/dev/null 2>&1 &
fi
cd "$HOME"
ulimit -u 32
ulimit -f 8192
ulimit -n 128
set +e
/bin/busybox setsid -c /bin/busybox su -s /bin/zsh ckguest
printf '\nPORTFOLIO_ZSH_EXIT\n'
/bin/busybox poweroff -f
