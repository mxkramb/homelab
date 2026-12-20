# Handoff

As of: 2026-12-20

## Where we are

- Phase 1 (inventory) and phase 2 (architecture) are done, the architecture is approved.
- Phase 3, step 0 (repo foundation) is done: docs, ADRs 0001–0009, tool container, pre-commit, SOPS with post-quantum age.
- Repo content translated to English (owner decision 2026-12-20).
- Remotes set (`origin` on GitHub, both repos private for now). Nothing pushed yet.
- Step 1 started: Raspberry Pi OS Lite 2026-12-18 (Trixie) downloaded into the tool cache volume (`/cache/images`), SHA256 verified.
- The detailed history up to 2026-12-20 and everything private live in the private repo `../homelab-private` (`docs/handoff/`).

## Important for the next session

- Rules: `CLAUDE.md`. Publicly, only state that private workloads exist, not which ones.
- Tools only in the container: `tools/wz <command>` (ADR 0009). Nothing is installed on the laptop. `tools/wz` works in the Git repo of the current folder, so also in `../homelab-private`; there this repo is mounted at `/toolkit`, the key read-only at `/secrets`.
- age key: `.secrets/age-key.txt` (git-ignored, copy in KeePass). Never print it.
- gitleaks does not know post-quantum age keys; custom rule in `.gitleaks.toml`.
- Once OS and SSH run on the Pi 5, the agent may check and debug there on its own. The Pi 4 stays read-only.

## Next step

1. Step 1 of the implementation plan: inspect cloud-init in the downloaded image, then templates, flash play and manual guide (`bootstrap/raspberry-pi/`), test against an image file.
2. Push only with the owner's approval.
