# Guide: SMB access on TrueNAS for csi-driver-smb

The cluster reads and writes media on the NAS over SMB3 (ADR 0013). Desktop clients already use the media dataset over SMB; the cluster gets its own user on the same share. The owner sets it up once; the agent stores the connection details encrypted. About 15 minutes.

Labels follow the TrueNAS documentation of late 2026 and were not checked in the owner's UI; they may differ slightly between versions.

## 0. Snapshots first

The cluster may write to the dataset, so a faulty workload must not be able to destroy files for good.

`Data Protection` → `Periodic Snapshot Tasks` → `Add`.

- **Dataset:** the media dataset.
- **Recursive:** on if it has child datasets.
- **Schedule:** daily. **Snapshot Lifetime:** for example 2 weeks.

Also note the group that owns the media files: `Datasets` → the media dataset → `Permissions`. The new user joins it in step 1.

## 1. Add a user for the cluster

`Credentials` → `Users` → `Add`.

- **Username:** for example `k8s-media`.
- **Password:** random, at least 32 characters, from your password manager. Do not reuse it anywhere.
- **SMB User:** on.
- **Primary Group:** create a new one, or use the media group. **Auxiliary Groups:** only the media group from step 0, nothing else (no `builtin_administrators`).
- **Home Directory:** none (`/var/empty`). **Shell:** `nologin`. **SSH password login:** off, no authorized keys.

`Save`.

The user can then reach only what grants access to the media group or to the user itself. Check that no other share's ACL grants `everyone@` or a group the user is in.

## 2. Grant access on the dataset

`Datasets` → the media dataset → `Permissions` → `Edit`.

- If the media group already has modify rights: nothing to do.
- Otherwise add an ACL entry for the media group (or the new user) with `Modify`, applied to child files and folders. Read-only is your call if the cluster only reads; it can be changed later.

Do not change the dataset's ACL type or preset; the existing SMB permissions stay valid.

The share itself stays as it is. Check that SMB1 is off in the SMB service (`System` → `Services` → `SMB`). The cluster mounts with encryption required (`seal`), so no server setting is needed for that.

## 3. Hand over

The agent prepares an encrypted file in the private repository with placeholders for the NAS name, the share name, the user name and the password. Fill it in yourself, so the password never passes through the chat:

```bash
tools/wz sops edit <file the agent names>
```

The agent then mounts the share once from the Pi 5 to check access and encryption, and sets up csi-driver-smb.

## Limits

- SMB3 encryption has no public-key step; it rests on the password and AES-GCM. A long random password keeps an offline attack on a captured login out of reach. Secrets and databases never go to this share.
- In the pod all files belong to one user and group (mount options `uid`, `gid`); the dataset ACL decides what is allowed on the NAS.
- SQLite and other databases do not belong on SMB (architecture, storage).

## Revoke

`Credentials` → `Users` → the cluster user → `Edit`: lock the account or delete it. Desktop clients keep working.
