# Target architecture: k3s with GitOps on Pi 5 and Pi 4

As of: 2026-12-19 · Status: **approved** (2026-12-20), nothing implemented yet.
Based on: [baseline.md](baseline.md) (today), [requirements.md](requirements.md) (guardrails and decisions). This document turns the requirements into a concrete design. Where the two disagree, requirements.md wins and the conflict is fixed here.

Labels: **decided** = confirmed by the owner. **proposed** = awaiting approval.

## Summary

| Layer | Choice | Status | Why |
|---|---|---|---|
| Nodes | Pi 5 (8 GB) as k3s server, Pi 4 (8 GB) later as worker | decided | Pi 5 has PCIe and more CPU; the Pi 4 stays in production until the migration is done |
| Disks | one NVMe per node on a 52Pi N16, two partitions (system, `scratch`), same layout everywhere | decided | simplest option, every node can run every workload |
| Provisioning | Ansible (flash) → cloud-init → Ansible (node, k3s) → Argo CD | decided | each stage does one thing, everything from the repo |
| Distribution | k3s, official collection `k3s-io/k3s-ansible` | decided | built for ARM and small nodes; Talos on the Pi 5 is only a community port |
| GitOps | Argo CD, app of apps, manages itself | decided | CNCF graduated, close to 60 % of clusters in the CNCF survey 2025 |
| Rollouts | Argo Rollouts, canary with Prometheus analysis, stateless apps only | decided | shows automatic rollback without putting data at risk |
| Ingress | Gateway API with Envoy Gateway, no Ingress objects; k3s Traefik disabled | decided | Gateway API is the successor of Ingress (GA since v1.0, 2023-10); Envoy is graduated, Envoy Gateway speaks only Gateway API and protects UIs without their own login via OIDC |
| Mesh | none for now, Istio ambient as a later stage | proposed | on two 8 GB nodes mostly RAM cost, little gain |
| Certificates | cert-manager, DNS-01 | decided | CNCF graduated, valid certificates even for internal-only names |
| Login | Keycloak (operator), password plus passkey; later LLDAP as user directory for media apps | decided | CNCF incubating, industry standard, everything as code except passkeys |
| Monitoring | kube-prometheus-stack (Prometheus, Alertmanager, Grafana), alerts to Telegram | decided | CNCF graduated, the standard; VictoriaMetrics is not a CNCF project |
| Secrets | SOPS with age, post-quantum recipients | decided | no extra service, protects against "harvest now, decrypt later" |
| Updates | Renovate (self-hosted in the cluster, ADR 0012), kured, system-upgrade-controller | decided | versions live in Git, reboots and k3s upgrades are coordinated |
| Backups | Velero (volumes) and CloudNativePG (databases) to S3 (Garage) on the NAS | decided | Velero does not back up running databases consistently |
| Scanning | OSV-Scanner in CI, Kubescape and Kyverno in the cluster | decided | Trivy was compromised in March 2026; chosen by CNCF status and backing |
| Repos | public monorepo, private repo for private workloads | decided | private content stays private, not just encrypted |
| CI | GitHub-hosted runners without cluster access | decided | free for public repos; Argo CD pulls, CI never reaches into the home network |

Honest limits: a k3s server with SQLite is not HA. If the Pi 5 fails, the cluster is down until it is rebuilt; rebuilding from Git and backup is part of the showcase. Canary only covers stateless apps.

---

## 1. Topology and migration

| Node | Role | Hardware | From |
|---|---|---|---|
| Pi 5 | k3s server (control plane, SQLite) and workloads | 8 GB, 52Pi N16, one NVMe | build |
| Pi 4 | k3s agent (worker) | 8 GB, NVMe via USB or existing SSD | after the migration, wiped and rebuilt |

The Pi 4 is in production today and stays untouched until its services run on the Pi 5. Since two systems must never write the same data, services move one at a time:

