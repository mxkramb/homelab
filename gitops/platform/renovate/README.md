# Renovate

Self-hosted Renovate as a daily CronJob (ADR 0012), for every repository the own GitHub App is installed on. Repository rules: `renovate.json5` in each repository.

| File | Purpose |
|---|---|
| `cronjob.yaml` | Runs at 03:00 Berlin time. Init container trades the app key for a one-hour installation token, then Renovate runs. Non-root, read-only root filesystem, no service account token. |
| `github-app-token.mjs` | The token exchange, with Node from the Renovate image; no extra image or dependencies. |
| `config.js` | Global config: GitHub, every repository of the installation, no onboarding, commits through the API. |
| `github-app.sops.yaml` | App ID and key (Secret `renovate-github-app`), SOPS-encrypted, decrypted by KSOPS. Created from the [guide](../../../docs/guides/renovate-github-app.md). |

Tests for the token exchange, against a local stand-in for the GitHub API (CI runs them too):

```bash
docker run --rm --read-only --tmpfs /tmp --user 12021:0 --network none \
  -v "$PWD/gitops/platform/renovate:/t:ro" -w /t --entrypoint node \
  "$(grep -m1 -oE 'ghcr.io/renovatebot/renovate:[^[:space:]]+' gitops/platform/renovate/cronjob.yaml)" \
  --test github-app-token.test.mjs
```

Run once now instead of waiting for the night:

```bash
tools/ansible-run ansible pi5 -b -m shell -a 'kubectl -n renovate create job --from=cronjob/renovate manual-$(date +%s)'
```
