# Requirements and guardrails

As of: 2026-12-19. Collects everything that has to be settled before the build. Decisions with reasoning move to `docs/adr/` as ADRs during the build. Open items are at the end.

## 1. Principles

- **Everything as code.** From flashing the disk to the app. Manual work only where there is no technical alternative, and then documented.
- **Ephemeral where it makes sense.** Node, disk and cluster are replaceable. State exists only in named places, and each of them has a backup and a tested restore.
- **Reasons belong next to values.** Every non-obvious setting gets a short comment pointing to an ADR. Goal: a year from now, a human or an agent understands why the value is what it is.
- **Simple first.** The lean variant first, extensions later as a separate step.
- **Official releases only.** No unofficial ports, no community forks for core components.
- **Hardware-agnostic.** The repo is organized by layer, not by device. Hardware specifics (Pi firmware, `config.txt`, later Proxmox) live only in their own folders under `bootstrap/`, in their own Ansible roles and in the inventory. Everything from k3s up runs on any node, whether Pi 5, Pi 4 or VM. Where an app needs specific hardware, node labels control it, not hostnames.

### Tool selection criteria (in this order)

1. CNCF status (graduated before incubating before sandbox).
2. Reputation and backing: known organization, several maintainers, active releases.
3. Free open-source license.
4. Official ARM64 images, fits into the RAM of a Pi.
5. Replaceable: speaks open standards, no lock-in.
6. Close to standards: OCI, OIDC, OpenTelemetry, Prometheus format, Gateway API, CSI, SBOM (SPDX or CycloneDX).

## 2. Layers

| Stage | Tool | Task |
|---|---|---|
| 0 Flash | Ansible, locally on the admin machine | check the target disk (ID, not the system disk, not mounted, size), download the pinned image and verify its SHA256, write, partition, place `user-data` and `config.txt` |
| 1 First boot | cloud-init (Raspberry Pi OS Trixie) | hostname, user, two SSH keys, no password login. Nothing else |
| 2 Node | Ansible | packages, disks, hardening, k3s as server or agent, on the first server a one-time install of Argo CD and the root app |
| 3 Cluster | Argo CD | everything in the cluster from Git, Argo CD manages itself |

No Terraform/OpenTofu: there is no API through which resources are created.

## 3. Repositories

- **Public:** one monorepo with `bootstrap/`, `ansible/`, `gitops/`, `docs/`. Reasons: the layers are coupled (node layout, labels), a change stays one commit, and readers see the whole chain.
- **Private:** a separate GitHub repo for private workloads only. The public repo holds a single Argo CD app pointing to it. It is visible that private workloads exist, not which ones.
- **No plaintext secrets in any repo.** Domain and other personal details only in the private repo or encrypted.

## 4. Hardware and nodes

