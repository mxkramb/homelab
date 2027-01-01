<h1 align="center">Homelab</h1>

<p align="center"><b>From bare metal to running apps, all from one repository.</b><br>
A self-managing, self-updating Kubernetes platform, post-quantum by default.</p>

<p align="center">
<a href="https://github.com/mxkramb/homelab/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/mxkramb/homelab/actions/workflows/ci.yml/badge.svg?branch=main"></a> <a href="docs/adr/0003-post-quantum-secrets.md"><img alt="post-quantum: ML-KEM-768 hybrid" src="https://img.shields.io/badge/post--quantum-ML--KEM--768%20hybrid-2EA44F?style=flat-square"></a> <a href="docs/adr/0004-pinning-and-renovate.md"><img alt="dependencies: pinned by digest" src="https://img.shields.io/badge/dependencies-pinned%20by%20digest-2EA44F?style=flat-square"></a>
</p>

<table align="center">
<tr><td align="right" valign="middle"><b>Platform</b></td><td valign="middle"><a href="docs/adr/0002-k3s.md"><img align="middle" alt="Kubernetes" src="https://img.shields.io/badge/Kubernetes-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white"></a> <a href="docs/adr/0002-k3s.md"><img align="middle" alt="k3s" src="https://img.shields.io/badge/k3s-FFC61C?style=for-the-badge&logo=k3s&logoColor=black"></a> <a href="gitops/"><img align="middle" alt="Argo CD" src="https://img.shields.io/badge/Argo%20CD-EF7B4D?style=for-the-badge&logo=argo&logoColor=white"></a> <a href="gitops/"><img align="middle" alt="Helm" src="https://img.shields.io/badge/Helm-0F1689?style=for-the-badge&logo=helm&logoColor=white"></a></td></tr>
<tr><td align="right" valign="middle"><b>Automation & CI</b></td><td valign="middle"><a href="ansible/"><img align="middle" alt="Ansible" src="https://img.shields.io/badge/Ansible-EE0000?style=for-the-badge&logo=ansible&logoColor=white"></a> <a href=".github/workflows/ci.yml"><img align="middle" alt="GitHub Actions" src="https://img.shields.io/badge/GitHub%20Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white"></a> <a href="renovate.json5"><img align="middle" alt="Renovate" src="https://img.shields.io/badge/Renovate-1A1F6C?style=for-the-badge&logo=renovate&logoColor=white"></a></td></tr>
<tr><td align="right" valign="middle"><b>Secrets</b></td><td valign="middle"><a href="docs/adr/0003-post-quantum-secrets.md"><img align="middle" alt="SOPS" src="https://img.shields.io/badge/SOPS-3B4A5A?style=for-the-badge"></a> <a href="docs/adr/0003-post-quantum-secrets.md"><img align="middle" alt="age" src="https://img.shields.io/badge/age-3B4A5A?style=for-the-badge"></a></td></tr>
</table>

## How it fits together

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagram/architecture-dark.svg">
  <img alt="Architecture: GitHub holds the desired state, Argo CD in the cluster pulls it, the admin machine flashes and bootstraps the node, the cluster upgrades its own k3s" src="docs/diagram/architecture-light.svg">
</picture>

**Once:** flash the node, run Ansible. It installs k3s and bootstraps Argo CD.<br>
**From then on:** the platform runs and updates itself. Fully managed by GitOps.<br>
**Today:** one node, a Raspberry Pi 5. Further nodes join as agents the same way.

## Highlights

- **Disaster recovery built in**
  - the whole platform is reproducible from Git, at any moment
  - Kubernetes is back in about 2 minutes, then Argo CD restores everything else (measured on a Raspberry Pi 5: reset to a running cluster with an identical state)
- **Fully GitOps, zero hand edits**
  - every change is a commit; Argo CD applies it and manages itself too
  - no kubectl fixes, no workarounds, no drift
- **Secure by default**
  - every secret in Git is post-quantum encrypted (ML-KEM-768)
  - SSH and the Kubernetes API use hybrid post-quantum key exchange
- **Autonomous, not just automated**
  - the platform updates itself: Renovate proposes, CI checks, Argo CD rolls out, k3s upgrades in place
  - every upgrade is a versioned commit, undone with one `git revert`
  - patches and minors land on their own after CI; majors wait for a human
- **Hardened supply chain**
  - every image, chart and action pinned by digest or commit
  - secret and vulnerability scans on every change
- **Tested at every layer**
  - flashing, node state and every manifest are checked automatically. On every change. No exceptions.

## Design decisions

