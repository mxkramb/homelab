# Handoff

As of: 2026-12-20

## Where we are

- Phase 1 (inventory) and phase 2 (architecture) are done, the architecture is approved.
- Phase 3, step 0 (repo foundation) is done: docs, ADRs 0001–0009, tool container, pre-commit, SOPS with post-quantum age.
- Repo content translated to English (owner decision 2026-12-20).
- Remotes set (`origin` on GitHub, both repos private for now). Pushed to `main` on 2026-12-20.
- Step 1 done 2026-12-20: the Pi 5 boots from the NVMe in slot 4 of the N16 (no EEPROM change needed), cloud-init `done`, SSH as `admin` with the key from `.secrets/ssh/` (host key in `.secrets/ssh/known_hosts`), sshd hardened with post-quantum key exchange only, no `pi` user, Wi-Fi connected (no Ethernet for now), memory cgroup active, 64 GiB system + 54.7 GiB scratch (not mounted yet), 29.6 °C, no throttling, no failed units. Built from `bootstrap/raspberry-pi/`; findings from the image are in the implementation plan, step 1.
- Fixed: the image's `cloud.cfg` listed a cloud-init module the package no longer ships (`netplan_nm_patch`), so cloud-init reported `degraded done`. `write-disk.sh` now drops such modules when flashing; on the running Pi 5 the line was removed over SSH and after a reboot cloud-init reports a clean `done`. The edited conffile stays on cloud-init upgrades (unattended-upgrades keeps local conffiles).
- The detailed history up to 2026-12-20 and everything private live in the private repo `../homelab-private` (`docs/handoff/`).

## Important for the next session

- Rules: `CLAUDE.md`. Publicly, only state that private workloads exist, not which ones.
- Tools only in the container: `tools/wz <command>` (ADR 0009). Nothing is installed on the laptop. `tools/wz` works in the Git repo of the current folder, so also in `../homelab-private`; there this repo is mounted at `/toolkit`, the key read-only at `/secrets`.
- age key: `.secrets/age-key.txt` (git-ignored, copy in KeePass). Never print it.
- gitleaks does not know post-quantum age keys; custom rule in `.gitleaks.toml`.
- `tools/wz` mounts `../homelab-private` read-only at `/private` (inventory) and takes extra docker options from `WZ_DOCKER_ARGS` (used for `--device` when flashing).
- Once OS and SSH run on the Pi 5, the agent may check and debug there on its own. The Pi 4 stays read-only.

## Next step

1. Owner: copy `.secrets/ssh/homelab_ed25519` (admin SSH key, ed25519, no passphrase) into KeePass if not done yet.
2. Step 2 of the implementation plan (node base with Ansible), including clearing the Wi-Fi password from the boot partition and mounting `scratch`.
3. SSH from the tool container: `tools/wz ssh -i /repo/.secrets/ssh/homelab_ed25519 -o UserKnownHostsFile=/repo/.secrets/ssh/known_hosts -o HostKeyAlias=pi5 admin@<address of pi5.local>`. The container cannot resolve `.local` names; resolve on the host with `getent hosts pi5.local`. Step 2 should make this an Ansible inventory setting.
4. Commit and push once a package is done and checked for private data; making a repo public only with the owner's approval.
