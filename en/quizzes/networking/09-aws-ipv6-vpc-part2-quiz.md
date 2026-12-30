# AWS IPv6 and VPC Connectivity Part 2 Quiz: IPv6 in a VPC

> **Last Updated**: December 30, 2026

Back to the [chapter](../../networking/09-aws-ipv6-vpc-part2.md). Choose one answer per question.

1. Which statement about VPCs and IPv6 is correct?
   - A) A VPC can be IPv6 only
   - B) Associating an IPv6 CIDR makes IPv4 routes apply to IPv6
   - C) A VPC must have an IPv4 CIDR, but a subnet can be IPv6 only
   - D) Every subnet must be dual stack

<details>
<summary>Show Answer</summary>

**Answer: C) A VPC must have an IPv4 CIDR, but a subnet can be IPv6 only**

**Explanation:** IPv4 cannot be disabled on a VPC, but each subnet can be IPv4 only, dual stack or IPv6 only.

</details>

2. For outbound-only IPv6 internet access from a private subnet, what is the target of `::/0`?
   - A) Egress-only internet gateway
   - B) Internet gateway
   - C) NAT gateway
   - D) Virtual private gateway

<details>
<summary>Show Answer</summary>

**Answer: A) Egress-only internet gateway**

**Explanation:** The egress-only internet gateway is stateful and blocks internet-initiated connections. The NAT gateway serves `64:ff9b::/96` (NAT64).

</details>

3. How does a workload in an IPv6-only subnet reach a destination that has only an A record?
   - A) Add only an egress-only internet gateway
   - B) Subnet DNS64 plus a `64:ff9b::/96` route to a NAT gateway
   - C) Add an IPv4 route to the internet gateway
   - D) Assign private IPv6 (ULA)

<details>
<summary>Show Answer</summary>

**Answer: B) Subnet DNS64 plus a `64:ff9b::/96` route to a NAT gateway**

**Explanation:** DNS64 synthesizes the AAAA record and the NAT gateway performs NAT64. Both are needed.

</details>

4. Which statement about private IPv6 (ULA or private GUA) addresses is correct?
   - A) They reach the internet through an egress-only internet gateway
   - B) The Amazon-provided `/56` is one of them
   - C) They are typed freely when creating the VPC
   - D) They come from IPAM and are dropped at the IGW edge, never routed to the internet

<details>
<summary>Show Answer</summary>

**Answer: D) They come from IPAM and are dropped at the IGW edge, never routed to the internet**

**Explanation:** Private IPv6 is available only through IPAM and AWS does not advertise it.

</details>

5. You associate an IPv6 CIDR with a VPC whose default NACL rules were edited. What happens?
   - A) An allow-all IPv6 rule is always added
   - B) The IPv4 rules apply to IPv6
   - C) The IPv6 allow rule may not be added, so you must check
   - D) The NACL is deleted

<details>
<summary>Show Answer</summary>

**Answer: C) The IPv6 allow rule may not be added, so you must check**

**Explanation:** If the default NACL's inbound (or outbound) rules were modified, the IPv6 allow rule is not added for that direction.

</details>

6. Which `protocol` value identifies ICMPv6 records in VPC Flow Logs?
   - A) 1
   - B) 58
   - C) 41
   - D) 6

<details>
<summary>Show Answer</summary>

**Answer: B) 58**

**Explanation:** ICMPv6 is protocol number 58; 1 is ICMPv4.

</details>

7. Which custom-format field records the original destination of traffic sent to a secondary address?
   - A) `pkt-dstaddr`
   - B) `dstport`
   - C) `az-id`
   - D) `log-status`

<details>
<summary>Show Answer</summary>

**Answer: A) `pkt-dstaddr`**

**Explanation:** `pkt-dstaddr` is the original packet destination. `dstaddr` in the default format can show the primary address (the current docs describe this for IPv4).

</details>

8. A security group audit query checks only `0.0.0.0/0`. What is the problem?
   - A) It counts IPv4 rules twice
   - B) It only checks egress rules
   - C) Security groups have no IPv6 CIDRs
   - D) It misses `::/0` inbound rules

<details>
<summary>Show Answer</summary>

**Answer: D) It misses `::/0` inbound rules**

**Explanation:** IPv4 and IPv6 rules are separate entries, so `CidrIpv6` must be checked too.

</details>
