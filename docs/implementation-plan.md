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
| 7 Login | `gitops/platform/` | Keycloak, SSO for Argo CD and Grafana, login at the Gateway |
| 8 Showcases | `gitops/apps/` | Homepage, podinfo with canary |
| 9 Migrate private services | private repo | service by service from the Pi 4 to the Pi 5 |
| 10 Pi 4 as worker | `bootstrap/`, `ansible/` | second node, Kubescape |
| 11 Wrap-up | `docs/` | DR rehearsal with timing, README as showcase, publication |
| 12 later: x86 worker | `bootstrap/proxmox/` | VM on Proxmox as code, joins as worker, iGPU for transcoding and AI |

## Step 0: Repo foundation

- Folders by layer (layout in architecture.md section 6): `bootstrap/raspberry-pi/`, `ansible/`, `gitops/`, `docs/adr/`. README with overview and commands.
- pre-commit: gitleaks, yamllint, ansible-lint, a check that every `*.sops.yaml` is encrypted.
- `.sops.yaml` with the age recipient (post-quantum). The key is generated locally and backed up offline; only the public recipient goes into the repo.
- ADR template (MADR) and the first ADRs from the decisions in the requirements.
- Done when: pre-commit runs green, a test secret can be encrypted and decrypted.
- Create the GitHub repo and push only with approval.

## Step 1: Image and flashing

Goal: the repo produces a bootable NVMe. Once plugged in, the Pi 5 appears on the LAN under its hostname and is reachable via SSH.

### Files

| File | Content |
|---|---|
| `bootstrap/raspberry-pi/image.yml` | Raspberry Pi OS Lite 64-bit (Trixie): pinned version, URL, SHA256. Renovate bumps the version via pull request |
| `bootstrap/raspberry-pi/templates/user-data.j2` | `#cloud-config`: hostname, admin user, public SSH keys, no password, hardened sshd with post-quantum key exchange only |
| `bootstrap/raspberry-pi/templates/network-config.j2` | netplan: DHCP on `eth0`; Wi-Fi as well if the private inventory has `wifi` (SOPS-encrypted, read by Ansible via `community.sops`) |
| `bootstrap/raspberry-pi/templates/meta-data.j2` | instance ID (a new ID forces a new cloud-init run) |
| `bootstrap/raspberry-pi/templates/config.txt.j2` | additions for the N16: `dtparam=pciex1` (PCIe Gen 2 is the default) |
| `bootstrap/raspberry-pi/flash` | host wrapper: lists USB disks, checks the target, asks for confirmation, starts the play in the tool container |
| `bootstrap/raspberry-pi/flash.yml` | Ansible play: checks inputs and disk size, downloads and verifies the image, renders the boot files |
| `bootstrap/raspberry-pi/write-disk.sh` | writes image, partitions and boot files; no root, no loop devices (sfdisk, offsets, mtools) |
| `ansible/inventory/group_vars/all.yml` | admin user, size rule for the system partition (50 %, 64–384 GiB); the public SSH key comes from the private inventory |

