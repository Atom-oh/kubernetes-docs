# AWS IPv6 and VPC Connectivity Part 3 Quiz: VPC, Hybrid and Service Connectivity

> **Last Updated**: December 30, 2026

Back to the [chapter](../../networking/09-aws-ipv6-vpc-part3.md). Choose one answer per question.

1. Two VPCs have overlapping IPv4 CIDRs but distinct IPv6 CIDRs. Can you peer them for IPv6 only?
   - A) Yes, add only IPv6 routes
   - B) No, the peering cannot be created, so another option is needed
   - C) Yes, after enabling DNS64
   - D) Yes, if it is inter-Region

<details>
<summary>Show Answer</summary>

**Answer: B) No, the peering cannot be created, so another option is needed**

**Explanation:** Any overlapping CIDR prevents a peering connection, even if you only intend to use IPv6.

</details>

2. What happens with IPv6 support `disable` on a Transit Gateway VPC attachment?
   - A) All IPv6 packets are blocked
   - B) Static IPv6 routes cannot be created
   - C) IPv4 stops too
   - D) No ENI IPv6 address or propagation, but it is not a packet filter

<details>
<summary>Show Answer</summary>

**Answer: D) No ENI IPv6 address or propagation, but it is not a packet filter**

**Explanation:** The setting only controls ENI addressing and propagation. Block with routes, NACLs and security groups.

</details>

3. Which statement about Site-to-Site VPN with IPv6 inner packets is correct?
   - A) It must terminate on a Transit Gateway or Cloud WAN
   - B) It works on a virtual private gateway
   - C) One connection carries IPv4 and IPv6 inner packets at once
   - D) You just modify the existing IPv4 connection

<details>
<summary>Show Answer</summary>

**Answer: A) It must terminate on a Transit Gateway or Cloud WAN**

**Explanation:** Virtual private gateways do not support IPv6, and two address families need two connections.

</details>

4. What are the IPv6 BGP peer addresses on a Direct Connect VIF?
   - A) The customer chooses a ULA
   - B) They are derived from the IPv4 peer addresses
   - C) AWS allocates a `/125` automatically
   - D) The customer configures link-local addresses

<details>
<summary>Show Answer</summary>

**Answer: C) AWS allocates a `/125` automatically**

**Explanation:** You cannot specify IPv6 peer addresses. IPv4 and IPv6 use separate BGP sessions.

</details>

5. When can you choose IP address type `ipv6` for an interface endpoint?
   - A) Whenever the VPC has an IPv6 CIDR
   - B) When all selected subnets are IPv6 only
   - C) When one dual-stack subnet exists
   - D) Regardless of service support

<details>
<summary>Show Answer</summary>

**Answer: B) When all selected subnets are IPv6 only**

**Explanation:** `ipv6` needs IPv6-only subnets, `dualstack` needs subnets with both, and the service must support IPv6.

</details>

6. What is the simplest ELB setup that gives clients IPv6 while backends stay IPv4?
   - A) Switch a Classic Load Balancer to dualstack
   - B) Attach an IPv6 target group to an `ipv4` load balancer
   - C) Apply DNS64 to the load balancer
   - D) A dualstack ALB, or NLB with a TCP/TLS listener, with an IPv4 target group

<details>
<summary>Show Answer</summary>

**Answer: D) A dualstack ALB, or NLB with a TCP/TLS listener, with an IPv4 target group**

**Explanation:** The client-side IP type and the target group IP type are independent. A UDP listener on a dualstack NLB cannot use an IPv4 target group. An `ipv6` target group needs a dualstack load balancer.

</details>

7. For which ingress attachments does a Transit Gateway generate Packet Too Big?
   - A) VPC and Connect attachments
   - B) VPN attachments
   - C) Direct Connect attachments
   - D) Peering attachments

<details>
<summary>Show Answer</summary>

**Answer: A) VPC and Connect attachments**

**Explanation:** PMTUD is not supported on VPN, Direct Connect or peering attachments.

</details>

8. How do you publish an ELB through Route 53 to IPv6 clients too?
   - A) Create a CNAME at the zone apex
   - B) Add a `PTR` record
   - C) Create both an alias `A` and an alias `AAAA` record
   - D) Put the IPv4 address in an `AAAA` record

<details>
<summary>Show Answer</summary>

**Answer: C) Create both an alias `A` and an alias `AAAA` record**

**Explanation:** Even with a dualstack load balancer, IPv6 clients need the `AAAA` record.

</details>
