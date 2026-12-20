General rules: see `../dev-toolkit/AGENTS.md`.

# Homelab: migration from Docker (Pi 4) to k3s with GitOps (Pi 5)

Goal: a platform showcase fit for public viewing. Status and next step: `docs/handoff/HANDOFF.md`.

## Rules for this project only
- The Pi 4 is in production. Read-only there: no changes, no reboot, no package installs unless the owner approves.
- Ask before touching running services.
- Never let two systems write the same data at the same time (Pi 4 and Pi 5 never in parallel on the same volumes, databases or NAS paths).
- No secrets, passwords, tokens, public IPs, domains or personal data in files, commits or output. Raw output from the Pi goes to `raw/` (git-ignored) and is sanitized before anything moves to `docs/`.
- This repo will become public. Private workloads, hostnames and the inventory of the old system belong in the private repo `../homelab-private`. Here, only state that private workloads exist, not which ones.
- Nothing is pushed and no repo is made public without the owner's approval.
- Repo content in English (docs, ADRs, comments, commits, repo descriptions). Chat with the owner stays in German.
- Everything sensitive is post-quantum encrypted (ADR 0003). Tools run only in the container via `tools/wz` (ADR 0009).
