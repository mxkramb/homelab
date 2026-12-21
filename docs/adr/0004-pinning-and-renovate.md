# 0004: Pin everything, Renovate with a 3-day wait

- Status: accepted; where Renovate runs and what merges itself changed by [0012](0012-self-hosted-renovate-and-automerge.md)
- Date: 2026-12-19

## Context

Tags of images and actions can be moved after the fact. In March 2026, tags of `trivy-action` were force-pushed to malicious code. At the same time, updates should arrive quickly and without manual work.

## Decision

- GitHub Actions and pre-commit hooks by commit SHA, images by digest, Helm charts by fixed version.
- Renovate as a GitHub app maintains the pins.
- Patches are merged automatically, no earlier than 3 days after release (`minimumReleaseAge: "3 days"`). Majors, k3s and platform components always as pull requests. Security fixes immediately as pull requests.

Why 3 days:
- npm allows unpublishing a package for 72 hours. After that a version is stable.
- Compromised releases are usually detected and pulled within hours to days, as in the Trivy incident in March 2026.
- Counterexample: the xz backdoor (CVE-2024-3094) went unnoticed for about a month. The wait protects against quickly detected attacks, not all of them.

## Consequences

Updates arrive up to 3 days later. Security fixes bypass the wait.

## Sources

- [Renovate: minimumReleaseAge](https://docs.renovatebot.com/configuration-options/#minimumreleaseage), retrieved 2026-12-19
- [npm unpublish policy](https://docs.npmjs.com/policies/unpublish), retrieved 2026-12-19
- [GHSA-69fq-xp46-6x23 (Trivy)](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23), retrieved 2026-12-19
- [CVE-2024-3094 (xz)](https://nvd.nist.gov/vuln/detail/CVE-2024-3094), retrieved 2026-12-19
