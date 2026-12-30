# Architecture decision records (ADR)

Format: [MADR](https://adr.github.io/madr/), kept short. One file per decision, numbered sequentially. A superseded decision is not deleted but marked "superseded by".

Configuration points to the ADR with a short comment, e.g. `# ADR 0004`.

| No. | Decision | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record decisions as ADRs | accepted |
| [0002](0002-k3s.md) | k3s as Kubernetes distribution | accepted |
| [0003](0003-post-quantum-secrets.md) | Secrets with SOPS and age, post-quantum only | accepted |
| [0004](0004-pinning-and-renovate.md) | Pin everything, Renovate with a 3-day wait | accepted, partly changed by 0012 |
| [0005](0005-gateway-api.md) | Gateway API with Envoy Gateway instead of Ingress | accepted |
| [0006](0006-keycloak.md) | Keycloak as login service | accepted |
| [0007](0007-prometheus.md) | Prometheus for metrics | accepted |
| [0008](0008-security-scanning.md) | OSV-Scanner, Kyverno, Kubescape | accepted |
| [0009](0009-tools-in-container.md) | Tools in a container instead of on the host | accepted |
| [0010](0010-bsi-tr-02102.md) | Algorithms follow BSI TR-02102; no 256-bit curves for signatures | superseded by 0011 |
| [0011](0011-ed25519-signatures.md) | Ed25519 for SSH and deploy keys, with a trigger to move on | accepted |
| [0012](0012-self-hosted-renovate-and-automerge.md) | Renovate self-hosted in the cluster, automerge up to minor | accepted |
| [0013](0013-media-share-over-smb.md) | Media share over SMB3 with csi-driver-smb | accepted |
| [0014](0014-fixed-addresses-kube-vip.md) | Fixed LAN addresses with kube-vip, Cilium later | accepted |
| [0015](0015-tls-for-backups-caddy-internal-ca.md) | TLS for the backup endpoint with Caddy and its own CA | accepted |

Template: [template.md](template.md).
