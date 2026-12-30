# Runbook: a database backup fails

Alerts `PostgresBackupTooOld` (no base backup for 26 hours), `PostgresBackupFailed`, `PostgresWALArchivingFailing` and `PostgresBackupNoMetrics`, from `gitops/platform/monitoring/resources/backups.yaml`. Each CloudNativePG database writes WAL continuously and a base backup daily through the Barman Cloud plugin to Garage on the NAS, over TLS through Caddy ([ADR 0015](../adr/0015-tls-for-backups-caddy-internal-ca.md)). Today this covers the Keycloak database (`keycloak/keycloak-db`).

## Where it fails

```bash
tools/ansible-run ansible pi5 -b -m shell -a 'k3s kubectl -n keycloak get backups; k3s kubectl -n keycloak get cluster keycloak-db -o jsonpath="{range .status.conditions[*]}{.type}={.status} {.message}{\"\n\"}{end}"; k3s kubectl -n keycloak logs keycloak-db-1 -c plugin-barman-cloud --tail=30'
```

Typical causes:

- The NAS, Garage or Caddy is down: the endpoint answers `403` when it works. From the node: `curl -so /dev/null -w '%{http_code}' --cacert <root.crt> https://<endpoint>:30443`.
- The Caddy root changed (new Caddy data): replace `gitops/platform/garage-ca/root.crt` with the new root, see the guide [TrueNAS: Garage for the backups](../guides/truenas-garage-backup.md).
- The bucket quota is full: `garage bucket info k8s-cnpg` on the NAS; old backups go by the ObjectStore's retention policy.
- The key was revoked or rotated: set it again in the SOPS file of the private repo (guide, step 3).
- `PostgresBackupNoMetrics`: the PodMonitor (`gitops/platform/keycloak/pod-monitor.yaml`) or the plugin sidecar in the database pod is missing.

## While WAL is not archived

Postgres keeps WAL on its own volume until archiving works again, so the volume fills. Fix the cause the same day; the disk alerts ([disk-full](disk-full.md)) warn too. A backup by hand once it works again:

```bash
tools/ansible-run ansible pi5 -b -m shell -a 'printf "apiVersion: postgresql.cnpg.io/v1\nkind: Backup\nmetadata:\n  name: keycloak-db-manual\n  namespace: keycloak\nspec:\n  cluster:\n    name: keycloak-db\n  method: plugin\n  pluginConfiguration:\n    name: barman-cloud.cloudnative-pg.io\n" | k3s kubectl create -f -'
```

## Restore

Not rehearsed yet (step 6 of the implementation plan).
