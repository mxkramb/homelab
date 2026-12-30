# Guide: Garage buckets and keys for the cluster's backups

Backups go to Garage, the S3 store that already runs on the NAS (requirements, section 7). Each purpose gets its own bucket and key, so one leaked key reaches one bucket only:

| Bucket and key | Used by | Content |
|---|---|---|
| `k8s-cnpg` | CloudNativePG (Barman Cloud) | base backups and WAL of the cluster's PostgreSQL databases (Keycloak today, passkeys included) |
| `k8s-velero` | Velero with node agent (Kopia) | Kubernetes objects and volume data, encrypted client-side |

The owner sets this up once; the agent never sees a secret key. About 15 minutes.

Commands follow the Garage v2 documentation of late 2026 and were not run against the owner's Garage (step 1 is from the owner's first try: the image has no shell); the TrueNAS labels may differ slightly between versions. If `garage --version` reports 1.x, the commands are the same except where noted.

## 0. Snapshots first

Garage has no object lock: whoever holds a key with write access can delete what it wrote. A compromised or broken cluster could therefore wipe its own backups. ZFS snapshots on the NAS are outside the cluster's reach and close that gap.

`Data Protection` → `Periodic Snapshot Tasks` → `Add`.

- **Dataset:** the dataset with Garage's data directory, and the one with its metadata directory if that is separate (see the app's storage settings).
- **Schedule:** daily. **Snapshot Lifetime:** for example 2 weeks.

A snapshot rolls back all of Garage, every bucket at once; it is the last resort, not the normal restore path. Skip this step if such a task already exists.

## 1. Reach the Garage CLI

The Garage image holds only the `/garage` binary, no shell, so the app's container shell fails with `stat /bin/sh: no such file or directory`. Run the CLI from the NAS itself instead: `System` → `Shell` (or SSH as the admin user), then:

```bash
c=$(sudo docker ps --format '{{.Names}}' | grep -i garage | head -1) && echo "$c" && garage() { sudo docker exec "$c" /garage "$@"; } && garage status
```

It prints the container name and the node status. The function `garage` lasts for this shell session; open a new shell and run the line again if needed.

## 2. Create buckets and keys

```bash
garage bucket create k8s-cnpg
garage bucket create k8s-velero
garage key create k8s-cnpg
garage key create k8s-velero
garage bucket allow --read --write --owner k8s-cnpg --key k8s-cnpg
garage bucket allow --read --write --owner k8s-velero --key k8s-velero
```

`--owner` lets the tools create and remove their own folders; neither key gets access to any other bucket. Each key has no other rights (`Can create buckets: false` in `garage key info`).

A quota keeps a runaway backup from filling the NAS. Sizes are a starting point (the databases are small; Velero grows with the migrated workloads) and can be raised at any time:

```bash
garage bucket set-quotas k8s-cnpg --max-size 20GiB
garage bucket set-quotas k8s-velero --max-size 150GiB
```

Check:

```bash
garage bucket info k8s-cnpg
garage bucket info k8s-velero
```

Each shows exactly one key with read, write and owner.

## 3. Hand over

`garage key create` prints the key ID (starts with `GK`) and the secret key. If the secret shows as redacted, `garage key info --show-secret <name>` prints it. Copy them straight into the prompts below, not into the chat or a file.

The agent prepared two SOPS-encrypted Secrets with placeholders in the private repository, in `gitops/backup-s3/`. Run both commands from the private repository (`cd ../homelab-private` first if you are in this one; elsewhere `tools/wz` cannot see the files); the values go in via stdin, never as arguments, and must be JSON, so `python3` encodes them.

CloudNativePG:

```bash
read -r "id?Key ID k8s-cnpg: " && read -rs "sk?Secret key k8s-cnpg: " && echo && f=gitops/backup-s3/cnpg-s3.sops.yaml && j() { python3 -Ic 'import json,sys; sys.stdout.write(json.dumps(sys.stdin.read()))'; } && printf '%s' "$id" | j | ../homelab/tools/wz sops set --value-stdin "$f" '["stringData"]["ACCESS_KEY_ID"]' && printf '%s' "$sk" | j | ../homelab/tools/wz sops set --value-stdin "$f" '["stringData"]["ACCESS_SECRET_KEY"]'; unset id sk
```

Velero (it reads an AWS credentials file):

```bash
read -r "id?Key ID k8s-velero: " && read -rs "sk?Secret key k8s-velero: " && echo && printf '[default]\naws_access_key_id=%s\naws_secret_access_key=%s\n' "$id" "$sk" | python3 -Ic 'import json,sys; sys.stdout.write(json.dumps(sys.stdin.read()))' | ../homelab/tools/wz sops set --value-stdin gitops/backup-s3/velero-s3.sops.yaml '["stringData"]["cloud"]'; unset id sk
```

Then tell the agent, from the Garage app settings or `garage.toml`:

- the S3 endpoint: host name of the NAS and the S3 API port (default 3900),
- whether it is `http` or `https`,
- the region (`s3_region`, often `garage`).

All three are private and go to the private repository only.

The agent then checks both keys from the Pi 5 (write, read and delete a test object, and that each key is refused on the other bucket) and sets up CloudNativePG backups and Velero.

## Limits

- CloudNativePG backups are not encrypted client-side (requirements, section 8). Whoever can read Garage's data directory on the NAS can read the databases, including password hashes. They therefore stay on the NAS in the home network; an off-site copy needs its own encryption.
- If the S3 endpoint is plain `http`, the database backups also cross the home network unencrypted (Wi-Fi only protects the radio link). The S3 signature never sends the secret key itself. TLS in front of Garage closes this; decided once the endpoint is known.
- Velero encrypts volume data with Kopia (AES-256-GCM); its repository password is a separate SOPS secret the agent generates.

## Revoke

In the NAS shell with the function from step 1: `garage key delete --yes <name>` removes a key at once; the bucket and its backups stay. Create a new key, allow it on the bucket, and set it again with step 3.
