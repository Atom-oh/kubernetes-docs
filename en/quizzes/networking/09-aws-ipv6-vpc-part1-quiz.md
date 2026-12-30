# AWS IPv6 and VPC Connectivity Part 1 Quiz: IPv6 Addressing and Protocols

> **Last Updated**: December 30, 2026

Back to the [chapter](../../networking/09-aws-ipv6-vpc-part1.md). Choose one answer per question.

1. What is the RFC 5952 canonical form of `2001:0db8:0000:0000:0001:0000:0000:0001`?
   - A) `2001:db8::1::1`
   - B) `2001:db8::1:0:0:1`
   - C) `2001:db8:0:0:1::1`
   - D) `2001:DB8::1:0000:0000:1`

<details>
<summary>Show Answer</summary>

**Answer: B) `2001:db8::1:0:0:1`**

**Explanation:** `::` can appear only once; when two zero runs have the same length the first is shortened. Hex digits are lowercase.

</details>

2. What is true of `fe80::/10` addresses?
   - A) They are routed on the internet
   - B) They are routed across a private site
   - C) They are valid only on one link and routers do not forward them
   - D) They exist only when a DHCPv6 server is present

<details>
<summary>Show Answer</summary>

**Answer: C) They are valid only on one link and routers do not forward them**

**Explanation:** Every IPv6 interface has a link-local address; a zone ID such as `%eth0` selects the interface.

</details>

3. How many `/64` subnets fit in one `/56` prefix?
   - A) 256
   - B) 64
   - C) 4,096
   - D) 65,536

<details>
<summary>Show Answer</summary>

**Answer: A) 256**

**Explanation:** `2^(64-56) = 256`.

</details>

4. Which IPv6 operation does the job of IPv4 ARP?
   - A) Router Solicitation
   - B) MLD report
   - C) DHCPv6 Solicit
   - D) Neighbor Solicitation sent to the solicited-node multicast address

<details>
<summary>Show Answer</summary>

**Answer: D) Neighbor Solicitation sent to the solicited-node multicast address**

**Explanation:** The NS goes to the solicited-node multicast group and the NA returns the link-layer address. IPv6 has no broadcast.

</details>

5. Which statement about DHCPv6 is correct?
   - A) It delivers the default router as an option
   - B) The default route comes from Router Advertisements
   - C) It uses UDP 67/68
   - D) It finds servers by broadcast

<details>
<summary>Show Answer</summary>

**Answer: B) The default route comes from Router Advertisements**

**Explanation:** DHCPv6 has no default router option. It uses ports 546/547 and the `ff02::1:2` multicast group.

</details>

6. Small requests succeed but the connection stalls on large responses. What do you check first?
   - A) The Router Advertisement interval
   - B) DAD failure logs
   - C) Whether ICMPv6 Packet Too Big (type 2) is blocked
   - D) The TTL of the AAAA record

<details>
<summary>Show Answer</summary>

**Answer: C) Whether ICMPv6 Packet Too Big (type 2) is blocked**

**Explanation:** IPv6 routers never fragment, so blocking Packet Too Big creates a PMTUD black hole.

</details>

7. Under RFC 4890, which ICMPv6 message must a transit firewall not drop?
   - A) Packet Too Big
   - B) Every Router Advertisement
   - C) Redirects forwarded off link
   - D) Node Information Query

<details>
<summary>Show Answer</summary>

**Answer: A) Packet Too Big**

**Explanation:** Destination Unreachable, Packet Too Big, Time Exceeded code 0 and Parameter Problem codes 1 and 2 must not be dropped. NDP messages stay on the link.

</details>

8. How do AWS documents say a VPC instance receives its IPv6 address?
   - A) The instance invents one with SLAAC
   - B) It negotiates with PPP
   - C) It is written only to user data
   - D) DHCPv6 delivers the address assigned to the ENI

<details>
<summary>Show Answer</summary>

**Answer: D) DHCPv6 delivers the address assigned to the ENI**

**Explanation:** DHCPv6 delivers the ENI address. No AWS document describing SLAAC support in a VPC was found.

</details>
