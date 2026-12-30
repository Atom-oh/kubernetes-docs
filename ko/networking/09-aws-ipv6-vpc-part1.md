# AWS IPv6와 VPC 연결 Part 1: IPv6 주소와 프로토콜

> **마지막 업데이트**: 2026년 12월 30일

IPv6를 AWS VPC에 적용하기 전에 알아야 하는 주소 체계와 link-local 동작을 정리합니다. 프로토콜 동작은 RFC, AWS 동작은 AWS 공식 문서를 근거로 합니다. 이 연재의 CLI 명령은 문법을 보여 주는 예시이며 **실행하지 않았습니다**. AWS resource도 만들지 않았습니다.

| Part | 다루는 내용 |
|---|---|
| **Part 1** | 주소 형식과 종류, prefix와 subnetting, ICMPv6, NDP, SLAAC, DHCPv6, PMTUD |
| [Part 2](09-aws-ipv6-vpc-part2.md) | VPC의 dual-stack·IPv6-only subnet, 주소 공급, routing, NAT64·DNS64, SG·NACL, 보안 점검 |
| [Part 3](09-aws-ipv6-vpc-part3.md) | Peering, Transit Gateway, Cloud WAN, VPN, Direct Connect, PrivateLink, ELB, Route 53 |
| [Part 4](09-aws-ipv6-vpc-part4.md) | EKS IPv6 cluster |

IPv6를 25개 protocol 중 하나로 짧게 본 설명은 [네트워크 기초 Part 1](../basics/06-network-fundamentals-part1.md)에 있습니다.

## 1. IPv6 주소 형식

