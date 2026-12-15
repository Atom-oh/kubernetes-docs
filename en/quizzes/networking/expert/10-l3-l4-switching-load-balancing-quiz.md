# 10. L3 Switches and L4 Switches: Forwarding Hardware and Load Balancing Quiz

> **Last Updated**: December 15, 2026

Return to the [workbook](../../../networking/expert/10-l3-l4-switching-load-balancing.md).
Choose one answer per question and explain which rule in the workbook supports it.
These are design reasoning exercises, not claims that a switch or load balancer was configured.

1. On a Junos QFX switch, you add a large firewall filter and the commit succeeds. Traffic that the filter should drop still passes. What is the most likely explanation and the right evidence?
   - A) The commit programs the hardware synchronously, so a successful commit proves the filter is installed; look for a term-order mistake in the configuration.
   - B) The filter exceeded the available TCAM; Junos completes the commit but does not apply the filter, so check the system log and the hardware resource output, not the configuration.
   - C) Firewall filters on QFX apply only to traffic addressed to the switch itself, so transit traffic is never filtered.

<details>
<summary>Show Answer</summary>

**Answer: B) The filter exceeded the available TCAM; Junos completes the commit but does not apply the filter, so check the system log and the hardware resource output, not the configuration.**

**Explanation:** The Junos troubleshooting page says that when a filter exceeds the available TCAM, "The filter is not applied, but the commit operation for the firewall filter configuration is completed in the CLI module." Other platforms fail differently (NX-OS rejects an atomic update, Catalyst 4500 can fall back to the CPU path), so a committed configuration is never proof that it is in hardware.

</details>

2. Host `10.0.10.5` in VLAN 10 sends a packet to `10.0.20.7` in VLAN 20 through the SVIs of one L3 switch. Which fields does the switch change?
   - A) Destination MAC, source MAC, VLAN, TTL (decremented by 1) and the IP header checksum; the IP addresses stay the same.
   - B) The source and destination IP addresses, because routing between subnets translates them into the new subnet's range, plus the TTL and the checksum that depend on them.
   - C) Nothing: an L3 switch bridges between VLANs in hardware, so the frame keeps both MAC addresses and only the 802.1Q tag changes on the way out.

<details>
<summary>Show Answer</summary>

**Answer: A) Destination MAC, source MAC, VLAN, TTL (decremented by 1) and the IP header checksum; the IP addresses stay the same.**

**Explanation:** The FIB lookup selects the adjacency for `10.0.20.7`, whose rewrite string holds the new MAC header (destination host B, source the switch's router MAC) and outbound interface. Routing lowers the TTL and recomputes the checksum. Only NAT changes IP addresses, which is the load balancer's job in section 7 of the workbook.

</details>

3. A switch spreads flows over 4 equal-cost next hops and one next hop fails. According to RFC 2991 and RFC 2992, what share of flows changes path with modulo-N hashing, and which method minimizes disruption?
   - A) 1/4 with modulo-N, because only the flows of the failed next hop move; modulo-N is the least disruptive method.
   - B) None; ECMP keeps every flow on its path and drops only the flows of the failed next hop.
   - C) 3/4 with modulo-N; highest random weight (HRW) moves only 1/N, at about N times the lookup cost of a modulo-N hash.

<details>
<summary>Show Answer</summary>

**Answer: C) 3/4 with modulo-N; highest random weight (HRW) moves only 1/N, at about N times the lookup cost of a modulo-N hash.**

**Explanation:** Modulo-N disrupts (N−1)/N of flows, which is 3/4 for N = 4. Hash-threshold disrupts between 1/4 and 1/2, and HRW disrupts 1/N but is "approximately N times as expensive as a modulo-N hash". The flows that used the failed next hop must move under any method.

</details>

