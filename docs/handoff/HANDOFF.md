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
- The detailed history up to 2026-12-20 and everything private live in the private repo `../homelab-private` (`docs/handoff/`).

## Important for the next session

- Rules: `CLAUDE.md`. Publicly, only state that private workloads exist, not which ones.
- Tools only in the container: `tools/wz <command>` (ADR 0009). Nothing is installed on the laptop. `tools/wz` works in the Git repo of the current folder, so also in `../homelab-private`; there this repo is mounted at `/toolkit`, the key read-only at `/secrets`.
- age key: `.secrets/age-key.txt` (git-ignored, copy in KeePass). Never print it.
- gitleaks does not know post-quantum age keys; custom rule in `.gitleaks.toml`.
- `tools/wz` mounts `../homelab-private` read-only at `/private` (inventory) and takes extra docker options from `WZ_DOCKER_ARGS` (used for `--device` when flashing).
- Once OS and SSH run on the Pi 5, the agent may check and debug there on its own. The Pi 4 stays read-only.

## Next step

1. Step 3 of the implementation plan (k3s via `k3s-io/k3s-ansible`, plus a reset play).
2. The acceptance test now has a watchdog (`ansible/files/acceptance-watchdog.sh`); it was added during the 2-hour run, which it watched from the second half on, and was tested afterwards (stops fio within seconds at a lowered limit).
3. Ad-hoc commands on a node: `tools/ansible-run ansible pi5 -b -m shell -a '<command>'` (see `ansible/README.md`).
4. Commit and push once a package is done and checked for private data; making a repo public only with the owner's approval.