- Pi 5 (8 GB) as the first server. The Pi 4 (8 GB) joins later as a worker after being wiped.
- 52Pi N16 quad NVMe board. Settings per the vendor wiki (version of 2025-05-28, [EP-0180, oldid=15904](https://wiki.52pi.com/index.php?title=EP-0180&oldid=15904)): `dtparam=pciex1`, EEPROM `BOOT_ORDER=0xf416`. **PCIe stays at Gen 2** (certified); Gen 3 gains nothing behind 1 GbE and is considered unstable.
- Power supply: USB PD, available (up to about 100 W), the vendor recommends up to 65 W.
- **One NVMe per node, two partitions:** system (OS, k3s, images, app configuration) and `scratch` for large, transient data. A separate file system for it, so a full cache cannot push the node into disk pressure.
- Every node gets the same layout. So every node can run every workload; a volume stays on the node where it was created.
- A second disk per node: later extension.
- **Acceptance test** for every new disk and node (as a script in the repo): a few hours of write/read testing with checksums under CPU load, while checking the kernel log (NVMe, PCIe AER), SMART, temperature and `vcgencmd get_throttled`.
- In operation: SMART values (wear, errors) and throttling as Prometheus metrics with alerts. Wear shows up early and the disk is replaced before it fails.

## 5. Operating system

- Raspberry Pi OS Lite 64-bit (Trixie), same version on all nodes.
- `unattended-upgrades` for every update the node's sources offer (Debian security, point releases, stable-updates, the Raspberry Pi archive with kernel and firmware), no automatic reboot. Debian majors stay manual (reflash). Recovery: [runbook](runbooks/node-updates.md). kured coordinates reboots in the cluster, node by node in a night window.
- Reduce write load: journald in RAM only, no rsyslog, log limits for kubelet/containerd, `noatime`, weekly `fstrim`.

## 6. Kubernetes

- k3s, single server with SQLite. Installed via the official collection `k3s-io/k3s-ansible`.
- k3s updates via the system-upgrade-controller; the version lives in Git, Renovate bumps it via pull request.
- Talos: only with official support. It cannot join a k3s cluster; possible later as a separate cluster on the Pi 4.

## 7. Storage and backup

- Local volumes via local-path-provisioner on the system or `scratch` partition.
- Media from TrueNAS over SMB3, in the cluster via `csi-driver-smb` with an own user and encryption (ADR 0013). Desktop clients use the same share.
- S3 on the NAS as backup target: Garage already runs there and is used (separate bucket and key per purpose). Velero for volumes, CloudNativePG for databases.
- Possible later: a copy at a cloud provider, shared by all workloads. Criteria: low cost, high availability, client-side encryption.
- **Disaster recovery as a goal:** new disk, run stages 0 to 3, data comes back from the backup automatically. The time to the previous state is measured and documented.
- Backed up outside the cluster: the age key (offline backup). Without it no restore is possible.

## 8. Secrets and encryption

**Mandatory (owner, 2026-12-20):** everything sensitive is post-quantum encrypted, without exception. Threat model: "harvest now, decrypt later" must gain nothing.

| What | How | Post-quantum |
|---|---|---|
| Secrets in the repo | SOPS v3.13 or later with age recipient `age1pq1…` (ML-KEM-768 + X25519). A check in pre-commit and CI rejects every file with a classic X25519 recipient | yes, verified on 2026-12-20 with sops 3.13.3 and age 1.4.0 |
| age key | outside the repository with an offline backup, and in the cluster as Secret `argocd/sops-age` for KSOPS (owner decision 2026-12-20). Never in Git; gitleaks with a custom rule for PQ keys prevents that. | – (only over SSH with post-quantum key exchange to the node) |
| SSH | key exchange `mlkem768x25519-sha256` only, host and user keys Ed25519 only, AES-GCM (ADR 0011); enforced at first boot and via Ansible. Private SSH keys never in the repo, public keys may be | key exchange yes. Signatures (Ed25519) are classic; they only protect authentication and cannot be used later to decrypt anything |
| GitHub secrets | none. CI needs no secrets (no cluster access); Renovate runs in the cluster with its key SOPS-encrypted (ADR 0012). GitHub encrypts secrets classically, so none are stored there | – |
| Backups | Velero (Kopia) encrypts client-side with a symmetric cipher (AES-256-GCM, considered quantum-safe), the password is in the repo via SOPS. CloudNativePG (Barman Cloud) does not encrypt client-side; its backups therefore stay on Garage in the home network | Velero yes; CNPG only in the home network, off-site only with additional encryption |
| Off-site backups (later) | only client-side symmetric encryption, key via SOPS. The provider never sees plaintext | yes |
| Network traffic | TLS with hybrid key exchange `X25519MLKEM768` where gateway and clients support it | to be checked during the build |

- Where possible, no secret in Git at all: operators generate passwords themselves (e.g. CloudNativePG).
- Secrets of the old system are rotated during the migration. Its Git history stays private.

## 9. Supply chain and CI

- **Pin everything immutably:** GitHub Actions by commit SHA, container images by digest, Helm charts by fixed version. Renovate maintains the pins.
- Renovate self-hosted as a CronJob in the cluster, authenticated as an own GitHub App (ADR 0012).
  - Patches and minors automatically, no earlier than a waiting period (`minimumReleaseAge`). Reasoning with sources in ADR 0004, short reference as a comment in `renovate.json5`.
  - Majors, Argo CD minors and k3s minors always as pull requests.
  - Known vulnerabilities immediately and automatically once CI is green (`vulnerabilityAlerts`).
- CI on GitHub runners (free for public repos): render and validate manifests, lint, scans. Required checks before merge, branch protection on `main`.
- CI has no cluster access and no cloud credentials. Workflows with minimal permissions.
- Secret scanning: gitleaks plus GitHub push protection.

## 10. Security scanning

Candidates (CNCF status per landscape of 2026-12-16, stars of 2026-12-19); selection decided in section 15:

| Tool | Purpose | CNCF | Backer | Stars |
|---|---|---|---|---|
| Kubescape | cluster configuration, images | incubating | ARMO | 12.1k |
| Kyverno | policies in the cluster (e.g. only signed/pinned images) | graduated | Nirmata | 8.5k |
| Falco | runtime detection | graduated | Sysdig | 9.7k |
| OSV-Scanner | dependencies and container images | – | Google | 11.8k |
| Grype | container images | – | Anchore | 13.5k |
| Trivy | images, configuration | – | Aqua | 41.2k |

Trivy was compromised in March 2026 through stolen credentials ([GHSA-69fq-xp46-6x23](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23)).

## 11. Observability

- Prometheus (graduated), Grafana, Alertmanager via kube-prometheus-stack, configured lean (short retention, longer scrape interval, drop unneeded metrics).
- OpenTelemetry (graduated) as the standard once traces or a collector are added.
- Notifications: Alertmanager and Argo CD to Telegram.
- Must be visible: state of nodes, disks (SMART), updates (OS, k3s, apps), sync status, rollouts.

## 12. Delivery

- Argo CD with app of apps and sync waves.
- Argo Rollouts with canary and analysis via Prometheus, for stateless showcase apps (e.g. podinfo). No automatic rollback for apps with database migrations.

## 13. Login and access

Requirements:
- Works without internet (local accounts).
- ~~Google as an additional login option~~: dropped by the owner 2026-12-29. Users exist in Keycloak anyway, so Google would only replace the password; a passkey does that and works offline.
- One account per person for media apps too (Jellyfin and its apps need user and password, no SSO): a shared user directory (LDAP), users as code like Keycloak's (owner 2026-12-29).
- Access controllable per workload and per person.
- Configuration as code; losing the database must not lock anyone out.
- Suitable later for publicly reachable services.
- Break-glass access independent of the login service: SSH to the node with its kubeconfig. The local Argo CD admin is switched off once SSO works ([runbook](runbooks/login.md)).

Decided (2026-12-19, confirmed by the owner on the condition "everything as code"): **Keycloak** as the central login service (broker).
- Users and groups as code (email, groups, only in the private repo because personal). Only these users may sign in.
- Password plus passkey per user; no external identity provider (Google dropped 2026-12-29).
- Later, for Jellyfin, Jellyseerr and co.: LLDAP as the user directory, users and groups as code (bootstrap from the private repo, passwords via SOPS); Keycloak reads users from it (LDAP federation), Jellyfin through its LDAP plugin. Not built yet.
- For the offline case every user registers a passkey. Long SSO sessions so existing logins survive an outage.
- Apps speak only OIDC. The login service stays replaceable.
- Compared: Authentik (meets everything, not CNCF), Authelia and Pocket ID (no Google integration), Dex (no own user management with passkeys), Zitadel (not CNCF).

As code, and where not:
- Operated via the official Keycloak operator, database via CloudNativePG.
- Realm, clients, groups, roles, login flows and user list via keycloak-config-cli (idempotent, runs as a job on every sync). Client secrets via SOPS.
- ~~Exception 1: the OAuth client at Google~~ (Google dropped 2026-12-29).
- **Exception:** passkeys are user data (the private key lives on the user's device). They are stored in the database and covered by the CNPG backup. If the database is lost, everything else is rebuilt from code; only the passkeys are registered again.

## 14. Workloads

| Workload | Where |
|---|---|
| Homepage (dashboard, replaces the old one), podinfo; URL checks with the blackbox exporter | public repo, showcase |
| Keycloak with CloudNativePG | public repo; also shows database, backup and restore |
| private workloads | private repo; publicly only their existence is stated |
| media server, DNS filter, Home Assistant | stay on Proxmox, not in the cluster |

- No extra app just for show; more showcases only if they are actually used.
- AI and compute-heavy apps (e.g. image recognition, OCR) do not belong on the Pis. Possible later: a VM on Proxmox as an x86 worker (section 16).

## 15. Decisions of 2026-12-20

- NVMe: no purchase. The Pi 5 starts with the second, unused Patriot P300 128 GB. A new disk only on failure or at a good price.
- Scanners: OSV-Scanner in CI, Kyverno and Kubescape in the cluster. Kubescape only once the Pi 4 as worker frees up RAM.
- Log storage: none for now. Later as a separate step.
- Off-site backup: later, with a cost estimate.
- Flashing: Ansible play on the admin machine with confirmation of the target device, plus a guide for the manual route with Raspberry Pi Imager.

## 16. Later: x86 worker on Proxmox

Idea (2026-12-20, not decided yet): a VM on the Proxmox host (Intel i5 8th gen, iGPU UHD 630 with Quick Sync) joins the cluster as an x86 worker for compute- and RAM-hungry workloads.
- A mixed arm64 and amd64 cluster is normal with k3s. Almost all images are multi-arch; Kyverno or CI checks that every image has both architectures or is pinned via `kubernetes.io/arch`.
- iGPU: passed through to the VM (fully or via GVT-g; whether that works with the current Proxmox kernel is to be checked). In the cluster via Node Feature Discovery (Kubernetes SIG) and the Intel GPU device plugin (Intel). Use: transcoding, image recognition with OpenVINO (e.g. Immich).
- VM as code, candidates: Crossplane (CNCF graduated since 2025-11) with the community provider for Proxmox, OpenTofu with the bpg provider, or the Ansible module for Proxmox. None of the three has an official provider from the vendor. Decided when the step comes up.
- Security: the Proxmox API token only gets permissions on its own resource pool, not on the whole host.

## 17. Open decisions

- None. New items are added during the build.