| Step | Pi 4 | Pi 5 |
|---|---|---|
| A: platform | runs unchanged | stages 0–3, platform and showcase apps with test data, hardware acceptance test |
| B: service by service | stop the service, data stays as the way back | copy data, start the service, verify |
| C: wrap-up, after 2–4 stable weeks | wiped, stages 0–2 as agent | – |

A service is only down during its own move. A way back exists until step C: stop the service on the Pi 5, start it again on the Pi 4.

Moving the second SSD between machines, as in the earlier draft, is no longer needed: every node has its own `scratch` partition.

## 2. Provisioning stages

| Stage | Tool | Runs on | Result |
|---|---|---|---|
| 0 Flash | Ansible play | admin machine, NVMe in a USB adapter | disk checked (ID, not the system disk, not mounted, size), pinned image verified by SHA256 and written, partitions created, `user-data` and `config.txt` placed |
| 1 First boot | cloud-init | node | hostname, user, two SSH keys, no password login |
| 2 Node | Ansible | admin machine against the node | packages, mounts, hardening, k3s as server or agent; on the first server only, a one-time install of Argo CD, the age key and the root app |
| 3 Cluster | Argo CD | cluster | everything else from Git, in sync waves: CRDs → operators → platform → apps |

The only manual step outside the code: provide the age key from its offline backup.