4. In a two-tier fabric, one uplink of every tier-2 switch runs hot while its siblings are nearly idle. Both tiers use the same hash algorithm with the same inputs. What is this, and which remedy does Cisco give?
   - A) A broadcast storm caused by a loop between the tiers; enable STP on the uplinks and confirm it with the broadcast counters on every tier-2 switch.
   - B) ECMP (CEF) polarization; vary the hash input per tier, alternate even and odd ECMP link counts, or add a per-router universal ID to the hash.
   - C) A microburst; increase the egress buffer.

<details>
<summary>Show Answer</summary>

**Answer: B) ECMP (CEF) polarization; vary the hash input per tier, alternate even and odd ECMP link counts, or add a per-router universal ID to the hash.**

**Explanation:** Cisco defines polarization as "the effect when a hash algorithm chooses a particular path", caused by the "same hash algorithm and same hash input" at successive layers. Tier 2 receives a flow set that tier 1 already sorted, and an identical hash sends it all the same way. A loop would load every link, not one uplink per switch.

</details>

5. On a Cisco Nexus 9000 in its default switching mode, a faulty NIC sends frames with bad FCS. The FCS error counter also rises on downstream switches, so the switch reporting errors is not necessarily the source. Why, and how do you find the source?
   - A) Cut-through, the default, forwards before the FCS arrives and stomps the CRC; trace back hop by hop to the first ingress port with non-stomped errors.
   - B) Store-and-forward is the default on that platform and writes a fresh, valid FCS on every forwarded frame, so the errors must come from the cabling of the downstream switch that reports them; replace its transceiver first.
   - C) Every switch recomputes the FCS, so errors only ever appear downstream.

<details>
<summary>Show Answer</summary>

**Answer: A) Cut-through, the default, forwards before the FCS arrives and stomps the CRC; trace back hop by hop to the first ingress port with non-stomped errors.**

**Explanation:** The Nexus 9000 guide states cut-through is enabled by default; store-and-forward "checks each frame for cyclic redundancy check (CRC) errors before forwarding" and drops packets with FCS errors. Cisco's CRC tracing note adds that a cut-through switch "stomps" the CRC of a corrupted frame, forwards it, and increments the input or CRC error counter on its ingress interface, so every cut-through hop on the path counts the frame. Since NX-OS 10.2(1) a stomped-CRC counter separates forwarded errors from errors received on the link: trace back hop by hop to the first ingress port where the errors start and are not stomped, and check that link.

</details>

6. During a burst of ARP traffic, a switch's BGP sessions flap although no link fails. What does the workbook point to?
   - A) TCAM exhaustion in the FIB: the ARP burst installs so many host routes that the BGP next hops fall out of hardware and the sessions reset when their routes disappear.
   - B) Cut-through switching corrupting BGP packets.
   - C) CoPP that is too tight, or a CPU overloaded with punted traffic, dropping legitimate control traffic to the CPU.

<details>
<summary>Show Answer</summary>

**Answer: C) CoPP that is too tight, or a CPU overloaded with punted traffic, dropping legitimate control traffic to the CPU.**

**Explanation:** Traffic addressed to the switch and exceptions the ASIC cannot handle go to the CPU. CoPP polices and rate-limits that traffic "to prevent the supervisor module from being overwhelmed", but a class that is too tight drops legitimate ARP or BGP and looks like a protocol flap. Check CoPP drop counters and CPU load.

</details>

7. In a Cisco vPC pair, the peer link fails while the peer-keepalive link still shows the other switch alive. What does the secondary vPC device do, and why?
   - A) It disables all of its vPC ports, to prevent loops and lost or flooded traffic (split brain).
   - B) It becomes primary as well, and both switches keep forwarding on all vPC ports while the keepalive link carries the synchronization traffic that the peer link used to carry.
   - C) It keeps forwarding on all vPC ports so that no capacity is lost.

<details>
<summary>Show Answer</summary>

**Answer: A) It disables all of its vPC ports, to prevent loops and lost or flooded traffic (split brain).**

**Explanation:** The NX-OS guide states that if the vPC peer device is up, "the secondary vPC device disables all vPC ports on its device". The keepalive carries no data or synchronization traffic; it only tells the secondary that the peer is alive, so one side must stop.

