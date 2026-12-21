# Handoff

As of: 2026-12-21

## Where we are

- Phase 1 (inventory) and phase 2 (architecture) are done, the architecture is approved.
- Phase 3, step 0 (repo foundation) is done: docs, ADRs 0001–0009, tool container, pre-commit, SOPS with post-quantum age.
- Repo content translated to English (owner decision 2026-12-20).
- Remotes set (`origin` on GitHub, both repos private for now). Pushed to `main` on 2026-12-20.
- Step 1 done 2026-12-20: the Pi 5 boots from the NVMe in slot 4 of the N16 (no EEPROM change needed), cloud-init `done`, SSH as `admin` with the key from `.secrets/ssh/` (host key in `.secrets/ssh/known_hosts`), sshd hardened with post-quantum key exchange only, no `pi` user, Wi-Fi connected (no Ethernet for now), memory cgroup active, 64 GiB system + 54.7 GiB scratch (not mounted yet), 29.6 °C, no throttling, no failed units. Built from `bootstrap/raspberry-pi/`; findings from the image are in the implementation plan, step 1.
- Fixed: the image's `cloud.cfg` listed a cloud-init module the package no longer ships (`netplan_nm_patch`), so cloud-init reported `degraded done`. `write-disk.sh` now drops such modules when flashing; on the running Pi 5 the line was removed over SSH and after a reboot cloud-init reports a clean `done`. The edited conffile stays on cloud-init upgrades (unattended-upgrades keeps local conffiles).
- Step 2 (node base) done 2026-12-20: `ansible/site.yml` with five roles, `ansible/verify.yml` (15 checks, all green), second run 0 changes. Ansible runs via `tools/ansible-run`, which resolves `pi5.local` on the host. EEPROM updated to the 2026-12-02 release with `BOOT_ORDER=0xf416` (one reboot). Acceptance test (2 h): passed: 75.6 GB written and 75.2 GB verified by checksum under full CPU load, SoC at most 69.7 °C, NVMe at most 45 °C (warning threshold 80 °C), no throttling, no under-voltage, no SMART or kernel errors.
- Step 3 (k3s) done 2026-12-20: k3s v1.37.4+k3s1 via the collection k3s-io/k3s-ansible 1.3.0 (pinned by commit in `tools/container/requirements.yml`), imported at the end of `ansible/site.yml`. Traefik off, pod logs capped, Secrets encrypted at rest, kubeconfig only on the node. `verify.yml` 23 of 23. `ansible/reset.yml -e reset_confirm=pi5` and a rebuild take about 2 minutes with an identical state. A repeat run reports 1 change (the collection always runs the install script; k3s is not restarted). Notes for step 5 (local-path second path, bundled Gateway API CRDs) are in the implementation plan, step 3.
- Step 4 (GitOps) deployed 2026-12-20: `ansible/argocd.yml` (imported by `site.yml`) installs Argo CD 3.6 with KSOPS once, stores the age key (`argocd/sops-age`, owner decision: same key in the cluster) and the repository credentials, applies the root app. Apps `root`, `argocd`, `private` Synced/Healthy; a pushed change reached the cluster in about 3 minutes without any manual step. `verify.yml` has 29 checks, all green. CI and Renovate config added 2026-12-21 (implementation plan, step 4). First CI run: the flash test failed on an empty cache (`/cache/images` missing), fixed in `flash.yml`.
- Signature keys, 2026-12-20: ADR 0010 moved SSH and deploy keys to ECDSA P-384 after the BSI note of 2026-12-18; ADR 0011 superseded it the same day and went back to Ed25519 (threat comparison and triggers to move on in the ADR). Kept: SSH key exchange ML-KEM-768 hybrid only, AES-GCM, `authorized_keys` managed by Ansible. Key material overview and loss/leak scenarios: `docs/secrets.md` in the private repo. The P-384 keys are deleted (owner, 2026-12-20).
- The detailed history up to 2026-12-20 and everything private live in the private repo `../homelab-private` (`docs/handoff/`).

- Step 5 started 2026-12-21 with Renovate: `gitops/platform/renovate/` (CronJob 03:00 Berlin, Renovate 45.43.0 pinned by digest, init container trades the GitHub App key for a one-hour token with `github-app-token.mjs`, Node from the same image; tests with `node --test`, also in CI). Checked locally: Renovate runs with a read-only root filesystem as user 12021 and finds its own image via the new `kubernetes` manager.

## Important for the next session

