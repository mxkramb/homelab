# bootstrap

Stages 0 and 1: flash the disk and first boot via cloud-init. One folder per kind of hardware.

## raspberry-pi/

Raspberry Pi 4 and 5. The NVMe sits in a USB adapter on the admin machine.

```bash
bootstrap/raspberry-pi/flash pi5                               # list USB disks
bootstrap/raspberry-pi/flash pi5 /dev/disk/by-id/usb-…         # check, confirm, write
```

Needs the private inventory next to this repo: `../homelab-private/ansible/inventory/group_vars/all/` with `ssh_authorized_keys` and, for nodes without Ethernet, `wifi` (`ssid`, `psk`, `country`) in a SOPS-encrypted `wifi.sops.yaml`. Ansible decrypts it on the fly (`community.sops`, `ansible.cfg`).

Result: boot partition from the image with cloud-init seed, system partition and `scratch` partition on the rest. The system partition gets 50 % of the disk, at least 64 GiB and at most 384 GiB (`system_partition` in `ansible/inventory/group_vars/all.yml`), so any disk size works: 128 GB gives 64 + 54 GiB, 1 TB gives 384 + 546 GiB. Details and findings from the image: [implementation plan, step 1](../docs/implementation-plan.md#step-1-image-and-flashing). Without the play: [MANUAL.md](raspberry-pi/MANUAL.md).

Tests:

```bash
tools/wz bootstrap/raspberry-pi/test_write_disk.sh   # play against an image file, ~15 s
bootstrap/raspberry-pi/test_flash_guard.sh           # disk safety checks
bootstrap/raspberry-pi/test_layout.sh                # partition sizes for several disk sizes
```
