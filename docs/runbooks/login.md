# Runbook: sign in, and access without the login service

## Argo CD until Keycloak is in place

Argo CD has one local user, `admin`. Its password is generated at random on the first install and stored in the cluster, never in Git. Read it on the node:

```bash
tools/ansible-run ansible pi5 -b -m shell -a 'kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo'
```

After a rebuild the password is a new one. Nothing needs to be kept: read it again with the same command. The secret stays in place on purpose (owner decision, 2026-12-28); only admins on the node can read it.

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