IPv6 주소는 128 bit입니다. 16 bit씩 8묶음으로 나누어 16진수로 쓰고 `:`로 구분합니다. 표기 방법은 [RFC 4291](https://www.rfc-editor.org/rfc/rfc4291), 권장 표준형은 [RFC 5952](https://www.rfc-editor.org/rfc/rfc5952)가 정합니다.

| 규칙 | 예 |
|---|---|
| 원래 형태 | `2001:0db8:1234:1a01:0000:0000:0000:0015` |
| 각 묶음의 앞자리 0 생략 | `2001:db8:1234:1a01:0:0:0:15` |
| 연속된 0 묶음을 `::`로 한 번만 줄임 | `2001:db8:1234:1a01::15` |
| 16진수는 소문자 | `fe80::1` |
| 0 묶음이 하나뿐이면 `::`를 쓰지 않음 | `2001:db8:0:1:1:1:1:1` |
| `::` 후보가 여럿이면 가장 긴 구간, 길이가 같으면 첫 구간 | `2001:db8::1:0:0:1` |
| URL이나 port와 함께 쓸 때 대괄호 | `https://[2001:db8::15]:443/` |

같은 주소가 여러 문자열로 표현될 수 있습니다. 로그 검색이나 allow list 비교는 문자열이 아니라 주소 타입(예: Python `ipaddress`)으로 비교합니다.

```python
import ipaddress
a = ipaddress.ip_address("2001:0DB8:1234:1A01:0000:0000:0000:0015")
b = ipaddress.ip_address("2001:db8:1234:1a01::15")
print(a == b, a.compressed)   # True 2001:db8:1234:1a01::15
```

## 2. 주소 종류

IPv6에는 broadcast가 없습니다. 전달 방식은 **unicast**(한 interface), **multicast**(group에 속한 모든 interface), **anycast**(같은 주소를 가진 interface 중 가까운 하나)입니다. anycast는 별도 대역 없이 unicast 대역에서 할당합니다.

| 종류 | 대역 | 범위와 용도 |
|---|---|---|
| Global Unicast (GUA) | `2000::/3` (현재 IANA 할당 대역) | internet에서 routing할 수 있는 주소 |
| Unique Local (ULA) | `fc00::/7`, 실제 사용은 `fd00::/8` | 사설망 내부용. [RFC 4193](https://www.rfc-editor.org/rfc/rfc4193)은 40 bit Global ID를 무작위로 생성하도록 정함 |
| Link-local | `fe80::/10` | 같은 link에서만 유효. router가 전달하지 않음 |
| Multicast | `ff00::/8` | group 전달 |
| Loopback | `::1/128` | 자기 자신 |
| Unspecified | `::/128` | 주소가 아직 없음 |
| 문서용 | `2001:db8::/32`, `3fff::/20` | 예제 전용 ([RFC 3849](https://www.rfc-editor.org/rfc/rfc3849), [RFC 9637](https://www.rfc-editor.org/rfc/rfc9637)) |
| NAT64 well-known prefix | `64:ff9b::/96` | IPv4 주소를 IPv6 주소 안에 담음 ([RFC 6052](https://www.rfc-editor.org/rfc/rfc6052)) |
| IPv4-mapped | `::ffff:0:0/96` | dual-stack socket API에서 IPv4 peer를 표현 |

interface 하나는 보통 여러 주소를 가집니다. 최소한 link-local 주소가 있고, 여기에 GUA나 ULA, 가입한 multicast group이 더해집니다. link-local 주소는 모든 interface에서 `fe80::/64`를 쓰므로 `fe80::1%eth0`처럼 zone ID로 interface를 지정해야 합니다.

multicast 주소의 앞부분은 `ff`, flag 4 bit, scope 4 bit입니다. scope `2`는 link-local, `5`는 site-local, `e`는 global입니다.

| multicast 주소 | 대상 |
|---|---|
| `ff02::1` | link의 모든 node |
| `ff02::2` | link의 모든 router |
| `ff02::1:2` | DHCPv6 relay agent와 server |
| `ff02::1:ffXX:XXXX` | solicited-node: unicast 주소의 마지막 24 bit로 만드는 group |

## 3. Prefix와 subnetting

prefix는 `주소/길이`로 쓰며 길이는 network 부분의 bit 수입니다. 일반적인 LAN segment는 `/64`를 씁니다. SLAAC가 64 bit interface ID를 전제로 하는 link type이 많기 때문입니다. IPv4처럼 host 수를 세어 subnet 크기를 줄이지 않고, **몇 개의 subnet이 필요한지**를 기준으로 상위 prefix를 정합니다.

![128 bit 주소 2001:db8:1234:1a01::15를 VPC CIDR /56, subnet ID 8 bit, interface ID 64 bit로 나눈 그림. /56 하나에서 /64 subnet 256개가 나온다.](../.gitbook/assets/ko-networking-09-aws-ipv6-vpc-part1-0.svg)

상위 prefix가 `/N`이면 `/64` subnet은 `2^(64-N)`개입니다.

| 상위 prefix | `/64` 수 |
|---|---|
| `/60` | 16 |
| `/56` | 256 |
| `/52` | 4,096 |
| `/48` | 65,536 |
| `/44` | 1,048,576 |

`/56`인 `2001:db8:1234:1a00::/56`을 나누면 subnet은 `2001:db8:1234:1a00::/64`부터 `2001:db8:1234:1aff::/64`까지입니다. 4 bit 단위(nibble)로 나누면 16진수 한 자리가 그대로 계층이 됩니다. 예를 들어 `1a0x`를 public, `1a1x`를 private, `1a2x`를 data 용으로 정하면 route table과 firewall에서 `/60` 한 줄로 묶을 수 있습니다. reverse DNS(`ip6.arpa`)도 nibble 단위로 위임합니다.

IPv6에서는 subnet 주소를 전부 scan하기가 현실적으로 어렵지만, 이것을 접근 통제로 간주하면 안 됩니다. 주소는 DNS, 로그, 순차 할당으로 노출될 수 있습니다.

## 4. ICMPv6

ICMPv6([RFC 4443](https://www.rfc-editor.org/rfc/rfc4443))는 next header 값 58을 씁니다. 오류 보고뿐 아니라 주소 해석과 router 발견도 ICMPv6입니다. 따라서 IPv4에서처럼 "ICMP 전부 차단"을 적용하면 통신이 실패합니다.

| Type | 이름 | 용도 |
|---|---|---|
| 1 | Destination Unreachable | 도달 불가 |
| 2 | Packet Too Big | PMTUD |
| 3 | Time Exceeded | Hop Limit 초과 |
| 4 | Parameter Problem | header 오류 |
| 128 / 129 | Echo Request / Reply | 연결 확인 |
| 133 / 134 | Router Solicitation / Advertisement | router·prefix 발견 |
| 135 / 136 | Neighbor Solicitation / Advertisement | link-layer 주소 해석 |
| 137 | Redirect | 더 나은 next hop 알림 |

firewall 정책의 출발점은 [RFC 4890](https://www.rfc-editor.org/rfc/rfc4890)입니다. 경유(transit) 트래픽에서 type 1, type 2, type 3 code 0, type 4 code 1·2는 버리면 안 되는 목록이고, Echo Request/Reply도 같은 절에 있습니다. NDP(133–137)는 link 안에서만 쓰입니다.

## 5. NDP (Neighbor Discovery Protocol)

NDP([RFC 4861](https://www.rfc-editor.org/rfc/rfc4861))는 IPv4의 ARP, ICMP router discovery, redirect 역할을 ICMPv6 message로 처리합니다.

- **주소 해석**: 대상의 solicited-node multicast 주소로 Neighbor Solicitation(NS)을 보내고 Neighbor Advertisement(NA)로 MAC 주소를 받습니다.
- **router 발견**: host가 Router Solicitation(RS)을 보내면 router가 Router Advertisement(RA)로 default router와 on-link prefix, MTU를 알립니다.
- **DAD (Duplicate Address Detection)**: 주소를 쓰기 전에 NS를 보내 이미 사용 중인지 확인합니다.
- **NUD (Neighbor Unreachability Detection)**: neighbor가 아직 응답하는지 추적합니다.

NDP message는 Hop Limit 255로 보내고 수신자는 255가 아니면 버립니다. router를 지나온 packet은 값이 줄어들므로 link 밖에서 위조할 수 없습니다. 같은 link 안의 위조(가짜 RA 등)는 막지 못하므로 일반 LAN에서는 switch의 RA Guard 같은 기능이 필요합니다.

## 6. SLAAC와 DHCPv6

host가 주소와 설정을 얻는 방법은 RA의 flag로 정해집니다.

| 방법 | RA flag | 주소 | 추가 설정 |
|---|---|---|---|
| SLAAC ([RFC 4862](https://www.rfc-editor.org/rfc/rfc4862)) | prefix의 A=1 | host가 prefix와 interface ID를 조합 | DNS는 RA의 RDNSS option([RFC 8106](https://www.rfc-editor.org/rfc/rfc8106))으로 가능 |
| Stateless DHCPv6 | A=1, O=1 | SLAAC | DNS 등은 DHCPv6 |
| Stateful DHCPv6 ([RFC 9915](https://www.rfc-editor.org/rfc/rfc9915)) | M=1 | DHCPv6 server가 할당 | DHCPv6 |

SLAAC 순서는 link-local 주소 생성 → DAD → RS/RA → prefix로 global 주소 생성 → DAD입니다. interface ID를 MAC 주소에서 만들면 장치가 추적될 수 있어 운영 체제는 임시 주소나 무작위 ID를 쓰기도 합니다.

DHCPv6는 UDP를 사용하며 client port 546, server·relay port 547입니다. client는 `ff02::1:2`로 message를 보냅니다. DHCPv6에는 default router option이 없으므로 **default route는 RA에서 옵니다**.

VPC에서는 ENI에 배정된 IPv6 주소를 VPC의 DHCPv6가 instance에 전달합니다([IPv6 on AWS whitepaper](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf), 과거 참고용으로만 남은 문서). DHCP option set으로는 IPv6 DNS server를 지정할 수 있습니다([DHCP option sets](https://docs.aws.amazon.com/vpc/latest/userguide/DHCPOptionSet.html)). VPC에서 SLAAC로 주소를 직접 구성하는 방식을 지원한다는 AWS 문서는 확인하지 못했습니다. 주소는 ENI에 할당된 값이어야 하며, 임의로 만든 주소는 VPC의 anti-spoofing 검사를 통과하지 못합니다.

## 7. PMTUD

IPv6 router는 packet을 fragment하지 않습니다. 모든 link는 최소 1280 byte MTU를 지원해야 합니다([RFC 8200](https://www.rfc-editor.org/rfc/rfc8200)). 더 큰 packet을 보낼 때는 [RFC 8201](https://www.rfc-editor.org/rfc/rfc8201)의 PMTUD를 씁니다.

1. 송신자가 첫 link의 MTU 크기로 보냅니다.
2. 경로의 router가 다음 link로 보낼 수 없으면 packet을 버리고 ICMPv6 Packet Too Big(type 2)에 MTU를 담아 보냅니다.
3. 송신자가 그 크기 이하로 다시 보냅니다. fragment가 필요하면 송신 host만 Fragment header를 붙입니다.

type 2가 firewall에서 차단되면 작은 요청은 성공하고 큰 응답에서 연결이 멈추는 증상(black hole)이 생깁니다. ICMP에 의존하지 않는 PLPMTUD도 있습니다(TCP는 [RFC 4821](https://www.rfc-editor.org/rfc/rfc4821), datagram 전송은 [RFC 8899](https://www.rfc-editor.org/rfc/rfc8899)).

AWS 경로의 MTU는 구간마다 다릅니다. internet gateway와 VPN은 1500([EC2 MTU 문서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html)), Transit Gateway는 VPC·Direct Connect·Connect·peering attachment 사이에서 8500입니다. Transit Gateway가 Packet Too Big을 생성하는 것은 VPC와 Connect attachment로 들어오는 트래픽이며 VPN, Direct Connect, peering attachment에서는 PMTUD를 지원하지 않습니다([Transit Gateway quotas](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)).

## 8. Host에서 확인하는 명령

다음은 Linux 예시이며 실행하지 않았습니다.

```bash
ip -6 address show dev eth0      # scope global / link 주소 확인
ip -6 route show                 # default via fe80::... 확인
ip -6 neigh show                 # NDP neighbor cache
ping -6 -c 3 2001:db8:1234:1a01::1
tracepath -6 2001:db8:1234:1a01::15   # 경로 MTU 확인
sudo tcpdump -ni eth0 'icmp6'    # NDP, Packet Too Big 관찰
```

## 확인 문제

[Part 1 퀴즈](../quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)

다음: [Part 2: VPC의 IPv6](09-aws-ipv6-vpc-part2.md)
