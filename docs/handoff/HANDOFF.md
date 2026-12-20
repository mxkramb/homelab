# Handoff

As of: 2026-12-20

## Where we are

- Phase 1 (inventory) and phase 2 (architecture) are done, the architecture is approved.
- Phase 3, step 0 (repo foundation) is done: docs, ADRs 0001–0009, tool container, pre-commit, SOPS with post-quantum age.
- Repo content translated to English (owner decision 2026-12-20).
- Remotes set (`origin` on GitHub, both repos private for now). Pushed to `main` on 2026-12-20.
- Step 1 done 2026-12-20: the Pi 5 boots from the NVMe in slot 4 of the N16 (no EEPROM change needed), cloud-init `done`, SSH as `admin` with the key from `.secrets/ssh/` (host key in `.secrets/ssh/known_hosts`), sshd hardened with post-quantum key exchange only, no `pi` user, Wi-Fi connected (no Ethernet for now), memory cgroup active, 64 GiB system + 54.7 GiB scratch (not mounted yet), 29.6 °C, no throttling, no failed units. Built from `bootstrap/raspberry-pi/`; findings from the image are in the implementation plan, step 1.
- Fixed: the image's `cloud.cfg` listed a cloud-init module the package no longer ships (`netplan_nm_patch`), so cloud-init reported `degraded done`. `write-disk.sh` now drops such modules when flashing; on the running Pi 5 the line was removed over SSH and after a reboot cloud-init reports a clean `done`. The edited conffile stays on cloud-init upgrades (unattended-upgrades keeps local conffiles).
- Step 2 (node base) done 2026-12-20: `ansible/site.yml` with five roles, `ansible/verify.yml` (15 checks, all green), second run 0 changes. Ansible runs via `tools/ansible-run`, which resolves `pi5.local` on the host. EEPROM updated to the 2026-12-02 release with `BOOT_ORDER=0xf416` (one reboot). Acceptance test (2 h): passed: 75.6 GB written and 75.2 GB verified by checksum under full CPU load, SoC at most 69.7 °C, NVMe at most 45 °C (warning threshold 80 °C), no throttling, no under-voltage, no SMART or kernel errors.
- Step 3 (k3s) done 2026-12-20: k3s v1.37.4+k3s1 via the collection k3s-io/k3s-ansible 1.3.0 (pinned by commit in `tools/container/requirements.yml`), imported at the end of `ansible/site.yml`. Traefik off, pod logs capped, Secrets encrypted at rest, kubeconfig only on the node. `verify.yml` 23 of 23. `ansible/reset.yml -e reset_confirm=pi5` and a rebuild take about 2 minutes with an identical state. A repeat run reports 1 change (the collection always runs the install script; k3s is not restarted). Notes for step 5 (local-path second path, bundled Gateway API CRDs) are in the implementation plan, step 3.
- Step 4 (GitOps) deployed 2026-12-20: `ansible/argocd.yml` (imported by `site.yml`) installs Argo CD 3.6 with KSOPS once, stores the age key (`argocd/sops-age`, owner decision: same key in the cluster) and the repository credentials, applies the root app. Apps `root`, `argocd`, `private` Synced/Healthy; a pushed change reached the cluster in about 3 minutes without any manual step. `verify.yml` has 29 checks, all green. Open: deploy key rotation (below), CI workflow, Renovate config, README/gitops docs.
- BSI TR-02102 update of 2026-12-18 (ADR 0010, commit `7617a7e`): SSH now only ML-KEM-768 hybrid, host and user keys ECDSA P-384, AES-GCM. New admin key `.secrets/ssh/homelab_ecdsa384` (the Ed25519 key is revoked on the node). Key material overview and loss/leak scenarios: `docs/secrets.md`.
- The detailed history up to 2026-12-20 and everything private live in the private repo `../homelab-private` (`docs/handoff/`).

## Important for the next session

- Rules: `CLAUDE.md`. Publicly, only state that private workloads exist, not which ones.
- Tools only in the container: `tools/wz <command>` (ADR 0009). Nothing is installed on the laptop. `tools/wz` works in the Git repo of the current folder, so also in `../homelab-private`; there this repo is mounted at `/toolkit`, the key read-only at `/secrets`.
- age key: `.secrets/age-key.txt` (git-ignored, copy in KeePass). Never print it.
- gitleaks does not know post-quantum age keys; custom rule in `.gitleaks.toml`.
- `tools/wz` mounts `../homelab-private` read-only at `/private` (inventory) and takes extra docker options from `WZ_DOCKER_ARGS` (used for `--device` when flashing).
- Once OS and SSH run on the Pi 5, the agent may check and debug there on its own. The Pi 4 stays read-only.

## Next step

1. Deploy key rotation to P-384 (ADR 0010): new keys are already in the two SOPS files under `gitops/platform/argocd/repos/` (uncommitted on purpose), public parts in `.secrets/deploy-*.pub`. Order: owner adds both public keys at GitHub as read-only deploy keys, then commit and push, wait for Argo CD to sync, check `verify.yml` and a fresh fetch, then the owner deletes the old Ed25519 deploy keys. Pushing before GitHub knows the keys cuts Argo CD off from Git.
2. Owner: store `.secrets/ssh/homelab_ecdsa384` in KeePass and remove the old Ed25519 admin key there.
3. Rest of step 4: CI workflow, Renovate config, docs.
4. Ad-hoc commands on a node: `tools/ansible-run ansible pi5 -b -m shell -a '<command>'`, kubectl the same way (see `ansible/README.md`).
5. Commit and push once a package is done and checked for private data; making a repo public only with the owner's approval.