Every non-obvious choice has an [architecture decision record](docs/adr/) with the options considered and the sources.

| Area | Choice | Why, in one line | ADR |
|---|---|---|---|
| Distribution | k3s | built for ARM and small nodes, official Ansible collection | [0002](docs/adr/0002-k3s.md) |
| Secrets | SOPS + age, post-quantum recipients only | no extra service, safe against harvest-now-decrypt-later | [0003](docs/adr/0003-post-quantum-secrets.md) |
| Supply chain | pin everything, 3-day release age | moved tags were a real attack in 2026 | [0004](docs/adr/0004-pinning-and-renovate.md) |
| Ingress | Gateway API with Envoy Gateway | the successor of Ingress | [0005](docs/adr/0005-gateway-api.md) |
| Scanning | OSV-Scanner, Kyverno, Kubescape | chosen by CNCF status and backing | [0008](docs/adr/0008-security-scanning.md) |
| Tooling | every tool in one pinned container | the admin machine and CI run identical versions | [0009](docs/adr/0009-tools-in-container.md) |
| Signatures | Ed25519, with triggers to move on | weighed against P-384 and RSA after a BSI note | [0011](docs/adr/0011-ed25519-signatures.md) |
| Updates | self-hosted Renovate, automerge up to minor | private repo stays home, review where it matters | [0012](docs/adr/0012-self-hosted-renovate-and-automerge.md) |

## Trade-offs

Deliberate choices, each reasoned in its ADR:

- **Post-quantum as far as the ecosystem goes.** Key exchange and secrets already are. Signatures follow once OpenSSH and GitHub offer post-quantum keys ([ADR 0011](docs/adr/0011-ed25519-signatures.md)).
- **Self-updating by design.** Renovate runs in the cluster and may open pull requests, so platform and apps stay current without a human in the loop. CI, a 3-day release age and review for majors keep it in check ([ADR 0012](docs/adr/0012-self-hosted-renovate-and-automerge.md)).
- **Argo CD updates itself, too.** If a release ever breaks it, a [tested runbook](docs/runbooks/argocd-recovery.md) brings it back in one command.

## Repository layout

| Folder | Content |
|---|---|
| [`bootstrap/`](bootstrap/) | ① flash the disk, first boot via cloud-init; one folder per kind of hardware |
| [`ansible/`](ansible/) | ② node base, k3s, one-time Argo CD bootstrap, verify and recovery playbooks |
| [`gitops/`](gitops/) | ③ everything in the cluster, managed by Argo CD |
| [`.github/workflows/`](.github/workflows/) | CI: the same checks in the same tool image as on the admin machine |
| [`tools/`](tools/) | tool container, check scripts with tests |
| [`docs/`](docs/) | requirements, architecture, plan, ADRs, runbooks |

## For reviewers and agents

- **Why:** [requirements](docs/requirements.md), [architecture](docs/architecture.md), [ADRs](docs/adr/)
- **Where it stands:** [implementation plan](docs/implementation-plan.md) with measured results per step
- **Check it without hardware:** the commands [CI](.github/workflows/ci.yml) runs, under "Checks and CI" below
- **Check it on the node:** [`ansible/verify.yml`](ansible/verify.yml), one check per promised property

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

The age private key lives in `.secrets/age-key.txt` (git-ignored, mode 600); `tools/wz` mounts it read-only into the container. Keep a backup outside the repository: without it no restore is possible. Generate a new one (only if none exists) without printing the private part; the public part goes into `.sops.yaml`:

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
| SSH to a node from your own shell | `ssh -o IdentitiesOnly=yes -i .secrets/ssh/homelab_ed25519 -o UserKnownHostsFile=.secrets/ssh/known_hosts -o HostKeyAlias=pi5 admin@pi5` |
| Roll out a push without waiting for the poll | `tools/ansible-run ansible-playbook ansible/argocd-refresh.yml` |
| Repair a broken Argo CD | [runbook](docs/runbooks/argocd-recovery.md) |
| Repair a node after an OS update (kernel rollback, reflash) | [runbook](docs/runbooks/node-updates.md) |
| A node on Wi-Fi stops answering on its address | [runbook](docs/runbooks/node-wifi.md) |
| Shut down or start a node with its power button, SSH from your own shell | [runbook](docs/runbooks/node-power.md) |
| Sign in to Argo CD, access when the login service is down | [runbook](docs/runbooks/login.md) |
| A database backup fails | [runbook](docs/runbooks/postgres-backup.md) |
| Velero backups, restore a namespace | [runbook](docs/runbooks/velero.md) |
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
