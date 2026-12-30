# AWS IPv6와 VPC 연결 Part 3: VPC 간·hybrid·서비스 연결

> **마지막 업데이트**: 2026년 12월 30일

VPC 간 연결, on-premises 연결, private endpoint, load balancer, DNS에서 IPv6 지원 여부와 제약을 정리합니다. 각 서비스의 IPv4 기준 설계는 반복하지 않습니다. [Cross-Org VPC 연결](05-cross-org-vpc-connectivity.md)과 [WAN과 하이브리드 연결 설계](expert/07-wan-hybrid-connectivity.md)를 함께 보세요. 지원 범위는 바뀔 수 있으므로 [IPv6 지원 서비스 목록](https://docs.aws.amazon.com/vpc/latest/userguide/aws-ipv6-support.html)과 링크한 문서를 확인합니다. CLI 명령은 **실행하지 않은 예시**입니다.

![가운데 dual-stack VPC에서 다른 VPC(peering, Transit Gateway, Cloud WAN), on-premises(VPN, Direct Connect), 서비스(VPC endpoint, PrivateLink), client(ELB, Route 53)로 연결하는 IPv6 경로.](../.gitbook/assets/ko-networking-09-aws-ipv6-vpc-part3-0.svg)

## 1. 요약

| 연결 | IPv6 | 핵심 제약 |
|---|---|---|
| VPC peering | 지원(같은 Region, inter-Region) | 양쪽 route 추가. CIDR이 겹치면 불가 |
| Transit Gateway | 지원 | VPC attachment의 IPv6 support 기본 `disable` |
| Cloud WAN | 지원 | VPC attachment의 `Ipv6Support` option |
| Site-to-Site VPN | 지원 | Transit Gateway·Cloud WAN만. virtual private gateway는 불가 |
| Direct Connect | 지원 | VIF에 IPv6 BGP session 추가. peer 주소는 AWS가 할당 |
| Interface endpoint | 서비스가 지원할 때 | endpoint IP address type 선택 |
| Gateway endpoint (S3, DynamoDB) | 지원 | IP address type이 `ipv6`·`dualstack`일 때 IPv6 prefix list 사용 |
| ALB / NLB / GWLB | dual-stack | Classic Load Balancer는 VPC에서 IPv6 불가 |
| Route 53 | AAAA, PTR, alias, health check | 이름 해석과 reachability는 별개 |

## 2. VPC peering

같은 peering connection으로 IPv4와 IPv6를 모두 보낼 수 있습니다. 양쪽 VPC에 IPv6 CIDR을 연결하고 상대 IPv6 CIDR의 route를 peering connection으로 추가합니다. IPv6 route만 추가하면 IPv6만 통하게 됩니다.

- 겹치는 IPv4 또는 IPv6 CIDR이 있으면 peering을 만들 수 없습니다. **IPv6만 쓰려 해도 IPv4 CIDR이 겹치면 불가**합니다.
- transitive peering은 지원하지 않습니다.
- peer VPC의 Amazon DNS server에는 질의할 수 없습니다.

([VPC peering 제한](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-basics.html))

## 3. Transit Gateway

[VPC attachment의 IPv6 support](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html)는 기본이 `disable`입니다. 켜면 attachment subnet의 transit gateway ENI에 IPv6 주소가 할당되고, route propagation을 설정한 경우 VPC의 IPv6 CIDR이 transit gateway route table에 전파됩니다.

이 설정은 **packet filter가 아닙니다**. 끈 상태에서도 static IPv6 route를 만들 수 있고, VPC route table이 IPv6를 transit gateway로 보내면 트래픽이 들어갈 수 있습니다. 차단은 route, NACL, SG로 합니다.

```bash
# 실행하지 않은 예시
aws ec2 modify-transit-gateway-vpc-attachment \
  --transit-gateway-attachment-id tgw-attach-EXAMPLE --options Ipv6Support=enable
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 2001:db8:2000::/56 --transit-gateway-id tgw-EXAMPLE
```

- attachment subnet에 IPv6 CIDR이 있어야 합니다. IPv6-only subnet으로는 attachment를 만들 수 없습니다([VPC attachments](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html)).
- 기존 attachment에 IPv6를 뒤늦게 추가했다면 IPv6 support 설정과 함께 transit gateway ENI에 IPv6 주소가 실제로 할당됐는지 확인합니다. 모든 경우에 자동 할당되는지는 확인하지 못했습니다.
- transit gateway peering은 IPv6 routing을 지원하며 peering 구간의 route는 static입니다.
- Transit Gateway가 Packet Too Big을 생성하는 것은 VPC와 Connect attachment로 들어오는 트래픽입니다. VPN, Direct Connect, peering attachment에서는 PMTUD를 지원하지 않습니다([quotas](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html)).

## 4. AWS Cloud WAN

Cloud WAN은 IPv4와 IPv6를 지원합니다. IPv6-only subnet만으로는 VPC attachment를 만들 수 없습니다([VPC attachment](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-vpc-attachment.html)). VPC attachment를 만들 때 [`Ipv6Support` option](https://docs.aws.amazon.com/networkmanager/latest/APIReference/API_CreateVpcAttachment.html)을 지정하고, segment와 VPC route table의 IPv6 route를 확인합니다. Connect attachment의 inside CIDR 같은 세부 설정은 [Cloud WAN 문서](https://docs.aws.amazon.com/network-manager/latest/cloudwan/cloudwan-create-policy-version.html)를 봅니다. option을 생략했을 때의 기본값은 이 글에서 확인하지 못했습니다.

```bash
# 실행하지 않은 예시 ($변수는 사용자가 지정)
aws networkmanager create-vpc-attachment --core-network-id core-network-EXAMPLE \
  --vpc-arn "$VPC_ARN" --subnet-arns "$SUBNET_ARN_A" "$SUBNET_ARN_C" \
  --options Ipv6Support=true
```

## 5. Site-to-Site VPN

VPN에서는 tunnel 바깥 주소(outer)와 tunnel 안 packet(inner)의 IP version을 따로 정합니다([IPv4 and IPv6 traffic](https://docs.aws.amazon.com/vpn/latest/s2svpn/ipv4-ipv6.html)).

| Outer / Inner | Virtual private gateway | Transit Gateway, Cloud WAN |
|---|---|---|
| IPv4 / IPv4 | 지원 | 지원 |
| IPv4 / IPv6 | 불가 | 지원 |
| IPv6 / IPv6 | 불가 | 지원 |
| IPv6 / IPv4 | 불가 | 지원 |

- VPN connection 하나는 inner IPv4와 IPv6를 **동시에 나를 수 없습니다**. 둘 다 필요하면 connection을 두 개 만듭니다.
- 기존 connection은 IPv6로 바꿀 수 없습니다. 새로 만듭니다.
- IPv6 outer를 쓰면 customer gateway도 두 tunnel에 IPv6 주소가 있어야 합니다. private IP VPN은 IPv6 outer를 지원하지 않습니다.
- Site-to-Site VPN은 PMTUD를 지원하지 않습니다([제한 사항](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPC_VPN.html)). MSS clamping 등으로 MTU를 맞춥니다.
- [VPN FAQ](https://aws.amazon.com/vpn/faqs/)에는 tunnel endpoint가 IPv4만이라는 이전 설명이 남아 있습니다. 위 표는 User Guide 기준입니다.

## 6. Direct Connect

virtual interface는 IPv4 BGP session 하나와 IPv6 BGP session 하나를 가질 수 있습니다. IPv6 peer 주소는 지정할 수 없고 AWS가 `/125`를 할당합니다. multi-protocol BGP는 지원하지 않으므로 address family별로 session을 둡니다([BGP peer 추가](https://docs.aws.amazon.com/directconnect/latest/UserGuide/add-peer-to-vif.html)).

```bash
# 실행하지 않은 예시: IPv6 peer는 주소를 지정하지 않는다
aws directconnect create-bgp-peer --virtual-interface-id dxvif-EXAMPLE \
  --new-bgp-peer asn=65010,addressFamily=ipv6
```

광고 prefix 수 quota와 VIF 종류별 설계는 [WAN 장](expert/07-wan-hybrid-connectivity.md)을 참고합니다. IPv4 경로만 이중화하고 IPv6 BGP session을 한쪽에만 만드는 실수를 점검하세요.

## 7. VPC endpoint와 PrivateLink

[Interface endpoint](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html)의 IP address type은 서비스 지원과 subnet에 맞아야 합니다.

| IP address type | 선택 가능한 subnet |
|---|---|
| `ipv4` | 모든 subnet에 IPv4가 있을 때 |
| `ipv6` | 모든 subnet이 IPv6-only일 때 |
| `dualstack` | 모든 subnet이 IPv4와 IPv6를 가질 때 |

- 서비스가 public endpoint에서 IPv6를 지원하지 않아도 PrivateLink endpoint에서는 지원할 수 있습니다. 반대도 있으므로 서비스별로 확인합니다.
- endpoint ENI의 IPv6 주소는 internet에서 도달할 수 없습니다(`denyAllIgwTraffic`).
- DNS record IP type이 어떤 record(A, AAAA)를 반환할지 정합니다.
- [Gateway endpoint](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-endpoints.html)는 IP address type에 따라 prefix list route를 추가합니다. IPv6 route는 `ipv6`(선택한 subnet이 모두 IPv6-only) 또는 `dualstack`(모두 IPv4와 IPv6 보유)일 때 추가됩니다. IPv6 record를 받으려면 `s3.dualstack.<region>.amazonaws.com` 같은 dual-stack endpoint를 쓰거나 DNS record IP type을 설정합니다. IPv4 endpoint용 gateway endpoint만 만들고 AAAA 주소로 접속하면 endpoint를 거치지 않습니다. DynamoDB는 DNS record IP type을 바꿀 수 없습니다.
- endpoint **service를 제공**하는 쪽이 IPv6 요청을 받으려면 NLB가 dualstack이어야 합니다. target은 IPv4여도 됩니다([endpoint service 설정](https://docs.aws.amazon.com/vpc/latest/privatelink/configure-endpoint-service.html)).

## 8. Elastic Load Balancing

client와 load balancer 사이(load balancer IP address type)와 load balancer와 target 사이(target group IP address type)를 따로 정합니다([ELB 동작](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html)).

| Load balancer | `ipv4` | `dualstack` | `dualstack-without-public-ipv4` |
|---|---|---|---|
| ALB | 지원 | 지원 | 지원 (internal scheme 불가) |
| NLB | 지원 | 지원 | 불가 |
| GWLB | 지원 | 지원 | 불가 |
| Classic | 지원 | VPC에서는 불가 | 불가 |

- `ipv6` target group은 dualstack load balancer에서만 쓸 수 있고 IPv6 주소 target을 등록합니다. IPv4 target group을 그대로 두면 backend를 바꾸지 않고 client 쪽에 IPv6를 제공할 수 있습니다. 단, dualstack load balancer의 UDP listener에는 IPv4 target group을 쓸 수 없고([NLB target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-target-groups.html)), NLB에서 IPv6 client를 IPv4 target에 전달하면 target은 client 주소가 아니라 NLB의 private IP를 봅니다([attributes](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html)).
- dualstack NLB에 UDP listener를 두려면 IPv6 source NAT prefix 설정이 필요합니다([Create NLB](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/create-network-load-balancer.html)).
- load balancer security group에 IPv6 inbound rule이 없으면 IPv6 client만 실패합니다. internal load balancer에는 VPC나 on-premises의 IPv6 prefix를 source로 씁니다.
- internal dualstack load balancer는 internet gateway를 통한 접근이 차단됩니다. peering, Transit Gateway, Direct Connect, VPN 경로는 막지 않습니다.
- client의 주소가 `X-Forwarded-For`에 IPv6로 들어오므로 application의 IP 파싱과 rate limit key를 확인합니다.

```bash
# 실행하지 않은 예시: internal ALB를 dualstack으로 변경
aws elbv2 set-ip-address-type --load-balancer-arn "$INTERNAL_ALB_ARN" \
  --ip-address-type dualstack
```

## 9. Route 53

- IPv4와 IPv6를 모두 제공하는 대상은 `A`와 `AAAA` record가 둘 다 필요합니다. ELB에는 alias `A`와 alias `AAAA`를 각각 만듭니다.
- reverse DNS는 `ip6.arpa`에서 nibble 단위로 `PTR`을 만듭니다. health check는 IP 주소로 지정하면 IPv6 endpoint를 검사할 수 있고, domain name으로 지정하면 IPv4만 씁니다([Route 53 FAQ](https://aws.amazon.com/route53/faqs/)).
- [Route 53 Resolver endpoint](https://aws.amazon.com/blogs/networking-and-content-delivery/introducing-dual-stack-and-ipv6-only-support-for-amazon-route-53-resolver-endpoints/)는 dual-stack과 IPv6-only를 지원합니다. on-premises가 IPv6-only라면 inbound·outbound endpoint의 IP version과 방화벽을 확인합니다.
- DNS64는 [Part 2](09-aws-ipv6-vpc-part2.md)의 subnet 속성입니다. AAAA가 반환된다고 그 경로가 열려 있다는 뜻은 아닙니다. client가 AAAA를 우선하면 IPv6 route나 SG 누락이 IPv4 환경에서 없던 지연·실패로 나타납니다.

## 확인 문제

[Part 3 퀴즈](../quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)

이전: [Part 2](09-aws-ipv6-vpc-part2.md) · 다음: [Part 4: EKS IPv6](09-aws-ipv6-vpc-part4.md)
