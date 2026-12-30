# 0015: TLS for the backup endpoint with Caddy and its own CA

- Status: accepted
- Date: 2026-12-30

## Context

Backups go to Garage on the NAS (requirements, section 7). Garage's S3 API speaks plain HTTP. CloudNativePG backups are not encrypted client-side (requirements, section 8), so without TLS the Keycloak database, password hashes included, crosses the home network in the clear; Wi-Fi only protects the radio link. The endpoint is a DNS alias under `home.arpa`, for which no public CA issues certificates. The cluster and the NAS should not depend on each other to keep certificates valid.

## Options

- **Caddy on the NAS with its own CA (`tls internal`):** Caddy creates a root (about 10 years), a short-lived intermediate and leaf, and renews them itself. Clients trust the public root, kept in the repository. No token, no internet access.
- **Caddy with Let's Encrypt over Cloudflare DNS-01:** a publicly trusted certificate, but it needs a name under the real domain and a second Cloudflare token with DNS edit rights stored on the NAS.
- **Certificate from cert-manager in the cluster:** the NAS would need every renewal copied over, by hand or by a script with access to both sides.
- **Plain HTTP:** accepted only as long as no backup runs.

## Decision

Chosen: Caddy with its own CA (owner, 2026-12-30), because it renews without any credential leaving the NAS and the clients still verify the full chain against a pinned root. Caddy runs as an app next to Garage, joins Garage's network and publishes only HTTPS; Garage's plain S3 port is no longer published on the LAN. Caddy (Go) negotiates the hybrid key exchange `X25519MLKEM768` with clients that offer it.

## Consequences

- CloudNativePG and Velero get the root as their CA bundle; a new root (after a loss of Caddy's data or in about 10 years) means updating that bundle.
- Caddy's CA key lies on the NAS. Whoever has a shell there can issue certificates for this CA, but can read the backups anyway.
- Caddy lives on the NAS, outside Renovate: it is updated with the NAS's apps.
- Whether the CloudNativePG backup client negotiates the post-quantum key exchange depends on its TLS library; checked when the backup is set up.

## Sources

- Caddy documentation, `tls internal` and the `pki` app: https://caddyserver.com/docs/caddyfile/directives/tls, retrieved 2026-12-30
- Guide: [truenas-garage-backup.md](../guides/truenas-garage-backup.md), step 4
