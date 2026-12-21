# 0012: Self-hosted Renovate, automerge up to minor

- Status: accepted
- Date: 2026-12-21
- Changes: ADR 0004 (where Renovate runs, what merges itself)

## Context

ADR 0004 planned Renovate as the hosted GitHub app and automerge for patches only. Two things changed that:

- The hosted app runs at Mend and clones every repository it is installed on. The private repo holds the inventory and the list of private workloads in plaintext (secrets stay SOPS-encrypted). The owner wants it to stay in the home network.
- The cluster is meant to look after itself. If every minor update waits for a click, the owner approves them without reading, which is review in name only.

## Options

Where Renovate runs:

- Hosted GitHub app (Mend): no operations work, but the private repo leaves the network.
- GitHub Actions in the repo: needs a token as a GitHub secret, which ADR 0003 rules out (GitHub encrypts secrets classically).
- CronJob in the cluster: one more workload, the token SOPS-encrypted with the post-quantum recipients like every other secret.

How Renovate authenticates:

- Personal access token: long-lived, tied to the owner's account.
- Own GitHub App (created by the owner, not Mend's): the job exchanges the app key for an installation token that expires after one hour, with only the permissions the app was given.

## Decision

- Renovate runs as a daily CronJob in the cluster (step 5), one job for both repos, same `renovate.json5`.
- It authenticates as an own GitHub App with minimal permissions: contents, pull requests, checks, commit statuses and workflows (write; workflows because the actions in `.github/workflows/` are pinned too), issues for the dependency dashboard, Dependabot alerts (read, for vulnerability fixes), no administration. Setup: [guide](../guides/renovate-github-app.md). The app's private key is SOPS-encrypted. GitHub only issues RSA keys for apps; this is an accepted exception to ADR 0011, the key only ever signs a short-lived token request.
- Pull requests opened with the app's token start CI, so automerge waits for real checks.

What merges itself, always after the 3-day wait of ADR 0004 and only through a pull request with all checks green (Renovate merges, not GitHub's auto-merge, which would merge at once without required checks):

| Update | Merges itself | Why |
|---|---|---|
| Patch, digest, pin | yes | bug and security fixes, same behaviour |
| Minor | yes | new features, no intended breaks; CI renders and validates every manifest |
| Known vulnerability | yes, without the wait | waiting is the larger risk |
| Major | no, pull request | breaking changes, migrations; reviewed with a coding agent |
| Argo CD minor | no, pull request | Argo CD updates itself; a broken Argo CD cannot roll itself back |
| k3s minor | no, pull request | a Kubernetes minor removes APIs |

## Consequences

- Most updates arrive without the owner. The owner sees majors, Argo CD minors and k3s minors.
- Accepted risk: the cluster holds a key that can write to both repos. Whoever takes over the cluster can open a pull request that merges itself if CI is green, and Argo CD rolls it out. Only a mandatory human review prevents that, and it would defeat self-management. Accepted because whoever controls the cluster already controls the workloads and their data; Git gains them persistence, not access. Limited by: the app's minimal permissions, the token's one-hour lifetime, required status checks once the repo is public, and Git history showing every change.
- The wait needs a release date, and some registries report none (the AWS mirror, GHCR, Quay); their updates would wait forever without a sign. Where Docker Hub carries the same image (same digest), Renovate looks it up there (`overridePackageName`). Two images exist only on registries without dates, Argo CD (Quay) and kured (GHCR); they are the exceptions without the wait: each is released together with its Helm chart (which keeps its wait) and grouped with it. A CI job (`tools/check_release_dates.py`) runs Renovate in lookup mode and fails when a dependency has no dates, so a new one shows up as a red check.
- A broken Argo CD after an update is recovered by hand: [runbook](../runbooks/argocd-recovery.md).
- If the cluster is down, no updates arrive. Recovery does not depend on Renovate, everything needed is pinned in Git.
- k3s: today Ansible applies `k3s_version`, so a merged k3s patch only takes effect on the next `site.yml` run. With the system-upgrade-controller (step 5) the version moves into a Plan in `gitops/` and k3s patches roll out by themselves.
- Until step 5 Renovate does not run. Its config is checked in CI-like conditions with `renovate-config-validator` and a local extract.

## Sources

- [Renovate: self-hosting](https://docs.renovatebot.com/getting-started/running/), retrieved 2026-12-21
- [Renovate: automerge, platformAutomerge](https://docs.renovatebot.com/key-concepts/automerge/), retrieved 2026-12-21
- [GitHub: authenticating as a GitHub App installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation), retrieved 2026-12-21
- [GitHub: managing private keys for GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps), retrieved 2026-12-21
