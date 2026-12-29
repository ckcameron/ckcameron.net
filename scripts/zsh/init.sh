#!/bin/busybox sh
# PID1 in the guest ONLY.
set -e
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sysfs /sys
/bin/busybox mount -t devtmpfs devtmpfs /dev
/bin/busybox hostname portfolio
export HOME=/home/ckguest USER=ckguest LOGNAME=ckguest TERM=xterm-256color PATH=/bin:/usr/bin ZDOTDIR=/home/ckguest
cd "$HOME"
ulimit -u 32
ulimit -f 8192
ulimit -n 128
set +e
/bin/busybox setsid -c /bin/busybox su -s /bin/zsh ckguest
printf '\nPORTFOLIO_ZSH_EXIT\n'
/bin/busybox poweroff -f
