#!/usr/bin/env bash
# Watches a running acceptance test every 15 s and stops it (fio, stress-ng) as soon as
# a limit is hit: NVMe at 75 C (its warning threshold is 80 C), SoC at 80 C, a new
# SMART critical warning or media error, a new kernel error, under-voltage.
# Usage: acceptance-watchdog.sh <result-dir>. Writes <result-dir>/abort.txt on a stop
# and logs NVMe temperature to <result-dir>/nvme.log.
set -uo pipefail
out=$1 disk=/dev/nvme0
nvme_max=${NVME_MAX:-75} soc_max=${SOC_MAX:-80}  # overridable to test the watchdog
smart() { smartctl -j -A -H "$disk" | python3 -c 'import json,sys; d=json.load(sys.stdin)["nvme_smart_health_information_log"]; print(d["temperature"], d["media_errors"], d["critical_warning"])'; }
read -r _ media0 _ <<<"$(smart)"
dmesg0=$(dmesg --level=emerg,alert,crit,err | wc -l)
stop() {
  echo "$(date -Is) $1" > "$out/abort.txt"
  pkill -x stress-ng; pkill -x fio
  exit 1
}
sleep 5
while pgrep -x fio >/dev/null; do
  read -r t media cw <<<"$(smart)"
  soc=$(vcgencmd measure_temp | tr -dc '0-9.')
  thr=$(( $(vcgencmd get_throttled | cut -d= -f2) ))
  echo "$(date +%s) $t $soc" >> "$out/nvme.log"
  [ "$t" -ge "$nvme_max" ] && stop "NVMe temperature $t C"
  [ "$media" -gt "$media0" ] && stop "new NVMe media errors ($media0 -> $media)"
  [ "$cw" -ne 0 ] && stop "NVMe critical warning $cw"
  awk -v s="$soc" -v m="$soc_max" 'BEGIN { exit !(s >= m) }' && stop "SoC temperature $soc C"
  (( thr & 0x1 )) && stop "under-voltage"
  [ "$(dmesg --level=emerg,alert,crit,err | wc -l)" -gt "$dmesg0" ] && stop "new kernel error: $(dmesg --level=emerg,alert,crit,err | tail -1)"
  sleep 15
done
