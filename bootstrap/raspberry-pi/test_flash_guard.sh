#!/usr/bin/env bash
# Tests the safety checks of ./flash with stubbed lsblk and findmnt. Runs anywhere.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
stub=$(mktemp -d)
trap 'rm -rf "$stub"' EXIT

cat > "$stub/lsblk" <<'STUB'
#!/bin/sh
for a; do last=$a; done
case "$*" in
  *-dno\ NAME*) [ "$last" = /dev/disk/by-id/usb-missing ] && exit 32; [ "$last" = /dev/root-part ] && echo sda || echo "${T_NAME:-sdb}" ;;
  *-dno\ TRAN*) echo "${T_TRAN:-usb}" ;;
  *-no\ MOUNTPOINTS*) printf '%s\n' "${T_MOUNT:-}" ;;
  *-no\ PKNAME*) echo "${T_SYSTEM:-sda}" ;;
  *-dno\ SIZE,MODEL*) echo "931.5G Test NVMe" ;;
esac
STUB
printf '#!/bin/sh\necho /dev/root-part\n' > "$stub/findmnt"
chmod +x "$stub/lsblk" "$stub/findmnt"

fails=0
check() { # expectation, description, env assignments…, then -- args
  local want=$1 what=$2; shift 2
  local envs=(); while [ "$1" != -- ]; do envs+=("$1"); shift; done; shift
  if env PATH="$stub:$PATH" FLASH_CHECK_ONLY=1 "${envs[@]}" "$here/flash" "$@" >/dev/null 2>&1; then got=pass; else got=refuse; fi
  if [ "$got" = "$want" ]; then echo "ok   $what"; else echo "FAIL $what (got $got)"; fails=$((fails + 1)); fi
}

check pass   "USB disk, unmounted"            -- pi5 /dev/disk/by-id/usb-Test_NVMe
check refuse "path not by-id"                 -- pi5 /dev/sdb
check refuse "not a disk"                     -- pi5 /dev/disk/by-id/usb-missing
check refuse "not attached via USB"           T_TRAN=nvme -- pi5 /dev/disk/by-id/usb-Test_NVMe
check refuse "mounted partition"              T_MOUNT=/media/x -- pi5 /dev/disk/by-id/usb-Test_NVMe
check refuse "system disk"                    T_SYSTEM=sdb -- pi5 /dev/disk/by-id/usb-Test_NVMe

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
