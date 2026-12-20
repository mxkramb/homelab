#!/usr/bin/env bash
# Runs flash.yml against a sparse image file and checks the result: partition
# table, file systems, labels and the boot files. Runs in the tool container:
#   tools/wz bootstrap/raspberry-pi/test_write_disk.sh
# Takes about a minute (unpacks the 3 GB image once).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
disk_gib=32 root_gib=10  # 50 % of 32 GiB = 16, capped by max_gib 10 in the test inventory
work=/cache/test
mkdir -p "$work"
disk="$work/disk.img"
rm -f "$disk"
truncate -s "${disk_gib}G" "$disk"
trap 'rm -f "$disk"' EXIT

ANSIBLE_STDOUT_CALLBACK=default ansible-playbook "$here/flash.yml" \
  -i "$here/../../ansible/inventory" -i "$here/tests/inventory" -l pi5 \
  -e flash_target="$disk" >"$work/flash.log" 2>&1 || { cat "$work/flash.log"; exit 1; }

fails=0
ok() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; fails=$((fails + 1)); fi; }
field() { sfdisk -d "$disk" | awk -v n="$1" -v k="$2" '$1 ~ ("[^0-9]" n "$") { gsub(/[=,]/, " "); for (i = 1; i <= NF; i++) if ($i == k) print $(i+1) }'; }

p1=$(field 1 start) p2=$(field 2 start) p3=$(field 3 start)
s2=$(field 2 size) s3=$(field 3 size)
total=$(( $(stat -c %s "$disk") / 512 ))

ok "three partitions"                 '[ "$(sfdisk -d "$disk" | grep -c "^$disk")" -eq 3 ]'
ok "system partition is ${root_gib} GiB"   '[ "$s2" -eq $(( root_gib * 2097152 )) ]'
ok "scratch is 1 MiB aligned"         '[ $(( p3 % 2048 )) -eq 0 ]'
ok "scratch follows system"           '[ "$p3" -ge $(( p2 + s2 )) ]'
ok "scratch ends at the disk end"     '[ $(( p3 + s3 )) -eq "$total" ]'
ok "system is ext4"                   'blkid -p -O $(( p2 * 512 )) -s TYPE -o value "$disk" | grep -qx ext4'
ok "scratch is ext4, label scratch"   '[ "$(blkid -p -O $(( p3 * 512 )) -s LABEL -o value "$disk")" = scratch ]'
ok "system file system is clean"      'e2fsck -fn "$disk?offset=$(( p2 * 512 ))" >/dev/null 2>&1'
ok "system file system fills p2"      'e2fsck -fn "$disk?offset=$(( p2 * 512 ))" 2>&1 | grep -q "/$(( s2 / 8 )) blocks"'
root="$disk?offset=$(( p2 * 512 ))"
debugfs -R "dump /etc/cloud/cloud.cfg $work/cloud.cfg" "$root" 2>/dev/null
ok "cloud.cfg: owned by root, 0644"   'debugfs -R "stat /etc/cloud/cloud.cfg" "$root" 2>/dev/null | grep -q "User:     0   Group:     0" && debugfs -R "stat /etc/cloud/cloud.cfg" "$root" 2>/dev/null | grep -q "Mode:  0644"'
ok "cloud.cfg: every module exists"   'for m in $(awk "/^[a-z_]+_modules:/ {s = 1; next} /^[^ ]/ {s = 0} s && /^  - [a-z_]+\$/ {print \$2}" "$work/cloud.cfg"); do debugfs -R "stat /usr/lib/python3/dist-packages/cloudinit/config/cc_$m.py" "$root" 2>/dev/null | grep -q "^Inode:" || return 1; done; [ "$(awk "/^[a-z_]+_modules:/ {s = 1; next} /^[^ ]/ {s = 0} s && /^  - [a-z_]+\$/" "$work/cloud.cfg" | wc -l)" -gt 30 ]'
ok "cloud.cfg: rest unchanged"        'grep -q "^  - runcmd$" "$work/cloud.cfg" && grep -q "distro: raspberry-pi-os" "$work/cloud.cfg"'
ok "scratch file system is clean"     'e2fsck -fn "$disk?offset=$(( p3 * 512 ))" >/dev/null 2>&1'

boot="$disk@@$(( p1 * 512 ))"
cmdline=$(mtype -i "$boot" ::/cmdline.txt)
ok "cmdline: no resize"               '! grep -q " resize" <<<"$cmdline"'
ok "cmdline: cgroups for k3s"         'grep -q "cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory" <<<"$cmdline"'
ok "cmdline: one line"                '[ "$(printf "%s\n" "$cmdline" | wc -l)" -eq 1 ]'
ok "config.txt: pciex1 for pi5"       'mtype -i "$boot" ::/config.txt | grep -A3 "^\[pi5\]" | grep -q "^dtparam=pciex1"'
ok "ssh switch file"                  'mdir -i "$boot" -b ::/ | grep -qx "::/ssh"'
ok "meta-data: instance id"           'mtype -i "$boot" ::/meta-data | grep -q "^instance-id: pi5-"'

mtype -i "$boot" ::/user-data > "$work/user-data"
mtype -i "$boot" ::/network-config > "$work/network-config"
ok "user-data starts with #cloud-config" '[ "$(head -1 "$work/user-data")" = "#cloud-config" ]'
ok "user-data: hostname, keys, no password" 'python3 - "$work/user-data" <<"PY"
import sys, yaml
d = yaml.safe_load(open(sys.argv[1]))
u = d["users"][0]
assert d["hostname"] == "pi5" and d["ssh_pwauth"] is False
assert u["lock_passwd"] is True and len(u["ssh_authorized_keys"]) == 2
assert "default" not in d["users"]
assert all(k.startswith("ecdsa-sha2-nistp384 ") for k in u["ssh_authorized_keys"])
assert any("ssh-keygen -q -t ecdsa -b 384" in str(c) for c in d["bootcmd"])
c = d["write_files"][0]["content"]
assert "KexAlgorithms mlkem768x25519-sha256\n" in c and "PubkeyAcceptedAlgorithms ecdsa-sha2-nistp384" in c
assert "HostKey /etc/ssh/homelab_host_ecdsa384_key" in c
PY'
ok "network-config: DHCP on eth0 and Wi-Fi" 'python3 - "$work/network-config" <<"PY"
import sys, yaml
n = yaml.safe_load(open(sys.argv[1]))["network"]
assert n["ethernets"]["eth0"]["dhcp4"]
w = n["wifis"]["wlan0"]
assert w["regulatory-domain"] == "DE" and w["access-points"]["Test Net"]["password"] == "test-passphrase"
PY'
ok "user-data: Wi-Fi unblocked"        'grep -q "rfkill, unblock, wifi" "$work/user-data"'

rm -f "$work/user-data" "$work/network-config" "$work/flash.log" "$work/cloud.cfg"
[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
