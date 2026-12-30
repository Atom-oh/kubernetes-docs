# AWS IPv6와 VPC 연결 Part 2: VPC의 IPv6

> **마지막 업데이트**: 2026년 12월 30일

VPC에 IPv6를 넣을 때의 subnet 유형, 주소 공급, routing, IPv4 전용 대상과의 통신, 접근 통제를 다룹니다. 마지막 절은 보안 담당자용 점검 항목입니다. 주소·프로토콜 기초는 [Part 1](09-aws-ipv6-vpc-part1.md)에 있습니다. CLI 명령은 **실행하지 않은 예시**입니다.

## 1. Subnet 유형

VPC에는 IPv4 CIDR이 반드시 있어야 하며 VPC 수준에서 IPv4를 끌 수 없습니다. IPv6는 추가로 연결합니다. 그 VPC 안에서 subnet은 세 유형 중 하나입니다.

| 유형 | 주소 | 전제 |
|---|---|---|
| IPv4-only | IPv4 | 기존 방식 |
| Dual-stack | IPv4 + IPv6 | 두 protocol은 서로 독립. route, SG, NACL을 각각 설정 |
| IPv6-only | IPv6 | EC2는 Nitro 기반 instance만. OS·AMI가 VPC IPv4 주소 없이 동작해야 함 |

CIDR 크기 규칙은 다음과 같습니다([VPC CIDR blocks](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-cidr-blocks.html), [Subnet CIDR blocks](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)).

- VPC: IPv6 CIDR을 최대 5개까지 연결할 수 있고 크기는 `/44`–`/60`(4 bit 단위)입니다.
- Subnet: `/44`–`/64`(4 bit 단위)입니다.
- subnet CIDR의 **처음 4개와 마지막 1개** 주소는 사용할 수 없습니다. `<subnet prefix>::1`(예: `2001:db8:1234:1a00::1`)은 VPC router입니다. VPC router는 EUI-64로 만든 link-local 주소와 `fe80:ec2::1`로도 접근할 수 있습니다.

IPv6-only subnet의 instance에도 IPv4 link-local 주소(`169.254.0.0/16`)가 배정되어 VPC 내부 service의 IPv4 link-local endpoint를 그대로 쓸 수 있습니다([Subnets](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html)). Nitro instance는 아래 ULA endpoint도 쓸 수 있습니다.

| 서비스 | IPv6 주소 | 비고 |
|---|---|---|
| Instance Metadata Service | `fd00:ec2::254` | instance에서 IMDS IPv6 endpoint를 켜야 함(실행 중인 instance는 `--http-protocol-ipv6 enabled`, 시작 시에는 `HttpProtocolIpv6=enabled`) ([신규 instance](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html), [기존 instance](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-existing-instances.html)) |
| Route 53 Resolver | `fd00:ec2::253` | Nitro instance |
| Amazon Time Sync Service | `fd00:ec2::123` | Nitro instance ([문서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-ec2-ntp.html)) |

IPv6를 받는 조건은 VPC와 subnet에 IPv6 CIDR이 있고, subnet의 자동 할당 속성이 켜져 있거나 launch·ENI에서 주소를 지정하는 것입니다. 할당한 주소는 instance를 stop/start해도 유지되고 terminate하면 해제됩니다([EC2 IP addressing](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html)).

## 2. 주소 공급: Amazon 제공, BYOIP, IPAM

AWS는 **public IPv6**를 AWS가 internet에 광고할 수 있는 주소, **private IPv6**를 광고하지 않고 광고할 수도 없는 주소로 구분합니다([IP addressing](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-ip-addressing.html)). RFC의 GUA/ULA 구분과 같지 않습니다. GUA도 private으로 쓸 수 있습니다.

