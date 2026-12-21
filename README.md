# Homelab

**Bare metal to running apps, entirely from this repository.** A Kubernetes platform on Raspberry Pi hardware that flashes its own disks, configures its own nodes, deploys itself through GitOps and keeps itself up to date, with every step tested and every decision written down.

[![CI](https://github.com/mxkramb/homelab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/mxkramb/homelab/actions/workflows/ci.yml)
[![k3s](https://img.shields.io/badge/dynamic/yaml?url=https%3A%2F%2Fraw.githubusercontent.com%2Fmxkramb%2Fhomelab%2Fmain%2Fansible%2Finventory%2Fgroup_vars%2Fk3s_cluster.yml&query=%24.k3s_version&label=k3s&logo=k3s&logoColor=white&color=FFC61C)](ansible/inventory/group_vars/k3s_cluster.yml)
[![Argo CD chart](https://img.shields.io/badge/dynamic/yaml?url=https%3A%2F%2Fraw.githubusercontent.com%2Fmxkramb%2Fhomelab%2Fmain%2Fgitops%2Fapps%2Fargocd.yaml&query=%24.spec.sources%5B0%5D.targetRevision&label=Argo%20CD%20chart&logo=argo&logoColor=white&color=EF7B4D)](gitops/apps/argocd.yaml)
[![GitOps](https://img.shields.io/badge/GitOps-Argo%20CD-EF7B4D?logo=argo&logoColor=white)](gitops/)
[![Ansible](https://img.shields.io/badge/config-Ansible-EE0000?logo=ansible&logoColor=white)](ansible/)
[![Secrets](https://img.shields.io/badge/secrets-SOPS%20%2B%20age%20ML--KEM--768-5C2D91?logo=letsencrypt&logoColor=white)](docs/adr/0003-post-quantum-secrets.md)
[![SSH](https://img.shields.io/badge/SSH-ML--KEM%20key%20exchange%20only-5C2D91?logo=openssh&logoColor=white)](docs/adr/0011-ed25519-signatures.md)
[![Renovate](https://img.shields.io/badge/updates-Renovate%2C%20self--hosted-1A1F6C?logo=renovatebot&logoColor=white)](docs/adr/0012-self-hosted-renovate-and-automerge.md)
[![pinned](https://img.shields.io/badge/supply%20chain-pinned%20by%20digest%20%26%20SHA-2EA44F?logo=githubactions&logoColor=white)](docs/adr/0004-pinning-and-renovate.md)
[![ADRs](https://img.shields.io/badge/decisions-12%20ADRs-555?logo=readthedocs&logoColor=white)](docs/adr/)

## Highlights

- **One repository, every layer.** Disk image, first boot, node hardening, Kubernetes, the GitOps controller and everything it deploys. Rebuilding the cluster takes one playbook and about two minutes.
- **Git is the only way in.** After a one-time bootstrap, Argo CD manages itself and the rest of the cluster. CI never touches the cluster; the cluster pulls.
- **Post-quantum by default.** Secrets in Git are encrypted to hybrid ML-KEM-768 recipients, SSH accepts only post-quantum key exchange, the Kubernetes API negotiates X25519MLKEM768.
- **Supply chain treated as an attack surface.** Every action, hook, image and chart is pinned by commit or digest, updates wait three days, CI scans the whole history for secrets and every dependency for known vulnerabilities.
- **Updates without babysitting.** Patches and minors merge themselves once CI is green; majors and anything that could break the control plane come as pull requests.
- **Tested, not assumed.** Flashing is tested against a disk image, every node is checked by a 29-point verify playbook, every manifest is rendered and validated against the cluster's Kubernetes version before it can merge.

## How it fits together

```mermaid
flowchart TB
  subgraph S1["① Bootstrap · from the laptop"]
    direction LR
    flash["flash.yml<br/>verified OS image → NVMe"] --> init["cloud-init<br/>admin user, keys, PQ-only sshd"]
  end

  subgraph S2["② Configure · Ansible"]
    direction LR
    base["node base<br/>hardening, mounts, low write load"] --> k3s["k3s<br/>official collection"] --> once["Argo CD bootstrap<br/>once"]
  end

  subgraph S3["③ Reconcile · GitOps"]
    direction LR
    argo["Argo CD<br/>manages itself"] --> apps["platform & apps<br/>sync waves"]
    ksops["KSOPS<br/>decrypts SOPS"] -.- argo
  end

  subgraph S4["④ Update loop"]
    direction LR
    ren["Renovate<br/>daily, in-cluster"] --> pr["pull request"] --> ci["CI<br/>lint · secrets · render · CVEs"] --> main[("Git main")]
  end

  S1 --> S2 -->|"hands over once"| S3
  S3 -.->|"runs Renovate"| S4
  S4 ==>|"Argo CD pulls main every 3 min"| S3
  S4 -.->|"k3s version"| suc["system-upgrade-controller"] -.->|"upgrades k3s"| S2

  classDef planned stroke-dasharray: 5 5
  class ren,suc planned
```

Dashed: planned for the platform step (see [status](#status)). Private workloads live in a separate private repository; Argo CD pulls it in through a single app, so this repository shows the platform without exposing what runs on it.

## Status

| Step | | Result |
|---|---|---|
| 0 Repo foundation | ✅ | structure, linting, secret scanning, post-quantum SOPS |
| 1 Image and flashing | ✅ | NVMe flashed from a pinned image, node reachable over PQ-only SSH |
| 2 Node base | ✅ | hardened OS, reduced write load, 2-hour hardware acceptance test |
| 3 k3s | ✅ | single-server cluster, reset and rebuild in about 2 minutes |
| 4 GitOps | ✅ | Argo CD manages itself, KSOPS, CI, Renovate config |
| 5 Platform | ⬜ | Gateway API, certificates, storage, monitoring, self-hosted Renovate, upgrades |
| 6 Data and backup | ⬜ | CloudNativePG, Velero, S3 on the NAS, restore rehearsed |
| 7 Login | ⬜ | Keycloak, SSO for Argo CD and Grafana |
| 8 Showcases | ⬜ | status page, canary rollouts |
| 9–10 Migration, second node | ⬜ | private services moved, a second node joins |
| 11 Wrap-up | ⬜ | disaster recovery rehearsal with timing |

Details and findings per step: [implementation plan](docs/implementation-plan.md).

## Design decisions

Every non-obvious choice has an [architecture decision record](docs/adr/) with the options considered and the sources.

| Area | Choice | Why, in one line | ADR |
|---|---|---|---|
| Distribution | k3s | built for ARM and small nodes, official Ansible collection | [0002](docs/adr/0002-k3s.md) |
| Secrets | SOPS + age, post-quantum recipients only | no extra service, safe against harvest-now-decrypt-later | [0003](docs/adr/0003-post-quantum-secrets.md) |
| Supply chain | pin everything, 3-day release age | moved tags were a real attack in 2026 | [0004](docs/adr/0004-pinning-and-renovate.md) |
| Ingress | Gateway API with Envoy Gateway | the successor of Ingress | [0005](docs/adr/0005-gateway-api.md) |
| Scanning | OSV-Scanner, Kyverno, Kubescape | chosen by CNCF status and backing | [0008](docs/adr/0008-security-scanning.md) |
| Tooling | every tool in one pinned container | the laptop and CI run identical versions | [0009](docs/adr/0009-tools-in-container.md) |
| Signatures | Ed25519, with triggers to move on | weighed against P-384 and RSA after a BSI note | [0011](docs/adr/0011-ed25519-signatures.md) |
| Updates | self-hosted Renovate, automerge up to minor | private repo stays home, review where it matters | [0012](docs/adr/0012-self-hosted-renovate-and-automerge.md) |

## Known limits

Stated up front, each with its reasoning in the linked document:

- **Single server, not highly available.** The control plane runs on one node with SQLite. If it fails, the cluster is down until it is rebuilt from Git and backups; that rebuild is part of the showcase ([architecture](docs/architecture.md#summary)).
- **Signatures are still classical.** Ed25519 for SSH and deploy keys, RSA for the Renovate GitHub App because GitHub offers nothing else. Key exchange and secrets at rest are post-quantum ([ADR 0011](docs/adr/0011-ed25519-signatures.md), [ADR 0012](docs/adr/0012-self-hosted-renovate-and-automerge.md)).
- **The cluster can write to Git.** Self-hosted Renovate holds a narrowly scoped app key; a compromised cluster could open a pull request that merges itself. Accepted, with reasons and limits, in [ADR 0012](docs/adr/0012-self-hosted-renovate-and-automerge.md).
- **Argo CD updates itself.** A broken Argo CD cannot roll itself back; there is a [tested runbook](docs/runbooks/argocd-recovery.md), and Argo CD minors need a human.
- **Some guardrails need a public repository.** Required status checks and code scanning are switched on at publication.

## Repository layout

| Folder | Content |
|---|---|
| [`bootstrap/`](bootstrap/) | ① flash the disk, first boot via cloud-init; one folder per kind of hardware |
| [`ansible/`](ansible/) | ② node base, k3s, one-time Argo CD bootstrap, verify and recovery playbooks |
| [`gitops/`](gitops/) | ③ everything in the cluster, managed by Argo CD |
| [`.github/workflows/`](.github/workflows/) | CI: the same checks in the same tool image as on the laptop |
| [`tools/`](tools/) | tool container, check scripts with tests |
| [`docs/`](docs/) | requirements, architecture, plan, ADRs, runbooks |

## For reviewers and agents

Where to look first, and how to check the claims above:

- **What and why:** [requirements](docs/requirements.md) (guardrails), [architecture](docs/architecture.md) (design), [ADRs](docs/adr/) (decisions with sources).
- **Where it stands:** [implementation plan](docs/implementation-plan.md) with measured results per step, [handoff](docs/handoff/HANDOFF.md) for the current state.
- **Verifiable without hardware:** `tools/wz pre-commit run --all-files`, `tools/wz python3 -I tools/check_manifests.py`, `tools/wz bootstrap/raspberry-pi/test_write_disk.sh`, exactly what [CI](.github/workflows/ci.yml) runs.
- **Verifiable on the node:** [`ansible/verify.yml`](ansible/verify.yml) lists every property the nodes and Argo CD must have, one check each.
- **Secrets:** [what exists, where, and what happens if it leaks](docs/secrets.md).

<details>
<summary><b>Getting started</b>: tool container, Git hook, age key</summary>

The host only needs Docker. All tools (sops, age, Ansible, Helm, linters, scanners) run in a short-lived container built from `tools/container/` (ADR 0009):

```bash
tools/wz <command>
```

Install the Git hook so every commit is checked:

```bash
ln -sf ../../tools/pre-commit-hook .git/hooks/pre-commit
```

The age private key lives in `.secrets/age-key.txt` (git-ignored, mode 600); `tools/wz` mounts it read-only into the container. Keep a copy in a password manager: without it no restore is possible. Generate a new one (only if none exists) without printing the private part; the public part goes into `.sops.yaml`:

```bash
mkdir -p -m 700 .secrets && tools/wz sh -c 'umask 077 && age-keygen -o .secrets/age-key.txt'
```

Alternatively without a file: `export SOPS_AGE_KEY="…"` for the shell session. Encrypt or decrypt a file: `tools/wz sops -e -i path/to/file.sops.yaml`, `tools/wz sops -d path/to/file.sops.yaml`.

</details>

<details>
<summary><b>Checks and CI</b></summary>

```bash
tools/wz pre-commit run --all-files
```

- `tools/check_sops.py`: allows only post-quantum encrypted SOPS files and no plaintext secrets (ADR 0003). Tests: `tools/wz python3 -I tools/test_check_sops.py`
- `tools/check_manifests.py`: renders every Helm chart an Argo CD app uses, validates all manifests with kubeconform against the cluster's Kubernetes version, and requires every image to be pinned by digest. Tests: `tools/wz python3 -I tools/test_check_manifests.py`
- Secrets over the whole history: `tools/wz gitleaks git --redact -c .gitleaks.toml .`
- Known vulnerabilities in dependencies: `tools/wz osv-scanner scan source -r .`
- Flashing: `tools/wz bootstrap/raspberry-pi/test_write_disk.sh` (not in pre-commit, downloads the OS image), see [bootstrap/README.md](bootstrap/README.md)

CI (`.github/workflows/ci.yml`) runs all of these on every push, every pull request and weekly, in the tool image built from the same Dockerfile. No secrets, no cluster access; actions pinned by commit, read-only token. zizmor (in pre-commit) checks the workflow itself.

Renovate (`renovate.json5`) keeps every pin current: 3 days wait after a release, vulnerabilities at once; patches and minors merge themselves once CI is green, majors and Argo CD and k3s minors come as pull requests (ADR 0004, ADR 0012). Versions outside standard files carry a `# renovate:` comment on the line above.

</details>

<details>
<summary><b>Operating the cluster</b>: Ansible playbooks, recovery</summary>

| Task | Command |
|---|---|
| Prepare nodes, install k3s and Argo CD | `tools/ansible-run ansible-playbook ansible/site.yml` |
| Check every node property | `tools/ansible-run ansible-playbook ansible/verify.yml` |
| Roll out a push without waiting for the poll | `tools/ansible-run ansible-playbook ansible/argocd-refresh.yml` |
| Repair a broken Argo CD | [runbook](docs/runbooks/argocd-recovery.md) |
| Delete the cluster | `tools/ansible-run ansible-playbook ansible/reset.yml -e reset_confirm=<node>` |

Details in [ansible/README.md](ansible/README.md).

</details>

<details>
<summary><b>Measuring write load</b>: sizing the disks</summary>

Measure the write load of a host (read-only via SSH, e.g. 6 hours) and analyze it:

```bash
tools/measure-write-load.sh <ssh-host> 360 > raw/write-load-6h.txt
tools/wz python3 -I tools/analyze_write_load.py raw/write-load-6h.txt
```

Tests: `tools/wz python3 -I tools/test_analyze_write_load.py`. Results: [baseline](docs/baseline.md).

</details>
