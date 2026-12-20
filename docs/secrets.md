# Secrets: what lives where, and what happens if a key is lost or leaks

Companion to ADR 0003 and requirements.md, section 8. Explains the model; step-by-step
runbooks follow with the backup work (step 6) and the DR rehearsal (step 11).

## The model in one paragraph

Every secret in Git is a SOPS file. SOPS encrypts the values with a random data key
(AES-256-GCM) and stores that data key encrypted to the age recipient in `.sops.yaml`
(post-quantum hybrid ML-KEM-768 + X25519). The recipient is public: anyone can encrypt,
only the holder of the age private key can decrypt. So the repo can be public; its
security rests on one key.

## Inventory

| What | Where | Protected by |
|---|---|---|
| age private key (the master key) | laptop `.secrets/age-key.txt` (git-ignored, mode 600); KeePass; cluster Secret `argocd/sops-age` (since step 4, owner decision 2026-12-20) | KeePass master password; on the Pi root access, and the k3s datastore encrypts Secrets at rest (AES, key on the same disk) |
| age public key (recipient) | `.sops.yaml` in both repos | public by design |
| SOPS files | `gitops/**/*.sops.yaml` (public repo), `ansible/**/*.sops.yaml` and private apps (private repo) | the age private key |
| Argo CD deploy keys (read-only, one per repo, ECDSA P-384) | private part: SOPS in `gitops/platform/argocd/repos/` and, decrypted, as Secrets in the cluster; public part: GitHub repo settings | SOPS; GitHub limits them to read access on one repo |
| Admin SSH key (ECDSA P-384, ADR 0010) | laptop `.secrets/ssh/homelab_ecdsa384` (git-ignored); KeePass; public part on the nodes and in the private inventory | KeePass; SSH with post-quantum key exchange only |
| SSH host key of each node (ECDSA P-384) | on each node in `/etc/ssh/homelab_host_ecdsa384_key`; pinned in `.secrets/ssh/known_hosts` | node root |
| Wi-Fi password | SOPS in the private inventory; on the node in `/etc/netplan` (root only) | SOPS, node root |
| k3s token, kubeconfig | on the server only (root only) | node root |

## Scenarios

**age key lost (laptop and KeePass).** Nothing in Git can be decrypted any more. While the
cluster runs, its copy (`sops-age`) still exists: read it from the node and store it in
KeePass again. If the cluster is gone too, every SOPS value is lost and has to be created
anew; today all of them can be (new deploy keys, the Wi-Fi password from the router).
That changes with backups (step 6): the backup passwords live in SOPS, and without them
the backups are unreadable. Hence a second offline copy of the age key (for example
printed and stored away from home) before step 6.

**age key leaked.** Whoever has it can decrypt every SOPS file, including old versions in
the Git history, and a public repo means everyone has the ciphertext. Generating a new key
and re-encrypting (`sops updatekeys`) only protects future secrets. Every secret that was
ever encrypted to the old key must itself be replaced: new deploy keys, new Wi-Fi password,
new tokens and passwords. The inventory above is the checklist.

**Node stolen or compromised.** The disk is not encrypted, and the cluster holds the age
key. Treat it as a leaked age key, plus remove the node's admin key access and replace the
deploy keys at GitHub.

**Admin SSH key lost.** No password login exists, so the nodes are locked. With physical
access: mount the NVMe on another machine and add a new public key, or rebuild the node
from Git (steps 1 to 4) and restore data from backup.

**Deploy key leaked.** It grants read access to one repo, nothing else. Delete it at
GitHub, generate a new one, encrypt it into `gitops/platform/argocd/repos/`.

## Limits

- One key for everything is simple, but a leak exposes everything. A separate cluster key
  was considered and declined for now (owner decision 2026-12-20).
- The k3s at-rest encryption key sits on the same disk as the datastore; it protects a
  copied datastore file, not a copied disk.
