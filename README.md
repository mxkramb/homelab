# Homelab

A production-grade Kubernetes homelab, fully declarative: GitOps with Argo CD, Gateway API, post-quantum encrypted secrets, automated backups and updates. Hardware-agnostic, from bare metal to running apps.

It replaces a Docker Compose setup on a Raspberry Pi 4. The first server is a Raspberry Pi 5; more nodes (the Pi 4, later an x86 VM) join over time.

Status: step 3 of 12 done: the Pi 5 boots from NVMe, set up by cloud-init, node base by Ansible, hardware acceptance test passed, k3s running (reset and rebuild in about 2 minutes). Next: GitOps with Argo CD (step 4).

## Layout

| Folder | Content |
|---|---|
| `bootstrap/` | stages 0–1: flash the disk, first boot via cloud-init; one folder per kind of hardware |
| `ansible/` | stage 2: prepare the node, k3s, one-time Argo CD bootstrap |
| `gitops/` | stage 3: everything in the cluster, managed by Argo CD |
| `docs/` | baseline, requirements, architecture, plan, ADRs |
| `tools/` | check and measurement scripts with tests, tool container |
| `.github/workflows/` | CI: the same checks in the same tool image |

Private workloads and real addresses live in a separate private repo. Argo CD pulls it in through a single app (architecture, section 6).

## Documents

- [docs/baseline.md](docs/baseline.md): starting point and measured write load
- [docs/requirements.md](docs/requirements.md): principles, guardrails and decisions
- [docs/architecture.md](docs/architecture.md): target architecture (approved 2026-12-20)
- [docs/implementation-plan.md](docs/implementation-plan.md): steps 0 to 12
- [docs/adr/](docs/adr/): architecture decisions with reasoning
- [docs/handoff/HANDOFF.md](docs/handoff/HANDOFF.md): current status and next step

## Setup

The host only needs Docker. All tools (sops, age, pre-commit, Ansible, linters) run in a short-lived container built from `tools/container/` (ADR 0009):

```bash
tools/wz <command>
```

Install the Git hook so every commit is checked:

```bash
ln -sf ../../tools/pre-commit-hook .git/hooks/pre-commit
```

### age key

The private key lives in `.secrets/age-key.txt` (git-ignored, mode 600); `tools/wz` mounts it read-only into the container. Keep a copy in a password manager: without it no restore is possible.

Generate a new one (only if none exists) without printing the private part; the public part goes into `.sops.yaml`:

```bash
mkdir -p -m 700 .secrets && tools/wz sh -c 'umask 077 && age-keygen -o .secrets/age-key.txt'
```

Alternatively without a file: `export SOPS_AGE_KEY="…"` for the shell session.

Encrypt or decrypt a file: `tools/wz sops -e -i path/to/file.sops.yaml`, `tools/wz sops -d path/to/file.sops.yaml`.

## Checks

```bash
tools/wz pre-commit run --all-files
```

- `tools/check_sops.py`: allows only post-quantum encrypted SOPS files and no plaintext secrets (ADR 0003). Tests: `tools/wz python3 -I tools/test_check_sops.py`
- `tools/check_manifests.py`: renders every Helm chart an Argo CD app uses, validates all manifests with kubeconform against the cluster's Kubernetes version, and requires every image to be pinned by digest. Tests: `tools/wz python3 -I tools/test_check_manifests.py`
- Secrets over the whole history: `tools/wz gitleaks git --redact -c .gitleaks.toml .`
- Known vulnerabilities in dependencies: `tools/wz osv-scanner scan source -r .`
- Flashing: `tools/wz bootstrap/raspberry-pi/test_write_disk.sh` (not in pre-commit, needs the image), see [bootstrap/README.md](bootstrap/README.md)

CI (`.github/workflows/ci.yml`) runs all of these on every push, every pull request and weekly, in the tool image built from the same Dockerfile. No secrets, no cluster access; actions pinned by commit, read-only token. zizmor (in pre-commit) checks the workflow itself.

Renovate (`renovate.json5`, GitHub app) keeps every pin current: 3 days wait after a release, vulnerabilities at once; patch and digest updates of tools merge themselves once CI is green, everything the cluster runs (Argo CD, k3s) always as a pull request (ADR 0004). Versions outside standard files carry a `# renovate:` comment on the line above.

## Ansible

Prepare the nodes and install k3s: `tools/ansible-run ansible-playbook ansible/site.yml`, check them: `ansible/verify.yml`, roll out a push without waiting for Argo CD's poll: `ansible/argocd-refresh.yml`, delete the cluster: `ansible/reset.yml`. Details in [ansible/README.md](ansible/README.md).

## Tools

Measure the write load of a host (read-only via SSH, e.g. 6 hours) and analyze it:

```bash
tools/measure-write-load.sh <ssh-host> 360 > raw/write-load-6h.txt
tools/wz python3 -I tools/analyze_write_load.py raw/write-load-6h.txt
```

Tests: `tools/wz python3 -I tools/test_analyze_write_load.py`
