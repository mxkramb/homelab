# 0003: Secrets with SOPS and age, post-quantum only

- Status: accepted
- Date: 2026-12-20

## Context

The repo will be public. Anyone can copy and keep the encrypted secrets in it. If the encryption is broken later (quantum computers), they become readable ("harvest now, decrypt later"). Owner requirement: everything sensitive is post-quantum encrypted.

## Options

- SOPS with age (values encrypted in Git, Argo CD decrypts)
- External Secrets Operator with an external vault
- Sealed Secrets (key in the cluster)

## Decision

SOPS v3.13 or later with age recipients `age1pq1…` (hybrid ML-KEM-768 and X25519). No extra service; a copy of the key is kept offline in KeePass.

Enforced by `tools/check_sops.py` in pre-commit and CI: only `age1pq1…` recipients with the stanza `mlkem768x25519`, no plaintext values, no plaintext Kubernetes Secret.

Verified on 2026-12-20: sops 3.13.3 encrypts to a PQ key generated with age 1.4.0 and writes the stanza `mlkem768x25519`.

## Consequences

- age v1.3 or later is needed to generate keys; v1.4 generates PQ keys by default and warns about classic ones.
- PQ recipients are long (about 2,000 characters); purely cosmetic.
- Without the age key no restore is possible. It is stored locally in `.secrets/age-key.txt` (git-ignored) with a copy in KeePass, and in the cluster for KSOPS (from step 4). What lives where and what a lost or leaked key means: `docs/secrets.md`.
- gitleaks v8.30.1 does not detect post-quantum keys (`AGE-SECRET-KEY-PQ-1…`); a custom rule in `.gitleaks.toml` adds that (tested on 2026-12-20).
- Further rules for SSH, backups and GitHub secrets: `docs/requirements.md`, section 8.

## Sources

- [age v1.4.0 release notes](https://github.com/FiloSottile/age/releases/tag/v1.4.0), retrieved 2026-12-20
- [SOPS v3.13.3](https://github.com/getsops/sops/releases/tag/v3.13.3), retrieved 2026-12-20
