<h1 align="center">Homelab</h1>

<p align="center"><b>From bare metal to running apps, all from one repository.</b><br>
A self-managing, self-updating Kubernetes platform, post-quantum by default.</p>

<p align="center">
<a href="https://github.com/mxkramb/homelab/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/mxkramb/homelab/actions/workflows/ci.yml/badge.svg?branch=main"></a>
</p>
<p align="center">
<a href="bootstrap/"><img alt="hardware: Raspberry Pi" src="https://img.shields.io/badge/hardware-Raspberry%20Pi-A22846?style=flat-square&logo=raspberrypi&logoColor=white"></a> <a href="ansible/"><img alt="kubernetes: k3s" src="https://img.shields.io/badge/kubernetes-k3s-FFC61C?style=flat-square&logo=k3s&logoColor=white"></a> <a href="gitops/"><img alt="gitops: Argo CD" src="https://img.shields.io/badge/gitops-Argo%20CD-EF7B4D?style=flat-square&logo=argo&logoColor=white"></a> <a href="ansible/"><img alt="config: Ansible" src="https://img.shields.io/badge/config-Ansible-EE0000?style=flat-square&logo=ansible&logoColor=white"></a> <a href="gitops/"><img alt="packages: Helm" src="https://img.shields.io/badge/packages-Helm-0F1689?style=flat-square&logo=helm&logoColor=white"></a>
</p>
<p align="center">
<a href="docs/adr/0003-post-quantum-secrets.md"><img alt="secrets: SOPS + age · ML-KEM-768" src="https://img.shields.io/badge/secrets-SOPS%20%2B%20age%20%C2%B7%20ML--KEM--768-5C2D91?style=flat-square&logo=letsencrypt&logoColor=white"></a> <a href="docs/adr/0011-ed25519-signatures.md"><img alt="key exchange: post-quantum" src="https://img.shields.io/badge/key%20exchange-post--quantum-5C2D91?style=flat-square&logo=openssh&logoColor=white"></a> <a href="docs/adr/0004-pinning-and-renovate.md"><img alt="supply chain: pinned by digest" src="https://img.shields.io/badge/supply%20chain-pinned%20by%20digest-2EA44F?style=flat-square&logo=githubactions&logoColor=white"></a> <a href=".github/workflows/ci.yml"><img alt="scans: gitleaks · OSV-Scanner" src="https://img.shields.io/badge/scans-gitleaks%20%C2%B7%20OSV--Scanner-2EA44F?style=flat-square&logo=github&logoColor=white"></a>
</p>

## Highlights

- **End to end from one repo**
  - disk → operating system → Kubernetes → apps
  - cluster rebuild in minutes
- **GitOps, pull only**
  - Argo CD runs the cluster, including itself
  - CI never touches the cluster
- **Post-quantum**
  - secrets in Git: ML-KEM-768
  - SSH and the Kubernetes API: hybrid ML-KEM key exchange
- **Keeps itself current**
  - updates flow through pull request, CI and GitOps
  - majors wait for a human
- **Hardened supply chain**
  - every image, chart and action pinned by digest or commit
  - secret and vulnerability scans on every change
- **Tested at every layer**
  - flashing, node state and every manifest are checked automatically

## How it fits together

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontFamily':'Inter, Segoe UI, Helvetica, sans-serif','fontSize':'16px','lineColor':'#64748b','primaryTextColor':'#0f172a','edgeLabelBackground':'#ffffff'}}}%%
flowchart TB
  subgraph S1["①  Node bootstrap  ·  💻 admin machine"]
    direction LR
    flash(["flash OS image"]) --> boot(["first boot · cloud-init"])
  end

  subgraph S2["②  Node configuration  ·  🍓 k3s node, via Ansible"]
    direction LR
    base(["hardened OS"]) --> k3s(["k3s"])
  end

  subgraph S3["③  Cluster bootstrap & GitOps  ·  ☸️ Kubernetes"]
    direction LR
    argo(["Argo CD"]) --> apps(["platform & apps"])
  end

  subgraph S4["④  Continuous updates  ·  ☸️ Kubernetes"]
    direction LR
    ren(["Renovate"])
    suc(["upgrade controller"])
  end

  subgraph GH["🐙  GitHub"]
    direction LR
    repo[("Git repo")] ~~~ ci(["CI checks"])
  end

  S1 --> S2
  S2 -- "installs once" --> S3
  GH == pull ==> S3
  S3 -- deploys --> S4
  S4 -- "pull request" --> GH
  S4 -. "upgrades k3s" .-> S2

  classDef c1 fill:#e0e7ff,stroke:#6366f1,stroke-width:2px,color:#1e1b4b
  classDef c2 fill:#fce7f3,stroke:#db2777,stroke-width:2px,color:#500724
  classDef c3 fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#172554
  classDef c4 fill:#fef3c7,stroke:#d97706,stroke-width:2px,color:#451a03
  classDef git fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#052e16
  class flash,boot c1
  class base,k3s c2
  class argo,apps c3
  class ren,suc c4
  class repo,ci git
  style S1 fill:#f5f7ff,stroke:#6366f1,stroke-width:2px,color:#312e81
  style S2 fill:#fff5fa,stroke:#db2777,stroke-width:2px,color:#831843
  style S3 fill:#f3f8ff,stroke:#2563eb,stroke-width:2px,color:#1e3a8a
  style S4 fill:#fffbeb,stroke:#d97706,stroke-width:2px,color:#78350f
  style GH fill:#f3fdf6,stroke:#16a34a,stroke-width:2px,color:#14532d
```

Runs on a single node today. Further nodes, Raspberry Pi or x86, join through the same stages.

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
