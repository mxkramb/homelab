# ansible

Stage 2: prepare the nodes and install k3s. Later also the one-time Argo CD bootstrap (step 4).

Runs in the tool container through `tools/ansible-run`. Nodes are reached by DNS name: the router registers each node's DHCP hostname (its inventory name), the private inventory adds the domain. No fixed addresses and no mDNS, so it works over a VPN too; host keys are pinned per node name (`HostKeyAlias`), not per address. The admin key and pinned host keys come from `.secrets/ssh/` (git-ignored), the private inventory from `../homelab-private`.

```bash
tools/ansible-run ansible-playbook ansible/site.yml        # node base, k3s and the Argo CD bootstrap, idempotent
tools/ansible-run ansible-playbook ansible/verify.yml      # checks only, changes nothing
tools/ansible-run ansible-playbook ansible/argocd-refresh.yml -e revision=$(git rev-parse HEAD)  # after a push: Argo CD fetches now, waits for that commit
tools/ansible-run ansible-playbook ansible/argocd.yml -e argocd_reinstall=true  # repair a broken Argo CD, see docs/runbooks/argocd-recovery.md
tools/ansible-run ansible-playbook ansible/storage-test.yml # one volume per StorageClass, checks path and partition, cleans up
tools/ansible-run ansible-playbook ansible/acceptance.yml  # hardware test, 2 hours (-e acceptance_seconds=300 for a quick run)
tools/ansible-run ansible-playbook ansible/reset.yml -e reset_confirm=pi5  # deletes the cluster, node base stays
tools/ansible-run ansible pi5 -b -a 'kubectl get pods -A'  # kubectl runs on the node
```

| Role | What it does |
|---|---|
| `base` | packages (incl. smartmontools, fio, stress-ng), time zone, unattended-upgrades from Debian (security, point releases, updates) and the Raspberry Pi archive, previous kernel kept, never rebooting (kured reboots later), sshd: key only, post-quantum key exchange only |
| `cloud_init_seed` | removes the Wi-Fi password from `network-config` on the boot partition (FAT, world-readable); the live copy stays in `/etc/netplan` (root only) |
| `write_reduction` | journal in RAM only (64 MB) and not forwarded, no rsyslog, swap only in zram (the image default also writes idle pages to `/var/swap`), weekly TRIM |
| `k3s_prereqs` | cgroup kernel parameters (set at flashing already; added with one reboot on older nodes), mounts the `scratch` partition at `/srv/scratch` by label, base directories for local volumes with the marker the provisioner requires (`gitops/platform/local-path`) |
| `firmware` | bootloader EEPROM to the latest release of the installed `rpi-eeprom`, boot order NVMe, SD, USB (`0xf416`); reboots when changed |

`acceptance.yml` writes random blocks with checksums (fio, 10 MB/s, read back and verified continuously) on the scratch partition under full CPU load (stress-ng), records temperature and throttling every 30 s and compares SMART and the kernel log before and after. A watchdog checks every 15 s and stops the test at once at 75 °C on the NVMe (warning threshold 80 °C), 80 °C on the SoC, a new SMART warning or media error, a new kernel error or under-voltage. Results stay on the node in `/var/tmp/acceptance`.

## k3s

`site.yml` ends with the official collection `k3s.orchestration` (k3s-io/k3s-ansible, pinned in `tools/container/requirements.yml`). Settings in `inventory/group_vars/k3s_cluster.yml`: version, Traefik, ServiceLB (kube-vip instead, ADR 0014) and the bundled local-path add-on off (it comes from GitOps), pod logs capped at 2 x 10 MiB, Secrets encrypted at rest, config and kubeconfig root-only. The kubeconfig stays on the server: the collection copies it to the control node only if kubectl is installed there, and the tool container has none. The last play waits until the bundled add-ons are up, so `verify.yml` can run right after.

`reset.yml` runs the collection's reset (k3s uninstall, data under `/var/lib/rancher/k3s` removed) and asks for the server name as confirmation. Reset and rebuild take about 2 minutes and give the same state.

Known: the collection runs the k3s install script on every run and reports it as changed (upstream design); k3s itself is restarted only when its binary or configuration changed. So a repeat run reports exactly 1 change.
