# AWS IPv6 and VPC Connectivity Part 1: IPv6 Addressing and Protocols

> **Last Updated**: December 30, 2026

This page covers the address architecture and link-local behavior you need before applying IPv6 to an AWS VPC. Protocol behavior is based on RFCs and AWS behavior on official AWS documentation. The CLI commands in this series only illustrate syntax and **were not run**. No AWS resources were created.

| Part | Topics |
|---|---|
| **Part 1** | Address format and types, prefixes and subnetting, ICMPv6, NDP, SLAAC, DHCPv6, PMTUD |
| [Part 2](09-aws-ipv6-vpc-part2.md) | Dual-stack and IPv6-only subnets, address sources, routing, NAT64 and DNS64, security groups and NACLs, security checks |
| [Part 3](09-aws-ipv6-vpc-part3.md) | Peering, Transit Gateway, Cloud WAN, VPN, Direct Connect, PrivateLink, ELB, Route 53 |
| [Part 4](09-aws-ipv6-vpc-part4.md) | EKS IPv6 clusters |

A short treatment of IPv6 as one of 25 protocols is in [Network Fundamentals Part 1](../basics/06-network-fundamentals-part1.md).

## 1. IPv6 address format

An IPv6 address is 128 bits, written as eight groups of 16 bits in hexadecimal separated by `:`. [RFC 4291](https://www.rfc-editor.org/rfc/rfc4291) defines the notation and [RFC 5952](https://www.rfc-editor.org/rfc/rfc5952) the recommended canonical form.

| Rule | Example |
|---|---|
| Full form | `2001:0db8:1234:1a01:0000:0000:0000:0015` |
| Drop leading zeros in each group | `2001:db8:1234:1a01:0:0:0:15` |
| Replace one run of zero groups with `::`, only once | `2001:db8:1234:1a01::15` |
| Lowercase hex digits | `fe80::1` |
| Do not use `::` for a single zero group | `2001:db8:0:1:1:1:1:1` |
| With several candidates use the longest run, or the first if equal | `2001:db8::1:0:0:1` |
| Brackets with a URL or port | `https://[2001:db8::15]:443/` |

One address can be written as several strings. Compare addresses as address types (for example Python `ipaddress`), not strings, in log searches and allow lists.

```python
import ipaddress
a = ipaddress.ip_address("2001:0DB8:1234:1A01:0000:0000:0000:0015")
b = ipaddress.ip_address("2001:db8:1234:1a01::15")
print(a == b, a.compressed)   # True 2001:db8:1234:1a01::15
```

## 2. Address types

IPv6 has no broadcast. Delivery is **unicast** (one interface), **multicast** (every interface in a group) or **anycast** (the nearest of the interfaces sharing an address). Anycast has no range of its own; it is allocated from unicast space.

| Type | Range | Scope and use |
|---|---|---|
| Global Unicast (GUA) | `2000::/3` (current IANA allocation) | Routable on the internet |
| Unique Local (ULA) | `fc00::/7`, in practice `fd00::/8` | Private networks. [RFC 4193](https://www.rfc-editor.org/rfc/rfc4193) requires a random 40-bit Global ID |
| Link-local | `fe80::/10` | Valid on one link only; routers do not forward it |
| Multicast | `ff00::/8` | Group delivery |
| Loopback | `::1/128` | The host itself |
| Unspecified | `::/128` | No address yet |
| Documentation | `2001:db8::/32`, `3fff::/20` | Examples only ([RFC 3849](https://www.rfc-editor.org/rfc/rfc3849), [RFC 9637](https://www.rfc-editor.org/rfc/rfc9637)) |
| NAT64 well-known prefix | `64:ff9b::/96` | Embeds an IPv4 address in IPv6 ([RFC 6052](https://www.rfc-editor.org/rfc/rfc6052)) |
| IPv4-mapped | `::ffff:0:0/96` | Represents an IPv4 peer in a dual-stack socket API |

An interface usually has several addresses: at least a link-local address, plus GUA or ULA addresses and the multicast groups it joined. Every interface uses `fe80::/64` for link-local, so you select the interface with a zone ID such as `fe80::1%eth0`.

A multicast address starts with `ff`, then 4 flag bits and 4 scope bits. Scope `2` is link-local, `5` site-local and `e` global.

| Multicast address | Targets |
|---|---|
| `ff02::1` | All nodes on the link |
| `ff02::2` | All routers on the link |
| `ff02::1:2` | DHCPv6 relay agents and servers |
| `ff02::1:ffXX:XXXX` | Solicited-node: a group built from the last 24 bits of a unicast address |

## 3. Prefixes and subnetting

A prefix is written `address/length`, where the length is the number of network bits. A LAN segment normally uses `/64`, because SLAAC on many link types assumes a 64-bit interface ID. You do not shrink subnets by counting hosts as with IPv4; you choose the parent prefix by **how many subnets you need**.

![The 128-bit address 2001:db8:1234:1a01::15 split into a /56 VPC CIDR, an 8-bit subnet ID and a 64-bit interface ID. One /56 yields 256 /64 subnets.](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part1-0.svg)

A parent `/N` contains `2^(64-N)` `/64` subnets.

| Parent prefix | `/64` subnets |
|---|---|
| `/60` | 16 |
| `/56` | 256 |
| `/52` | 4,096 |
| `/48` | 65,536 |
| `/44` | 1,048,576 |

Splitting `2001:db8:1234:1a00::/56` gives `2001:db8:1234:1a00::/64` through `2001:db8:1234:1aff::/64`. Splitting on 4-bit (nibble) boundaries makes one hex digit a level of hierarchy. If `1a0x` is public, `1a1x` private and `1a2x` data, route tables and firewalls can match each tier with one `/60`. Reverse DNS (`ip6.arpa`) is also delegated per nibble.

Scanning a whole IPv6 subnet is impractical, but that is not an access control: addresses leak through DNS, logs and sequential assignment.

## 4. ICMPv6

ICMPv6 ([RFC 4443](https://www.rfc-editor.org/rfc/rfc4443)) uses next header value 58. It carries not only errors but also address resolution and router discovery, so an IPv4-style "block all ICMP" rule breaks communication itself.

| Type | Name | Use |
|---|---|---|
| 1 | Destination Unreachable | Unreachable destination |
| 2 | Packet Too Big | PMTUD |
| 3 | Time Exceeded | Hop Limit reached |
| 4 | Parameter Problem | Header error |
| 128 / 129 | Echo Request / Reply | Reachability test |
| 133 / 134 | Router Solicitation / Advertisement | Router and prefix discovery |
| 135 / 136 | Neighbor Solicitation / Advertisement | Link-layer address resolution |
| 137 | Redirect | Better next hop |

Start firewall policy from [RFC 4890](https://www.rfc-editor.org/rfc/rfc4890). For transit traffic, type 1, type 2, type 3 code 0 and type 4 codes 1 and 2 must not be dropped; Echo Request/Reply are listed in the same section. NDP (133–137) is used only on a link.

## 5. NDP (Neighbor Discovery Protocol)

NDP ([RFC 4861](https://www.rfc-editor.org/rfc/rfc4861)) performs the roles of IPv4 ARP, ICMP router discovery and redirect with ICMPv6 messages.

- **Address resolution**: a Neighbor Solicitation (NS) goes to the target's solicited-node multicast address and a Neighbor Advertisement (NA) returns the MAC address.
- **Router discovery**: a host sends a Router Solicitation (RS) and the router's Router Advertisement (RA) announces the default router, on-link prefixes and MTU.
- **DAD (Duplicate Address Detection)**: an NS checks whether an address is already in use before it is used.
- **NUD (Neighbor Unreachability Detection)**: tracks whether a neighbor still answers.

NDP messages are sent with Hop Limit 255 and receivers discard anything else. A packet that crossed a router has a lower value, so these messages cannot be forged from off the link. Forgery on the same link (a rogue RA, for example) is not prevented; physical LANs need features such as switch RA Guard.

## 6. SLAAC and DHCPv6

RA flags decide how a host gets addresses and settings.

| Method | RA flags | Address | Other settings |
|---|---|---|---|
| SLAAC ([RFC 4862](https://www.rfc-editor.org/rfc/rfc4862)) | Prefix A=1 | Host combines prefix and interface ID | DNS possible through the RA RDNSS option ([RFC 8106](https://www.rfc-editor.org/rfc/rfc8106)) |
| Stateless DHCPv6 | A=1, O=1 | SLAAC | DNS and others from DHCPv6 |
| Stateful DHCPv6 ([RFC 9915](https://www.rfc-editor.org/rfc/rfc9915)) | M=1 | Assigned by the DHCPv6 server | DHCPv6 |

SLAAC runs: create the link-local address, DAD, RS/RA, form the global address from the prefix, DAD again. An interface ID derived from the MAC address can track a device, so operating systems also use temporary or random IDs.

DHCPv6 runs over UDP: clients use port 546, servers and relays port 547, and clients send to `ff02::1:2`. DHCPv6 has no default router option, so **the default route comes from the RA**.

In a VPC, DHCPv6 delivers to the instance the IPv6 address assigned to its ENI ([IPv6 on AWS whitepaper](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf), kept for historical reference only). A DHCP option set can specify IPv6 DNS servers ([DHCP option sets](https://docs.aws.amazon.com/vpc/latest/userguide/DHCPOptionSet.html)). We found no AWS document stating that a VPC supports SLAAC for configuring addresses. The address must be one assigned to the ENI; a self-generated address does not pass the VPC anti-spoofing check.

## 7. PMTUD

IPv6 routers do not fragment. Every link must support an MTU of at least 1280 bytes ([RFC 8200](https://www.rfc-editor.org/rfc/rfc8200)). For larger packets, use PMTUD from [RFC 8201](https://www.rfc-editor.org/rfc/rfc8201).

1. The sender starts with the MTU of the first link.
2. A router that cannot forward the packet drops it and returns ICMPv6 Packet Too Big (type 2) with the MTU.
3. The sender resends at or below that size. If fragmentation is needed, only the sending host adds a Fragment header.

If a firewall blocks type 2, small requests succeed while large responses stall (a black hole). PLPMTUD does not depend on ICMP ([RFC 4821](https://www.rfc-editor.org/rfc/rfc4821) for TCP, [RFC 8899](https://www.rfc-editor.org/rfc/rfc8899) for datagram transports).

MTU differs along AWS paths: 1500 over internet gateways and VPN ([EC2 MTU](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html)), and 8500 over Transit Gateway between VPC, Direct Connect, Connect and peering attachments. Transit Gateway generates Packet Too Big for traffic entering VPC and Connect attachments; it does not support PMTUD on VPN, Direct Connect or peering attachments ([Transit Gateway quotas](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)).

## 8. Host commands

Linux examples, not run.

```bash
ip -6 address show dev eth0      # scope global / link addresses
ip -6 route show                 # default via fe80::...
ip -6 neigh show                 # NDP neighbor cache
ping -6 -c 3 2001:db8:1234:1a01::1
tracepath -6 2001:db8:1234:1a01::15   # path MTU
sudo tcpdump -ni eth0 'icmp6'    # watch NDP and Packet Too Big
```

## Review questions

[Part 1 quiz](../quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)

Next: [Part 2: IPv6 in a VPC](09-aws-ipv6-vpc-part2.md)
