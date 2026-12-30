# AWS IPv6 and VPC Connectivity Part 2: IPv6 in a VPC

> **Last Updated**: December 30, 2026

This page covers subnet types, address sources, routing, access to IPv4-only destinations and access control when you add IPv6 to a VPC. The last section is a checklist for security teams. Protocol basics are in [Part 1](09-aws-ipv6-vpc-part1.md). CLI commands are **examples that were not run**.

## 1. Subnet types

A VPC must have an IPv4 CIDR and IPv4 cannot be turned off at VPC level; IPv6 is added to it. Each subnet in the VPC is one of three types.

| Type | Addresses | Requirements |
|---|---|---|
| IPv4-only | IPv4 | The traditional setup |
| Dual stack | IPv4 + IPv6 | The protocols are independent; configure routes, SGs and NACLs for each |
| IPv6-only | IPv6 | EC2 Nitro instances only; the OS and AMI must work without a VPC IPv4 address |

CIDR size rules ([VPC CIDR blocks](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-cidr-blocks.html), [Subnet CIDR blocks](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)):

- VPC: up to five IPv6 CIDRs, sized `/44`–`/60` in steps of 4 bits.
- Subnet: `/44`–`/64` in steps of 4 bits.
- The **first four and the last** addresses of a subnet CIDR are unavailable. `<subnet prefix>::1` (for example `2001:db8:1234:1a00::1`) is the VPC router, which is also reachable at an EUI-64 link-local address and at `fe80:ec2::1`.

Instances in an IPv6-only subnet still get IPv4 link-local addresses (`169.254.0.0/16`) and can use the IPv4 link-local endpoints of in-VPC services ([Subnets](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html)). Nitro instances can also use the ULA endpoints below.

| Service | IPv6 address | Note |
|---|---|---|
| Instance Metadata Service | `fd00:ec2::254` | Enable the IMDS IPv6 endpoint on the instance (`--http-protocol-ipv6 enabled` on a running instance, `HttpProtocolIpv6=enabled` at launch) ([new instances](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html), [existing instances](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-existing-instances.html)) |
| Route 53 Resolver | `fd00:ec2::253` | Nitro instances |
| Amazon Time Sync Service | `fd00:ec2::123` | Nitro instances ([docs](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-ec2-ntp.html)) |

To receive IPv6, the VPC and subnet need IPv6 CIDRs, and either the subnet auto-assigns addresses or one is specified at launch or on the ENI. The address survives stop/start and is released on termination ([EC2 IP addressing](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html)).

## 2. Address sources: Amazon-provided, BYOIP, IPAM

AWS calls an address **public IPv6** if AWS can advertise it to the internet and **private IPv6** if it is not and cannot be advertised ([IP addressing](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-ip-addressing.html)). This is not the same as the RFC GUA/ULA split: a GUA can also be private.

