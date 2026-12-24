# Runbook: a partition runs full

Alerts `DiskUsageHigh` (80 %), `DiskUsageCritical` (90 %) and `DiskFullWithin7Days` (linear trend of two days), from `gitops/platform/monitoring/resources/disk-fill.yaml`. The dashboard "Disk fill" in Grafana shows each partition with its trend.

Partitions per node: `/boot/firmware` (kernel, firmware), `/` (system: OS, k3s, images, `local-system` volumes, Prometheus) and `/srv/scratch` (`local-scratch` volumes, disposable data only).

## What takes the space

```bash
tools/ansible-run ansible pi5 -b -m shell -a 'df -h / /srv/scratch /boot/firmware; du -xh -d2 / 2>/dev/null | sort -h | tail -15'
```

Typical causes on `/`:

- Container images: k3s removes unused images at 85 % disk use by itself (kubelet image GC). By hand: `k3s crictl rmi --prune`.
- A volume of `local-system`: `kubectl get pv` and `du -sh /var/lib/local-path/*`.
- Prometheus: capped at 4 GB (`retentionSize` in `gitops/platform/monitoring/values.yaml`).
- Old kernels: apt keeps four (`KernelCount`), `apt autoremove` removes the rest.

On `/srv/scratch`: delete what the owning app can fetch again, or shrink its cache setting.

## The partition is too small

If `/` keeps growing with the real workload, the partition rule (architecture, section 3) does not fit. scratch only holds disposable data, so it is recreated smaller and partition 2 grown online. That step is not rehearsed yet; plan it with the owner before running it.
