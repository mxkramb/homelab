# 0013: Media share over SMB with csi-driver-smb

- Status: accepted
- Date: 2026-12-22

## Context

Workloads in the cluster read and write media files that live on the NAS (TrueNAS, ZFS). Desktop clients already use the same dataset over SMB, and the old system mounts it over CIFS. The cluster needs a shared filesystem for it, mountable from any node.

Constraints:

- The nodes have no fixed IP address and no DHCP reservation; they are reached by DNS name.
- Media is not sensitive in the sense of ADR 0003, but the home network is not trusted to keep traffic private either.
- Files written by the cluster must stay usable for the SMB clients.

## Options

- NFSv4 with `SYS` security and `csi-driver-nfs`: simple, but the server only checks the client's address and trusts the user IDs it reports. Without a fixed address the export cannot be limited to the node. Traffic is unencrypted.
- NFSv4 with Kerberos (`krb5p`): authenticated and encrypted, but needs a KDC and keytabs on every node, far too much for one share.
- SMB3 with `csi-driver-smb`: a login per user, transport encryption with `seal`, the same protocol the dataset already serves.
- iSCSI: a block device with its own filesystem. The files would no longer be visible to the SMB clients.

## Decision

SMB3 with `csi-driver-smb` (Kubernetes SIG Storage).

- An own TrueNAS user for the cluster, with access to the media dataset only, no shell, no other groups.
- Mount options force SMB 3.1.1 and encryption (`vers=3.1.1,seal`); all files appear in the pod as one fixed user and group.
- The password is random, at least 32 characters, and exists only SOPS-encrypted in the private repo (SMB has no key login). The NAS name, share name and user name live there too.
- Setup by the owner: [guide](../guides/truenas-smb-share.md).

## Consequences

- No dependency on node addresses: a new node mounts the share with the same credentials.
- ADR 0003 holds: the password is stored only with the post-quantum age recipients. On the wire SMB3 uses no public-key step that a quantum computer could break later; login and encryption rest on the password and AES-GCM. A long random password keeps an offline attack on a captured login out of reach. Nothing sensitive goes to this share anyway.
- The client and the NAS negotiate AES128-GCM (seen 2026-12-22). Owner decision 2026-12-22: kept, not forced to AES-256-GCM. It only protects transport inside the home network, for media; secrets at rest stay with SOPS and the post-quantum recipients.
- SMB has no POSIX ownership per file inside the pod and no reliable file locking for databases: SQLite and other databases stay on local volumes (architecture, storage).
- Hardlinks are not available. Not needed: incomplete downloads stay on `local-scratch` and are copied once finished.
- The mount credentials are a Kubernetes Secret, encrypted at rest by k3s (`secrets-encryption`, step 3).
- No two systems write the same data: a cluster workload gets write access to a path only after the old system's writer for that path is stopped (migration per workload).
- Before the cluster may write, the media dataset gets daily ZFS snapshots, so a faulty workload cannot destroy files for good.

## Sources

- [csi-driver-smb](https://github.com/kubernetes-csi/csi-driver-smb), release v1.20.4 of 2026-10-23, retrieved 2026-12-22
- [mount.cifs(8)](https://man7.org/linux/man-pages/man8/mount.cifs.8.html), options `vers`, `seal`, `uid`, `gid`, retrieved 2026-12-22