| 공급 방식 | public/private | 특징 |
|---|---|---|
| Amazon 제공 | public | VPC 생성 시 요청하면 `/56`. 범위를 직접 고를 수 없음. 연결을 해제한 뒤 같은 범위를 다시 받는다고 기대할 수 없음 |
| IPAM의 Amazon 소유 pool | public | 연속된 CIDR을 pool로 받아 여러 VPC에 나눔. [VPC FAQ](https://aws.amazon.com/vpc/faqs/)는 `/52` 단위부터라고 안내 |
| BYOIPv6 | public 또는 private | 소유한 prefix를 가져옴. 광고 가능 pool은 `/48`보다 작게 가져올 수 없고 ROA가 필요. 광고하지 않는 pool은 `/60`까지([EC2 BYOIP](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-byoip.html)) |
| IPAM private IPv6 | private | ULA 또는 소유한 GUA. IPAM에서만 가능. 무료 |

BYOIP의 비광고 최소 크기는 문서마다 다릅니다. EC2 User Guide는 `/60`, API reference와 [IPv6 on AWS whitepaper](https://docs.aws.amazon.com/pdfs/whitepapers/latest/ipv6-on-aws/ipv6-on-aws.pdf)(과거 참고용)는 `/56`으로 적혀 있습니다. 실제 provisioning 전에 확인하세요.

private IPv6의 제약:

- ULA는 `fd80::/9` 안에서 `/9`–`/60`을 씁니다. `fd00::/16`은 Amazon 예약 대역입니다.
- 소유하지 않은 GUA를 private으로 쓸 수 없고, private GUA 사용은 IPAM에서 별도로 활성화해야 합니다.
- private 주소는 internet gateway나 egress-only internet gateway가 있어도 internet으로 나갈 수 없습니다. IGW 경계에서 drop됩니다. internet이 필요하면 public IPv6를 가진 resource를 거쳐야 합니다.

## 3. Route table과 gateway

VPC에 IPv6 CIDR을 연결하면 그 CIDR의 `local` route가 생깁니다. 나머지는 직접 추가합니다. IPv4 route와 IPv6 route는 별개입니다.

![VPC의 public dual-stack subnet은 ::/0을 internet gateway로, private dual-stack subnet은 ::/0을 egress-only internet gateway로 보낸다. IPv6-only subnet은 ::/0을 egress-only internet gateway로, 64:ff9b::/96을 public subnet의 NAT gateway로 보낸다.](../.gitbook/assets/ko-networking-09-aws-ipv6-vpc-part2-0.svg)

| Destination | Target | 의미 |
|---|---|---|
| `2001:db8:1234:1a00::/56` | `local` | VPC 내부 |
| `::/0` | Internet Gateway | 양방향. internet에서 새 연결을 시작할 수 있음 |
| `::/0` | Egress-only Internet Gateway | VPC에서 시작한 연결과 그 응답만 |
| `64:ff9b::/96` | NAT Gateway | NAT64 |

IPv6에서는 internet gateway가 주소를 변환하지 않습니다. instance의 주소가 그대로 internet에 보입니다. 따라서 public/private subnet의 차이는 주소 모양이 아니라 **route target**에 있고, 실제 접근은 SG·NACL이 함께 결정합니다.

### Egress-only internet gateway

[Egress-only internet gateway](https://docs.aws.amazon.com/vpc/latest/userguide/egress-only-internet-gateway.html)는 IPv6 전용이며 stateful입니다. internet 쪽에서 시작하는 IPv6 연결을 막습니다. gateway에는 security group을 붙일 수 없고 subnet의 NACL로 제어합니다. gateway 자체는 요금이 없고 data transfer 요금은 발생합니다. IPv4에서 같은 목적에는 NAT gateway를 씁니다.

```bash
# 실행하지 않은 예시
aws ec2 create-egress-only-internet-gateway --vpc-id vpc-EXAMPLE
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block ::/0 \
  --egress-only-internet-gateway-id eigw-EXAMPLE
```

## 4. NAT64와 DNS64

IPv6-only workload가 IPv4만 제공하는 대상에 접속하려면 두 기능이 함께 필요합니다([DNS64 and NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)).

1. **DNS64**: subnet 속성으로 켭니다. 대상에 AAAA record가 있으면 그대로 돌려주고, 없으면 Route 53 Resolver가 IPv4 주소 앞에 `64:ff9b::/96`을 붙인 AAAA를 합성합니다. 예: `192.0.2.10` → `64:ff9b::c000:20a`.
2. **NAT64**: NAT gateway가 기본으로 지원합니다. 켜고 끄는 설정은 없습니다. `64:ff9b::/96`으로 온 packet의 source를 NAT gateway의 IPv4 주소로, destination을 뒤 32 bit의 IPv4 주소로 바꿉니다. NAT gateway가 있는 subnet은 dual-stack일 필요가 없습니다.

```bash
# 실행하지 않은 예시
aws ec2 create-route --route-table-id rtb-EXAMPLE \
  --destination-ipv6-cidr-block 64:ff9b::/96 --nat-gateway-id nat-EXAMPLE
aws ec2 modify-subnet-attribute --subnet-id subnet-EXAMPLE --enable-dns64
```

주의할 점:

- DNS64는 subnet의 **모든 resource**에 적용됩니다.
- DNS를 거치지 않는 IPv4 literal 주소(`http://192.0.2.10/`)는 합성되지 않아 연결할 수 없습니다.
- 자체 DNS resolver를 쓰면 그 resolver가 DNS64([RFC 6147](https://www.rfc-editor.org/rfc/rfc6147))를 수행해야 합니다.
- on-premises의 IPv4 대상은 Route 53 Resolver outbound endpoint와 NAT gateway(private NAT 포함) 경로로 구성합니다.
- NAT64를 쓰는 subnet의 SG·NACL은 `64:ff9b::/96` 트래픽을 허용해야 합니다([DNS64 and NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html)).
- NAT gateway 시간 요금과 처리 요금이 발생합니다. IPv6를 지원하는 대상은 egress-only internet gateway나 VPC endpoint로 직접 가는 편이 NAT 처리를 피합니다.

## 5. Security group과 NACL

규칙은 IP version별로 따로 평가합니다. `0.0.0.0/0` 규칙은 IPv6를 허용하지 않고 `::/0` 규칙은 IPv4를 허용하지 않습니다.

기본값은 다음과 같습니다.

| 대상 | IPv6 CIDR이 있는 VPC의 기본 |
|---|---|
| Default security group | egress `::/0` 전체 허용이 추가됨. 새 security group도 egress 전체 허용이 기본 |
| Default NACL | inbound·outbound `::/0` 허용 rule이 추가됨. 단, 해당 방향(inbound 또는 outbound)의 rule을 이미 수정했다면 그 방향에는 추가하지 않음 |
| Custom NACL | 자동 추가 없음. IPv6 rule을 직접 작성 |

([Default security group](https://docs.aws.amazon.com/vpc/latest/userguide/default-security-group.html), [Default network ACL](https://docs.aws.amazon.com/vpc/latest/userguide/default-network-acl.html))

### ICMPv6

- **NACL**은 stateless이므로 ICMPv6(protocol 58) rule이 필요합니다. 최소한 Packet Too Big(type 2)을 inbound와 outbound에 허용하세요. 제한적인 custom NACL은 응답의 ephemeral port와 함께 이 rule을 빠뜨리기 쉽습니다. AWS의 [PMTUD와 NACL 문서](https://docs.aws.amazon.com/vpc/latest/userguide/path_mtu_discovery.html)는 rule 추가 절차를 IPv4 예로만 설명합니다.
- **Security group**은 [EC2 MTU 문서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html)에 따르면, 연결이 자동 추적(NAT gateway, load balancer, egress-only internet gateway 등)되거나 untracked이거나 inbound ICMP rule이 있으면 PMTUD 응답을 받을 수 있습니다. 명시 rule이 필요한 경우에는 VPC CIDR이나 on-premises prefix처럼 좁은 source를 씁니다. security group을 `::/0`에 여는 rule은 만들지 않습니다. egress-only internet gateway의 자동 추적은 [connection tracking 문서](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-connection-tracking.html)에 있습니다(load balancer 중에서는 Network Load Balancer를 명시).
- SG와 NACL은 Amazon DNS, DHCP, instance metadata, Amazon Time Sync Service, VPC router가 쓰는 예약 주소와의 트래픽을 필터링하지 않습니다([security groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html), [network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)). 문서는 "DHCP"라고만 적어 DHCPv6를 따로 명시하지 않습니다. NDP에 어떻게 적용되는지는 확인하지 못했습니다.

## 6. 보안 점검 항목 (blue team)

IPv4 기준으로 만든 통제는 IPv6 트래픽에는 적용되지 않습니다. 아래 조회 명령은 읽기 전용 예시이며 실행하지 않았습니다.

### 6.1 `::/0` route

```bash
aws ec2 describe-route-tables \
  --query "RouteTables[].{id:RouteTableId,r:Routes[?DestinationIpv6CidrBlock=='::/0']}[?length(r)>\`0\`]" \
  --output json
```

- target이 `igw-`이면 internet에서 그 subnet으로 들어올 수 있는 경로입니다. public이어야 하는 subnet인지 확인합니다.
- private subnet의 `::/0` 대상은 보통 `eigw-`입니다. Transit Gateway나 firewall endpoint를 거치는 egress 설계라면 그 대상이 의도한 값인지 확인합니다.
- IPv4에서 NAT만 쓰던 private subnet에 IPv6를 추가하면서 public route table을 그대로 연결하지 않았는지 확인합니다.
- `::/0`보다 구체적인 prefix(`2000::/3` 등)로 IGW를 가리키는 route도 같은 효과가 있습니다.

### 6.2 Security group의 `::/0`

```bash
aws ec2 describe-security-group-rules \
  --query 'SecurityGroupRules[?IsEgress==`false` && CidrIpv6==`"::/0"`].[GroupId,IpProtocol,FromPort,ToPort]' \
  --output table
```

- `::/0` inbound는 finding입니다. `0.0.0.0/0`만 검사하는 rule(AWS Config custom rule, IaC scanner policy 등)은 IPv6를 놓칠 수 있습니다.
- prefix list 안의 IPv6 CIDR과 `/1`처럼 넓은 prefix도 검토합니다.
- egress `::/0`은 기본값입니다. 데이터 반출 통제가 필요한 workload는 egress도 제한합니다.

### 6.3 IPv6 주소가 있는 resource

```bash
aws ec2 describe-subnets \
  --query 'Subnets[?length(Ipv6CidrBlockAssociationSet)>`0`].[SubnetId,VpcId,AssignIpv6AddressOnCreation]' --output table
aws ec2 describe-network-interfaces \
  --query 'NetworkInterfaces[?length(Ipv6Addresses)>`0` || Ipv6Prefixes].[NetworkInterfaceId,InterfaceType,SubnetId]' \
  --output table
```

- host에서 `[::]`에 bind하는 service는 IPv6로도 열립니다. 관리 port의 listen 주소를 확인합니다.
- ALB·NLB의 `ipv6.deny_all_igw_traffic` 속성은 internal load balancer에서 기본 `true`입니다. peering, Transit Gateway, Direct Connect, VPN으로 오는 트래픽은 막지 않습니다.
- [VPC Block Public Access](https://aws.amazon.com/blogs/networking-and-content-delivery/best-practices-for-securing-your-ipv6-infrastructure-on-aws-using-vpc-block-public-access/)는 route와 SG 설정과 별개로 internet gateway와 egress-only internet gateway 트래픽을 차단합니다. bidirectional 또는 ingress-only mode를 선택합니다.

### 6.4 Egress-only internet gateway

```bash
aws ec2 describe-egress-only-internet-gateways \
  --query 'EgressOnlyInternetGateways[].[EgressOnlyInternetGatewayId,Attachments[0].VpcId]' \
  --output table
```

- egress-only는 **inbound 시작 연결만** 막습니다. outbound 목적지는 제한하지 않습니다. domain 단위 egress 통제는 [AWS Network Firewall](https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html)이나 proxy가 필요합니다.
- IPv6 주소는 NAT로 변환되지 않으므로 외부 로그에 workload 주소가 남습니다.

### 6.5 VPC Flow Logs

ENI에 주소가 여러 개면 기본 format(version 2)의 `dstaddr`가 packet의 원래 주소와 다를 수 있습니다. 현재 문서는 이를 보조 IPv4 주소에 대해 설명하며, 보조 IPv6 주소의 동작은 현재 문서에서 확인하지 못했습니다. 원래 주소는 custom format의 `pkt-srcaddr`/`pkt-dstaddr`로 남깁니다([Flow log records](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html), [limitations](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-limitations.html)). Flow Logs는 Amazon DNS, DHCP, default VPC router로의 트래픽 등을 기록하지 않습니다.

| Field | IPv6 점검에서 쓰는 이유 |
|---|---|
| `type` | `IPv4` / `IPv6` / `EFA` 구분 |
| `pkt-srcaddr`, `pkt-dstaddr` | packet의 원래 주소 (Pod, NAT 경유) |
| `protocol` | `58`이 ICMPv6 |
| `flow-direction` | interface 기준 `ingress` / `egress` |
| `traffic-path` | egress 경로(IGW, peering 등) |
| `action` | `ACCEPT` / `REJECT` |
| `tcp-flags` | 연결을 누가 시작했는지(SYN=2, SYN-ACK=18) |

```bash
# 실행하지 않은 예시
aws ec2 create-flow-logs --resource-type VPC --resource-ids vpc-EXAMPLE \
  --traffic-type ALL --log-destination-type cloud-watch-logs \
  --log-group-name /vpc/flowlogs/example --deliver-logs-permission-arn "$FLOW_LOG_ROLE_ARN" \
  --log-format '${version} ${interface-id} ${type} ${srcaddr} ${dstaddr} ${pkt-srcaddr} ${pkt-dstaddr} ${srcport} ${dstport} ${protocol} ${tcp-flags} ${flow-direction} ${traffic-path} ${action} ${start} ${end} ${log-status}'
```

아래는 설명을 위해 만든 record이며 실제 로그가 아닙니다. 외부 주소에서 시작한 TCP 22 SYN이 거부된 경우입니다.

```text
5 eni-EXAMPLE IPv6 2001:db8:ffff::9 2001:db8:1234:1a01::15 2001:db8:ffff::9 2001:db8:1234:1a01::15 50122 22 6 2 ingress - REJECT 1798600000 1798600060 OK
```

### 6.6 그 밖의 누락 지점

- AWS WAF IP set은 IPv4와 IPv6를 별도 set으로 만듭니다. `0.0.0.0/0`과 `::/0`은 IP set에 넣을 수 없습니다.
- IAM policy의 `aws:SourceIp` 조건이 IPv4 대역만 담고 있으면 IPv6 요청에서 결과가 달라집니다.
- SIEM의 탐지 rule, allow list, on-premises firewall이 IPv6 주소를 파싱하고 정규화하는지 확인합니다.

## 확인 문제

[Part 2 퀴즈](../quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)

이전: [Part 1](09-aws-ipv6-vpc-part1.md) · 다음: [Part 3: 연결](09-aws-ipv6-vpc-part3.md)