- Rules: `CLAUDE.md`. Publicly, only state that private workloads exist, not which ones.
- Tools only in the container: `tools/wz <command>` (ADR 0009). Nothing is installed on the admin machine. `tools/wz` works in the Git repo of the current folder, so also in `../homelab-private`; there this repo is mounted at `/toolkit`, the key read-only at `/secrets`.
- age key: `.secrets/age-key.txt` (git-ignored, offline backup). Never print it.
- gitleaks does not know post-quantum age keys; custom rule in `.gitleaks.toml`.
- `tools/wz` mounts `../homelab-private` read-only at `/private` (inventory) and takes extra docker options from `WZ_DOCKER_ARGS` (used for `--device` when flashing).
- Once OS and SSH run on the Pi 5, the agent may check and debug there on its own. The Pi 4 stays read-only.

## Next step

1. Step 5, Renovate done 2026-12-21: first runs in the cluster green for both repos (the private one extends `renovate.json5` of this repo). Pull requests come from `mxkramb-renovate[bot]` and start CI. PRs #1 and #2 merged.
   - Release dates (2026-12-21): the AWS mirror, GHCR and Quay report none, so their updates waited forever. Redis and Renovate are looked up on Docker Hub (same digests); Argo CD and kured images are exceptions grouped with their charts (ADR 0012). CI job "Every dependency has release dates" fails on any new case (not a required check).
   - system-upgrade-controller and kured running 2026-12-21 (`gitops/platform/system-upgrade`, `gitops/platform/kured`). k3s upgrades 03:30 to 04:30, reboots 04:30 to 06:00, Europe/Berlin. CI checks that the k3s version agrees in Ansible, the Plans and their images. Not yet seen: a real upgrade job and a real reboot by kured; check the morning after the first night (`kubectl -n system-upgrade get plans,jobs`, `kubectl -n kured logs ds/kured`).
   - OS updates from every source since 2026-12-21 (owner decision): Debian security, point releases, stable-updates and the Raspberry Pi archive (kernel, firmware); apt keeps the previous kernel (`KernelCount 4`). Runbook `docs/runbooks/node-updates.md`, rehearsed except removing a newer kernel (only one installed so far): do that with the first kernel update. The `rpi-eeprom-update` service applies bootloader releases at boot.
   - Node drift checked 2026-12-21 with `site.yml --check`: none left. Fixed on the way: forwarding now persisted in `/etc/sysctl.d` (Debian 13 ignores `/etc/sysctl.conf`), check-mode noise in the firmware and seed tasks.
   - Next in step 5: storage, Envoy Gateway, cert-manager, monitoring, Kyverno (implementation plan).
1. Check that CI is green on GitHub (no `gh` on the admin machine; the owner checks or the agent uses the browser on request). Then step 5 (platform).
   - Renovate is self-hosted (ADR 0012, owner decision 2026-12-21): CronJob in step 5 with an own GitHub App; the hosted Mend app is not used. Merge policy: patches, minors and vulnerability fixes merge themselves after CI, majors, Argo CD minors and k3s minors as pull requests.
   - Recovery of a broken Argo CD: `docs/runbooks/argocd-recovery.md`, `ansible/argocd.yml -e argocd_reinstall=true` (tested on the running cluster).
   - README rebuilt as the showcase entry (badges, Mermaid diagram, known limits, review guide). The dynamic version badges only render once the repo is public.
   - Open owner decisions: a license before publication; CodeRabbit (free for public repos) once work runs through pull requests.
   - Git history kept as is for publication (owner decision 2026-12-21): old commits mention the owner's backup tool and workstation, no secrets or personal data (gitleaks over all commits: clean). Small commits show how the repo grew.
   - README: architecture diagram is an SVG drawn by `tools/diagram.py` (light and dark, Simple Icons logos, Ansible steps 1–4 per node or per cluster, nodes linked to the cluster, upgrade controller to every node; pre-commit checks it is current), since GitHub Mermaid cannot show logos or route edges. Badges: status facts (CI, post-quantum, pinning) plus a grouped tech stack.
   - Repo public since 2026-12-21. Ruleset on `main`: no deletion, no force push, the three CI checks required; repository admins bypass (direct pushes stay possible), so only Renovate's pull requests are held to green checks. Advanced Security: dependency graph, Dependabot alerts (no Dependabot PRs, Renovate does updates), secret protection with push protection, private vulnerability reporting, CodeQL default setup.
2. Ad-hoc commands on a node: `tools/ansible-run ansible pi5 -b -m shell -a '<command>'`, kubectl the same way (see `ansible/README.md`).
3. Commit and push once a package is done and checked for private data; making a repo public only with the owner's approval.