</details>

8. An L4 switch in one-arm SNAT mode has VIP `10.0.200.100:443` and translation address `10.0.200.5`. The servers' default gateway is the L3 switch, not the load balancer. Which source address does a server see, and why does its reply still return through the load balancer?
   - A) The client's address; the L3 switch hands the reply to the load balancer because the load balancer announces a host route for each client.
   - B) The VIP `10.0.200.100`; the server replies from the VIP on its loopback.
   - C) `10.0.200.5`; the reply is addressed to the load balancer's translation address, so it returns there whatever the server's gateway is.

<details>
<summary>Show Answer</summary>

**Answer: C) `10.0.200.5`; the reply is addressed to the load balancer's translation address, so it returns there whatever the server's gateway is.**

**Explanation:** In one-arm mode the load balancer rewrites both source and destination. F5 describes SNAT as "a critical component in one-armed configurations, preventing the server from responding directly to the client". The cost is that the client IP is lost unless an L7 header (`X-Forwarded-For`) or a PROXY protocol header carries it.

</details>

9. In inline NAT mode (destination NAT only, the load balancer is the servers' gateway), someone adds a static route on a real server toward the user LAN through a different router. New connections to the VIP start failing. What does a capture on the client show?
   - A) A SYN-ACK from the VIP with a wrong sequence number, because the load balancer rewrote the sequence numbers on the way in and the reply skipped the reverse rewrite.
   - B) A SYN-ACK from the real server's address (for example `10.0.200.11`), not the VIP, which the client cannot match.
   - C) No SYN at all, because the load balancer drops it.

<details>
<summary>Show Answer</summary>

**Answer: B) A SYN-ACK from the real server's address (for example `10.0.200.11`), not the VIP, which the client cannot match.**

**Explanation:** Inline NAT rewrites the reply's source back to the VIP only if the reply passes through the load balancer, which is why the LVS page requires the real servers' default route to be the load balancer. An asymmetric return path bypasses the rewrite, and the load balancer's session entry never sees a reply. The mode translates addresses only; it does not rewrite sequence numbers.

</details>

10. Why can a load balancer in DSR (direct routing) mode not insert a cookie or offload TLS?
    - A) The server completes the TCP handshake, so the server is chosen at the SYN, before any HTTP request exists; replies bypass the load balancer.
    - B) DSR rewrites the destination IP to the server's address, which invalidates TLS session keys bound to the VIP, and any inserted cookie is lost when the reply is rewritten back.
    - C) DSR works only for UDP.

<details>
<summary>Show Answer</summary>

**Answer: A) The server completes the TCP handshake, so the server is chosen at the SYN, before any HTTP request exists; replies bypass the load balancer.**

**Explanation:** LVS notes that for DR and TUN "LinuxDirector is only on the client-to-server half connection". The load balancer only rewrites the destination MAC and leaves the IP header untouched, so the server is the TCP endpoint. DSR also requires the VIP on each server's loopback with ARP suppressed (for example `arp_ignore=1`, `arp_announce=2` on Linux), so that only the load balancer answers ARP for the VIP.

</details>

11. After enabling `proxy_protocol_v2.enabled=true` on an NLB target group, all targets turn unhealthy and the server log shows HTTP 400 errors. Client traffic was never tested. What happened?
    - A) Proxy Protocol v2 is not supported on TCP listeners, so the NLB closed the health check connections.
    - B) The NLB also prepends the Proxy Protocol header to health check connections; the servers were not configured to parse it, so they treated the binary header as a bad request.
    - C) The NLB stopped sending health checks.

<details>
<summary>Show Answer</summary>

**Answer: B) The NLB also prepends the Proxy Protocol header to health check connections; the servers were not configured to parse it, so they treated the binary header as a bad request.**

