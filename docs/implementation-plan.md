# Implementation plan

As of: 2026-12-20. Based on: [architecture.md](architecture.md) (approved) and [requirements.md](requirements.md).

Every step ends with a verifiable result and a commit. The next step starts only once the previous one runs on the hardware. **Owner** marks what only the owner can do (physical work, accounts, approvals).

Project rules still apply: the Pi 4 stays untouched until step 9. Never two systems on the same data. Nothing is pushed or made public without approval.

## Overview

| Step | Folder | Result |
|---|---|---|
| 0 Repo foundation | `/`, `docs/adr/` | structure, lint, secret scanning, age key |
| 1 Image and flashing | `bootstrap/raspberry-pi/` | NVMe with Raspberry Pi OS and cloud-init, Pi 5 reachable via SSH |
| 2 Node base | `ansible/` | OS prepared for k3s, write load reduced, acceptance test passed |
| 3 k3s | `ansible/` | single-server cluster, reset play |
| 4 GitOps | `ansible/`, `gitops/` | Argo CD manages itself, SOPS, CI, Renovate |
| 5 Platform | `gitops/platform/` | ingress, certificates, storage, monitoring, updates, policies |
| 6 Data and backup | `gitops/platform/` | CloudNativePG, Velero, S3 on the NAS, restore rehearsed |
| 7 Login | `gitops/platform/` | Keycloak, Google, SSO for Argo CD and Grafana |
| 8 Showcases | `gitops/apps/` | Homepage, Gatus, podinfo with canary |
| 9 Migrate private services | private repo | service by service from the Pi 4 to the Pi 5 |
| 10 Pi 4 as worker | `bootstrap/`, `ansible/` | second node, Kubescape |
| 11 Wrap-up | `docs/` | DR rehearsal with timing, README as showcase, publication |
| 12 later: x86 worker | `bootstrap/proxmox/` | VM on Proxmox as code, joins as worker, iGPU for transcoding and AI |

## Step 0: Repo foundation

- Folders by layer (layout in architecture.md section 6): `bootstrap/raspberry-pi/`, `ansible/`, `gitops/`, `docs/adr/`. README with overview and commands.
- pre-commit: gitleaks, yamllint, ansible-lint, a check that every `*.sops.yaml` is encrypted.
- `.sops.yaml` with the age recipient (post-quantum). The key is generated locally and backed up in KeePass; only the public recipient goes into the repo.
- ADR template (MADR) and the first ADRs from the decisions in the requirements.
- Done when: pre-commit runs green, a test secret can be encrypted and decrypted.
- Create the GitHub repo and push only with approval.

## Step 1: Image and flashing

Goal: the repo produces a bootable NVMe. Once plugged in, the Pi 5 appears on the LAN under its hostname and is reachable via SSH.

### Files

| File | Content |
|---|---|
| `bootstrap/raspberry-pi/image.yml` | Raspberry Pi OS Lite 64-bit (Trixie): pinned version, URL, SHA256. Renovate bumps the version via pull request |
| `bootstrap/raspberry-pi/templates/user-data.j2` | `#cloud-config`: hostname, user, two public SSH keys, no password, SSH on |
| `bootstrap/raspberry-pi/templates/network-config.j2` | netplan: DHCP on `eth0` |
| `bootstrap/raspberry-pi/templates/meta-data.j2` | instance ID (a new ID forces a new cloud-init run) |
| `bootstrap/raspberry-pi/templates/config.txt.j2` | additions for the N16: `dtparam=pciex1`, PCIe Gen 2 |
| `bootstrap/raspberry-pi/flash.yml` | Ansible play for the laptop |
| `ansible/inventory/host_vars/pi5.yml` | hostname, expected disk size, size of the `scratch` partition |

