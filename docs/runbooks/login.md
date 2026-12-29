# Runbook: sign in, and access without the login service

## Quick reference: your account

All web UIs sign in through Keycloak, realm `homelab`. One sign-in counts for all of them (single sign-on).

| What | How |
|---|---|
| Your password | In your own terminal (not in a chat with an agent), in the homelab repo: `git -C ../homelab-private pull --ff-only && tools/wz sops -d --extract '["stringData"]["MXKRAMB_PASSWORD"]' /private/gitops/keycloak/keycloak-user-passwords.sops.yaml; echo` (the `echo` ends the line, so zsh shows no `%` after the password) (`tools/wz` mounts the private repo at `/private`; other users: their key, `<USERNAME>_PASSWORD`) |
| See your account (profile, sessions, passkeys) | `https://<auth host>/realms/homelab/account` |
| Sign out of Keycloak | "Sign out" in the account console. Log out in Argo CD ends only the Argo CD session (owner decision); Grafana's log out goes through Keycloak, as Grafana would otherwise sign you straight back in |
| Sign in as another user | Sign out of Keycloak first (above), then open the app: Keycloak asks for user and password again. Or a private browser window |
| Argo CD | "Log in via Keycloak", or `https://<argocd host>/auth/login` directly |
| Keycloak admin console | Your user, realm `homelab`: `https://<auth host>/admin/homelab/console/` (group `admins`). Realm `master` has no human admin: see "Keycloak admin" below |

The hosts are in the private repo (`gitops/routes/`).

## Argo CD

Argo CD has no local user: `admin` is switched off (`admin.enabled: "false"`, since 2026-12-29). Sign in through Keycloak. If the "Log in via Keycloak" button does nothing in a browser (seen in one browser; the request never leaves it), open `https://<argocd host>/auth/login` directly.

The Secret `argocd-initial-admin-secret` from the first install is still in the cluster but no longer opens anything. A fresh install has the admin switched off from the start; until Argo CD has synced itself with the private values (OIDC), use break-glass below.

## Users (realm homelab)

Keycloak is the user store itself; there is no LDAP. Realm, groups and OIDC clients are code (`gitops/platform/keycloak/realm.yaml`); users live in the private repo (`gitops/keycloak/users.yaml`), their passwords SOPS-encrypted (`keycloak-user-passwords.sops.yaml`, one key per user). keycloak-config-cli applies both every hour, so a lost database comes back with the same users and passwords; only passkeys and sessions are lost.

- New user: an entry in `users.yaml` (profile, group `admins` or `users`) and a password key in the SOPS file, then push. To apply at once:
  `tools/ansible-run ansible pi5 -b -m shell -a 'kubectl -n keycloak create job --from=cronjob/keycloak-config-cli config-cli-now'`
- Change a password: in the SOPS file, not in Keycloak (the next run resets it to the code).
- Read a password: see the quick reference at the top.
- Email (verified), first and last name are part of the entry, so no login asks for them; the email links a Google login later.

Signs in through Keycloak today: Grafana (group `admins` becomes Admin, everyone else Viewer) and Argo CD ("Log in via Keycloak"; group `admins` gets `role:admin`, everyone else no rights). Argo CD CLI: `argocd login <host> --sso` (PKCE, callback on `localhost:8085`).

## Keycloak admin

- Realm `homelab`: group `admins` holds `realm-admin`. Sign in with your own user at `https://<auth host>/admin/homelab/console/`. Realm, clients and users are code: changes in the console are reset by the next config-cli run (hourly), so change them in Git.
- Realm `master` has no human admin (`temp-admin` was deleted 2026-12-29). The only admin there is the service account of keycloak-config-cli (Secret `keycloak-config-cli-client`, client credentials). On a fresh install the operator hands it to Keycloak as bootstrap admin (`bootstrapAdmin.service` in `keycloak.yaml`); the operator also still creates a `temp-admin` user then. Delete it once config-cli has run:

```bash
tools/ansible-run ansible pi5 -b -m script -a tools/keycloak-delete-temp-admin.sh
```

- A human admin in `master` is needed only when the service account is broken. Keycloak's recovery command creates one (not tested here): `kubectl -n keycloak exec -it keycloak-0 -- /opt/keycloak/bin/kc.sh bootstrap-admin user`. Delete that user again afterwards.

## After step 7 (Keycloak)

- Every UI signs in through Keycloak (its own login or the Gateway's): password now, Google once the OAuth client exists ([guide](../guides/google-login.md)), a passkey when the internet is down.
- Keycloak keeps its own local users with passkeys, so sign-in works without Google. These are not break-glass: if Keycloak is down, they are down too.

## Login at the Gateway (UIs without their own login)

- Homepage, Prometheus and Alertmanager have no login of their own. Envoy Gateway signs users in through Keycloak (client `gateway`), one SecurityPolicy per route in the private repo. Homepage: any user of realm `homelab`. Prometheus and Alertmanager: group `admins` only (claim `groups` in the access token, audience `gateway`); others get 403.
- Sign out of one of them: `https://<host>/oauth2/logout` (ends the Keycloak session too).
- Kyverno policy `routes-need-login` refuses a route unless a SecurityPolicy of the same name with OIDC targets it. Exceptions are listed in the policy: Argo CD, Keycloak and Grafana (own Keycloak login), the HTTP-to-HTTPS redirect. A new UI with its own Keycloak login goes on that list.
- If Keycloak cannot be reached or a SecurityPolicy is invalid, the route answers 500 (tested with an issuer that does not exist): it fails closed.

## Break-glass: Keycloak or the Gateway is down

The only access that needs neither Keycloak nor the Gateway is SSH to the node with its kubeconfig:

```bash
tools/ansible-run ansible pi5 -b -m shell -a 'kubectl get pods -A'
tools/ansible-run ansible pi5 -b -m shell -a 'kubectl -n argocd get applications'
```

Argo CD is driven through the Kubernetes API from there (`kubectl` on the `Application` resources). Fix Keycloak the GitOps way; if Argo CD itself is broken, see [argocd-recovery.md](argocd-recovery.md). If the node cannot be reached on its address, see [node-wifi.md](node-wifi.md).
