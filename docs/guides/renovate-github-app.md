# Guide: GitHub App for Renovate

Renovate runs as a CronJob in the cluster and signs in as its own GitHub App (ADR 0012). The owner creates the app once; the agent encrypts its key with SOPS. About 10 minutes.

## 1. Create the app

GitHub → profile picture → `Settings` → `Developer settings` → `GitHub Apps` → `New GitHub App`.

- **GitHub App name:** anything unique, for example `<your-name>-renovate`. It shows as the author of the pull requests.
- **Homepage URL:** the URL of this repository.
- **Webhook:** untick `Active`. Renovate runs on a schedule and needs no events.
- **Repository permissions** (everything else stays `No access`):

  | Permission | Access | Why |
  |---|---|---|
  | Checks | Read and write | read CI results before it merges |
  | Commit statuses | Read and write | its own status, for example the 3-day wait |
  | Contents | Read and write | branches and commits for updates |
  | Dependabot alerts | Read-only | known vulnerabilities, merged without the wait |
  | Issues | Read and write | the dependency dashboard |
  | Metadata | Read-only | mandatory |
  | Pull requests | Read and write | open, update and merge its pull requests |
  | Workflows | Read and write | update the pinned actions in `.github/workflows/` |

- **Organization and account permissions:** none.
- **Where can this GitHub App be installed?** `Only on this account`.

`Create GitHub App`.

## 2. Key and App ID

On the app's page:

1. Note the **App ID** under `About`. It is not a secret.
2. `Private keys` → `Generate a private key`. The browser downloads a `.pem` file.
3. Move it into this repository as `.secrets/renovate-app.pem`. `.secrets/` is git-ignored.

## 3. Install the app

App page → `Install App` → your account → `Only select repositories` → this repository and the private one → `Install`.

## 4. Hand over

Tell the agent the App ID. The agent encrypts the App ID and the key into `gitops/platform/renovate/github-app.sops.yaml` and deletes the plaintext `.pem`. No copy is needed: if the key is lost, generate a new one on the app's page and repeat step 2; the old one can be deleted there.

## Rotate or revoke

- Rotate: generate a new key, hand it over as above, then delete the old key on the app's page.
- Revoke at once: delete the key on the app's page, or suspend the installation under `Settings` → `Applications`.