**Explanation:** The NLB documentation says that after you enable proxy protocol, "the proxy protocol header is also included in health check connections", and that targets that cannot parse it can fail health checks, for example with "HTTP 400: Bad request". The PROXY protocol is stateless: the sender does not wait, so both sides must be switched on together.

</details>

12. A `Service` is exposed through an internal NLB with `nlb-target-type: ip` and a TCP listener, with no target group attributes set. Which source address does the Pod see?
    - A) The client's IP address, because an NLB preserves the client IP for every target type and protocol; only an ALB replaces it with its own address and an `X-Forwarded-For` header.
    - B) The address of the node that hosts the Pod, because kube-proxy applies SNAT.
    - C) The NLB node's private IP, because client IP preservation is off by default for IP targets with TCP or TLS.

<details>
<summary>Show Answer</summary>

**Answer: C) The NLB node's private IP, because client IP preservation is off by default for IP targets with TCP or TLS.**

**Explanation:** The NLB defaults are: instance targets enabled, IP targets with UDP enabled, IP targets with TCP or TLS disabled. Set `preserve_client_ip.enabled=true` (the targets must be in the same VPC or a peered VPC and not reached through a transit gateway), or use Proxy Protocol v2. With IP targets the NLB sends straight to the Pod IP, so kube-proxy is not in the path.

</details>

13. In the workbook exercise, 400 call-center users reach the service from one branch NAT address `10.9.0.1`, and the L4 switch uses source-IP persistence. With an NLB using `stickiness.type=source_ip` and four Pods, what happens, and what avoids it?
    - A) All 400 users stick to one Pod, as they do today; an ALB with a cookie (`AWSALB` or an application cookie) can separate them, but only if TLS terminates at the ALB.
    - B) The NLB spreads them evenly, because its flow hash includes the TCP sequence number.
    - C) Source-IP stickiness is not available on NLBs, so the users spread across the Pods.

<details>
<summary>Show Answer</summary>

**Answer: A) All 400 users stick to one Pod, as they do today; an ALB with a cookie (`AWSALB` or an application cookie) can separate them, but only if TLS terminates at the ALB.**

**Explanation:** The NLB documentation warns that "all clients behind the same NAT device have the same source IP address" and therefore go to the same target. Stickiness overrides the flow hash. A cookie identifies each browser, but the ALB can read cookies only after decrypting TLS.

</details>

14. You create an internal NLB through the AWS Load Balancer Controller (`spec.loadBalancerClass: service.k8s.aws/nlb`) with only `aws-load-balancer-scheme: internal` set. Why does this course consider the result non-compliant, and what is the fix?
    - A) It is compliant: an internal scheme creates no inbound rule.
    - B) Unless you specify otherwise, the controller's documented default source range is `0.0.0.0/0`, which this course never accepts; supply your own security group that admits only private on-premises ranges (with `manage-backend-security-group-rules` set explicitly).
    - C) Internal NLBs cannot have security groups, so the scheme must be internet-facing.

<details>
<summary>Show Answer</summary>

**Answer: B) Unless you specify otherwise, the controller's documented default source range is `0.0.0.0/0`, which this course never accepts; supply your own security group that admits only private on-premises ranges (with `manage-backend-security-group-rules` set explicitly).**

**Explanation:** The controller reference lists `0.0.0.0/0` as the default for `load-balancer-source-ranges` (and for the ALB's `inbound-cidrs`). An internal scheme limits reachability to networks routed to the VPC, but the security group rule itself would still be a public CIDR. The same reference says source ranges are ignored when client IP preservation is off (the default for IP targets) or when `aws-load-balancer-security-groups` is set, so your own security group is the reliable control; backend rule management must then be set explicitly. The class is in the question because this course installs the controller with `enableServiceMutatorWebhook: false`: without `service.k8s.aws/nlb`, the in-tree controller, not the AWS Load Balancer Controller, would reconcile the Service.

</details>

Completion criteria: explain every answer with a rule from the workbook, and mark the migration plan as a **worked scenario, not measured**.
