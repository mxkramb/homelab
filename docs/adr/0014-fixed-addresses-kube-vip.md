# 0014: Fixed LAN addresses with kube-vip, Cilium later

- Status: accepted
- Date: 2026-12-28

## Context

Services in the home network are reached by name: the home DNS points one wildcard of the
service zone at one address, and Gateway `main` routes by host name. That address must not
depend on which node runs, or how many there are. The nodes themselves have no fixed
address and no DHCP reservation (ADR 0013); a small range outside the router's DHCP pool
is free for the cluster to manage.

k3s ships ServiceLB: a LoadBalancer Service opens its ports on every node and reports the
node addresses. DNS would then point at a node. The API server has no shared address
either; agents join through the first server's DNS name.

## Options

- ServiceLB (k3s default): no extra parts, but addresses are node addresses.
- MetalLB (CNCF Sandbox): Service addresses by ARP or BGP; nothing for the API server, so a
  second tool would follow with a second server.
- kube-vip (CNCF Sandbox): Service addresses by ARP or BGP, and an address for the API
  server from the same tool (`cp_enable`) when there is more than one server.
- Cilium (CNCF Graduated): replaces flannel, kube-proxy, ServiceLB and the policy engine
  with eBPF, brings Hubble, LB-IPAM and L2 announcements. Changing the CNI means
  rebuilding the cluster, and it cannot carry the API address before the cluster is up.
- A load balancer on the router (HAProxy on the firewall): couples the cluster to the
  router's configuration.

## Decision

kube-vip with its cloud provider, ServiceLB off. ARP mode, one leader per Service. The
address ranges live in the private repo: the Gateway's namespace gets one fixed address,
the rest a small pool. No address for the API server yet: one server, kubectl runs on the
node.

Cilium stays the next step for the network itself (eBPF data path, Hubble, L7 and FQDN
policies). It would take over the Service addresses; kube-vip would keep only the API
address.

## Consequences

- One wildcard rewrite in the home DNS, set once; nodes can come and go.
- With one node the address lives on that node: no failover until a second node joins.
- ARP works within one network segment; nodes in another VLAN would need BGP, which
  couples the router again.
- With a second server: `cp_enable` and an API address, plus `tls-san` and the agents'
  `api_endpoint` on a name for it. Servers with embedded etcd should then keep their
  addresses, as etcd records its peers by address (not yet tested here).