**N16 settings** per the vendor wiki ([EP-0180, oldid=15904](https://wiki.52pi.com/index.php?title=EP-0180&oldid=15904)): `dtparam=pciex1` in `config.txt`, EEPROM `BOOT_ORDER=0xf416`, PCIe Gen 2 (default). Whether the Pi 5 boots straight from the NVMe behind the board is proven by the boot test in the acceptance test. If not: boot partition on microSD, `/` on the NVMe; the card is only read at boot.

**Kernel parameters for k3s:** `cgroup_enable=cpuset cgroup_memory=1 cgroup_enable=memory` in `cmdline.txt`. The Pi 4 lacks this today.

## 3. Storage

| Location | Content | Access in the cluster |
|---|---|---|
| NVMe, system partition | OS, k3s (SQLite, images, pod logs), app configuration, databases, Prometheus TSDB | local-path-provisioner, StorageClass `local-system` |
| NVMe, `scratch` partition | large, transient data (cache) | local-path-provisioner, StorageClass `local-scratch` |
| TrueNAS, SMB3 | media files (same share as the desktop clients, own user, encrypted, ADR 0013) | csi-driver-smb |
| TrueNAS, S3 (Garage) | backups | Velero, CloudNativePG |

- A local volume stays on the node where it was created. local-path sets a nodeAffinity for that. Moving a service to another node goes through backup and restore.
- local-path must create volumes of type `local`, not `hostPath`, otherwise Velero cannot back them up ([Velero FSB docs](https://velero.io/docs/v1.18/file-system-backup/)).
- App SQLite databases stay local. SQLite over NFS or SMB leads to locking problems ([Red Hat](https://access.redhat.com/solutions/120733)).
- Capacity: private data is about 30 GB today. A 128 GB disk will get tight; a new disk is bought when needed.

**Write load:** about 15 GB per day on the boot SSD today (baseline.md). At 40 TBW (P300) that lasts about 7 years, at 600 TBW over 100. It is reduced anyway: journald in RAM only, no rsyslog, capped pod logs (`container-log-max-size=10Mi`, `container-log-max-files=2`), short Prometheus retention, `noatime`, zram instead of a swap file, weekly `fstrim`.

## 4. Platform components

### Tools with numbers

Retrieved 2026-12-16 (release data) and 2026-12-19 (stars added later). CNCF status: [cncf/landscape](https://github.com/cncf/landscape/blob/master/landscape.yml). Stars and releases: GitHub API. RAM: estimates from the sources in the footnotes, measured after the build.

| Tool | Purpose | CNCF (since) | Stars | Latest release | RAM (estimate) |
|---|---|---|---|---|---|
| k3s | Kubernetes | sandbox (2020-08) | 34.7k | v1.37.3+k3s1 | 1.0–1.6 GB incl. OS ¹ |
| Argo CD | GitOps | graduated (2022-12) | 24.8k | v3.6.7 | 0.4–0.7 GB ² |
| Argo Rollouts | canary | part of Argo | 3.7k | v1.11.0 | ~0.1 GB |
| Envoy Gateway | Gateway API | part of Envoy (graduated) | 3.2k | v1.10.1 | ~0.2 GB |
| cert-manager | certificates | graduated (2024-09) | 14.2k | v1.22.0 | ~0.1 GB |
| Keycloak | login (OIDC) | incubating (2023-04) | 38.5k | – | 0.5–0.8 GB plus Postgres ³ |
| Prometheus | metrics | graduated (2018-08) | 68.4k | v3.17.0 | 0.48 GB measured (2026-12-24, 54k samples per scrape) |
| Grafana | dashboards | – (Grafana Labs) | 78.6k | v13.4.0 | 0.38 GB measured (2026-12-24, chart dashboards) |
| SOPS | secrets | sandbox (2023-05) | 24.1k | v3.13.3 | 0 (inside the Argo CD repo-server) |
| Velero | volume backup | sandbox (2026-03) | 10.4k | v1.18.5 | 0.15–0.3 GB |
| CloudNativePG | Postgres | incubating (2026-11) | 9.7k | v1.31.0 | operator ~0.1 GB, 0.2–0.5 GB per database |
| csi-driver-smb | SMB | Kubernetes SIG | 0.7k | v1.20.4 ⁵ | ~0.05 GB |
| Kyverno | policies | graduated | 8.5k | v1.20.0 | ~0.11 GB measured (2026-12-24, three controllers) |
| Kubescape | cluster and image scanning | incubating (2025-02) | 12.1k | – | ~0.3–0.5 GB ⁴ |
| Renovate | updates | – (Mend) | 23.5k | 45.38.0 | short daily CronJob (ADR 0012) |
| OSV-Scanner | scanning in CI | – (Google) | 11.8k | – | 0 (CI) |

"–" for release: not collected for the tools added later; pinned at install time anyway.

¹ [k3s resource profiling](https://docs.k3s.io/reference/resource-profiling): 1,588 MB on a Pi 4B with SQLite and a simple workload.
² Homelab measurement, about 200 MB for controller and repo-server after the base install ([source](https://anshulbisen.pages.dev/blog/argocd-single-node-k3s-overkill-or-right)).
³ Keycloak runs on the JVM (Quarkus); memory is set via heap limits and measured during the build.
⁴ Rough estimate without a solid source; will be measured.
⁵ Retrieved 2026-12-22; replaces csi-driver-nfs after the decision for SMB (ADR 0013).

Rejected, with reasons:
- **ingress-nginx:** retired since March 2026 ([Kubernetes blog](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)).
- **VictoriaMetrics:** not a CNCF project.
- **Trivy:** compromised in March 2026 through stolen credentials ([GHSA-69fq-xp46-6x23](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23)).
- **Sealed Secrets, External Secrets Operator:** Sealed Secrets ties the key to the cluster; ESO needs a separate vault. SOPS needs no extra service.
- **Talos:** only a community port on the Pi 5 (RP1 driver not in the mainline kernel). Possible later as a separate cluster on officially supported hardware.

### Ingress and certificates (decided)

- Envoy Gateway implements Gateway API. The Traefik bundled with k3s is disabled so there is exactly one entry point.
- UIs without their own login (e.g. Prometheus, Alertmanager) are protected by a `SecurityPolicy` with OIDC against Keycloak. Apps with their own OIDC (Argo CD, Grafana) talk to Keycloak directly.
- cert-manager obtains certificates via DNS-01, so internal-only names get valid certificates too. The domain lives only in the private repo.
- Public access to individual services later via Cloudflare Tunnel, without an open port on the router.

### Login

Decided, details in requirements.md section 13.

- Keycloak via the official operator, database via CloudNativePG with backup to S3.
- Configuration via keycloak-config-cli as a job: realm, clients, groups, login flows. The user list (email, groups) lives in the private repo and doubles as the allow list.
- Everyone signs in with password or their own registered passkey; no external identity provider (Google dropped 2026-12-29), so login works without internet. Long SSO sessions bridge short outages.
- Access per app and person via groups.
- Exception to code: the passkeys (user data, included in the database backup).
- Later for Jellyfin, Jellyseerr and co.: LLDAP as user directory with users as code; Keycloak federates it, Jellyfin uses LDAP (its apps need user and password).
- Break-glass access without Keycloak: SSH to the node with its kubeconfig. The local Argo CD admin is switched off once SSO works ([runbook](runbooks/login.md)).
- Build order: platform first without SSO, then Keycloak, then switch apps to OIDC one by one.

### Observability

- kube-prometheus-stack, slimmed down: 7 days retention, 60 s scrape interval, unneeded metrics dropped.
- Additionally: smartctl-exporter (wear, errors), Pi throttling, Argo CD and Rollouts metrics.
- Alerts via Alertmanager to Telegram; Argo CD reports sync failures there too.
- OpenTelemetry once traces or a collector are added. Log storage is still open.

### Updates

| What | How |
|---|---|
| OS updates (Debian and the Raspberry Pi archive, kernel included) | `unattended-upgrades` without reboot; kured reboots nodes one at a time in a night window; [runbook](runbooks/node-updates.md) |
| k3s | system-upgrade-controller, version in Git; Renovate merges patches, minors as pull requests (ADR 0012) |
| Images, charts, actions | Renovate; patches and minors automatically after a 3-day wait, majors and Argo CD minors as pull requests, security fixes immediately (ADR 0012) |

The reasoning for the 3 days, with sources, is in ADR 0004.

### Backup and disaster recovery

- Velero backs up volumes (Kopia) to S3, CloudNativePG backs up databases (Barman Cloud plugin) with point-in-time recovery.
- The cluster itself is not backed up: it is rebuilt from Git.
- Outside the cluster: the age key, backed up offline.
- Goal and showcase: new disk, stages 0–3, data restored from backup. The time is measured and documented in the README. Restores are rehearsed regularly.
- Honestly: the NAS is in the same house. An off-site copy is still missing and costs money; the owner decides.

### Security and supply chain

- Pinning: actions by commit SHA, images by digest, charts by version. Kyverno rejects pods with unpinned images.
- CI (in place): render manifests and validate with kubeconform, ansible-lint, gitleaks, OSV-Scanner on dependencies and images, CodeQL for own code. Required checks and branch protection on `main`.
- In the cluster (proposed): Kubescape continuously checks configuration and images and exports metrics to Prometheus. Falco as a later stage.
- GitHub push protection and secret scanning on top of gitleaks.

## 5. RAM budget

Two nodes with 8 GB each, 16 GB in total. For comparison: the Docker stack uses 2.9 GB today.

| Block | GB (estimate) |
|---|---|
| OS and k3s server (Pi 5) | 1.4 |
| OS and k3s agent (Pi 4) | 0.6 |
| Argo CD and Rollouts | 0.7 |
| Envoy Gateway, cert-manager | 0.3 |
| Monitoring (Prometheus, Alertmanager, Grafana, exporters) | 1.3 |
| Keycloak with Postgres | 1.0 |
| CNPG operator, Velero, kured, system-upgrade-controller, csi-driver-smb | 0.6 |
| Kyverno, Kubescape | 0.7 |
| **Platform** | **~6.6** |
| private workloads (today's scope without legacy) | 2.5 |
| podinfo, Homepage, blackbox exporter | 0.2 |
| **Total** | **~9.3 of 16 GB** |

Until the Pi 4 joins, the Pi 5 carries everything alone. For step B that means: platform without Kubescape and with a small Prometheus, apps one after another. Measured with `kubectl top` after every step.

## 6. Repositories

| Public monorepo | Private repo |
|---|---|
| `bootstrap/` (flashing, cloud-init), `ansible/`, `gitops/`, `docs/` with ADRs | private workloads, inventory of the old system, real hostnames and addresses |
| platform, showcase apps (podinfo, Homepage; Keycloak shows database and backup) | user list for Keycloak, domain |
| one Argo CD app pointing to the private repo | secrets of the private apps, encrypted with SOPS |

Layout of the public repo, by layer instead of by device:

```
bootstrap/raspberry-pi/   flashing, cloud-init templates (Pi only)
bootstrap/proxmox/        later: VM as code
ansible/inventory/        nodes, groups by role (server, agent) and hardware (rpi, vm)
ansible/roles/            generic roles; Pi roles only run for the group rpi
gitops/                   hardware-agnostic; placement via node labels
docs/                     architecture, plan, ADRs
```

Both repos sit next to each other locally and share the same base name:

```
homelab/           public: platform, docs, tooling
homelab-private/   private: workloads, inventory with real addresses, inventory of the old system
```

- Ansible in the public repo gets the real inventory via `-i ../homelab-private/ansible/inventory`. The public repo only holds an example inventory.
- The tool container and the checks exist once, in the public repo; the private repo uses `../homelab/tools/wz`.
- Argo CD reads the private repo with a read-only deploy key stored encrypted in the public repo.
- The public repo starts with an empty history. The history of the old system stays private; its secrets are rotated during the migration.
- Before every push: gitleaks as a pre-commit hook and in CI, plus a check that every `*.sops.yaml` is encrypted.

## 7. Testing

Principle: test up front what is cheap to test, everything else directly on the Pi 5. No effort on test environments that cost more than a run on the real hardware.

| Stage | What is checked | Where | Duration (estimate) |
|---|---|---|---|
| Static | lint (ansible-lint, yamllint), render manifests and validate against schemas (kubeconform), gitleaks, SOPS file check | CI on every push | 1–2 min |
| Flashing | the flash play writes to an image file instead of a disk; a test checks partitions, `config.txt`, `user-data` | admin machine or CI | 1–2 min |
| Cluster | k3s in containers (k3d), Argo CD bootstrap, all apps "Synced/Healthy", login flow with a local test user | CI on GitHub arm64 runners | about 15 min, only if easy to build |
| Hardware | everything from OS and SSH up on the Pi 5 | Pi 5 | at every larger step |

Deliberately left out: a VM for stages 1–2 (more effort than a run on the Pi) and a maintenance disk for flashing without swapping disks (it would itself need a way back). The NVMe is only moved for a rebuild or in a disaster.

**Repeating on the hardware without swapping disks:**
- Ansible is idempotent: a second run must report 0 changes. That is the idempotence test.
- A reset play removes k3s and everything above it (the k3s-ansible collection ships one). The normal run then rebuilds the cluster up to Argo CD and the apps. This replaces a full run from stage 2 without flashing.
- Only stages 0 and 1 (flashing, cloud-init) need the disk moved.

**Checking and debugging from the coding session:** the Pi runs headless. Once SSH is up, the agent checks and debugs on its own via SSH, Ansible and kubectl from the admin machine: services, logs, kernel log, cluster state, Argo CD, login. This uses a dedicated SSH key and an SSH config entry `pi5`. A verify play (`ansible/verify.yml`) bundles the checks so every run is checked the same way.

Limit: if the Pi does not boot far enough for SSH, the agent sees nothing. Then only a monitor or the Pi 5 UART debug port with a debug probe helps. Both are connected only when needed.

## 8. Decided on 2026-12-20, open items

Decided (details in requirements.md, sections 14 and 15): no NVMe purchase, the Pi 5 starts with the second P300. Scanners as above. No log storage for now. Off-site backup later. Flashing via Ansible with a manual guide as fallback. Workloads: section 14 of the requirements.

Also decided: no extra app as a database showcase; Keycloak with CloudNativePG covers that.

Open: nothing. The x86 worker on Proxmox is a later stage (requirements.md section 16).

Approved on 2026-12-20. The implementation plan is in [implementation-plan.md](implementation-plan.md).