Raspberry Pi OS Trixie ships cloud-init ([Raspberry Pi News](https://raspberrypi.com/news/cloud-init-on-raspberry-pi-os)). Checked in the 2026-12-18 image:

- cloud-init 25.2, datasource NoCloud seeded from the boot partition (`user-data`, `network-config`, `meta-data`).
- Without a `users` entry the image creates the locked default user `pi`; the template replaces it.
- SSH is turned on by an empty file `ssh` on the boot partition (`sshswitch.service`); host keys are created on first boot (`regenerate_ssh_host_keys.service`).
- Growing `/` is not done by cloud-init: an initramfs script grows partition 2 to the end of the disk if `cmdline.txt` contains ` resize`. The play removes that flag and sizes partitions and file systems itself before the first boot. Side effect: the disk ID is not randomized on first boot; it stays the image's ID, which only matters with two such disks in one machine.
- The image's `cloud.cfg` (package cloud-init 25.2-1~bpo13+1+rpt20) still lists the module `netplan_nm_patch`, which that package no longer ships; every boot then ends as `degraded done`. `write-disk.sh` drops listed modules that do not exist in the image (via `debugfs`, offline), so newer images without the bug are left alone.
- Partition sizes follow the disk: the system partition gets 50 % of it, at least 64 GiB and at most 384 GiB, scratch the rest (at least 16 GiB). 128 GB gives 64 + 54 GiB, 1 TB 384 + 546 GiB.
- The kernel parameters for k3s (`cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory`) are set here already, which saves a reboot in step 2.

### Flash play flow

1. `bootstrap/raspberry-pi/flash pi5` lists all USB disks with by-id, model and size.
2. The **owner** runs it again with the by-id of the target disk. It aborts if the path is not a by-id path, the disk is mounted, is the admin machine's system disk or is not attached via USB.
3. Final confirmation with model and size: the owner types the host name.
4. In the tool container, the play checks the inputs, downloads the image (unless cached) and verifies the SHA256, then renders the boot files.
5. `write-disk.sh` writes the image, grows partition 2 to the size from the rule above, creates partition 3 (ext4, label `scratch`) up to the end of the disk and writes the boot files.

Then the **owner**: NVMe into the N16, power on the Pi 5. From here on, checks run via SSH.

### Manual route (`bootstrap/raspberry-pi/MANUAL.md`)

Raspberry Pi Imager writes the image, then the same layout and boot files by hand (`parted`, `resize2fs`, `mkfs.ext4`, edit `cmdline.txt` and `config.txt`). This must happen before the first boot.

### Verification

- Test: `tools/wz bootstrap/raspberry-pi/test_write_disk.sh` runs the play against a sparse image file and checks partition table, file systems, labels and boot files (about 15 s with the image cached). `bootstrap/raspberry-pi/test_flash_guard.sh` checks the disk safety checks with stubbed `lsblk`.
- On the hardware: the Pi 5 boots from the NVMe, is reachable via SSH as `pi5`, `cloud-init status` reports `done`.

### Risks, to be settled on the device

- Does a factory-new Pi 5 boot straight from the NVMe on the N16? Depending on the firmware it may first need an EEPROM update or `BOOT_ORDER`. If not: boot once from a microSD with Raspberry Pi OS, update the EEPROM and set `BOOT_ORDER=0xf416`, remove the card. The guide describes this as a first-boot step.

## Step 2: Node base (done 2026-12-20)

- Connection: Ansible inventory instead of an SSH config entry (`ansible_host` is the mDNS name, key and pinned host keys from `.secrets/ssh/`); `tools/ansible-run` resolves the mDNS names on the host and hands them to the container. Changed 2026-12-21: DNS names from the router instead of mDNS, which does not cross a VPN; host keys pinned per node name.
- Ansible roles:
  - `base`: packages, time zone, `unattended-upgrades` for security only without reboot, SSH hardening.
  - `cloud-init-seed`: remove the Wi-Fi password from `network-config` on the boot partition (FAT, world-readable) once the node is set up; NetworkManager keeps its own root-only copy.
  - `write-reduction`: journald in RAM only, no rsyslog, `noatime`, zram instead of a swap file, `fstrim.timer`.
  - `k3s-prereqs`: check the kernel parameters set at flashing (`cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory`), mount of the `scratch` partition.
  - `firmware`: check the EEPROM version, `BOOT_ORDER=0xf416`.
- `ansible/verify.yml`: checks state and settings (extended in every later step).
- Acceptance test as a play: a few hours of fio with checksums under CPU load, while watching the kernel log, SMART, temperature and `vcgencmd get_throttled`.
- Done when: a second Ansible run reports 0 changes, `verify.yml` is green, the acceptance test passed.

Findings on the Pi 5 (2026-12-20), see `ansible/README.md` for the roles:

- The image already keeps the journal in RAM (`Storage=volatile`), mounts `/` with `noatime` and ships no rsyslog; the roles pin this down anyway, so a future image cannot silently change it.
- The image default for swap is `zram+file` (`rpi-swap`): zram plus a 2 GiB `/var/swap` on the disk for idle pages. Set to `zram` only; the file is removed.
- Unattended upgrades: the Debian default also installs point releases. The role clears the origins and allows only `trixie-security`. Changed 2026-12-21 (owner decision): every source, with a kernel rollback path ([runbook](runbooks/node-updates.md)).
- The bootloader was one release behind and booted with `BOOT_ORDER=0xf461` (SD first). Updated, now `0xf416`.
- First run 9 changes and one reboot, second run 0 changes, `verify.yml` 15 of 15. Acceptance test: passed: 75.6 GB written and 75.2 GB verified by checksum under full CPU load, SoC at most 69.7 °C, NVMe at most 45 °C (warning threshold 80 °C), no throttling, no under-voltage, no SMART or kernel errors.

## Step 3: k3s (done 2026-12-20)

- Official collection `k3s-io/k3s-ansible`, pinned version. Traefik off, pod log limits, local-path with volume type `local`.
- Reset play: removes k3s and everything above it, so steps 3 to 8 can be repeated without flashing.
- Done when: node `Ready`, reset and rerun produce the same state.

Findings (k3s v1.37.4+k3s1, collection 1.3.0, see `ansible/README.md`):

- The collection is not on Galaxy; it is installed from Git, pinned by commit, in `tools/container/requirements.yml`. Its dependencies (community.general, ansible.posix, ansible.utils) are pinned there too instead of resolved at build time.
- Its Raspberry Pi role adds `cgroup_enable=cpuset` and reboots with a 60 s timeout. Flashing now sets that parameter too, and `k3s_prereqs` adds missing ones with its own reboot, so the collection finds nothing to do.
- It runs the install script on every run and reports a change (upstream design); k3s is not restarted (checked: same start time and 0 restarts over three runs). A repeat run therefore reports 1 change, not 0.
- The install script itself is downloaded unpinned from get.k3s.io on first install; it verifies the pinned k3s binary by checksum. The collection's airgap mode would avoid the download; not needed for now.
- The bundled StorageClass `local-path` already creates volumes of type `local` (annotation `defaultVolumeType`), as Velero needs. For step 5: k3s rewrites its local-path ConfigMap, so the second path for `local-scratch` needs either the provisioner from GitOps with k3s `local-storage` disabled, or a separate provisioner instance.
- k3s 1.37 ships the Gateway API CRDs (Helm job `gateway-api-crd`). For step 5: check whether Envoy Gateway's CRD version matches, otherwise disable the bundled ones. Resolved in step 5: they did not match, the bundled ones are disabled.
- Additionally: Secrets encrypted at rest (`secrets-encryption`), config and kubeconfig readable by root only, kubeconfig never leaves the node.
- Result: node `Ready`, `verify.yml` 23 of 23, reset and rebuild in about 2 minutes with an identical state (versions, images, StorageClass, CRDs, configuration checksum).

## Step 4: GitOps

- Ansible installs Argo CD, the age key (released by the **owner**) and the root app once. From then on Argo CD manages itself.
- App of apps with sync waves: CRDs, operators, platform, apps.
- SOPS via KSOPS in the repo-server.
- CI on GitHub runners: render, kubeconform, ansible-lint, gitleaks, OSV-Scanner, flash test. Actions pinned by SHA, minimal permissions.
- Renovate config with the rules from the requirements. Where it runs: changed to self-hosted in step 5 (ADR 0012).
- Done when: a change in Git reaches the cluster without manual steps, all apps "Synced/Healthy".
- Result (2026-12-21): apps `root`, `argocd`, `private` Synced/Healthy, a pushed change reaches the cluster within one poll (180 s) or at once with `ansible/argocd-refresh.yml`. `verify.yml` 29 of 29.
- CI (`.github/workflows/ci.yml`): pre-commit (with zizmor for the workflow), gitleaks over the whole history, `tools/check_manifests.py` (Helm render, kubeconform against the cluster version and pinned schema commits, images by digest), OSV-Scanner, flash test. Everything in the tool image from the same Dockerfile, so the admin machine and CI agree; a clean clone without `.secrets` and the private repo passes.
- Renovate: config checked with `renovate-config-validator` and a local extract run; it finds 50 pins in 9 managers. Merge policy and the decision to self-host it in ADR 0012; recovery of a broken Argo CD in `docs/runbooks/argocd-recovery.md` (step 3 tested on the running cluster).
- Deferred until the repo is public: CodeQL / code scanning (needs GitHub Advanced Security on private repos) and required status checks via branch protection or rulesets. Until then CI minutes count against the free quota for private repos.

## Step 5: Platform

- Envoy Gateway (Gateway API), cert-manager with DNS-01 (domain and token only encrypted in the private repo). Certificate key type decided here; Ed25519 is not available for public certificates (ADR 0011).
  - Result (2026-12-22): Envoy Gateway v1.10.1 (`gitops/apps/envoy-gateway.yaml`, chart from Docker Hub's OCI registry, server-side apply for the large CRDs; images by digest, Renovate group `envoy-gateway`, all with release dates). The Envoy proxy image is the controller's built-in default, pinned by digest upstream, so it moves with the controller. Gateway API CRDs: k3s bundled v1.7.0 standard, Envoy Gateway 1.10 is built for v1.6.1 experimental and ships a safe-upgrade admission policy that refuses experimental over standard. So the chart owns the CRDs: k3s add-on `gateway-api-crd` disabled, the bundled CRDs (no objects) deleted by hand once, before the first sync. `gitops/platform/gateway/`: GatewayClass `envoy` and the shared Gateway `main` (HTTP on port 80, routes from all namespaces), exposed by k3s ServiceLB. Test with a throwaway HTTPRoute: the route's host reaches its backend, any other host gets 404; route removed. `verify.yml` 32 of 32 (new: Gateway API CRDs from Envoy Gateway; the app list check now ignores apps of the private repo). HTTPS listener follows with cert-manager.
  - Result (2026-12-23): cert-manager v1.22.0 (`gitops/apps/cert-manager.yaml`, chart from charts.jetstack.io with CRDs kept on uninstall, Gateway API support on, images by digest; Quay gives no release dates, so the images are grouped with the chart under `timestamp-optional`, ADR 0012). Tested with a self-signed Issuer: a Certificate and one requested by a Gateway annotation both became Ready. Open: DNS-01 issuer (DNS provider and zone-limited token from the owner, SOPS-encrypted in the private repo), certificate key type, HTTPS listener on `main`.
- StorageClasses `local-system` and `local-scratch`, csi-driver-smb (ADR 0013). The **owner** sets up daily snapshots of the media dataset and an own SMB user for the cluster ([guide](guides/truenas-smb-share.md)).
  - Result (2026-12-21): `gitops/platform/local-path/`, local-path-provisioner v0.0.39 from GitOps with one path per class (`/var/lib/local-path`, `/srv/scratch/local-path`); the k3s add-on `local-storage` is disabled (k3s rewrites its ConfigMap). `local-system` is the default class, both create volumes of type `local`. The scratch partition is mounted `nofail`, so the setup script refuses a base directory without the marker `.local-path-root` that Ansible writes on the mounted partition: a cache never fills the system partition. End-to-end test: `ansible/storage-test.yml`. csi-driver-smb deployed 2026-12-22 (`gitops/platform/csi-driver-smb/`, chart 1.20.4, images by digest, all with arm64); login as a KSOPS Secret in the private repo. Test with a throwaway read-only volume: the pod sees the share, a write fails with `Read-only file system`, the kernel reports dialect 3.1.1 and encryption with AES128-GCM (`/proc/fs/cifs/DebugData`). Volumes per workload follow with the workloads, read-only until the old system's writer is stopped.
- kube-prometheus-stack (lean), smartctl-exporter, alerts to Telegram. The **owner** creates the Telegram bot.
  - Result (2026-12-24): kube-prometheus-stack 96.9.5 (`gitops/apps/monitoring.yaml`, `gitops/platform/monitoring/`), lean per ADR 0007. On k3s the kubelet endpoint repeats the API server's metrics; dropping those and unused histograms cut 158k to 54k samples per scrape. About 0.96 GB measured. Grafana without admin and route until Keycloak, Alertmanager without receiver until the Telegram bot exists. smartctl-exporter (chart 0.20.1) and alerts for Pi under-voltage and SoC temperature added the same day. Argo CD metrics with alerts for apps that stay unhealthy or out of sync.
- Disk fill level per partition (system and `scratch`, from node-exporter): Grafana panel with trend, alerts at 80 % and 90 % and on "full within 7 days" (`predict_linear`). Rule `disk-fill`, dashboard "Disk fill" and [runbook](runbooks/disk-full.md) in place (2026-12-24). This shows whether the 50 % / 64–384 GiB rule fits; if not, the cache partition is shrunk in favour of the system (scratch only holds disposable data, so it can be recreated smaller and partition 2 grown online).
- kured, system-upgrade-controller.
  - Result (2026-12-21): `gitops/platform/system-upgrade/` (upstream release manifests, Plans for servers and agents, 03:30 to 04:30) and `gitops/platform/kured/` (04:30 to 06:00, blocked while an upgrade job runs). Renovate moves the k3s version in Ansible, Plans and images in one pull request; `tools/check_manifests.py` fails if they differ.
- Renovate as a daily CronJob for both repos (ADR 0012). The **owner** creates the GitHub App (guide included); its key is SOPS-encrypted.
  - Result (2026-12-21): `gitops/platform/renovate/`, GitHub App with the permissions of the [guide](guides/renovate-github-app.md), token exchange tested (4 cases, also in CI). First runs: both repos processed, pull requests by the app's bot start CI, the 3-day wait shows as status `renovate/stability-days`.
- Kyverno with a policy: pinned images only.
  - Result (2026-12-24): Kyverno 1.20 (`gitops/apps/kyverno.yaml`, about 110 MiB) and the `ValidatingPolicy` `require-image-digest` (`gitops/platform/policies/`), denying pods with images not pinned by digest outside `kube-system`, ephemeral containers and image volumes included. Enforced as a native ValidatingAdmissionPolicy, which Kyverno only generates with pod-controller autogen off. Tested: unpinned pod and `kubectl debug` image denied, pinned admitted, background reports without failures.

## Step 6: Data and backup

- Garage already runs on TrueNAS. The **owner** creates buckets and keys ([guide](guides/truenas-garage-backup.md): `k8s-cnpg` and `k8s-velero`, one key each, quotas, ZFS snapshots of Garage's dataset since Garage has no object lock); the keys are encrypted with SOPS in the private repository (`gitops/backup-s3/`).
- CloudNativePG with backup to S3, Velero with node agent.
- Restore rehearsal: delete a namespace, restore it from backup, record the time.
  - Result (2026-12-30): CloudNativePG backs up the Keycloak database with the Barman Cloud plugin (WAL continuously, base backup daily, [runbook](runbooks/postgres-backup.md)); restore into a throwaway cluster ready in 49 s, data identical. Velero 1.18.3 (chart 12.2.6, `gitops/platform/velero/`) with node agent and Kopia, daily, Secrets excluded, scratch, SMB, `emptyDir`, database and Prometheus volumes skipped ([runbook](runbooks/velero.md)); namespace deleted and restored in 12 s, volume byte-identical. Alerts for both in `gitops/platform/monitoring/resources/backups.yaml`.

## Step 7: Login

- Keycloak via the operator, database via CloudNativePG, configuration via keycloak-config-cli.
- ~~The owner creates the OAuth client at Google~~: Google dropped by the owner 2026-12-29 (passkeys instead).
- SSO for Argo CD and Grafana, `SecurityPolicy` for UIs without their own login.
- Switch off the local Argo CD admin once SSO works; break-glass is SSH with the kubeconfig ([runbook](runbooks/login.md)).
- Done when: login via password and via passkey works, an unknown user is rejected, break-glass access works without Keycloak.
- Progress 2026-12-28: CloudNativePG, Keycloak operator and Keycloak running (`gitops/platform/keycloak*`, `gitops/platform/cloudnative-pg`), reachable through the Gateway; the Gateway drops client-sent forwarding headers. Realm as code, OIDC clients and Google still open.

## Step 8: Showcases

- Homepage (replaces the old dashboard) and URL checks with the blackbox exporter: done 2026-12-28, ahead of steps 6 and 7 (owner decision). Homepage lists every HTTPRoute with `gethomepage.dev` annotations; the routes and probes live in the private repo. No Gatus: uptime stays in Prometheus and Alertmanager.
- podinfo with Argo Rollouts and analysis against Prometheus.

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

## Idea (not planned): agent-driven remediation

Alerts (for example "system partition full within 7 days") go to a coding agent instead of only to Telegram. The agent reads metrics and logs, opens a pull request with the fix (for example a new partition size rule plus the runbook step), CI tests it, the **owner** reviews and merges, Argo CD rolls it out. The agent gets read access to monitoring and write access only via pull requests, never directly to the cluster. Decided later, after step 11.