Raspberry Pi OS Trixie ships cloud-init. The files `user-data`, `network-config` and `meta-data` sit on the FAT boot partition next to `config.txt` ([Raspberry Pi News](https://raspberrypi.com/news/cloud-init-on-raspberry-pi-os), [Hackster](https://www.hackster.io/news/raspberry-pi-aims-for-more-flexible-os-configuration-with-a-move-to-cloud-init-4394fd2c5adc)).

### Flash play flow

1. Download the image (unless cached) and verify the SHA256. Abort on mismatch.
2. List all USB disks with by-id, model and size.
3. The **owner** types the by-id of the target disk. The play aborts if it is mounted, is the laptop's system disk, is not attached via USB or does not match the expected size.
4. Final confirmation with model and size, then write.
5. Create partition 3 (ext4, label `scratch`) at the end of the disk, so `/` only grows up to it on first boot.
6. Write the files from the templates onto the boot partition.

Then the **owner**: NVMe into the N16, power on the Pi 5. From here on, checks run via SSH.

### Manual route (`bootstrap/raspberry-pi/MANUAL.md`)

1. Raspberry Pi Imager: device Pi 5, Raspberry Pi OS Lite 64-bit, target the NVMe in the USB adapter.
2. Customization in Imager: hostname, user, SSH with key only. Imager 2.0 turns this into cloud-init files.
3. Then replace the generated `user-data` and `network-config` on the boot partition with the files from the repo and add the N16 lines to `config.txt`.
4. Create the `scratch` partition: this is where it differs from the play. The guide lists the commands (`parted`, `mkfs.ext4`). This must happen before the first boot, otherwise `/` takes the whole disk.

### Verification

- Test in CI: the play writes to an image file. A test then checks the partition table, labels and the content of the boot files.
- On the hardware: the Pi 5 boots from the NVMe, is reachable via SSH as `pi5`, `cloud-init status` reports `done`.

### Risks, to be settled on the device

- Does a factory-new Pi 5 boot straight from the NVMe on the N16? Depending on the firmware it may first need an EEPROM update or `BOOT_ORDER`. If not: boot once from a microSD with Raspberry Pi OS, update the EEPROM and set `BOOT_ORDER=0xf416`, remove the card. The guide describes this as a first-boot step.
- Whether Trixie grows `/` via cloud-init or its own service is checked during the build; partition 3 limits the growth either way.

## Step 2: Node base

- SSH config entry `pi5` with a dedicated key.
- Ansible roles:
  - `base`: packages, time zone, `unattended-upgrades` for security only without reboot, SSH hardening.
  - `write-reduction`: journald in RAM only, no rsyslog, `noatime`, zram instead of a swap file, `fstrim.timer`.
  - `k3s-prereqs`: `cgroup_memory=1 cgroup_enable=memory` in `cmdline.txt`, mount of the `scratch` partition.
  - `firmware`: check the EEPROM version, `BOOT_ORDER=0xf416`.
- `ansible/verify.yml`: checks state and settings (extended in every later step).
- Acceptance test as a play: a few hours of fio with checksums under CPU load, while watching the kernel log, SMART, temperature and `vcgencmd get_throttled`.
- Done when: a second Ansible run reports 0 changes, `verify.yml` is green, the acceptance test passed.

## Step 3: k3s

- Official collection `k3s-io/k3s-ansible`, pinned version. Traefik off, pod log limits, local-path with volume type `local`.
- Reset play: removes k3s and everything above it, so steps 3 to 8 can be repeated without flashing.
- Done when: node `Ready`, reset and rerun produce the same state.

## Step 4: GitOps

- Ansible installs Argo CD, the age key (from KeePass, released by the **owner**) and the root app once. From then on Argo CD manages itself.
- App of apps with sync waves: CRDs, operators, platform, apps.
- SOPS via KSOPS in the repo-server.
- CI on GitHub runners: render, kubeconform, ansible-lint, gitleaks, OSV-Scanner, flash test. Actions pinned by SHA, minimal permissions.
- Renovate as a GitHub app with the rules from the requirements. The **owner** installs the app.
- Done when: a change in Git reaches the cluster without manual steps, all apps "Synced/Healthy".

## Step 5: Platform

- Envoy Gateway (Gateway API), cert-manager with DNS-01 (domain and token only encrypted in the private repo).
- StorageClasses `local-system` and `local-scratch`, csi-driver-nfs. The **owner** creates the NFS share on TrueNAS (guide included).
- kube-prometheus-stack (lean), smartctl-exporter, alerts to Telegram. The **owner** creates the Telegram bot.
- kured, system-upgrade-controller.
- Kyverno with a policy: pinned images only.

## Step 6: Data and backup

- Garage already runs on TrueNAS. The **owner** creates bucket and key (guide included); the key is encrypted with SOPS.
- CloudNativePG with backup to S3, Velero with node agent.
- Restore rehearsal: delete a namespace, restore it from backup, record the time.

## Step 7: Login

- Keycloak via the operator, database via CloudNativePG, configuration via keycloak-config-cli.
- The **owner** creates the OAuth client at Google (guide in the repo).
- SSO for Argo CD and Grafana, `SecurityPolicy` for UIs without their own login.
- Done when: login via Google and via passkey works, a foreign Google account is rejected, break-glass access works without Keycloak.

## Step 8: Showcases

- Homepage (replaces the old dashboard), Gatus, podinfo with Argo Rollouts and analysis against Prometheus.

## Step 9: Migrate private services

- One Argo CD app in the public repo points to the private repo.
- Order and list live in the private repo.
- Per service, each with the owner's approval: stop on the Pi 4, copy data, start on the Pi 5, verify. Way back: stop on the Pi 5, start again on the Pi 4.
- Secrets are rotated along the way.

## Step 10: Pi 4 as worker

- After 2–4 stable weeks and with the owner's approval.
- Rebuild the Pi 4 with steps 1 and 2, k3s as agent. Same disk layout.
- Enable Kubescape once RAM allows.

## Step 11: Wrap-up

- DR rehearsal: new disk, steps 1 to 4, data from backup. Measure the time and put it in the README.
- README as showcase: architecture diagram, decisions with ADR links, honest limits.
- Make public only with the owner's approval, after a final secret scan across the whole history.

## Step 12 (later): x86 worker on Proxmox

- Decide on the tool for the VM (Crossplane, OpenTofu or Ansible), see requirements.md section 16.
- VM with cloud-init, then the same Ansible roles as the Pis (without Pi roles), k3s as agent.
- Pass through the iGPU, Node Feature Discovery and Intel GPU device plugin.
