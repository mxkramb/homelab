# 0008: OSV-Scanner, Kyverno, Kubescape

- Status: accepted
- Date: 2026-12-20

## Context

Dependencies, images and cluster configuration should be checked continuously. Trivy, the most widespread tool, was compromised in March 2026 through stolen credentials.

## Options

| Tool | Purpose | CNCF | Backer |
|---|---|---|---|
| OSV-Scanner | dependencies, images | – | Google |
| Grype | images | – | Anchore |
| Trivy | images, configuration | – | Aqua |
| Kyverno | policies in the cluster | graduated | Nirmata |
| Kubescape | cluster and images | incubating | ARMO |
| Falco | runtime | graduated | Sysdig |

## Decision

- CI: OSV-Scanner, gitleaks, CodeQL for own code.
- Cluster: Kyverno (e.g. pinned images only), Kubescape once the Pi 4 as worker frees up RAM.
- Falco later.

## Consequences

Several tools instead of one; in return each is the standard for its purpose and none has a fresh supply-chain incident.

## Sources

- [GHSA-69fq-xp46-6x23 (Trivy)](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23), retrieved 2026-12-19
- CNCF status: [cncf/landscape](https://github.com/cncf/landscape/blob/master/landscape.yml), retrieved 2026-12-16
