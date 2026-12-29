# Runbook: sign in, and access without the login service

## Argo CD until Keycloak is in place

Argo CD has one local user, `admin`. Its password is generated at random on the first install and stored in the cluster, never in Git. Read it on the node:

```bash
tools/ansible-run ansible pi5 -b -m shell -a 'kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo'
```

After a rebuild the password is a new one. Nothing needs to be kept: read it again with the same command. The secret stays in place on purpose (owner decision, 2026-12-28); only admins on the node can read it.

## Users (realm homelab)

Keycloak is the user store itself; there is no LDAP. Realm, groups and OIDC clients are code (`gitops/platform/keycloak/realm.yaml`); users live in the private repo (`gitops/keycloak/users.yaml`), their passwords SOPS-encrypted (`keycloak-user-passwords.sops.yaml`, one key per user). keycloak-config-cli applies both every hour, so a lost database comes back with the same users and passwords; only passkeys and sessions are lost.

- New user: an entry in `users.yaml` (profile, group `admins` or `users`) and a password key in the SOPS file, then push. To apply at once:
  `tools/ansible-run ansible pi5 -b -m shell -a 'kubectl -n keycloak create job --from=cronjob/keycloak-config-cli config-cli-now'`
- Change a password: in the SOPS file, not in Keycloak (the next run resets it to the code).
- Read your password in your own terminal, not in a chat with an agent:
  `cd ../homelab-private && ../homelab/tools/wz sops -d --extract '["stringData"]["MXKRAMB_PASSWORD"]' gitops/keycloak/keycloak-user-passwords.sops.yaml`
- Email (verified), first and last name are part of the entry, so no login asks for them; the email links a Google login later.

Signs in through Keycloak today: Grafana (group `admins` becomes Admin, everyone else Viewer) and Argo CD ("Log in via Keycloak"; group `admins` gets `role:admin`, everyone else no rights). Argo CD CLI: `argocd login <host> --sso` (PKCE, callback on `localhost:8085`).

## After step 7 (Keycloak)

- Every UI signs in through Keycloak: Google, or a passkey when the internet is down.
- The local Argo CD `admin` is switched off (`admin.enabled: "false"`). The initial secret goes with it.
- Keycloak keeps its own local users with passkeys, so sign-in works without Google. These are not break-glass: if Keycloak is down, they are down too.

## Break-glass: Keycloak or the Gateway is down

The only access that needs neither Keycloak nor the Gateway is SSH to the node with its kubeconfig:

```bash
tools/ansible-run ansible pi5 -b -m shell -a 'kubectl get pods -A'
tools/ansible-run ansible pi5 -b -m shell -a 'kubectl -n argocd get applications'
```

Argo CD is driven through the Kubernetes API from there (`kubectl` on the `Application` resources). Fix Keycloak the GitOps way; if Argo CD itself is broken, see [argocd-recovery.md](argocd-recovery.md). If the node cannot be reached on its address, see [node-wifi.md](node-wifi.md).
