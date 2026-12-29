# 0006: Keycloak as login service

- Status: accepted
- Date: 2026-12-19

## Context

All UIs should share one login. Requirements: Google login for the household, login without internet, access per app and person, configuration as code, later also for public services.

## Options

| | Google | own users and passkeys | as code | CNCF |
|---|---|---|---|---|
| Keycloak | yes | yes | yes (keycloak-config-cli) | incubating |
| Authentik | yes | yes | yes (blueprints) | – |
| Zitadel | yes | yes | partly | – |
| Dex | yes | no | yes | sandbox |
| Authelia | no | yes | yes | – |
| Pocket ID | no | passkeys only | partly | – |

## Decision

Keycloak as broker, run via the official operator, database via CloudNativePG, configuration via keycloak-config-cli. User list (email, groups) in the private repo, doubling as the allow list. Google as identity provider, linked via the verified email. Without internet: self-registered passkeys. Apps speak only OIDC.

## Consequences

- More RAM than Authentik.
- Two things cannot be code: the OAuth client at Google (created once by hand) and the passkeys (user data, in the database backup).
- Amended 2026-12-29 (owner decision): Google is dropped. Users exist in Keycloak anyway, so Google would only replace the password; a passkey does that and works offline. Only the passkeys remain outside code.
- Amended 2026-12-29 (owner decision): for Jellyfin, Jellyseerr and co., whose apps need user and password, LLDAP becomes the shared user directory later, with users and groups as code in the private repo so a rebuild restores everyone. Keycloak federates it.
- Break-glass access without Keycloak: SSH to the node with its kubeconfig. Amended 2026-12-28 (owner decision): the local Argo CD admin is switched off once SSO works, because the kubeconfig already covers it. Keycloak's own local users with passkeys cover sign-in without Google, not an outage of Keycloak.
- Other identity providers (LDAP, Active Directory) can be added later as Keycloak federation without touching the apps.
- The login service stays replaceable because apps only know OIDC.
