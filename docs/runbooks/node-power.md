# Runbook: shut down and start a node at the device

For the Raspberry Pi 5 node, without SSH or the network. The Pi 5 has a power button on the board edge next to the USB-C power socket. It is not a reset button. (The Pi 4 has no button.)

## The button

| Action | Effect |
|---|---|
| Short press while running | Clean shutdown (systemd stops all services, then powers off) |
| Short press while off, power supply still plugged in | Boots |
| Hold for about 10 seconds | Hard power off by the firmware, no clean shutdown. Emergency only, as bad as pulling the plug |

Shutdown is done when the status LED turns red. Only then unplug, if needed.

## Why a short press shuts down

systemd-logind receives the button as a power key and acts on `HandlePowerKey`. Nothing in this repository sets it: neither the image customisation in `bootstrap/` nor an Ansible role writes `logind.conf` or a drop-in. So the defaults of Debian 13 apply:

- `HandlePowerKey=poweroff`: a short press shuts down.
- `HandlePowerKeyLongPress=ignore`: the OS ignores a long press; the firmware cuts power anyway.

Check on the node (read only):

```bash
grep -H HandlePowerKey /etc/systemd/logind.conf /etc/systemd/logind.conf.d/*.conf /usr/lib/systemd/logind.conf.d/*.conf 2>/dev/null
```

Lines starting with `#` are the commented defaults. An uncommented line or a drop-in would override them.

## What happens to k3s

systemd stops `k3s.service`, then sends the remaining containers SIGTERM and, after the stop timeout, SIGKILL. Databases get SIGTERM and can shut down cleanly. Kubelet's graceful node shutdown (`shutdownGracePeriod`) is not configured, so pods are not drained in a defined order. With a single node that makes little difference: everything stops either way.

After the boot, check that the cluster is back: `tools/ansible-run ansible-playbook ansible/verify.yml`.

## SSH from your own shell

Ansible pins the node's host key in `.secrets/ssh/known_hosts` under the node name (`HostKeyAlias`) and logs in with `.secrets/ssh/homelab_ed25519`. A plain `ssh <node>` uses neither, so two errors are common:

- `REMOTE HOST IDENTIFICATION HAS CHANGED`: `~/.ssh/known_hosts` still holds the key from before a reflash. Compare the fingerprint shown with `ssh-keygen -lf .secrets/ssh/known_hosts`. Only if they match, remove the old line with `ssh-keygen -R <node>`.
- `Too many authentication failures`: the SSH agent offers its keys one after the other, and sshd gives up after `MaxAuthTries` attempts before the right key comes.

Both go away with the same options Ansible uses:

```bash
ssh -o IdentitiesOnly=yes -i .secrets/ssh/homelab_ed25519 -o UserKnownHostsFile=.secrets/ssh/known_hosts -o HostKeyAlias=pi5 admin@<node>
```
