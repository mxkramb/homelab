# Runbook: a node on Wi-Fi stops answering on its address

Seen on the Pi 5 on 2026-12-28. The node's Wi-Fi chip (brcmfmac) stopped receiving broadcast frames. ARP requests for the node address never reached the kernel, so other hosts could no longer find it. Everything addressed to the node directly kept working: established connections, the kube-vip Service addresses (kube-vip announces them itself every few seconds), and IPv6.

## Symptoms

- `ssh: connect to host <node> port 22: No route to host`, or Ansible `UNREACHABLE`, now and then or for minutes at a time.
- `ip neigh` on the client shows the node address as `INCOMPLETE` or `FAILED`.
- A Service address on the same node (for example the Gateway's) still answers. Other hosts in the LAN answer normally.

## Get onto the node anyway

Over IPv6 link-local, which uses multicast neighbour discovery instead of ARP. Find the address by the node's MAC, then SSH with the inventory's key and pinned host key:

```bash
ping -6 -c2 ff02::1%<client-interface> >/dev/null; ip -6 neigh | grep -i <node-mac>
ssh -o IdentitiesOnly=yes -i .secrets/ssh/homelab_ed25519 -o UserKnownHostsFile=.secrets/ssh/known_hosts -o HostKeyAlias=pi5 'admin@fe80::...%<client-interface>'
```

Or through a Service address that lives on the node: `tools/ansible-run ansible pi5 -e ansible_host=<service-address> -m ping`.

## Fix

A Wi-Fi reconnect clears it. Run it detached, so the SSH session dropping does not stop it halfway:

```bash
sudo systemd-run --unit=wifi-reconnect sh -c 'nmcli device disconnect wlan0; sleep 3; nmcli device connect wlan0'
```

## Prevention

The base role turns Wi-Fi power save off (`/etc/NetworkManager/conf.d/10-wifi-powersave-off.conf`, `wifi.powersave = 2`), a known weak spot of this chip. Check with `iw dev wlan0 get power_save`. If the fault comes back anyway, the node needs a cable (a small switch is enough).

## What it was not

- Not kube-vip: two minutes with kube-vip stopped did not bring the address back, and after the reconnect it stayed reachable with kube-vip running.
- Not the access point's settings: Intra-BSS blocking is off, and every other client is reachable.
