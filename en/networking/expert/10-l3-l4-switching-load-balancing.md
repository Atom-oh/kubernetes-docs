# 10. L3 Switches and L4 Switches: Forwarding Hardware and Load Balancing

> **Last Updated**: December 15, 2026
> **Lab boundary**: Desk exercise only. You fill in a mapping sheet and a migration plan on paper; this workbook configures no switch or load balancer, creates no AWS resource or Kubernetes object, and sends no traffic to any system.
> **Verification status**:
>
> - **Checked:**
>   - AWS: the Elastic Load Balancing user guides for Network, Application and Gateway Load Balancers, the ELB API reference, the Amazon VPC user guide (source/destination checks), the AWS Transit Gateway guide, and the AWS Load Balancer Controller documentation (Service annotations and the NLB guide, read from the controller's documentation source on GitHub, `main`).
>   - Standards: RFC 2991, RFC 2992, RFC 9568, RFC 7239 and the PROXY protocol specification.
>   - Linux and HAProxy: the Linux Virtual Server pages, `ipvsadm(8)`, the Linux kernel `ip-sysctl` and `ipvs-sysctl` documentation, the DPVS documentation, and the HAProxy 3.0 configuration manual.
>   - Vendors: Cisco NX-OS guides (switching modes, ACL TCAM regions, CoPP, vPC), the Cisco CEF switching-path, CEF polarization and Nexus 9000 CRC tracing notes, the Cisco Catalyst 4500 TCAM note, the Junos architecture overview and Junos firewall filter troubleshooting page, and F5 SNAT material (a certification study guide and a BIG-IP 11.6 manual chapter, not a current product guide).
> - **Not verified:**
>   - Buffer sizes and microburst behavior on any platform.
>   - Whether a given platform keeps its route table in TCAM.
>   - Any vendor's L7 or TLS session mirroring on failover.
>   - The default MAC aging timer (no number is given).
>   - The name "half NAT" for destination-only NAT.
>   - General explanations given without a vendor quote: how a TCAM compares entries and why it is costly, the L3 switch versus router table, the chassis and stack definitions, the MAC and TTL column of the section 7 walkthroughs, the gratuitous ARP behavior of products that move the VIP with each unit's own MAC, and the DSR row of the failover table.
>   - Anything measured: nothing was configured or measured, and the exercise numbers are a worked scenario.

After this workbook, you should be able to:

- explain what the ASIC and the CPU each do inside an L3 switch;
- walk a routed frame through the MAC table, TCAM, FIB and adjacency rewrite;
- follow source and destination addresses through the three classic load balancer forwarding modes;
- say which client sessions survive a load balancer failover;
- map an on-premises "L4 switch" VIP onto an internal NLB or ALB in front of EKS, with a list of what changes.

This chapter builds on [Network Fundamentals Part 5](../../basics/06-network-fundamentals-part5.md) and does not re-teach it: device roles ([section 1](../../basics/06-network-fundamentals-part5.md#device-roles)), VLANs, 802.1Q and router-on-a-stick ([section 2](../../basics/06-network-fundamentals-part5.md#vlan-trunk)), STP, LACP and VRRP/HSRP ([section 3](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)), campus tiers and spine-leaf ([section 4](../../basics/06-network-fundamentals-part5.md#lan-topologies)), NAT, PAT and port exhaustion ([section 5](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)) and the first AWS mapping table ([section 7](../../basics/06-network-fundamentals-part5.md#cloud-mapping)). RIB, BGP and the routing table versus the kernel forwarding table are in [workbook 02](./02-routing-policy-convergence.md) section 2; VXLAN/EVPN and IRB on a fabric are in [workbook 03](./03-datacenter-evpn.md) sections 1 and 2. Transit Gateway ECMP over VPN is in [workbook 07](./07-wan-hybrid-connectivity.md) sections 3 and 5. Kubernetes-side annotations for the AWS Load Balancer Controller are in [AWS Load Balancer Controller](../03-aws-lb-controller.md), and GENEVE inspection paths in [GWLB and GENEVE](../../security/16-gwlb-geneve-inspection.md). A managed Envoy load balancer is covered in [ELB for Envoy](../08-elb-for-envoy.md), and WAF rule authoring in [workbook 11](./11-waf-rule-engineering.md).

**Readiness:** a text editor and the documents above. No AWS account and no network device are needed. Building the AWS side yourself incurs load balancer, data transfer and EKS charges; **that cost and the cleanup are the learner's own.**

## 1. Read with a question to answer

| Read | Question to answer in your own words |
|---|---|
| [Cisco NX-OS: Configuring Control Plane Policing](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_010111.html), [Junos OS architecture overview](https://networkingdocs.hpe.com/documentation/us/en/software/junos/junos-overview/topics/concept/junos-software-architecture.html) | Which traffic does the switch CPU see at all, and why must that traffic be rate limited? |
| [Cisco: How to Choose the Best Router Switching Path](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/13706-20.html) | Why is reachability (FIB) stored apart from the MAC rewrite (adjacency)? |
| [RFC 2991](https://www.rfc-editor.org/rfc/rfc2991.html), [RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html), [Cisco: CEF polarization](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/116376-technote-cef-00.html) | How many flows move when one ECMP next hop is removed, and why can every tier of switches pick the same link? |
| [LVS: VS/NAT](http://www.linuxvirtualserver.org/VS-NAT.html), [VS/DR](http://www.linuxvirtualserver.org/VS-DRouting.html), [ARP problem](http://www.linuxvirtualserver.org/docs/arp.html), [`ipvsadm(8)`](https://git.kernel.org/pub/scm/utils/kernel/ipvsadm/ipvsadm.git/plain/ipvsadm.8) | In each mode, which header fields does the load balancer rewrite, and which way does the reply travel? |
| [NLB target group attributes](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html), [How Elastic Load Balancing works](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html) | When does an NLB target see the client's address, and when the load balancer's? |

After reading, draw one L3 switch and one load balancer pair on paper and mark, for every table in sections 3 and 6, where it lives (ASIC, CPU, or both).

<a id="switch-planes"></a>

## 2. Three planes in one box: control, data and management

Cisco's NX-OS security guide divides a switch into three planes: the **data plane** "handles all the data traffic", the **control plane** "handles all routing protocol control traffic", and the **management plane** runs the components used to manage the device (SSH, SNMP and similar).

| Plane | Runs on | Builds or uses | Fails how |
|---|---|---|---|
| Data (forwarding) | Forwarding ASIC or network processor on each line card or the fixed switch | Uses the MAC table, TCAM entries, FIB and adjacency table programmed into hardware | Wrong or missing entries; drops on full queues |
| Control | CPU (supervisor or routing engine) | Runs OSPF, BGP, STP, LACP, ARP; builds the RIB and pushes the FIB into hardware | Slow convergence; CPU overload from punted traffic |
| Management | CPU | SSH, SNMP, API, logging | Lost access; no visibility, while forwarding may continue |

Juniper describes the same split: the Routing Engine "controls the routing updates and the system management", and the Packet Forwarding Engine performs "Layer 2 and Layer 3 packet switching, route lookups, and packet forwarding". The Routing Engine derives "a table of active routes, called the forwarding table", "which is then copied into the Packet Forwarding Engine", and Juniper notes that this table "can be updated without interrupting the router's forwarding".

**What reaches the CPU.** Only traffic addressed to the switch itself (routing protocols, ARP for its own addresses, SSH), plus exceptions the hardware cannot handle. Cisco's switching-path note calls the second case a **punt**: CEF "cannot switch this packet" and passes it to a slower software path. A switch whose CPU is busy with punted packets can drop its own BGP or LACP keepalives, which is why section 4 adds control-plane policing.

**L3 switch versus router.** "Routers route and switches switch" is no longer a useful rule: both forward IP packets using a FIB. The practical differences are design emphases, so read the data sheet of the platform you actually have.

| Property | Typical L3 switch | Typical router |
|---|---|---|
| Port density | Many Ethernet ports of one or two speeds | Fewer ports, mixed types |
| Forwarding | Fixed-function ASIC pipeline at line rate for supported features | Network processor or software path that supports more features per packet |
| Feature set | VLAN, SVI, ACL, QoS, ECMP; limited NAT, tunnel or VPN scale | Large route tables, NAT, IPsec, MPLS, rich policy |
| WAN interfaces | Usually none | Serial, carrier Ethernet, sometimes optical or cellular modules |
| Buffers | Often shallow and shared between ports | Often deeper, sized for WAN speed mismatch |

This workbook gives no buffer or table sizes: they differ by platform and software release. If a design depends on a number, take it from that platform's documentation and cite it.

<a id="forwarding-tables"></a>

## 3. Forwarding tables: MAC table, TCAM, FIB and adjacency

### MAC (CAM) table

The L2 lookup described in [Part 5 section 1](../../basics/06-network-fundamentals-part5.md#device-roles) is an exact-match table keyed by (VLAN, MAC). It **learns** the source MAC of each frame against the ingress port, **ages** entries that have not been seen for the configured aging time, and **floods** frames whose destination is unknown (and broadcasts) to every port in the VLAN. An exact match fits ordinary binary content-addressable memory or hash tables; that is why the MAC table is often called the CAM table. Unknown unicast flooding is normal for a moment after aging or a topology change, and a sustained flood of it is a symptom: an asymmetric path where one direction never refreshes the MAC entry is a common cause.

### TCAM: ternary match for ACL, QoS and policy

A **ternary** CAM stores, for each bit, 0, 1 or "don't care". Cisco's Catalyst 4500 note shows an ACL entry that must "Match: all 32 bits of the source IP address" while all other fields are "Don't care", and explains that the platform supports "the wire-rate access control list (ACL) and QoS feature with use of the ternary content addressable memory (TCAM)". One TCAM lookup compares the packet against every entry at once and returns the highest-priority match, so an ACL of many entries costs no more time per packet than an ACL of one. The same mechanism serves QoS classification and policy-based routing (PBR), and some platforms also use it for the longest-prefix match of the route table.

TCAM is scarce because every entry is compared in parallel on every lookup, which costs chip area and power. Vendors therefore split it into regions per feature and let you resize them:

- Cisco NX-OS: "You can change the size of the ACL ternary content addressable memory (TCAM) regions in the hardware." With the default atomic update, the guide says that when TCAM resources are insufficient the device reports an error and the ACL update fails; a non-atomic update "drops all the traffic until the ACL update completes".
- Cisco Catalyst 4500: "If the TCAM is exhausted, the packets may be forwarded via the CPU path, which can decrease performance for those packets."
- Junos (QFX): when a filter exceeds the available TCAM, "The filter is not applied, but the commit operation for the firewall filter configuration is completed in the CLI module."

Three different failure behaviors from three platforms is the lesson: a configuration that commits is not proof that it is in hardware. The evidence is the platform's hardware resource or ACL programming output, not the running configuration.

### FIB and adjacency table

The control plane selects routes into the RIB ([workbook 02 section 2](./02-routing-policy-convergence.md) separates the BGP table, the routing table and the forwarding table). The forwarding plane needs two smaller structures. Cisco's CEF note describes the "separation of the reachability information (in the Cisco Express Forwarding table) and the forwarding information (in the adjacency table)": the FIB answers "which next hop for this prefix", and an adjacency holds "A MAC header rewrite string and outbound interface used to reach a particular adjacent host or router". Both are "pre-built based on the information contained in the routing table and ARP cache". Many prefixes share one adjacency, so a next hop's new MAC address changes one entry instead of thousands.

<a id="worked-lookup"></a>

### Worked lookup: VLAN 10 to VLAN 20 through SVIs

One L3 switch has SVI VLAN 10 `10.0.10.1/24` and SVI VLAN 20 `10.0.20.1/24`, both using the switch's router MAC `SW-MAC`. Host A (`10.0.10.5`, `MAC-A`) on access port 1 sends to host B (`10.0.20.7`, `MAC-B`) on access port 7. A has already resolved its gateway `10.0.10.1` to `SW-MAC`.

| Step | Table consulted | Result | Frame and packet after this step |
|---|---|---|---|
| 1. Ingress on port 1 (access, VLAN 10) | MAC table: learn (VLAN 10, `MAC-A`) → port 1 | Destination `SW-MAC` is the router MAC, so the frame goes to the L3 stage instead of the L2 lookup | dst `SW-MAC`, src `MAC-A`, VLAN 10; IP `10.0.10.5` → `10.0.20.7`, TTL 64 |
| 2. Ingress ACL on SVI 10 | TCAM | Permit (or drop here, before any routing work) | Unchanged |
| 3. Route lookup | FIB, longest-prefix match | `10.0.20.0/24` connected on VLAN 20; adjacency for `10.0.20.7` | Unchanged |
| 4. Adjacency rewrite | Adjacency table (built from ARP) | Rewrite string: dst `MAC-B`, src `SW-MAC`, egress VLAN 20 | dst `MAC-B`, src `SW-MAC`, VLAN 20; IP unchanged, **TTL 63**, header checksum recomputed |
| 5. Egress L2 lookup | MAC table: (VLAN 20, `MAC-B`) → port 7 | Known unicast, one port | Same |
| 6. Egress ACL and queue | TCAM, then the port's egress queue | Permit; transmitted untagged on the access port | Same |

If step 4 finds no ARP entry for `10.0.20.7`, the hardware has no rewrite string yet, so the packet is punted to the CPU, which sends the ARP request; platforms differ in whether they hold or drop the packets that arrive meanwhile. Compare this with [router-on-a-stick in Part 5](../../basics/06-network-fundamentals-part5.md#vlan-trunk): the same TTL and MAC rewrite happens, but inside the switch ASIC instead of after a trip up and down a trunk. The IP addresses never change; only NAT changes them, and that is the load balancer's job in section 7.

<a id="l3-features"></a>

## 4. L3 switch features and their limits

### SVI, routed port and subinterface

| Interface | What it is | Typical use |
|---|---|---|
| SVI (VLAN interface) | A virtual L3 interface for a whole VLAN; any port in the VLAN reaches it | Default gateway for hosts on access ports, inter-VLAN routing |
| Routed port | A physical port taken out of L2 switching and given an IP address | Point-to-point uplinks in a routed (spine-leaf) fabric, no STP on the link |
| Subinterface | One L3 interface per 802.1Q tag on a routed port | Router-on-a-stick, peering with several VRFs or customers over one link |

<a id="ecmp-hashing"></a>

### ECMP and hashing

With several equal-cost next hops, a switch must spread traffic without reordering packets of one flow. It hashes the fields that identify a flow (often the 5-tuple: protocol, source and destination IP, source and destination port) and maps the result to a next hop, so a flow always takes one path. [RFC 2991](https://www.rfc-editor.org/rfc/rfc2991.html) and [RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html) compare the mapping methods by how many flows move when a next hop is added or removed:

| Method | How the next hop is picked | Flows disrupted when one of N next hops changes |
|---|---|---|
| Modulo-N | hash mod N | (N−1)/N, the most disruptive |
| Hash-threshold | Each next hop owns an equal region of the hash space | Between 1/4 and 1/2 |
| Highest random weight (HRW) | Each next hop gets a weight from the hash; highest wins | 1/N, but about N times the work per lookup |

Two consequences follow. First, one large flow cannot use more than one path, the same limit as one flow on a LAG ([Part 5 section 3](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)). Second, **polarization**: Cisco defines CEF polarization as "the effect when a hash algorithm chooses a particular path", caused by "use of the same hash algorithm and same hash input" at successive tiers. A flow set that tier 1 sent to its left uplink arrives at tier 2 already filtered, and if tier 2 hashes identically it sends all of them to its own left uplink, leaving the others idle. Cisco's remedies are to vary the hash input between tiers, to "Alternate between an even and odd number of ECMP links at each layer", or to add a per-router value (a "universal ID") to the hash. The AWS counterpart, Transit Gateway ECMP across VPN tunnels, is in [workbook 07](./07-wan-hybrid-connectivity.md) section 3.

### Hardware ACLs

ACLs are compiled into TCAM entries (section 3). Their limits are TCAM capacity, the way some features (port ranges, object groups) expand into several entries, and the update behavior on change. Stateless hardware ACLs evaluate each packet alone, so return traffic needs its own permit, the same lesson as a VPC network ACL in [Part 5 section 7](../../basics/06-network-fundamentals-part5.md#cloud-mapping). A stateful firewall or load balancer keeps a session table instead.

### Control-plane policing (CoPP)

Cisco: "Control Plane Policing (CoPP) protects the control plane and separates it from the data plane." The threats it addresses "typically involve high rates of traffic directed to the supervisor module or CPU"; the two mechanisms are "policing and rate limiting", so that the device "polices the packets to prevent the supervisor module from being overwhelmed". On NX-OS, if no option is chosen at setup, "the software applies strict policing" (the `copp-system-p-policy-strict` policy). Two operational consequences: a CoPP class that is too tight drops legitimate ARP or BGP during a burst and looks like a protocol flap, and `ping` to the switch's own address measures the CPU path, not the forwarding path.

### Store-and-forward and cut-through

The Cisco Nexus 9000 guide defines the modes. **Cut-through** (the default on that platform) starts forwarding "as soon as the switch has read the destination details in the packet header"; **store-and-forward** "checks each frame for cyclic redundancy check (CRC) errors before forwarding", and in that mode "Packets with FCS errors are dropped". Store-and-forward "activates automatically for a port when the switch identifies that the port is oversubscribed and the ingress rate is greater than the switching capacity of the egress port", for example 10G in and 1G out. So a corrupted frame can travel beyond a cut-through switch. Cisco's CRC tracing note for Nexus 9000 describes what happens: the switch cannot check the FCS before it forwards, so it replaces the CRC with a deliberately invalid one ("stomping" the CRC), forwards the rest of the frame, and increments the input or CRC error counter on its own ingress interface. The next cut-through device counts the stomped frame again, so the switch that reports errors is not necessarily the source. Since NX-OS 10.2(1) a separate stomped-CRC counter tells the two cases apart; trace back hop by hop to the first ingress port whose errors are not stomped, and check that link.

### Buffers and microbursts

A switch queues packets when several ingress ports send to one egress port at the same instant. A **microburst** is such an overload that lasts microseconds to milliseconds: the queue overflows and drops packets, while a one-minute utilization average still shows the link as lightly used. Evidence is the egress discard or queue-drop counter of that port, not the utilization graph. Buffer architecture and sizes differ by platform and are not verified here.

<a id="mlag-vpc"></a>

## 5. Chassis, fixed switches, stacking and MLAG

A **chassis** switch has supervisor modules (control plane, often redundant), line cards (ports and forwarding ASICs) and a switching fabric between the cards; a **fixed** switch has everything in one box. A **stack** joins several fixed switches with stacking links so that they act as one switch with one control plane, which also means that one software fault or upgrade can affect every member.

**MLAG** (multi-chassis link aggregation; Cisco's version is vPC) keeps two separate control planes but presents one LACP partner to the device below, so that a server or access switch can bundle links to two switches ([LACP in Part 5](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)) and STP blocks nothing. In Cisco's NX-OS guide, a vPC lets links that are physically connected to two Nexus 9000 switches appear to a third device as a single port channel. The **peer link** is "The link used to synchronize state between the vPC peer devices"; the **peer-keepalive** link "monitors the vitality of a vPC peer", and "No data or synchronization traffic moves over the vPC peer-keepalive link". If the peer link fails while the keepalive still shows the peer alive, "the secondary vPC device disables all vPC ports on its device, to prevent loops and disappearing or flooding traffic". That rule is what prevents split brain: both switches forwarding independently with inconsistent MAC and ARP state.

Load balancer pairs (section 9) face the same problem and use the same idea: a separate heartbeat path, and a rule for which side stops when the two cannot agree.

<a id="slb-vocabulary"></a>

## 6. The "L4 switch": vocabulary

In Korean enterprise and financial data centers, **L4 스위치 (L4 switch)** is the field term for a server load balancer (SLB) appliance, and "L7 switch" or ADC (application delivery controller) for one that also works at HTTP. Products from vendors such as F5, Citrix (NetScaler), Radware (Alteon), A10 Networks and Piolink fill this role. Command syntax differs between them, so this workbook uses vendor-neutral terms and, where a concrete reference implementation helps, Linux IPVS (LVS) and HAProxy, whose documentation is public.

| Term | Meaning | Reference implementation |
|---|---|---|
| VIP (virtual IP) and service port | The address and port clients connect to, for example `10.0.200.100:443` | IPVS virtual service `-t host:port` |
| Real server, pool or group | The servers behind the VIP, each with an IP, port and weight | IPVS real servers; HAProxy `server` lines |
| Health check | A probe that removes failing real servers: **L3** (ICMP echo; proves only that the host answers), **L4** (TCP connect; proves something listens), **L7** (HTTP request with an expected status or content; proves the application answers) | HAProxy `check` treats a server as available "when a connection can be established"; with `option httpchk`, "responses 2xx and 3xx are considered valid" |
| Scheduling | How a new connection picks a server: round robin, weighted round robin, least connections, weighted least connections, source or destination hash | IPVS `rr`, `wrr`, `lc`, `wlc` (the default), `sh`, `dh`, `mh` (Maglev hashing) |
| Persistence (stickiness) | Send later connections from the same client to the same server: by **source IP** (any protocol, but breaks for many users behind one NAT) or by an inserted **cookie** (HTTP only) | IPVS `-p [timeout]`, default 300 seconds; HAProxy `cookie <name> insert`, inserted "if the client did not already have a cookie" |
| Session (connection) table | Per-connection state: client IP:port, VIP:port, chosen server, NAT mapping, TCP state, timers | IPVS keeps a connection hash table and removes an entry when the connection "terminates or timeouts" |

A **persistence table** is separate from the session table: it maps a client (for example its source IP) to a server for the persistence timeout, even across connections, whereas a session entry lives only as long as one connection.

<a id="lb-forwarding-modes"></a>

## 7. Forwarding modes with header walkthroughs

The three classic modes differ in **what the load balancer rewrites** and therefore in **which way the reply returns**. IPVS names them directly: `-m` masquerading (NAT), `-g` gatewaying (direct routing, the `ipvsadm` default) and `-i` IP-in-IP tunneling.

Addresses: client `10.1.20.50` in a user LAN (it reaches the data center through routers), ephemeral port `51000`.

### Inline NAT (destination NAT only, gateway mode)

The load balancer sits **between** two subnets: VIP `10.0.100.10:443` on its front side, real servers `10.0.200.11` and `10.0.200.12` listening on `8443` behind it, and its back-side address `10.0.200.1` is the **real servers' default gateway**. The LVS page states this requirement: "the default route of real servers must be the virtual server". LVS calls this mode VS/NAT (`ipvsadm -m`), and some texts call it half NAT. It is not what DPVS calls full NAT (FNAT): there both addresses are rewritten, and the DPVS documentation says "The original client addresses are substituted with DPVS's local addresses in Fullnat forwarding mode". That is the one-arm SNAT case below: "one-arm" names the topology, "full NAT" the translation.

| Hop | Source IP:port | Destination IP:port | Who rewrote what | L2 and TTL |
|---|---|---|---|---|
| Client → LB | `10.1.20.50:51000` | `10.0.100.10:443` | Nothing yet | src MAC = last router, dst MAC = LB front side; TTL already lowered by each router on the way |
| LB → server | `10.1.20.50:51000` | `10.0.200.11:8443` | LB: destination (DNAT), session entry created | src MAC = LB back side, dst MAC = server; TTL −1 (the LB routes the packet) |
| Server → LB (reply, via default gateway) | `10.0.200.11:8443` | `10.1.20.50:51000` | Nothing; the server sees the **real client address** | src MAC = server, dst MAC = LB back side (the server's gateway); TTL set by the server |
| LB → client | `10.0.100.10:443` | `10.1.20.50:51000` | LB: source back to the VIP using the session entry | src MAC = LB front side, dst MAC = next router toward the client; TTL −1 |

### One-arm SNAT (one-armed mode)

The load balancer hangs off one VLAN of the L3 switch, on the same segment as the servers; the servers keep the L3 switch `10.0.200.1` as their gateway. VIP `10.0.200.100:443`, load balancer translation address `10.0.200.5`.

| Hop | Source IP:port | Destination IP:port | Who rewrote what | L2 and TTL |
|---|---|---|---|---|
| Client → LB | `10.1.20.50:51000` | `10.0.200.100:443` | Nothing yet | Routed by the L3 switch: src MAC = switch SVI, dst MAC = LB; TTL −1 at the switch |
| LB → server | `10.0.200.5:40001` | `10.0.200.11:8443` | LB: destination **and** source (SNAT to its own address, new port) | Same VLAN: src MAC = LB, dst MAC = server; TTL depends on the product (a NAT forwarder lowers it, a full proxy sends a new packet with its own TTL) |
| Server → LB | `10.0.200.11:8443` | `10.0.200.5:40001` | Nothing; the reply is addressed to the LB, so it returns there whatever the server's gateway is | Same subnet, so no gateway: src MAC = server, dst MAC = LB; TTL set by the server |
| LB → client | `10.0.200.100:443` | `10.1.20.50:51000` | LB: both addresses back from the session entry | src MAC = LB, dst MAC = switch SVI (the LB's gateway); TTL as for the LB → server hop |

F5's training material describes SNAT as "a critical component in one-armed configurations, preventing the server from responding directly to the client", and its clustering guide notes that with SNAT Auto Map "each server response returns through the originating device". The price is that **the server sees `10.0.200.5`, not the client**. At L7 the load balancer can add `X-Forwarded-For`; at L4 the client address is lost unless the server accepts a PROXY protocol header (section 8). The translation address is also a PAT pool with 16-bit ports, so very many concurrent connections to one server port exhaust it ([Part 5 section 5](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)).

<a id="dsr"></a>

### Direct server return (DSR, direct routing)

The load balancer and the servers share one L2 segment. The VIP `10.0.200.100` is configured on the load balancer **and** on each server's loopback (or a dummy interface). The load balancer picks a server and, in the LVS description, "simply changes the MAC address of the data frame to that of the chosen server and restransmits it on the LAN".

| Hop | Source IP:port | Destination IP:port | L2 and TTL |
|---|---|---|---|
| Client → LB | `10.1.20.50:51000` | `10.0.200.100:443` | Routed by the L3 switch: src MAC = switch SVI, dst MAC = LB; TTL −1 at the switch |
| LB → server | `10.1.20.50:51000` | `10.0.200.100:443` (unchanged) | LB: src MAC = LB, dst MAC = server 1's MAC; IP header untouched, so the TTL is unchanged |
| Server → client (direct, via `10.0.200.1`) | `10.0.200.100:443` | `10.1.20.50:51000` | The server answers from the VIP on its loopback: src MAC = server, dst MAC = switch SVI; TTL set by the server |

Three requirements follow:

- **ARP suppression.** If servers answered ARP for the VIP, "Packets for the VIP may be sent to the load balancer at one time, to a real server at another time", and connections break. Only the load balancer may answer. On Linux, `arp_ignore=1` replies "only if the target IP address is local address configured on the incoming interface", so a VIP on `lo` is not announced on `eth0`; `arp_announce=2` makes the host "Always use the best local address for this target" as the source of its own ARP requests, so it never advertises the VIP ([kernel ip-sysctl](https://docs.kernel.org/networking/ip-sysctl.html)).
- **Same L2 segment.** Only the MAC changes, so the LVS page requires that the load balancer and each server "must be directly connected to one another by a single uninterrupted segment of a LAN". IPVS tunneling mode (`-i`) lifts that by encapsulating the packet to the server instead.
- **No L7.** The load balancer never sees the reply: LVS notes that for DR and TUN "LinuxDirector is only on the client-to-server half connection". The server, not the load balancer, completes the TCP handshake, so the load balancer chooses the server at the SYN, before any HTTP request exists. It therefore cannot route on the request, cannot insert a cookie or header, cannot offload TLS, and cannot see response codes. DSR's benefit is that reply bandwidth, usually the larger direction, bypasses the load balancer.

<a id="return-symmetry"></a>

### Return-path symmetry

| | Inline NAT (destination only) | One-arm SNAT | DSR |
|---|---|---|---|
| LB rewrites | Destination IP (and port) in, source back out | Source and destination both ways | Destination MAC only |
| Server's gateway must be | The load balancer | Anything (reply is addressed to the LB) | Any router; not the LB |
| Server sees client IP | Yes | No (XFF or PROXY protocol needed) | Yes |
| LB sees replies | Yes | Yes | No |
| L7 features possible | Yes, if the product proxies | Yes, if the product proxies | No |

The inline NAT mode **breaks when the return path is asymmetric**. Suppose a server gets a second route to the user LAN through another router (a new management default route, a static route added during troubleshooting, or ECMP that skips the load balancer). Its reply then leaves with source `10.0.200.11:8443` and never passes the load balancer, so nobody rewrites it back to the VIP. The client's TCP stack receives a SYN-ACK from an address it never contacted and does not match it to its connection, which retries and fails; meanwhile the load balancer's session entry never sees a reply and times out. One-arm SNAT avoids the problem by construction, which is why it is the common choice when the load balancer must not be the servers' gateway. The same symmetry rule applies to any stateful middlebox, including the inspection appliances behind a GWLB ([GWLB and GENEVE](../../security/16-gwlb-geneve-inspection.md) section 3).

<a id="l4-vs-l7"></a>

## 8. L4 versus L7: connection splitting, TLS and client IP

An **L4** load balancer in NAT or DSR mode forwards the client's packets: there is one TCP connection, from client to server, and the load balancer only rewrites headers and tracks state. An **L7** load balancer is a **proxy**: it terminates the client's TCP (and usually TLS) connection and opens a separate connection to the server, so there are two connections with different sequence numbers, windows and timeouts. Many L4 switch products can do both per VIP; the mode decides what is possible.

| Capability | L4 forwarding | L7 proxy |
|---|---|---|
| Decision input | 5-tuple at connection start | Host, path, headers, cookies of each request |
| TCP connections | One, end to end | Two (client side and server side), possibly reused across clients |
| TLS | Passed through; the server holds the certificate | Terminated (offloaded) at the LB, optionally re-encrypted to the server |
| Persistence | Source IP (or source hash) | Cookie insert or the application's cookie, plus source IP |
| Client IP at the server | Packet source, if the mode preserves it (inline NAT, DSR) | Lost at the packet level; carried in a header |

**Carrying the client address.** A proxy can add `X-Forwarded-For`. It is not a standard; [RFC 7239](https://www.rfc-editor.org/rfc/rfc7239.html) standardizes the `Forwarded` header for the same purpose. AWS's ALB documentation warns that `X-Forwarded-For` entries "can only be considered trustworthy if added by systems that are properly secured within the network": the client can send its own value, so the server must read the entry added by the last trusted proxy, not the first one.

For non-HTTP protocols, or a TLS stream the load balancer does not decrypt, the **PROXY protocol** carries the address instead. Its specification defines a header "placed by the connection initiator at the beginning of each connection" with the source and destination addresses and ports; version 1 is human-readable text, and version 2 is binary and "starts with a constant 12 bytes block containing the protocol signature". The protocol is "intentionally stateless": the sender does not wait for the receiver, so a server that does not expect the header reads it as application data and fails the request. Both sides must be switched on together, including the health checks (section 10).

<a id="lb-ha"></a>

## 9. HA pairs: VIP failover, session sync and what survives

L4 switches are almost always deployed as an **active-standby pair** that shares the VIP, the same idea as a first-hop redundancy protocol ([VRRP in Part 5](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)). Many products use VRRP itself or a vendor protocol over a dedicated heartbeat link.

1. **Failure detection.** The standby misses heartbeats for the detection interval. In VRRPv3 ([RFC 9568](https://www.rfc-editor.org/rfc/rfc9568.html)) that is `Active_Down_Interval`, about 3.61 s with the defaults that Part 5 works through.
2. **Taking over the address.** The new active node owns the VIP and, for VRRP, the virtual MAC. RFC 9568 requires the router that becomes Active to "broadcast a gratuitous ARP message containing the Virtual Router MAC address" for each IPv4 address. With VRRP's virtual MAC the IP-to-MAC mapping does not change, so the message mainly makes learning switches relearn the MAC on the new port; RFC 9568 asks the protocol to "Trigger a message immediately after transitioning to the Active Router to update MAC learning". Products that move the VIP with each unit's own MAC are different: every ARP cache, including the L3 switch's, must accept the new mapping.
3. **Continuing existing connections.** This needs **state synchronization**. IPVS has an in-kernel sync daemon: "The master daemon running at the primary load balancer multicasts changes of connections periodically, and the backup daemon ... creates corresponding connections", so after takeover the backup "has state of almost all connections". The LVS page lists what must be sent per connection: `<Protocol, CIP:CPort, VIP:VPort, RIP:RPort, Flags, State>`.

**What survives a failover:**

| Session type | With connection sync | Without sync |
|---|---|---|
| L4 connection through inline NAT or one-arm SNAT | Usually continues: the backup has the translation entry; connections changed since the last sync message can still break ("almost all") | Breaks: the backup has no translation for mid-stream packets, so the client must reconnect |
| L4 connection in DSR | Continues if the backup sends the next packets to the same server (synced entry or a deterministic hash) | Can survive only if the backup's hash picks the same server |
| L7 or TLS-terminated connection | The load balancer is itself a TCP and TLS endpoint, so a table entry does not carry the socket and TLS state; treat these as broken unless the vendor documents full mirroring (not verified here) | Broken |
| Persistence record (source IP to server) | Survives only if the product syncs the persistence table too; check. IPVS does: `sync_persist_mode` 0 (the default) synchronizes "All types of connections", and mode 1 skips normal connections of persistent services and syncs "only for persistence templates" ([kernel ipvs-sysctl](https://docs.kernel.org/networking/ipvs-sysctl.html)) | Lost: the next connection may land on a different server |
| HTTP cookie persistence | Survives: the server identity is in the client's cookie | Survives |

Two practical tests follow from the table: measure failover with a long-lived connection (a file transfer or a WebSocket), not only new requests, and, for a product that moves the VIP with each unit's own MAC, check that the gratuitous ARP actually updated the L3 switch's ARP entry. A stale entry there is the classic reason for "the standby took over but nothing works for several minutes".

<a id="aws-mapping"></a>

## 10. Mapping to AWS and EKS

[Part 5 section 7](../../basics/06-network-fundamentals-part5.md#cloud-mapping) already maps the default gateway and SVI to the VPC router and route tables, FHRP to "not configured by you", the stateful firewall to security groups and router ACLs to network ACLs. The rows below add the switching and load balancing concepts of this workbook. Every load balancer in this course is **internal**: its nodes "have only private IP addresses". If internet users must reach the service, the only public entry is CloudFront through a VPC origin to an internal ALB ([workbook 08](./08-cdn-edge-delivery.md#edge-origin-path)).

| On-premises concept | AWS counterpart | What differs (from the AWS documentation) |
|---|---|---|
| SVI as subnet gateway, hardware FIB | VPC router, subnet route table | No ARP-visible gateway you manage; see [Part 5 section 7](../../basics/06-network-fundamentals-part5.md#cloud-mapping) |
| ECMP across uplinks | Transit Gateway ECMP over VPN attachments | Needs the VPN ECMP support option and dynamic routing; "ECMP is not supported between different attachment types", and AS-path relax is not supported. Details in [workbook 07](./07-wan-hybrid-connectivity.md) |
| L4 switch VIP | Internal **NLB** | The VIP becomes a DNS name; ELB creates "a network interface for each Availability Zone", each with its own static private IP, and the DNS record has a 60-second TTL |
| L4 scheduling | NLB flow hash | No algorithm to choose: a flow hash over "The protocol", source IP and port, destination IP and port and "The TCP sequence number"; each TCP connection stays on one target "for the life of the connection" |
| Source-IP persistence | NLB `stickiness.type` = `source_ip` | Not supported on TLS or QUIC listeners; clients behind one NAT all land on one target; the load balancer "might reset the sticky sessions" when target health or membership changes |
| Client IP at the server | NLB `preserve_client_ip.enabled` | Defaults: instance targets enabled; IP targets with UDP enabled; IP targets with TCP or TLS **disabled**. Not supported "when targets are reached through a transit gateway"; NAT loopback (a target connecting to its own NLB) is not supported when enabled |
| PROXY protocol on the L4 VIP | NLB `proxy_protocol_v2.enabled` | The NLB prepends a v2 header and keeps any existing ones, so a target can receive more than one; health check connections also carry the header (without client information) |
| L7 ADC (cookie insert, XFF, TLS offload) | Internal **ALB** | Listener rules in priority order; `X-Forwarded-For` processing mode `append` by default; connection multiplexing to targets; duration-based cookie `AWSALB` (load-balancer generated) or application-based cookie; sticky sessions require cross-zone load balancing |
| L7 scheduling | ALB `load_balancing.algorithm.type` | `round_robin` (default), `least_outstanding_requests`, `weighted_random` |
| L3, L4 and L7 health checks | Target group health checks | NLB: TCP by default, interval 30 s, healthy threshold 5, unhealthy 2, HTTP matcher `200-399`. ALB: HTTP `GET` by default, path `/`, timeout 5 s, interval 30 s, matcher `200`. No ICMP option. If every target fails, both **fail open** and send to all targets |
| Connection draining | Deregistration delay | Default 300 seconds (range 0 to 3600) |
| Session table timeout | NLB TCP idle timeout | 350 seconds by default (configurable on TCP listeners; fixed on TLS listeners) |
| Inline security chain (firewall, IPS between LB and servers) | **GWLB** with GWLB endpoints | Operates at L3, listens on all ports, keeps flow stickiness by 5-tuple (default), 3-tuple or 2-tuple, and talks to appliances with "the GENEVE protocol on port 6081". See [GWLB and GENEVE](../../security/16-gwlb-geneve-inspection.md) |
| Active-standby pair, VIP failover | Load balancer nodes in several AZs | No gratuitous ARP or VIP move: for an NLB, a zone whose target groups have no healthy target has its IP removed from DNS. ALB requires at least two AZs. Cross-zone load balancing is on for ALB, off by default for NLB |
| Session sync on failover | No customer-visible equivalent | When an NLB target becomes unhealthy, the NLB "sends a TCP RST" for its client connections unless it fails open (the connection-termination attribute defaults to `true`) |
| DSR | None documented | This workbook found no direct-server-return mode in the ELB documentation, and VPCs do not support broadcast ([Part 5 section 7](../../basics/06-network-fundamentals-part5.md#cloud-mapping)), so the shared-segment ARP behavior DSR relies on is not available. EC2 source/destination checks, on by default, mean that an instance "must be the source or destination of any traffic it sends or receives", so a reply sourced from a VIP its network interface does not own fails that check unless the check is disabled. Plan for replies to pass back through the load balancer |

**The EKS side.** The [AWS Load Balancer Controller](../03-aws-lb-controller.md) turns an `Ingress` into an ALB and a `Service` of type `LoadBalancer` into an NLB, but only a Service it reconciles. Its NLB guide says that by default such a Service is reconciled by the in-tree controller of the `kube-controller-manager` or `cloud-controller-manager`, and that the controller takes charge when `spec.loadBalancerClass` is `service.k8s.aws/nlb`. This course installs the controller with `enableServiceMutatorWebhook: false` ([AWS Load Balancer Controller](../03-aws-lb-controller.md), Helm values), so nothing adds the class for you: every NLB Service sets it. The annotation names below are from the controller's annotation reference: `service.beta.kubernetes.io/aws-load-balancer-scheme` (default `internal`), `service.beta.kubernetes.io/aws-load-balancer-nlb-target-type` (`ip` sends straight to Pod IPs), `service.beta.kubernetes.io/aws-load-balancer-target-group-attributes` (for example `stickiness.enabled=true,stickiness.type=source_ip` or `preserve_client_ip.enabled=true`), `service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol` and `-healthcheck-path`; for the ALB, `alb.ingress.kubernetes.io/scheme`, `alb.ingress.kubernetes.io/target-type` and `alb.ingress.kubernetes.io/target-group-attributes`.

**Security trap.** The same reference documents that, unless you say otherwise, the controller opens the load balancer's front-end security group to `0.0.0.0/0` (the default of `service.beta.kubernetes.io/load-balancer-source-ranges`, and of `alb.ingress.kubernetes.io/inbound-cidrs`). An internal scheme limits reachability to networks routed to the VPC, but this course never accepts a `0.0.0.0/0` ingress rule. Give the controller your own security group instead. In this fragment `sg-0aaaexample` is a security group you create separately whose only inbound rules admit TCP 443 from the on-premises client ranges of the section 11 scenario, `10.1.0.0/16` and `10.9.0.1/32`:

```yaml
# Fragment of a Service; not a complete manifest. The security group
# sg-0aaaexample admits only TCP 443 from 10.1.0.0/16 and 10.9.0.1/32
# (on-premises clients). The HTTPS health check uses the traffic port (8443).
metadata:
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internal"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-security-groups: "sg-0aaaexample"
    service.beta.kubernetes.io/aws-load-balancer-manage-backend-security-group-rules: "true"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol: "https"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-path: "/health"
    service.beta.kubernetes.io/aws-load-balancer-target-group-attributes: "preserve_client_ip.enabled=true,stickiness.enabled=true,stickiness.type=source_ip"
spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
```

The controller reference says that when you specify `aws-load-balancer-security-groups`, `manage-backend-security-group-rules` must also be set explicitly or it defaults to `false`, and that `load-balancer-source-ranges` is then ignored. Source ranges are also ignored when client IP preservation is not enabled (the default for IP targets), which is one more reason to rely on your own security group. For an ALB, `alb.ingress.kubernetes.io/security-groups` likewise replaces `inbound-cidrs`.

<a id="vip-migration-exercise"></a>

## 11. Exercise: migrate a VIP from an L4 switch pair to EKS

Desk exercise. You produce a mapping sheet and a cutover plan; you do not build anything. Mark the result **worked scenario, not measured**.

**Scenario.** An internal loan-review application is served today by an L4 switch pair:

| Item | Current value |
|---|---|
| VIP | `10.0.200.100:443`, DNS name `loan.corp.example` (TTL 300 s) |
| Mode | One-arm SNAT; translation address `10.0.200.5`; TLS passes through to the servers (no offload) |
| Real servers | Four VMs on `10.0.200.11` to `.14`, port `8443` |
| Scheduling | Weighted least connections |
| Persistence | Source IP, timeout 30 minutes |
| Health check | HTTPS `GET /health` on port `8443` (the TLS traffic port) every 5 s, expecting `200`; 3 failures mark a server down |
| HA | Active-standby with connection sync |
| Clients | 1,800 staff in `10.1.0.0/16` (HQ, routed); 400 call-center staff behind one branch NAT address `10.9.0.1` |
| Logging | The application logs show only `10.0.200.5` as the client; the audit team now requires the real client IP |

The target is EKS in the existing VPC, reached from on premises over the current hybrid connection, with Pods as `ip` targets.

**Task 1: fill the mapping sheet.**

| Item | Option A: internal NLB (TCP 443, IP targets) | Option B: internal ALB (HTTPS, TLS terminated at the ALB) | Evidence that proves it |
|---|---|---|---|
| VIP | DNS name, one private IP per AZ | DNS name, node IPs that change with scaling | |
| Forwarding | Flow hash | Listener rules, then round robin or least outstanding requests | |
| Persistence | `source_ip` | `AWSALB` cookie or application cookie | |
| Health check protocol and port | | | |
| Health check timing and matcher | | | |
| Client IP at the Pod | | | |
| HA and draining | | | |
| Access control | | | |

**Task 2: predict what changes.** For each option, write down what happens to:

- **Client IP visibility.** Today the servers see `10.0.200.5`. With option A and `preserve_client_ip.enabled=true`, the Pod sees `10.1.x.x` or `10.9.0.1` in the packet, because the NLB and the Pods are in one VPC. The documented restriction is about targets reached through a transit gateway; it does not describe clients that arrive over one, so confirm the observed source address with a test client before relying on it. With client IP preservation on, the packets reach the Pods from client addresses, so the Pods' security group must allow them. The NLB security groups page says a target rule that references the NLB's own security group lets targets accept traffic from the NLB "even if you enable client IP preservation"; without an NLB security group you would have to list the client ranges on the targets. With option B, the Pod sees the ALB's address and reads `X-Forwarded-For`; decide which entry the application trusts.
- **Persistence.** All 400 call-center users share `10.9.0.1`, so source-IP persistence sends them to one Pod today and will do the same on an NLB. Calculate the share of load on that Pod with four Pods. An ALB cookie separates them, but only once TLS terminates at the ALB, which moves the certificate off the servers.
- **Health checks.** The current check (5 s interval, 3 failures) detects a failure in about 15 s. Compute the NLB and ALB detection times with the defaults (interval 30 s, unhealthy threshold 2) and choose values that keep within your recovery objective. Note that the NLB's default HTTP matcher (`200-399`) accepts redirects that the current check treats as failure.
- **Failover.** There is no VIP move. A Pod that fails health checks gets its NLB connections reset; an NLB zone without healthy targets is removed from DNS. Users with an open session lose it either way; record whether that is acceptable.

**Task 3: list the evidence to collect** before and after the cutover: current session and persistence table counts at peak from the L4 switch, health-check failures for the last month, the application's log of client addresses (today only `10.0.200.5`), target health state and reason codes from the target group, the Pod-side view of the source address for one known test client, and load per Pod for the call-center NAT address.

**Task 4: write the cutover and the rollback trigger.** The cutover is a DNS change of `loan.corp.example` from the VIP to the load balancer name; lower the record's TTL to 60 s at least one old TTL (300 s) beforehand, and keep the L4 switch VIP and its servers untouched during the observation window. The rollback trigger must contain a measurable threshold, a time window, an owner and the exact action. Example: "If the HTTP 5xx rate for `loan.corp.example` stays more than 1 percentage point above the 7-day baseline for 10 consecutive minutes, or any target group shows fewer than two healthy targets, or the synthetic login check fails twice in a row, the on-call network engineer restores the DNS record to `10.0.200.100` and records the change." Note that clients keep the old answer until their cached TTL expires.

**Task 5: decide.** Pick option A or B, and state in two sentences why, naming the audit requirement and the call-center NAT.

**Review criteria:**

- Every AWS behavior in the sheet cites a row of section 10 or an AWS page.
- The persistence prediction includes the arithmetic for the shared NAT address.
- The security groups admit only private on-premises ranges, never `0.0.0.0/0`, and the load balancer scheme is internal.
- The rollback trigger can be evaluated by someone who did not write it.

## 12. Observing failure and recovery

This table is an exercise in **which evidence confirms each diagnosis**. If you later reproduce a scenario in an approved environment, collect exactly this evidence.

| Failure | Expected behavior | Evidence | What that evidence does not prove |
|---|---|---|---|
| TCAM region full after an ACL change | Change commits but is not (fully) in hardware, or traffic falls to the CPU path | Platform ACL or TCAM resource output; CPU and CoPP drop counters | That the running configuration matches hardware |
| ECMP polarization | One uplink at high utilization, its peers idle | Per-member interface counters on two tiers | Which flows are large |
| Server gains a second route in inline NAT mode | New connections fail; the LB shows sessions with no replies | Capture on the client: SYN-ACK from `10.0.200.11`, not the VIP | That the LB itself is healthy |
| DSR server answers ARP for the VIP | Intermittent resets, varying by client | ARP table of the L3 switch shows the VIP on a server MAC | Which server misconfigured `arp_ignore` |
| LB failover without sync | Long-lived connections reset; new ones work | Session counts on the new active node start near zero | That gratuitous ARP worked (test separately) |
| PROXY protocol enabled on one side only | Health checks fail, or HTTP 400 at the server | Target health reason codes; server error log showing the binary signature | That client traffic would have worked |
| NLB health check accepts a redirect | Target healthy while users get errors | Health check settings show matcher `200-399`; the application returns `302` on `/health` | That the application is healthy |

## 13. Deliverables and completion criteria

| Deliverable | Completion criteria |
|---|---|
| Switch table map | For one L3 switch, every table (MAC, TCAM, FIB, adjacency, ARP) placed in hardware or CPU, with the command or document that shows it |
| Worked lookup | The section 3 lookup redone for your own addressing, including the TTL and MAC rewrite |
| Forwarding-mode tables | Source and destination at every hop for inline NAT, one-arm SNAT and DSR, and the return-path failure for inline NAT |
| Failover table | Which sessions survive on your L4 switch product, with the vendor document cited |
| Mapping sheet and cutover plan | Section 11 tasks complete, with the rollback trigger and the security group rules |

You are done when you can explain, with sources, why a committed ACL may not be in hardware, how many flows move when an ECMP next hop disappears, which address a server sees in each load balancer mode, why DSR rules out L7 features, what an NLB or ALB does instead of a gratuitous ARP failover, and why the controller's default source range must be overridden. Revisit the [Part 5 device basics](../../basics/06-network-fundamentals-part5.md), the [AWS Load Balancer Controller](../03-aws-lb-controller.md) annotations, and take the [quiz](../../quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md).

## References

Standards and specifications

- [RFC 2991: Multipath Issues in Unicast and Multicast Next-Hop Selection](https://www.rfc-editor.org/rfc/rfc2991.html) (modulo-N, hash-threshold, HRW)
- [RFC 2992: Analysis of an Equal-Cost Multi-Path Algorithm](https://www.rfc-editor.org/rfc/rfc2992.html) (disruption 1/4 to 1/2 for hash-threshold)
- [RFC 9568: Virtual Router Redundancy Protocol (VRRP) Version 3](https://www.rfc-editor.org/rfc/rfc9568.html) (gratuitous ARP on becoming Active)
- [RFC 7239: Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html)
- [The PROXY protocol, versions 1 and 2](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) (example addresses)

Vendor documentation (switching hardware)

- [Cisco Nexus 9000 NX-OS Security Configuration Guide 9.3(x): Configuring IP ACLs](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_01010.html) (ACL TCAM regions, atomic update)
- [Cisco Nexus 9000 NX-OS Security Configuration Guide 9.3(x): Configuring Control Plane Policing](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_010111.html) (planes, CoPP, default strict policy)
- [Cisco Nexus 9000 Layer 2 Switching Configuration Guide 9.2(x): Configuring Switching Modes](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/Layer-2_switching/configuration/guide/b-cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-92x/b-cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-92x_chapter_01000.pdf) (cut-through, store-and-forward, automatic fallback)
- [Cisco: Identify and Trace Nexus 9000 Cloud Scale ASIC CRC](https://www.cisco.com/c/en/us/support/docs/switches/nexus-9000-series-switches/216239-nexus-9000-cloud-scale-asic-crc-identifi.html) (stomped CRC, ingress counters, tracing)
- [Cisco Nexus 9000 NX-OS Interfaces Configuration Guide 10.2(x): Configuring vPCs](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/interfaces/cisco-nexus-9000-nx-os-interfaces-configuration-guide-102x/b-cisco-nexus-9000-nx-os-interfaces-configuration-guide-93x_chapter_01000.html)
- [Cisco: How to Choose the Best Router Switching Path for Your Network](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/13706-20.html) (CEF table, adjacency table, punt)
- [Cisco: CEF Polarization](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/116376-technote-cef-00.html)
- [Cisco: ACL and QoS TCAM Exhaustion Avoidance on Catalyst 4500 Switches](https://www.cisco.com/c/en/us/support/docs/switches/catalyst-4000-series-switches/66978-tcam-cat-4500.html)
- [Junos OS Architecture Overview](https://networkingdocs.hpe.com/documentation/us/en/software/junos/junos-overview/topics/concept/junos-software-architecture.html), [Troubleshooting Firewall Filters (QFX)](https://networkingdocs.hpe.com/documentation/us/en/software/junos/routing-policy/topics/topic-map/firewall-filter-troubleshooting-qfx-series.html)

Load balancer implementations

- [Linux Virtual Server: VS/NAT](http://www.linuxvirtualserver.org/VS-NAT.html), [VS/DR](http://www.linuxvirtualserver.org/VS-DRouting.html), [VS/TUN](http://www.linuxvirtualserver.org/VS-IPTunneling.html), [ARP problem](http://www.linuxvirtualserver.org/docs/arp.html), [persistence](http://www.linuxvirtualserver.org/docs/persistence.html), [connection synchronization](http://www.linuxvirtualserver.org/docs/sync.html)
- [`ipvsadm(8)`](https://git.kernel.org/pub/scm/utils/kernel/ipvsadm/ipvsadm.git/plain/ipvsadm.8) (forwarding methods, schedulers, `-p` default 300 s, sync daemon)
- [Linux kernel: IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html) (`arp_ignore`, `arp_announce`), [IPVS sysctl](https://docs.kernel.org/networking/ipvs-sysctl.html) (`sync_persist_mode`)
- [DPVS: Client Address Conservation in Fullnat](https://github.com/iqiyi/dpvs/blob/master/doc/client-address-conservation-in-fullnat.md) (FNAT rewrites the client address)
- [HAProxy 3.0 configuration manual](https://www.haproxy.org/download/3.0/doc/configuration.txt) (`check`, `option httpchk`, `cookie ... insert`, `send-proxy-v2`)
- [F5 301a certification study guide (community training material): SNAT](https://clouddocs.f5.com/training/community/f5cert/html/class7/modules/module1.html), [BIG-IP 11.6 manual, clustering with ECMP: SNAT Auto Map](https://techdocs.f5.com/kb/en-us/products/big-ip_ltm/manuals/product/bigip-system-ecmp-clustering-11-6-0/3.html)

AWS documentation

- [How Elastic Load Balancing works](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html) (AZ nodes, cross-zone defaults, routing algorithms, NLB flow hash, GWLB GENEVE 6081, scheme)
- [Edit target group attributes for your Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html) (client IP preservation, deregistration delay, Proxy Protocol v2, sticky sessions)
- [Health checks for Network Load Balancer target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/target-group-health-checks.html), [Update the TCP idle timeout](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/update-idle-timeout.html)
- [Edit target group attributes for your Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html) (routing algorithm, sticky sessions), [Health checks for ALB target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html), [HTTP headers and Application Load Balancers](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html)
- [ELB API reference: TargetGroupAttribute](https://docs.aws.amazon.com/elasticloadbalancing/latest/APIReference/API_TargetGroupAttribute.html) (`stickiness.type` values, defaults)
- [What is a Gateway Load Balancer?](https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/introduction.html)
- [How AWS Transit Gateway works: Equal Cost Multipath routing](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html)
- [Amazon VPC: NAT instances, disable source/destination checks](https://docs.aws.amazon.com/vpc/latest/userguide/work-with-nat-instances.html)
- [Update the security groups for your Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-security-groups.html) (target rules that reference the NLB security group)
- [AWS Load Balancer Controller: Network Load Balancer](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/nlb/) (`loadBalancerClass`), [Service annotations](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/annotations/), [Ingress annotations](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/ingress/annotations/) (read from the documentation source in the controller's GitHub repository, `main` branch)
