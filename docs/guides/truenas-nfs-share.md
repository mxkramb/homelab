# Guide: NFS share on TrueNAS for csi-driver-nfs

The cluster reads media from the NAS over NFS (requirements, storage). The dataset that desktop clients already use over SMB gets a second share over NFS; SMB stays as it is. The owner sets it up once; the agent stores the address and path encrypted. About 10 minutes.

Labels follow the TrueNAS documentation of late 2026 and may differ slightly between versions.

## 0. Before you start

- The Pi 5 needs a fixed address: a DHCP reservation on the router for its Wi-Fi interface. Later the Pi 4 joins as a worker (step 10) and needs one too.
- Find the user and group that own the media files: `Datasets` → the media dataset → `Permissions`. The NFS share maps every client to them (step 2).

## 1. Turn on NFSv4

`System` → `Services` → `NFS` → edit.

- **Enabled Protocols:** tick `NFSv4`. Leave `NFSv3` as it is if other clients use it; the cluster only needs NFSv4.
- **Require Kerberos for NFSv4:** off (no directory service here, see "Limits").
- **Bind IP Addresses:** the NAS address on the home network, or empty for all.
- **Start Automatically:** on.

`Save`.

## 2. Add the share

`Shares` → `Unix (NFS) Shares` → `Add`.

- **Path:** the media dataset, the same one the SMB share uses. Not its parent.
- **Description:** for example `k8s media`.
- **Hosts:** the Pi 5 address only. Leave **Networks** empty, so no other device can mount it.
- `Advanced Options`:
  - **Read-Only:** tick it if the cluster only ever reads media. Untick it if workloads must write (new files, metadata). Your call; it can be changed later.
  - **Mapall User** and **Mapall Group:** the owner of the media files from step 0. Every access from the cluster then acts as that user: files written by pods look the same to SMB clients, and no pod can act as root on the NAS.
  - Leave **Maproot User** and **Maproot Group** empty (mapall covers root too).
  - **Security:** `SYS`.

`Save`. If TrueNAS asks to enable the service, choose `Enable Service`.

Do not change the dataset's ACL or preset for this: preset and case sensitivity cannot be changed after creation, and the existing SMB permissions stay valid.

## 3. Hand over

Tell the agent the NAS address and the share's path. Both are private: the agent stores them SOPS-encrypted in the private repository, never in this one. The agent then mounts the share once from the Pi 5 to check access and sets up csi-driver-nfs.

## Limits

- `SYS` security trusts the user IDs the client reports, and NFS traffic is not encrypted on the home network. Mapall and the single allowed host limit what a client can do; encryption in transit (`KRB5P`) would need Kerberos and a directory service. Fine for media, not for anything sensitive: secrets and databases never go to this share.
- NFS ignores the SMB share's own ACL; only the dataset ACL applies to both.
- Copying files over NFS can drop extended attributes that SMB clients rely on. Workloads that write should create new files, not copy SMB-managed ones around.
- SQLite and other databases do not belong on NFS (architecture, storage).

## Revoke

Disable or delete the share under `Shares` → `Unix (NFS) Shares`. The SMB share keeps working.
