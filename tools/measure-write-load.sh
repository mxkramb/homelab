#!/usr/bin/env bash
# Measures the write load on a host via SSH without installing or writing anything there.
# All data goes back to the local machine via stdout.
#
# Usage: tools/measure-write-load.sh <ssh-host> <minutes> > raw/write-load.txt
#
# Per minute: /proc/diskstats, one vmstat line and the write I/Os per cgroup
# (Docker containers, journald, rsyslog ...). Without the memory controller in cgroup v2
# the byte counters per cgroup are 0, so only write operations (wios) are counted there.
set -euo pipefail

host=${1:?ssh host missing}
minutes=${2:-360}

exec ssh -o BatchMode=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=6 "$host" "bash -s" <<EOF 2> >(grep -v -e WARNING -e 'store now' -e 'may need' >&2)
echo "#CONTAINERS"
docker ps --no-trunc --format '{{.ID}} {{.Names}}'
for i in \$(seq $minutes); do
  echo "#SAMPLE \$(date +%s)"
  grep -E ' (sda|sdb) ' /proc/diskstats
  echo "#VMSTAT \$(vmstat 1 2 | tail -1)"
  for f in /sys/fs/cgroup/system.slice/*/io.stat; do
    w=\$(awk '/^8:0 /{for(i=2;i<=NF;i++) if(\$i ~ /^wios=/){sub("wios=","",\$i); print \$i}}' "\$f")
    [ -n "\$w" ] && [ "\$w" != 0 ] && echo "#CG \$(basename \$(dirname \$f)) \$w"
  done
  sleep 59
done
EOF
