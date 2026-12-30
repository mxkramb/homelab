# Runbook: Velero backups and restores

Velero (`gitops/platform/velero/`) backs up the Kubernetes objects of all namespaces and the content of volumes (node agent, Kopia) every day at 01:30 UTC to bucket `k8s-velero` on Garage, over TLS through Caddy ([ADR 0015](../adr/0015-tls-for-backups-caddy-internal-ca.md)). Backups are kept 30 days. Target, key and the Kopia repository password are in the private repo (app `velero-backup-target`).

Not in the backup:

- **Secrets.** They would land unencrypted in the bucket, Argo CD's SOPS key among them. They come back from Git (SOPS) or their operators create them again.
- **Volumes** listed in `gitops/platform/velero/resources/resource-policy.yaml`: `local-scratch` (disposable), SMB shares (ZFS snapshots on the NAS), `emptyDir`, CloudNativePG volumes ([database backups](postgres-backup.md)), Prometheus.

Volume data is encrypted in the Kopia repository (AES-256-GCM, key from the repository password). Without that password the volume backups cannot be read: it lives only in `gitops/velero/repo-credentials.sops.yaml` of the private repo.

## Alerts

`VeleroBackupTooOld`, `VeleroBackupFailed` and `VeleroNoMetrics` in `gitops/platform/monitoring/resources/backups.yaml`.

```bash
tools/ansible-run ansible pi5 -b -m shell -a 'k3s kubectl -n velero get bsl,schedules.velero.io,backups.velero.io; k3s kubectl -n velero get backuprepositories.velero.io -o custom-columns=N:.metadata.name,P:.status.phase,M:.status.message'
```

The full name `backups.velero.io` matters: `kubectl get backup` means CloudNativePG's Backup. The CLI runs in the server pod: `P=$(k3s kubectl -n velero get pod -o name | grep pod/velero-); k3s kubectl -n velero exec $P -c velero -- /velero backup logs <name>`.

Typical causes: the NAS, Garage or Caddy is down (the BackupStorageLocation shows `Unavailable`); the Caddy root changed (replace it in the BSL's `caCert` of the private repo); the bucket quota is full; a BackupRepository stays `NotReady` after an error (delete it, Velero creates it again).

## Restore a namespace

Rehearsed 2026-12-30 with a throwaway namespace (a `local-system` volume, a `local-scratch` volume and an `emptyDir`): backup in 16 s, namespace deleted, restored and its app running again **12 seconds** after the Restore was created. The `local-system` volume came back byte-identical; the scratch volume came back empty, as intended.

```yaml
# k3s kubectl apply -f -; the namespace must be gone (or the objects absent) first
apiVersion: velero.io/v1
kind: Restore
metadata:
  name: <namespace>-<date>
  namespace: velero
spec:
  backupName: <backup>   # for example velero-daily-20270101013000
  includedNamespaces: [<namespace>]
```

For a namespace Argo CD manages, pause its app's automated sync first, or Argo CD recreates the objects empty before Velero restores the volumes. Secrets of the namespace come back through Argo CD.
