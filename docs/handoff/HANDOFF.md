# Handoff

As of: 2026-12-20

## Where we are

- Phase 1 (inventory) and phase 2 (architecture) are done, the architecture is approved.
- Phase 3, step 0 (repo foundation) is done: docs, ADRs 0001–0009, tool container, pre-commit, SOPS with post-quantum age.
- Repo content translated to English (owner decision 2026-12-20).
- Remotes set (`origin` on GitHub, both repos private for now). Pushed to `main` on 2026-12-20.
- Step 1: the Pi 5 NVMe (128 GB) was flashed on 2026-12-20 and checked read-only (64 GiB system, 54 GiB scratch, boot files in place); first boot on the Pi 5 still pending. Built from `bootstrap/raspberry-pi/` with host wrapper `flash`, play `flash.yml`, `write-disk.sh`, templates, `MANUAL.md`, tests. Findings from the image are in the implementation plan, step 1.
- The detailed history up to 2026-12-20 and everything private live in the private repo `../homelab-private` (`docs/handoff/`).

## Important for the next session

- Rules: `CLAUDE.md`. Publicly, only state that private workloads exist, not which ones.
- Tools only in the container: `tools/wz <command>` (ADR 0009). Nothing is installed on the laptop. `tools/wz` works in the Git repo of the current folder, so also in `../homelab-private`; there this repo is mounted at `/toolkit`, the key read-only at `/secrets`.
- age key: `.secrets/age-key.txt` (git-ignored, copy in KeePass). Never print it.
- gitleaks does not know post-quantum age keys; custom rule in `.gitleaks.toml`.
- `tools/wz` mounts `../homelab-private` read-only at `/private` (inventory) and takes extra docker options from `WZ_DOCKER_ARGS` (used for `--device` when flashing).
- Once OS and SSH run on the Pi 5, the agent may check and debug there on its own. The Pi 4 stays read-only.

## Next step

0. Wi-Fi added 2026-12-20 (the Pi 5 has no Ethernet for now): credentials SOPS-encrypted in the private inventory; disk flashed again with them. Reach the Pi as `pi5.local` (avahi).
1. Owner: copy `.secrets/ssh/homelab_ed25519` (admin SSH key, ed25519, no passphrase) into KeePass. Its public key is in `../homelab-private/ansible/inventory/group_vars/all.yml`.
2. Owner: NVMe into the N16, power on the Pi 5. Then check SSH (`admin@pi5` with the key from `.secrets/ssh/`), `cloud-init status`, `lsblk -f`. If it does not boot from NVMe: EEPROM `BOOT_ORDER`, see `bootstrap/raspberry-pi/MANUAL.md`, section 5.
3. SSH from the tool container works (nss_wrapper entrypoint); the admin key is at `/repo/.secrets/ssh/` there.
4. Commit and push once a package is done and checked for private data; making a repo public only with the owner's approval.
