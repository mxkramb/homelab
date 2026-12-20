#!/usr/bin/env bash
# Tests the partition sizing of write-disk.sh for several disk sizes. Runs anywhere.
set -euo pipefail
w="$(cd "$(dirname "$0")" && pwd)/write-disk.sh"
fails=0
check() { # disk bytes, expected output ("refuse" for too small)
  local got
  got=$("$w" --plan "$1" 50 64 384 2>/dev/null) || got=refuse
  if [ "$got" = "$2" ]; then echo "ok   $1 bytes: $got"; else echo "FAIL $1 bytes: got '$got', want '$2'"; fails=$((fails + 1)); fi
}
check 128035676160  "system 64 GiB, scratch 54 GiB"     # 128 GB: minimum applies
check 256060514304  "system 119 GiB, scratch 118 GiB"   # 256 GB: half
check 1000204886016 "system 384 GiB, scratch 546 GiB"   # 1 TB: maximum applies
check 2000398934016 "system 384 GiB, scratch 1478 GiB"  # 2 TB
check 64023257088   refuse                              # 64 GB: scratch would be too small
[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
