<h1 align="center">Homelab</h1>

<p align="center"><b>From bare metal to running apps, all from one repository.</b><br>
A self-managing, self-updating Kubernetes platform, post-quantum by default.</p>

<p align="center">
<a href="https://github.com/mxkramb/homelab/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/mxkramb/homelab/actions/workflows/ci.yml/badge.svg?branch=main"></a> <a href="docs/adr/0003-post-quantum-secrets.md"><img alt="secrets: ML-KEM-768" src="https://img.shields.io/badge/secrets-ML--KEM--768-2EA44F?style=flat-square"></a> <a href="docs/adr/0011-ed25519-signatures.md"><img alt="SSH key exchange: ML-KEM-768 hybrid" src="https://img.shields.io/badge/SSH%20key%20exchange-ML--KEM--768%20hybrid-2EA44F?style=flat-square"></a> <a href="docs/adr/0004-pinning-and-renovate.md"><img alt="dependencies: pinned by digest" src="https://img.shields.io/badge/dependencies-pinned%20by%20digest-2EA44F?style=flat-square"></a>
</p>

<p align="center">
<a href="docs/adr/0002-k3s.md"><img alt="Kubernetes" src="https://img.shields.io/badge/Kubernetes-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white"></a> <a href="docs/adr/0002-k3s.md"><img alt="k3s" src="https://img.shields.io/badge/k3s-FFC61C?style=for-the-badge&logo=k3s&logoColor=black"></a> <a href="gitops/"><img alt="Argo CD" src="https://img.shields.io/badge/Argo%20CD-EF7B4D?style=for-the-badge&logo=argo&logoColor=white"></a> <a href="gitops/"><img alt="Helm" src="https://img.shields.io/badge/Helm-0F1689?style=for-the-badge&logo=helm&logoColor=white"></a> <a href="ansible/"><img alt="Ansible" src="https://img.shields.io/badge/Ansible-EE0000?style=for-the-badge&logo=ansible&logoColor=white"></a> <a href=".github/workflows/ci.yml"><img alt="GitHub Actions" src="https://img.shields.io/badge/GitHub%20Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white"></a> <a href="renovate.json5"><img alt="Renovate" src="https://img.shields.io/badge/Renovate-1A1F6C?style=for-the-badge&logo=renovate&logoColor=white"></a> <a href="docs/adr/0003-post-quantum-secrets.md"><img alt="SOPS + age" src="https://img.shields.io/badge/SOPS%20%2B%20age-5C2D91?style=for-the-badge"></a>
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
  subgraph GH["GitHub"]
    repo[("Git repository<br/>desired state")]
    ci(["CI checks"])
  end

  subgraph NODE["Node · Linux"]
    os(["hardened OS"])
    k3s(["k3s"])
    subgraph CLUSTER["Kubernetes cluster"]
      argo(["Argo CD"])
      apps(["platform & apps"])
      ren(["Renovate"])
      suc(["upgrade controller"])
    end
  end

  subgraph ADMIN["Admin machine · on demand"]
    flash(["flash disk"])
    ansible(["Ansible"])
  end

  repo == "GitOps pull" ==> argo
  argo -- sync --> apps
  ren -- "pull request" --> ci -- merge --> repo
  suc -- upgrade --> k3s
  flash -. "OS + first boot" .-> os
  ansible -. "configure, install" .-> k3s
  ansible -. "bootstrap" .-> argo

  classDef admin fill:#ede9fe,stroke:#7c3aed,stroke-width:2px,color:#2e1065
  classDef node fill:#f1f5f9,stroke:#475569,stroke-width:2px,color:#0f172a
  classDef k8s fill:#dbe7fd,stroke:#326ce5,stroke-width:2px,color:#0b2a6b
  classDef argo fill:#fde4d9,stroke:#ef7b4d,stroke-width:2px,color:#5a1d05
  classDef gh fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#052e16
  class flash,ansible admin
  class os,k3s node
  class apps,ren,suc k8s
  class argo argo
  class repo,ci gh
  style ADMIN fill:#faf8ff,stroke:#7c3aed,stroke-width:2px,stroke-dasharray:6 4,color:#4c1d95
  style NODE fill:#f8fafc,stroke:#475569,stroke-width:2px,color:#1e293b
  style CLUSTER fill:#f2f6fe,stroke:#326ce5,stroke-width:2px,color:#1e3a8a
  style GH fill:#f3fdf6,stroke:#16a34a,stroke-width:2px,color:#14532d
```

Steps from the admin machine (dotted) build the node once and hand over to Argo CD. From then on Git is the only way in: Argo CD pulls the desired state, Renovate proposes updates, the upgrade controller keeps k3s current. Runs on a single node today; further nodes join the same way.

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
