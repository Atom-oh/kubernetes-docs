# AWS IPv6 and VPC Connectivity Part 3: VPC, Hybrid and Service Connectivity

> **Last Updated**: December 30, 2026

This page records IPv6 support and constraints for VPC-to-VPC and on-premises connectivity, private endpoints, load balancers and DNS. It does not repeat IPv4 design; see [Cross-Org VPC Connectivity](05-cross-org-vpc-connectivity.md) and [WAN and Hybrid Connectivity Design](expert/07-wan-hybrid-connectivity.md). Support changes, so check the [IPv6 support list](https://docs.aws.amazon.com/vpc/latest/userguide/aws-ipv6-support.html) and the linked documents. CLI commands are **examples that were not run**.

![IPv6 paths from a dual-stack VPC to other VPCs (peering, Transit Gateway, Cloud WAN), on premises (VPN, Direct Connect), services (VPC endpoint, PrivateLink) and clients (ELB, Route 53).](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part3-0.svg)

## 1. Summary

| Connection | IPv6 | Key constraint |
|---|---|---|
| VPC peering | Supported (same and inter-Region) | Routes on both sides; no overlapping CIDRs |
| Transit Gateway | Supported | VPC attachment IPv6 support defaults to `disable` |
| Cloud WAN | Supported | `Ipv6Support` option on VPC attachments |
| Site-to-Site VPN | Supported | Transit Gateway and Cloud WAN only, not virtual private gateway |
| Direct Connect | Supported | Add an IPv6 BGP session on the VIF; AWS assigns peer addresses |
| Interface endpoint | If the service supports it | Choose the endpoint IP address type |
| Gateway endpoint (S3, DynamoDB) | Supported | IPv6 prefix list only with IP address type `ipv6` or `dualstack` |
| ALB / NLB / GWLB | Dual stack | Classic Load Balancer has no IPv6 in a VPC |
| Route 53 | AAAA, PTR, alias, health checks | Resolution and reachability are separate |

## 2. VPC peering

One peering connection carries both IPv4 and IPv6. Associate IPv6 CIDRs with both VPCs and add routes for the peer IPv6 CIDR to the peering connection. Adding only IPv6 routes gives IPv6-only connectivity.

- Overlapping IPv4 or IPv6 CIDRs prevent a peering connection. **Overlapping IPv4 CIDRs prevent it even if you only want IPv6.**
- Transitive peering is not supported.
- You cannot query the Amazon DNS server in the peer VPC.

([VPC peering limitations](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-basics.html))

## 3. Transit Gateway

[IPv6 support on a VPC attachment](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html) defaults to `disable`. When enabled, the transit gateway ENI in the attachment subnet gets an IPv6 address and, with route propagation configured, the VPC IPv6 CIDRs propagate to the transit gateway route table.

The setting is **not a packet filter**. While disabled you can still create static IPv6 routes, and traffic can enter if the VPC route table sends IPv6 to the transit gateway. Block with routes, NACLs and SGs.

```bash
# Example, not run
aws ec2 modify-transit-gateway-vpc-attachment \
  --transit-gateway-attachment-id tgw-attach-EXAMPLE --options Ipv6Support=enable
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 2001:db8:2000::/56 --transit-gateway-id tgw-EXAMPLE
```

- Attachment subnets need IPv6 CIDRs, and you cannot create an attachment with IPv6-only subnets ([VPC attachments](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html)).
- After adding IPv6 to an existing attachment, check both the IPv6 support setting and that the transit gateway ENI actually has an IPv6 address. We did not confirm that it is always assigned automatically.
- Transit gateway peering supports IPv6 routing, with static routes across the peering.
- Transit Gateway generates Packet Too Big for traffic entering VPC and Connect attachments. It does not support PMTUD on VPN, Direct Connect or peering attachments ([quotas](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)).

## 4. AWS Cloud WAN

Cloud WAN supports IPv4 and IPv6. A VPC attachment cannot use only IPv6 subnets ([VPC attachment](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-vpc-attachment.html)). Set the [`Ipv6Support` option](https://docs.aws.amazon.com/networkmanager/latest/APIReference/API_CreateVpcAttachment.html) when creating a VPC attachment and check IPv6 routes in segments and VPC route tables. For details such as Connect attachment inside CIDRs, see the [Cloud WAN documentation](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-create-policy-version.html). We did not confirm the default when the option is omitted.

```bash
# Example, not run (you supply the variables)
aws networkmanager create-vpc-attachment --core-network-id core-network-EXAMPLE \
  --vpc-arn "$VPC_ARN" --subnet-arns "$SUBNET_ARN_A" "$SUBNET_ARN_C" \
  --options Ipv6Support=true
```

## 5. Site-to-Site VPN

A VPN chooses the IP version of the tunnel outer addresses and of the inner packets separately ([IPv4 and IPv6 traffic](https://docs.aws.amazon.com/vpn/latest/s2svpn/ipv4-ipv6.html)).

| Outer / Inner | Virtual private gateway | Transit Gateway, Cloud WAN |
|---|---|---|
| IPv4 / IPv4 | Yes | Yes |
| IPv4 / IPv6 | No | Yes |
| IPv6 / IPv6 | No | Yes |
| IPv6 / IPv4 | No | Yes |

- One VPN connection **cannot carry** inner IPv4 and IPv6 at the same time. Create two connections if you need both.
- You cannot change an existing connection to IPv6; create a new one.
- With IPv6 outer addresses the customer gateway needs IPv6 on both tunnels. Private IP VPN does not support IPv6 outer addresses.
- Site-to-Site VPN does not support PMTUD ([limitations](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPC_VPN.html)); handle MTU with MSS clamping or similar.
- The [VPN FAQ](https://aws.amazon.com/vpn/faqs/) still carries an older statement that tunnel endpoints are IPv4 only. The table follows the User Guide.

## 6. Direct Connect

A virtual interface can have one IPv4 and one IPv6 BGP session. You cannot specify IPv6 peer addresses; AWS allocates a `/125`. Multiprotocol BGP is not supported, so each address family has its own session ([add a BGP peer](https://docs.aws.amazon.com/directconnect/latest/UserGuide/add-peer-to-vif.html)).

```bash
# Example, not run: no addresses are given for an IPv6 peer
aws directconnect create-bgp-peer --virtual-interface-id dxvif-EXAMPLE \
  --new-bgp-peer asn=65010,addressFamily=ipv6
```

For prefix quotas and VIF design see the [WAN chapter](expert/07-wan-hybrid-connectivity.md). Check for the mistake of making IPv4 redundant while creating the IPv6 BGP session on only one path.

## 7. VPC endpoints and PrivateLink

The [interface endpoint](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html) IP address type must match service support and subnets.

| IP address type | Allowed when |
|---|---|
| `ipv4` | All selected subnets have IPv4 |
| `ipv6` | All selected subnets are IPv6 only |
| `dualstack` | All selected subnets have IPv4 and IPv6 |

- A service may support IPv6 on its PrivateLink endpoint but not on its public endpoint, or the reverse. Check per service.
- The IPv6 address of an endpoint ENI is unreachable from the internet (`denyAllIgwTraffic`).
- The DNS record IP type decides whether A, AAAA or both are returned.
- A [gateway endpoint](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html) adds prefix list routes according to its IP address type. The IPv6 route is added with `ipv6` (all selected subnets IPv6 only) or `dualstack` (all have IPv4 and IPv6). To get IPv6 records, use a dual-stack endpoint such as `s3.dualstack.<region>.amazonaws.com` or set the DNS record IP type. With an IPv4-only gateway endpoint, traffic to AAAA addresses does not use it. DynamoDB's DNS record IP type cannot be changed.
- For an endpoint **service you provide** to accept IPv6, its NLB must be dualstack; targets can stay IPv4 ([configure an endpoint service](https://docs.aws.amazon.com/vpc/latest/privatelink/configure-endpoint-service.html)).

## 8. Elastic Load Balancing

Client-to-load-balancer (load balancer IP address type) and load-balancer-to-target (target group IP address type) are chosen separately ([how ELB works](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)).

| Load balancer | `ipv4` | `dualstack` | `dualstack-without-public-ipv4` |
|---|---|---|---|
| ALB | Yes | Yes | Yes (not with internal scheme) |
| NLB | Yes | Yes | No |
| GWLB | Yes | Yes | No |
| Classic | Yes | No in a VPC | No |

- An `ipv6` target group requires a dualstack load balancer and IPv6 targets. Keeping an IPv4 target group gives clients IPv6 without changing backends. However, a UDP listener on a dualstack load balancer cannot use an IPv4 target group ([NLB target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-target-groups.html)), and when an NLB forwards an IPv6 client to an IPv4 target, the target sees the NLB private IP, not the client address ([attributes](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html)).
- A dualstack NLB needs the IPv6 source NAT prefix setting to have a UDP listener ([Create NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/create-network-load-balancer.html)).
- Without IPv6 inbound rules in the load balancer security group, only IPv6 clients fail. For internal load balancers, use VPC or on-premises IPv6 prefixes as sources.
- Internet gateway access to internal dualstack load balancers is blocked; peering, Transit Gateway, Direct Connect and VPN paths are not.
- Client addresses appear as IPv6 in `X-Forwarded-For`, so check IP parsing and rate-limit keys in the application.

```bash
# Example, not run: make an internal ALB dualstack
aws elbv2 set-ip-address-type --load-balancer-arn "$INTERNAL_ALB_ARN" \
  --ip-address-type dualstack
```

## 9. Route 53

- A target serving IPv4 and IPv6 needs both `A` and `AAAA` records. For ELB create both an alias `A` and an alias `AAAA`.
- Create reverse `PTR` records per nibble under `ip6.arpa`. Health checks can test IPv6 endpoints specified by IP address; checks specified by domain name use IPv4 only ([Route 53 FAQ](https://aws.amazon.com/route53/faqs/)).
- [Route 53 Resolver endpoints](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-dual-stack-and-ipv6-only-support-for-amazon-route-53-resolver-endpoints/) support dual stack and IPv6 only. For an IPv6-only on-premises network, check endpoint IP versions and firewalls.
- DNS64 is the subnet setting in [Part 2](09-aws-ipv6-vpc-part2.md). Returning an AAAA record does not mean the path is open: if clients prefer AAAA, a missing IPv6 route or SG rule appears as delay or failure that IPv4 did not have.

## Review questions

[Part 3 quiz](../quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)

Previous: [Part 2](09-aws-ipv6-vpc-part2.md) · Next: [Part 4: EKS IPv6](09-aws-ipv6-vpc-part4.md)
