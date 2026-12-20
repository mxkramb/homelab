# ansible

Stage 2: prepare the nodes. Later also k3s (step 3) and the one-time Argo CD bootstrap (step 4).

Runs in the tool container through `tools/ansible-run`, which resolves the nodes' mDNS names (`pi5.local`) on the host; the container cannot. The admin key and pinned host keys come from `.secrets/ssh/` (git-ignored), the private inventory from `../homelab-private`.

```bash
tools/ansible-run ansible-playbook ansible/site.yml        # node base, idempotent
tools/ansible-run ansible-playbook ansible/verify.yml      # checks only, changes nothing
tools/ansible-run ansible-playbook ansible/acceptance.yml  # hardware test, 2 hours (-e acceptance_seconds=300 for a quick run)
```

| Role | What it does |
|---|---|
| `base` | packages (incl. smartmontools, fio, stress-ng), time zone, unattended-upgrades for Debian security only and never rebooting (kured reboots later), sshd: key only, post-quantum key exchange only |
| `cloud_init_seed` | removes the Wi-Fi password from `network-config` on the boot partition (FAT, world-readable); the live copy stays in `/etc/netplan` (root only) |
| `write_reduction` | journal in RAM only (64 MB) and not forwarded, no rsyslog, swap only in zram (the image default also writes idle pages to `/var/swap`), weekly TRIM |
| `k3s_prereqs` | asserts the memory cgroup (kernel parameters set at flashing), mounts the `scratch` partition at `/srv/scratch` by label |
| `firmware` | bootloader EEPROM to the latest release of the installed `rpi-eeprom`, boot order NVMe, SD, USB (`0xf416`); reboots when changed |

`acceptance.yml` writes random blocks with checksums (fio, 10 MB/s, read back and verified continuously) on the scratch partition under full CPU load (stress-ng), records temperature and throttling every 30 s and compares SMART and the kernel log before and after. A watchdog checks every 15 s and stops the test at once at 75 °C on the NVMe (warning threshold 80 °C), 80 °C on the SoC, a new SMART warning or media error, a new kernel error or under-voltage. Results stay on the node in `/var/tmp/acceptance`.
