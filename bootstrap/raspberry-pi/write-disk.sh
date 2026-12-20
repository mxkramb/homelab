#!/usr/bin/env bash
# Writes a Raspberry Pi OS image to a disk or an image file and lays out the disk.
# Runs in the tool container, called by flash.yml. Needs no root and no loop devices:
# partitions via sfdisk, file systems via offsets, the FAT partition via mtools.
#
# Usage: write-disk.sh <image.img.xz> <target> <boot-files-dir> <percent> <min-gib> <max-gib>
#        write-disk.sh --plan <disk-bytes> <percent> <min-gib> <max-gib>   (print the layout only)
#   target: block device (passed in with --device) or an existing image file
#   boot-files-dir: user-data, network-config, meta-data, config.txt.append
#
# Layout: p1 boot (FAT, from the image), p2 system (ext4), p3 scratch (ext4, label
# "scratch", rest of the disk). The system partition gets <percent> of the disk, at
# least <min-gib> and at most <max-gib>, so any disk size works; scratch needs 16 GiB.
# " resize" is removed from cmdline.txt, so the initramfs does not grow p2 over p3.
set -euo pipefail

scratch_min_gib=16

system_gib() { # disk size in sectors, percent, min, max -> size of the system partition in GiB
  local gib=$(( $1 / 2097152 )) want
  want=$(( gib * $2 / 100 ))
  [ "$want" -ge "$3" ] || want=$3
  [ "$want" -le "$4" ] || want=$4
  if [ $(( gib - want - 1 )) -lt "$scratch_min_gib" ]; then
    echo "Disk too small: $gib GiB leaves less than $scratch_min_gib GiB scratch next to a $want GiB system partition" >&2
    return 1
  fi
  echo "$want"
}

if [ "${1:-}" = --plan ]; then
  sys=$(system_gib $(( $2 / 512 )) "$3" "$4" "$5")
  echo "system $sys GiB, scratch $(( $2 / 1073741824 - sys - 1 )) GiB"
  exit 0
fi

img=$1 target=$2 files=$3

sectors() { # size of the target in 512-byte sectors
  if [ -b "$1" ]; then blockdev --getsz "$1"; else echo $(( $(stat -c %s "$1") / 512 )); fi
}
part() { # start and size of partition $2 in sectors
  sfdisk -d "$1" | awk -v n="$2" '$1 ~ ("[^0-9]" n "$") {
    gsub(/[=,]/, " "); for (i = 1; i <= NF; i++) { if ($i == "start") s = $(i+1); if ($i == "size") z = $(i+1) }
    print s, z }'
}

total=$(sectors "$target")
root_gib=$(system_gib "$total" "$4" "$5" "$6")
root_sectors=$(( root_gib * 2097152 ))

echo "Writing $(basename "$img") ..."
xz -dc "$img" | dd of="$target" bs=4M conv=notrunc,fsync status=none

read -r p1_start _ < <(part "$target" 1)
read -r p2_start _ < <(part "$target" 2)
p3_start=$(( (p2_start + root_sectors + 2047) / 2048 * 2048 ))
p3_sectors=$(( total - p3_start ))

echo "Partitions: system $root_gib GiB, scratch $(( p3_sectors / 2 / 1024 / 1024 )) GiB"
echo ",$root_sectors" | sfdisk -q --no-reread --no-tell-kernel -N 2 "$target"
echo "start=$p3_start, size=$p3_sectors, type=83" | sfdisk -q --no-reread --no-tell-kernel --append "$target"

root="$target?offset=$(( p2_start * 512 ))"
e2fsck -fy "$root" >/dev/null || [ $? -le 1 ]
resize2fs "$root" "$(( root_sectors / 2 ))K" >/dev/null 2>&1
mkfs.ext4 -q -F -L scratch -E offset=$(( p3_start * 512 )) "$target" "$(( p3_sectors / 2 ))k"

# The image's cloud.cfg may list cloud-init modules its cloud-init no longer ships
# (2026-12-18: netplan_nm_patch), which leaves every boot "degraded". Drop those.
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cfg=/etc/cloud/cloud.cfg
moddir=/usr/lib/python3/dist-packages/cloudinit/config
debugfs -R "dump $cfg $work/cloud.cfg" "$root" 2>/dev/null
missing=()
for m in $(awk '/^[a-z_]+_modules:/ {s = 1; next} /^[^ ]/ {s = 0} s && /^  - [a-z_]+$/ {print $2}' "$work/cloud.cfg"); do
  debugfs -R "stat $moddir/cc_$m.py" "$root" 2>/dev/null | grep -q '^Inode:' || missing+=("$m")
done
if [ ${#missing[@]} -gt 0 ]; then
  echo "cloud.cfg: dropping modules missing in the image: ${missing[*]}"
  for m in "${missing[@]}"; do sed -i "/^  - $m\$/d" "$work/cloud.cfg"; done
  printf '%s\n' "rm $cfg" "write $work/cloud.cfg $cfg" "sif $cfg uid 0" "sif $cfg gid 0" "sif $cfg mode 0100644" \
    | debugfs -w -f - "$root" >/dev/null 2>&1
fi

boot="$target@@$(( p1_start * 512 ))"
mtype -i "$boot" ::/cmdline.txt | tr -d '\n' | sed 's/ resize//' > "$work/cmdline.txt"
grep -q cgroup_enable=memory "$work/cmdline.txt" || printf ' cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory' >> "$work/cmdline.txt"
echo >> "$work/cmdline.txt"
mtype -i "$boot" ::/config.txt > "$work/config.txt"
grep -q '^# --- homelab' "$work/config.txt" || cat "$files/config.txt.append" >> "$work/config.txt"
: > "$work/ssh" # sshswitch.service enables SSH when this file exists
mcopy -o -i "$boot" "$work/cmdline.txt" "$work/config.txt" "$work/ssh" \
  "$files/user-data" "$files/network-config" "$files/meta-data" ::/

if [ -b "$target" ]; then sync; blockdev --rereadpt "$target" 2>/dev/null || true; fi
echo "Done: $target"
