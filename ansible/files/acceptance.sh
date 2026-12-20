#!/usr/bin/env bash
# Acceptance test of a node: random writes with checksums (fio, read back and verified
# continuously) under full CPU load (stress-ng), while recording temperature and
# throttling, and comparing SMART and the kernel log before and after. A watchdog
# (acceptance-watchdog) stops the test at once on heat, disk or kernel errors.
# Usage: acceptance.sh <seconds> <test-dir> <result-dir>. Exit 0 = passed.
set -uo pipefail
dur=$1 dir=$2 out=$3
disk=/dev/nvme0
rm -rf "$out" && mkdir -p "$dir" "$out"

smartctl -j -a "$disk" > "$out/smart-before.json"
dmesg --level=emerg,alert,crit,err > "$out/dmesg-before.txt"

stress-ng --cpu 0 --timeout "${dur}s" --quiet &
stress=$!
( while kill -0 "$stress" 2>/dev/null; do
    echo "$(date +%s) $(vcgencmd measure_temp | tr -dc '0-9.') $(vcgencmd get_throttled | cut -d= -f2)"
    sleep 30
  done ) > "$out/health.log" &

acceptance-watchdog "$out" &
watchdog=$!

# Write rate capped at 10 MB/s to spare the disk (about 36 GB per hour)
fio --name=verify --directory="$dir" --size=8G --rw=randwrite --bsrange=4k-1m \
  --ioengine=libaio --direct=1 --iodepth=16 --verify=crc32c --verify_backlog=1024 \
  --verify_fatal=1 --time_based --runtime="$dur" --rate=,10m \
  --output-format=json --output="$out/fio.json"
fio_rc=$?
wait "$stress"
wait "$watchdog"
rm -rf "$dir"

smartctl -j -a "$disk" > "$out/smart-after.json"
dmesg --level=emerg,alert,crit,err > "$out/dmesg-after.txt"

python3 - "$out" "$fio_rc" <<'PY'
import json, sys, pathlib
out, fio_rc = pathlib.Path(sys.argv[1]), int(sys.argv[2])
fio = json.loads((out / "fio.json").read_text())["jobs"][0]
before = json.loads((out / "smart-before.json").read_text())["nvme_smart_health_information_log"]
after = json.loads((out / "smart-after.json").read_text())["nvme_smart_health_information_log"]
new_kernel_errors = len((out / "dmesg-after.txt").read_text().splitlines()) - len((out / "dmesg-before.txt").read_text().splitlines())
health = [l.split() for l in (out / "health.log").read_text().splitlines() if len(l.split()) == 3]
temps = [float(t) for _, t, _ in health]
throttled = int(health[-1][2], 16) if health else 0
nvme_temps = [int(l.split()[1]) for l in (out / "nvme.log").read_text().splitlines()] if (out / "nvme.log").exists() else []
abort = (out / "abort.txt").read_text().strip() if (out / "abort.txt").exists() else ""
written_gb = after["data_units_written"] * 512000 / 1e9 - before["data_units_written"] * 512000 / 1e9
checks = {
    "watchdog did not stop the test" + (f" ({abort})" if abort else ""): not abort,
    "fio finished without error": fio_rc == 0 and fio["error"] == 0,
    "no new SMART media errors": after["media_errors"] == before["media_errors"],
    "no SMART critical warning": after["critical_warning"] == 0,
    "no new kernel errors": new_kernel_errors <= 0,
    "never under-voltage": not throttled & 0x10001,
}
print(f"written {written_gb:.1f} GB, verified {fio['read']['io_bytes'] / 1e9:.1f} GB, "
      f"SoC max {max(temps, default=0):.1f} C, NVMe max {max(nvme_temps, default=0)} C, throttled flags {throttled:#x} "
      f"({'temperature limit reached' if throttled & 0xA000A else 'no thermal throttling'})")
for name, ok in checks.items():
    print(("ok   " if ok else "FAIL ") + name)
sys.exit(0 if all(checks.values()) else 1)
PY