| Source | Public/private | Characteristics |
|---|---|---|
| Amazon-provided | Public | `/56` when requested on the VPC. You cannot choose the range, and should not expect the same range after disassociating it |
| Amazon-owned pool in IPAM | Public | Contiguous CIDRs in a pool shared among VPCs. The [VPC FAQ](https://aws.amazon.com/vpc/faqs/) says allocation starts in `/52` increments |
| BYOIPv6 | Public or private | Bring your own prefix. Publicly advertisable pools accept nothing smaller than `/48` and need a ROA; non-advertisable pools accept down to `/60` ([EC2 BYOIP](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-byoip.html)) |
| IPAM private IPv6 | Private | ULA or your own GUA, only through IPAM, at no charge |

Documents disagree on the minimum non-advertisable BYOIP size: the EC2 User Guide says `/60`, while the API reference and the [IPv6 on AWS whitepaper](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf) (historical) say `/56`. Check before provisioning.

Private IPv6 constraints:

- ULA ranges are `/9`–`/60` within `fd80::/9`. `fd00::/16` is reserved by Amazon.
- You cannot use a GUA you do not own as private, and private GUA provisioning must be enabled in IPAM.
- A private address cannot reach the internet even with an internet gateway or egress-only internet gateway; it is dropped at the IGW edge. Internet access must go through a resource that has public IPv6.

## 3. Route tables and gateways

Associating an IPv6 CIDR with a VPC creates a `local` route for it. You add the rest. IPv4 and IPv6 routes are separate.

![A public dual-stack subnet sends ::/0 to the internet gateway and a private dual-stack subnet sends ::/0 to the egress-only internet gateway. An IPv6-only subnet sends ::/0 to the egress-only internet gateway and 64:ff9b::/96 to the NAT gateway in the public subnet.](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part2-0.svg)

| Destination | Target | Meaning |
|---|---|---|
| `2001:db8:1234:1a00::/56` | `local` | Inside the VPC |
| `::/0` | Internet Gateway | Both directions; the internet can initiate connections |
| `::/0` | Egress-only Internet Gateway | Connections initiated from the VPC and their replies |
| `64:ff9b::/96` | NAT Gateway | NAT64 |

With IPv6 the internet gateway does not translate addresses; the internet sees the instance address. What separates public and private subnets is therefore the **route target**, not the address shape, and SGs and NACLs decide actual access.

### Egress-only internet gateway

An [egress-only internet gateway](https://docs.aws.amazon.com/vpc/latest/userguide/egress-only-internet-gateway.html) is IPv6 only and stateful. It blocks IPv6 connections initiated from the internet. You cannot attach a security group to it; control traffic with the subnet NACL. The gateway itself is free; data transfer is charged. For IPv4 the equivalent is a NAT gateway.

```bash
# Example, not run
aws ec2 create-egress-only-internet-gateway --vpc-id vpc-EXAMPLE
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block ::/0 \
  --egress-only-internet-gateway-id eigw-EXAMPLE
```

## 4. NAT64 and DNS64

For an IPv6-only workload to reach an IPv4-only destination, two features work together ([DNS64 and NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)).

1. **DNS64**: a subnet setting. If the name has an AAAA record it is returned unchanged; otherwise Route 53 Resolver synthesizes one by prefixing `64:ff9b::/96` to the IPv4 address, for example `192.0.2.10` → `64:ff9b::c000:20a`.
2. **NAT64**: built into NAT gateways, with nothing to switch on. A packet to `64:ff9b::/96` gets the NAT gateway IPv4 address as source and the last 32 bits as IPv4 destination. The NAT gateway's subnet does not need to be dual stack.

```bash
# Example, not run
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 64:ff9b::/96 --nat-gateway-id nat-EXAMPLE
aws ec2 modify-subnet-attribute --subnet-id subnet-EXAMPLE --enable-dns64
```

Cautions:

- DNS64 applies to **every resource** in the subnet.
- IPv4 literals (`http://192.0.2.10/`) bypass DNS, so nothing is synthesized and the connection fails.
- With your own DNS resolver, that resolver must perform DNS64 ([RFC 6147](https://www.rfc-editor.org/rfc/rfc6147)).
- For on-premises IPv4 destinations, use Route 53 Resolver outbound endpoints and a NAT gateway path (including private NAT).
- SGs and NACLs on a subnet that uses NAT64 must allow `64:ff9b::/96` traffic ([DNS64 and NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)).
- NAT gateway hourly and processing charges apply. Reaching IPv6-capable destinations directly through an egress-only internet gateway or VPC endpoint avoids NAT processing.

## 5. Security groups and NACLs

Rules are evaluated per IP version. A `0.0.0.0/0` rule does not permit IPv6, and `::/0` does not permit IPv4.

| Object | Default in a VPC with an IPv6 CIDR |
|---|---|
| Default security group | An egress allow-all for `::/0` is added; new security groups also allow all egress by default |
| Default NACL | Inbound and outbound `::/0` allow rules are added, except in a direction (inbound or outbound) whose rules you already modified |
| Custom NACL | Nothing is added; write IPv6 rules yourself |

([Default security group](https://docs.aws.amazon.com/vpc/latest/userguide/default-security-group.html), [Default network ACL](https://docs.aws.amazon.com/vpc/latest/userguide/default-network-acl.html))

### ICMPv6

- **NACLs** are stateless, so they need ICMPv6 (protocol 58) rules. Allow at least Packet Too Big (type 2) inbound and outbound. A restrictive custom NACL easily misses this along with response ephemeral ports. The AWS [PMTUD and NACL page](https://docs.aws.amazon.com/vpc/latest/userguide/path_mtu_discovery.html) shows the rule steps with IPv4 examples only.
- **Security groups**: according to the [EC2 MTU page](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html), you can receive PMTUD responses if the connection is automatically tracked (NAT gateway, load balancer, egress-only internet gateway and so on), is untracked, or inbound ICMP is allowed. When an explicit rule is needed, use a narrow source such as the VPC CIDR or on-premises prefix. Do not open a security group to `::/0`. Automatic tracking for egress-only internet gateways is listed on the [connection tracking page](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html), which names Network Load Balancers among load balancers.
- SGs and NACLs do not filter traffic to and from Amazon DNS, DHCP, instance metadata, the Amazon Time Sync Service and the reserved addresses used by the VPC router ([security groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html), [network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)). The pages say "DHCP" and do not name DHCPv6. We did not confirm how they apply to NDP.

## 6. Security checks (blue team)

Controls written for IPv4 leave a gap the moment IPv6 is enabled. The query commands below are read-only examples that were not run.

### 6.1 `::/0` routes

```bash
aws ec2 describe-route-tables \
  --query "RouteTables[].{id:RouteTableId,r:Routes[?DestinationIpv6CidrBlock=='::/0']}[?length(r)>\`0\`]" \
  --output json
```

- A target of `igw-` is a path from the internet into that subnet. Confirm the subnet is meant to be public.
- `::/0` in a private subnet is normally `eigw-`. With egress through a Transit Gateway or firewall endpoint, confirm the target is the intended one.
- When adding IPv6 to a private subnet that used only NAT for IPv4, make sure it was not associated with the public route table.
- Routes to the IGW for other broad prefixes such as `2000::/3` have the same effect.

### 6.2 `::/0` in security groups

```bash
aws ec2 describe-security-group-rules \
  --query 'SecurityGroupRules[?IsEgress==`false` && CidrIpv6==`"::/0"`].[GroupId,IpProtocol,FromPort,ToPort]' \
  --output table
```

- An inbound `::/0` is a finding. Rules that check only `0.0.0.0/0` (custom AWS Config rules, IaC scanner policies and so on) can miss IPv6.
- Also review IPv6 CIDRs inside prefix lists and very wide prefixes such as `/1`.
- Egress `::/0` is a default. Restrict egress for workloads that need data exfiltration control.

### 6.3 Resources with IPv6 addresses

```bash
aws ec2 describe-subnets \
  --query 'Subnets[?length(Ipv6CidrBlockAssociationSet)>`0`].[SubnetId,VpcId,AssignIpv6AddressOnCreation]' --output table
aws ec2 describe-network-interfaces \
  --query 'NetworkInterfaces[?length(Ipv6Addresses)>`0` || Ipv6Prefixes].[NetworkInterfaceId,InterfaceType,SubnetId]' \
  --output table
```

- A service bound to `[::]` is open over IPv6 too. Check listen addresses of management ports.
- `ipv6.deny_all_igw_traffic` defaults to `true` on internal ALBs and NLBs. It does not block traffic over peering, Transit Gateway, Direct Connect or VPN.
- [VPC Block Public Access](https://aws.amazon.com/blogs/networking-and-content-delivery/best-practices-for-securing-your-ipv6-infrastructure-on-aws-using-vpc-block-public-access/) blocks internet gateway and egress-only internet gateway traffic regardless of routes and SGs, in bidirectional or ingress-only mode.

### 6.4 Egress-only internet gateway

```bash
aws ec2 describe-egress-only-internet-gateways \
  --query 'EgressOnlyInternetGateways[].[EgressOnlyInternetGatewayId,Attachments[0].VpcId]' \
  --output table
```

- Egress-only blocks **inbound-initiated connections** only; it does not limit outbound destinations. Domain-level egress control needs [AWS Network Firewall](https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html) or a proxy.
- IPv6 addresses are not hidden behind NAT, so external logs record workload addresses.

### 6.5 VPC Flow Logs

When an ENI has several addresses, `dstaddr` in the default (version 2) format can differ from the original packet address. The current docs describe this for secondary IPv4 addresses; we did not confirm the secondary IPv6 behavior there. Keep original addresses with custom-format `pkt-srcaddr`/`pkt-dstaddr` ([Flow log records](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html), [limitations](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-limitations.html)). Flow Logs do not record traffic to Amazon DNS, DHCP, the default VPC router and some other destinations.

| Field | Why it matters for IPv6 |
|---|---|
| `type` | `IPv4` / `IPv6` / `EFA` |
| `pkt-srcaddr`, `pkt-dstaddr` | Original packet addresses (Pods, NAT) |
| `protocol` | `58` is ICMPv6 |
| `flow-direction` | `ingress` / `egress` relative to the interface |
| `traffic-path` | Egress path (IGW, peering and so on) |
| `action` | `ACCEPT` / `REJECT` |
| `tcp-flags` | Who initiated (SYN=2, SYN-ACK=18) |

```bash
# Example, not run
aws ec2 create-flow-logs --resource-type VPC --resource-ids vpc-EXAMPLE \
  --traffic-type ALL --log-destination-type cloud-watch-logs \
  --log-group-name /vpc/flowlogs/example --deliver-logs-permission-arn "$FLOW_LOG_ROLE_ARN" \
  --log-format '${version} ${interface-id} ${type} ${srcaddr} ${dstaddr} ${pkt-srcaddr} ${pkt-dstaddr} ${srcport} ${dstport} ${protocol} ${tcp-flags} ${flow-direction} ${traffic-path} ${action} ${start} ${end} ${log-status}'
```

The following record was composed for explanation and is not a real log: a TCP 22 SYN from an external address was rejected.

```text
5 eni-EXAMPLE IPv6 2001:db8:ffff::9 2001:db8:1234:1a01::15 2001:db8:ffff::9 2001:db8:1234:1a01::15 50122 22 6 2 ingress - REJECT 1798600000 1798600060 OK
```

### 6.6 Other gaps

- AWS WAF uses separate IPv4 and IPv6 IP sets; IP sets cannot contain `0.0.0.0/0` or `::/0`.
- An IAM `aws:SourceIp` condition listing only IPv4 ranges behaves differently for IPv6 requests.
- Confirm that SIEM detections, allow lists and on-premises firewalls parse and normalize IPv6 addresses.

## Review questions

[Part 2 quiz](../quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)

Previous: [Part 1](09-aws-ipv6-vpc-part1.md) · Next: [Part 3: Connectivity](09-aws-ipv6-vpc-part3.md)
