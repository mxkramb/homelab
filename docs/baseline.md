# Baseline

As of: 2026-12-16. Summary of the inventory; the full version with services and configuration lives in the private repo.

## The old system

- Raspberry Pi 4 (8 GB), Raspberry Pi OS on Debian 11, about 20 containers with Docker Compose.
- Boot SSD via USB, a second SSD as cache, media via SMB from the NAS.
- No infrastructure as code: Compose files in a private Git repo, changes by hand on the host.

## What the migration has to solve

| Problem | Solution in the target architecture |
|---|---|
| No backups | Velero and CloudNativePG to S3 on the NAS, rehearsed restore |
| Secrets not encrypted | SOPS with post-quantum age (ADR 0003) |
| OS without security updates (Debian 11) | fresh OS as code, updates automatic and coordinated |
| No memory controller, memory limits ineffective | cgroup settings via Ansible, limits in Kubernetes |
| Images without fixed versions | pinning by digest, Renovate (ADR 0004) |
| Manual work on the host | GitOps with Argo CD |

## Measured write load

Over 5.3 hours on 2026-12-16 (317 samples, one per minute, from `/proc/diskstats` via SSH; nothing was written on the host):

| | written | per hour | extrapolated per day | peak |
|---|---|---|---|---|
| Boot SSD | 3.3 GB | 622 MB | ≈ 15 GB | 65 MB/min |

- Matches the long-term value since the last boot (≈ 13 GB per day).
- Most of it comes from application databases and logs, followed by containerd and Docker.
- At a rated 600 TBW (23 TB so far, SMART: 3 % used) wear is not a problem. A 128 GB SSD with 40 TBW would last about 7 years; measures to reduce it are in the architecture.

Tooling: `tools/measure-write-load.sh`, analyzed with `tools/analyze_write_load.py`.
