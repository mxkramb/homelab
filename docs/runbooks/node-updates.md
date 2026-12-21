# Runbook: a node broken after an OS update

Nodes install every update their sources offer on their own: Debian security, point releases and stable-updates, and the Raspberry Pi archive with kernel, firmware and bootloader releases (`ansible/roles/base`). Nothing reboots at install time. kured reboots one node at a time between 04:30 and 06:00 (`gitops/platform/kured/values.yaml`), so a new kernel takes effect in the night after it was installed.

Package versions are not in Git. Git holds the policy: which sources, when to reboot. What a node installed is in `/var/log/apt/history.log` on the node.

## Symptoms

- After a night with a reboot, a node is `NotReady`, pods crash, or `ansible/verify.yml` fails.
- The node rebooted: `kubectl get node <node> -o yaml | grep kured`, `kubectl -n kured logs ds/kured`.
- An update came in the day before:

  ```bash
  tools/ansible-run ansible pi5 -b -m shell -a 'grep -A4 "^Start-Date" /var/log/apt/history.log | tail -30'
  ```

## First: stop further reboots

kured reboots no node while its lock is taken. Take it by hand:

```bash
tools/ansible-run ansible pi5 -b -m shell -a "kubectl -n kured annotate ds kured weave.works/kured-node-lock='{\"nodeID\":\"manual\"}'"
```

Release it again when done: the same command with `weave.works/kured-node-lock-` instead of the value.

## Node boots, but the new kernel is the problem

The boot partition only holds one kernel per board: `kernel_2712.img` (Pi 5) is a copy of the newest installed `linux-image-*-rpi-2712`. apt keeps the previous version installed (`APT::NeverAutoRemove::KernelCount "4"`: two versions of both flavours), so a rollback needs no download.

1. List the installed kernels and the one running:

   ```bash
   tools/ansible-run ansible pi5 -b -m shell -a 'uname -r; dpkg -l "linux-image-*" | grep ^ii'
   ```

2. Keep the metapackages from pulling the bad version back in:

   ```bash
   tools/ansible-run ansible pi5 -b -m shell -a 'apt-mark hold linux-image-rpi-2712 linux-image-rpi-v8'
   ```

3. Remove the bad version (both flavours), then make the previous one the boot kernel again. Removing does not restore the older copy on the boot partition; reconfiguring the older package does (kernel and initramfs):

   ```bash
   tools/ansible-run ansible pi5 -b -m shell -a 'apt-get -y purge linux-image-<bad>-rpi-2712 linux-image-<bad>-rpi-v8 && dpkg-reconfigure linux-image-<good>-rpi-2712 linux-image-<good>-rpi-v8'
   ```

4. Reboot and check:

   ```bash
   tools/ansible-run ansible pi5 -b -m reboot
   tools/ansible-run ansible-playbook ansible/verify.yml
   ```

5. Release the kured lock. Remove the hold (`apt-mark unhold ...`) once a fixed kernel is out; until then the node gets every other update.

## Node boots, another package is the problem

`apt-mark hold <package>` stops further updates of it. To go back a version, `apt-get install <package>=<version>` works only while the older version is still in the archive (Debian point releases replace it); otherwise reflash.

## Node does not boot

The node holds no state the cluster needs from it alone: its configuration is in Git and Ansible, the workloads' data lives on the NAS and in backups (step 6). Reflash it:

1. Take the NVMe out and flash it from the admin machine: `bootstrap/raspberry-pi/flash` ([bootstrap/README.md](../../bootstrap/README.md), by hand: [MANUAL.md](../../bootstrap/raspberry-pi/MANUAL.md)). The image version is pinned in `bootstrap/raspberry-pi/image.yml`.
2. Before the first `site.yml`, hold the package that broke it (step 2 above), or the node installs it again the next morning.
3. `tools/ansible-run ansible-playbook ansible/site.yml`, then `ansible/verify.yml`. With a single node this bootstraps the cluster anew (Argo CD from Git, secrets with the age key).

## Limits

- Until monitoring with alerts exists (step 5), nobody is told that a node did not come back after a reboot. Check after a night with an update.
- Debian majors (13 to 14) are not installed on their own; they are a reflash, node by node.
- k3s upgrades are a separate path (`gitops/platform/system-upgrade`); k3s does not support downgrades, so a bad k3s version is fixed forward or by a reflash.

Rehearsed 2026-12-21 on the Pi 5: lock and release, hold and unhold, and step 3 with the installed version (reconfigure, boot kernel rewritten, reboot, all checks green). Only one kernel version was installed, so removing a newer one has not been rehearsed yet; do it with the first kernel update.
