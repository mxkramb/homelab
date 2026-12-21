# Manual route: flash without the play

Same result as `flash`, by hand, for when the play cannot be used. Needs a Linux machine and the Pi's NVMe in a USB adapter.

## 1. Render the boot files

The templates in `templates/` need the inventory values (host name, admin user, SSH keys). Render them without writing a disk:

```bash
tools/wz ansible localhost -m template -a "src=bootstrap/raspberry-pi/templates/user-data.j2 dest=/repo/raw/user-data" -e @ansible/inventory/group_vars/all.yml -e @/private/ansible/inventory/group_vars/all.yml -e inventory_hostname=pi5
```

Repeat for `network-config.j2` and `meta-data.j2` (`meta-data.j2` also needs `-e @bootstrap/raspberry-pi/image.yml`). Or write the three files by hand after the templates.

## 2. Write the image

Raspberry Pi Imager: device Raspberry Pi 5, OS Raspberry Pi OS Lite (64-bit), target the NVMe in the USB adapter. Skip the customization; the files from step 1 replace it.

Check that the version matches `image.yml`.

## 3. Lay out the disk (before the first boot)

On first boot the initramfs grows partition 2 to the end of the disk if `cmdline.txt` contains ` resize`. The scratch partition has to exist first, and ` resize` has to go. With the disk as `/dev/sdX` and nothing mounted:

```bash
bootstrap/raspberry-pi/write-disk.sh --plan "$(lsblk -bdno SIZE /dev/sdX)" 50 64 384   # prints the system size, e.g. 64
sudo parted /dev/sdX unit GiB resizepart 2 64 mkpart primary ext4 64 100%
sudo e2fsck -f /dev/sdX2 && sudo resize2fs /dev/sdX2
sudo mkfs.ext4 -L scratch /dev/sdX3
```

Replace `64` with the system size printed by `--plan` (values from `system_partition` in the inventory).

## 4. Boot partition

Mount `/dev/sdX1`, then:

1. Copy `user-data`, `network-config` and `meta-data` from step 1 over the existing files.
2. Create an empty file `ssh` (turns on SSH at first boot).
3. `cmdline.txt` (one line): remove ` resize`, append ` cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory`.
4. Append to `config.txt`:

   ```ini
   [pi5]
   dtparam=pciex1
   [all]
   ```

Unmount, then put the NVMe into the N16.

## 5. First boot

If the Pi 5 does not boot from the NVMe: boot it once from a microSD card with Raspberry Pi OS, run `sudo rpi-eeprom-config --edit`, set `BOOT_ORDER=0xf416` and `PCIE_PROBE=1`, save, power off, remove the card.

Check: `ssh admin@pi5` works with the key, then `cloud-init status --wait` reports `done`, and `lsblk -f` shows the `scratch` partition.
