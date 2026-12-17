# Palo Alto·Fortinet NGFW의 AWS·EKS 설계와 운영

> **검토 기준**: VM-Series·FortiGate-VM의 공식 AWS GWLB 통합 문서와 제조사 보안 경보. 구성 예시는 지원 브랜치·배포 모드별로 검토해야 합니다.
> **마지막 업데이트**: 2026년 12월 16일

NGFW(Next-Generation Firewall)는 통과한 세션에 설정한 정책을 적용합니다. 장비를 추가하는 것만으로 VPC·Pod 트래픽 전체가 검사되지는 않습니다. 이 장은 제조사별 통합 조건과 관리면·TLS·세션·용량을 비교하고, [GWLB 경로 검증](./16-gwlb-geneve-inspection.md)으로 연결합니다.

## 1. 먼저 선택해야 할 배치 방식

| 방식 | 구조 | PoC에서 입증할 사항 |
|---|---|---|
| 분산 검사 | 워크로드 VPC마다 검사 경로와 장비 배치 | 로컬 경로·AZ 분리·여러 fleet의 정책 일관성 |
| 중앙 검사 | 여러 VPC의 지정 트래픽을 TGW·검사 VPC로 집약 | 대칭 경로·TGW appliance mode·NAT·예외 |
| GWLB 삽입 | GWLBE에서 GWLB와 GENEVE 호환 fleet으로 전달 | encapsulation·health check·세션 재배치·장비 정책 |
| 제조사 관리형 서비스 | 관리형 NGFW 상품의 지원 배치 사용 | 상품별 routing·정책·로그·계정 책임 |

중앙 검사는 TGW에 라우팅한 트래픽에 적용됩니다. 동일 VPC local·노드 내부·다른 연결 경로는 별도 검증합니다. GWLB endpoint와 TGW appliance mode는 장비가 없어도 검사 기능을 제공하는 서비스가 아닙니다. [S24] [S29] [S30]

VM-Series와 Palo Alto Cloud NGFW, FortiGate-VM과 FortiWeb는 서로 다른 제품입니다. 기능·지원·보안 경보의 범위를 제품 이름에 맞춰 구분합니다. CVE-2026-0322의 Cloud NGFW 제외는 이 경보에 한정됩니다. [S03]

### 2026년 12월 업데이트: 비교 대상인 AWS Network Firewall의 변화

제조사 PoC는 보통 AWS Network Firewall과 비교됩니다. 2026년 하반기 변경 몇 가지가 이 비교 기준을 바꾸므로, 기준선이 실제로 무엇을 쓰는지 기록합니다.

| 변경 | AWS 설명 | 비교 시 참고 |
|---|---|---|
| [차세대 방화벽(NGFW) 정책][S79] (11월 10일) | 접근 제어용 **firewall engine**과 관리형·사용자 IPS rule group용 **IPS engine**을 가진 `FirewallPolicyV2` 정책입니다. 두 엔진은 용량을 따로 가지며, embedded rule group은 미리 할당하지 않고 필요할 때 용량을 씁니다. 모든 규칙은 stateful입니다. 기존(Classic) 정책은 그대로 동작하고, 방화벽 하나는 두 정책 유형 중 하나만 씁니다. 모든 상용 리전과 AWS GovCloud (US) 리전, 추가 요금 없음. [S79] [S80] | 장비의 zone·보안 정책과 위협 profile을, Classic 규칙 목록 하나가 아니라 firewall·IPS 두 영역과 비교합니다. |
| [active threat defense의 Agentic Offensive Frameworks 탐지][S81] (12월 14일) | active threat defense 관리형 rule group(`AttackInfrastructure`)에 agentic offensive framework 인프라 지표가 추가됐고, 갱신은 AWS가 합니다. Next Generation 정책에서는 IPS 영역에 넣는 IPS 유형 관리형 rule group이므로 `ActionOrder` 변형을 씁니다. Network Firewall이 제공되는 모든 리전(GovCloud (US)·중국 포함)에서 적용됩니다. [S81] [S82] | 차단율을 비교하기 전에 제조사 fleet과 AWS 기준선이 각각 어떤 위협 인텔리전스 feed를 쓰는지 기록합니다. |
| [Explicit proxy와 NAT Gateway 연결][S83] (11월 19일) | NAT Gateway에 연결한 Network Firewall이 하나의 정책으로 explicit proxy와 native NAT를 가진 투명 방화벽 역할을 함께 합니다. CIDR가 겹치는 VPC도 VPC endpoint로 접근하고, 필터링된 트래픽은 NAT Gateway 주소로 나갑니다. 16개 리전이 나열됐으며 **아시아 태평양(서울)은 목록에 없습니다**. [S83] | 트래픽이 NAT Gateway로 나가므로 outbound 경로로 다룹니다. 제조사 explicit proxy 모드와, client proxy 설정 배포 방식까지 비교합니다. |
| [자동 인터넷 방화벽][S84] (**preview**, 11월 20일) | native NAT를 가진 Network Firewall을 범위 안 VPC(선택한 VPC, 계정, organization, OU)의 Internet Gateway에서 inbound·outbound 트래픽에 적용하며, 라우팅 변경이 필요 없습니다. Amazon 관리형 rule group(active threat defense 포함)을 쓰는 기본 정책이 있고, 앞으로 만들 VPC·subnet에도 자동으로 넓힐 수 있습니다. 발표 문구로는 "MXP", AWS GovCloud, 중국을 뺀 모든 리전에서 preview입니다. Amazon VPC 또는 Network Security Manager 콘솔에서 시작합니다. [S84] | 이미 있는 IGW를 위한 guardrail입니다. 이 가이드의 노출 모델은 바뀌지 않습니다. 공개 진입점은 VPC origin을 거쳐 internal load balancer로 가는 CloudFront 하나이며, compute에는 공인 IP를 두지 않습니다. preview 조건이 적용됩니다. |
| [VPC IPAM 정책][S85] (11월 20일) | IPAM 정책으로 자동 인터넷 방화벽이 쓰는 공인 IPv4를 지정한 IPAM pool(BYOIP 또는 Amazon 제공 연속 블록)에서 할당할 수 있으며, 모든 상용 리전에서 제공됩니다. pool이 바닥나면 Amazon 제공 주소로 대체됩니다. [S85] | egress 주소를 allowlist하는 파트너에게 이 대체 상황도 알려 둡니다. |

AWS 관리형 선택지는 장비 패치와 GENEVE 처리를 없애 주지만, 이 장이 요구하는 증거까지 없애지는 않습니다. 경로 범위, NAT 위치, Pod 식별, 로그 보존은 같은 PoC 기록이 필요합니다. AWS Network Firewall과 Palo Alto Networks Software Firewalls가 받을 수 있는 Transit Gateway context 공유는 [GWLB·GENEVE](./16-gwlb-geneve-inspection.md#tgw-network-function-attachment)를 봅니다.

### 신규 계정 연결: 트래픽이 검사 방화벽을 지나는가?

새 계정이나 VPC를 기존 네트워크에 붙일 때는 연결 방식이 중앙 검사가 그 트래픽을 볼 수 있는지 자체를 결정합니다. 판단 기준은 두 가지입니다. 이 흐름이 중앙 방화벽을 꼭 지나야 하는가, 그리고 출발지가 데이터센터·사무실인가 다른 VPC인가.

| 연결 방식 | 중앙 검사 경유 | 적합한 경우 |
|---|---|---|
| Transit Gateway attachment (AWS RAM으로 공유한 TGW) | TGW route table이 흐름을 검사 VPC로 보내면 경유 [S91] | 흐름을 반드시 검사해야 하고, 기존 방화벽 정책과 route table 설계를 재사용하려는 경우. attachment마다 비용이 붙습니다. |
| VPC peering | 경유하지 않음. peering은 transitive하지 않고 edge-to-edge routing을 지원하지 않아 검사 VPC를 거쳐 돌아갈 수 없습니다 [S91] [S92] | 몇 개 VPC 사이의 VPC 간 트래픽을 security group과 NACL만으로 통제해도 되는 경우 |
| Direct Connect gateway를 새 VPC의 virtual private gateway와 연결 | TGW 기반 검사는 경유하지 않음. 온프레미스 트래픽이 private virtual interface로 VPC에 바로 들어옵니다. 이미 TGW와 연결된 Direct Connect gateway에는 virtual private gateway를 붙일 수 없으므로 별도 Direct Connect gateway가 필요하고, 한 Direct Connect gateway에 연결된 VPC끼리는 CIDR이 겹칠 수 없습니다 [S95] | 중앙 검사보다 지연이 중요하고, 데이터센터 방화벽이나 VPC 내부 통제가 흐름을 검사하는 경우 |
| AWS PrivateLink (NLB endpoint service) | endpoint에서 서비스로 가는 구간은 경유하지 않음. TGW를 거쳐 interface endpoint에 도달하는 클라이언트는 그 도중에 검사 VPC를 지날 수 있습니다. 서비스의 listener 포트만 노출되고, 연결은 consumer 쪽에서만 시작되며, CIDR이 겹쳐도 됩니다 [S93] | 내부 API 하나처럼 서비스 하나만 제공하고 그 밖에는 접근할 필요가 없는 경우 |

경로 광고는 검사와 별개의 통제입니다. TGW를 Direct Connect gateway에 연결하면 온프레미스는 연결된 VPC CIDR이 아니라 그 association에 설정한 **allowed prefixes만** 받습니다. 흔히 놓치는 것은 새 VPC 대역을 이미 포함하는 기존 요약 prefix(예: `/8`이나 `/16`)입니다. 이 경우 데이터센터는 첫날부터 그 대역으로 라우팅할 수 있고, 트래픽이 실제로 도착하는지는 TGW route table의 association과 propagation이 결정합니다. 새 대역을 분리하려면 공유 TGW에 전용 route table을 두고, 더 구체적인 광고가 필요하면 allowed prefixes를 조정합니다. TGW를 하나 더 두고 peering으로 잇는 방법도 경로를 분리하지만, hop 하나와 운영할 route table 세트가 하나 더 늘어납니다. [S94]

선택한 연결 방식은 어느 경로를 쓰는지 증명하는 흐름 테스트와 함께 PoC 계획서(8절)에 기록합니다. 검사해야 하는 흐름은 방화벽 로그에 나타나야 하고, 검사하지 않는 흐름은 위 표로 설명할 수 있어야 합니다.

## 2. 제조사별 GWLB 통합

| 검토 항목 | Palo Alto VM-Series | Fortinet FortiGate-VM |
|---|---|---|
| GWLB 연동 | PAN-OS GWLB integration 기능, 제조사 deployment template 또는 수동 구성 | GENEVE interface, 단일·다중 AZ deployment guide |
| 데이터 경로 | GENEVE decapsulation 후 interface·zone·보안 정책 | GWLB에서 유입된 GENEVE를 해제하고 interface·정책에 따라 처리 |
| encapsulation | UDP 6081, 지원 릴리스·모드의 GWLB integration | UDP 6081, GWLB node를 향한 GENEVE 설정과 AWS TLV 처리 [S42] |
| 정책의 시작점 | 인터페이스·zone·허용 정책·security profile 확인 | GENEVE interface·firewall policy·UTM/security profile 확인 |
| 운영 관리 | Panorama 등 해당 관리 구조와 변경 감사 | FortiManager/FortiAnalyzer 등 해당 관리 구조와 변경 감사 |
| 장애·스케일 | GWLB 등록·해제와 장비 세션/설정 처리 | GWLB 등록·해제와 장비 세션/설정 처리 |

통합 근거는 [VM-Series 개요][S19], [수동 구성][S20], [integration 활성화][S21], [Fortinet interface 구성][S22], [FortiGate 배치 가이드][S23]입니다. AWS는 GENEVE TLV 형식과 Option Class `0x0108`을 [target group 문서][S42]에 별도로 정의합니다. Fortinet 7.0.0 가이드는 배치 동작의 근거이며 **운영 권장 버전이 아닙니다**. 실제 채택한 최신 지원 브랜치의 가이드·PSIRT·이미지를 확인합니다.

### Palo Alto: integration·interface·기본 zone 정책 검토

GWLB integration 지원과 실제 인터페이스·zone·health-check·보안 정책이 일치해야 합니다. 공식 enable 가이드는 data/management interface swap과 GWLB inspection 활성화를 설명합니다. 기능의 최소 지원 버전은 현재 안전한 patch 버전이나 운영 권장 버전이 아닙니다. [S21]

수동 구성 가이드는 HTTP health check를 사용할 수 없고 HTTPS 또는 TCP를 사용하라고 설명하지만, 뒤의 management profile 단계에는 HTTP 활성화 문장이 함께 있습니다. **이 모호성을 자동 설정으로 옮기지 않습니다.** 선택 버전·template에서 TCP/HTTPS 등 지원 protocol과 실제 응답을 확인하고 제조사 설명을 요청합니다. endpoint 응답만으로 위협 검사·서명·라이선스·정책 동작까지 입증되지 않습니다. [S20]

AWS는 TLS 1.3만 지원하는 target의 HTTPS health check가 실패하므로 health endpoint가 TLS 1.2 같은 이전 버전을 지원해야 한다고 설명합니다. 이는 검사 대상 앱의 TLS 지원과는 별개의 조건입니다. [S26]

같은 가이드는 GWLB 통합 트래픽을 intrazone으로 취급하고 기본 intrazone 규칙이 모든 트래픽을 허용한다고 설명합니다. 의도한 보안 규칙에 일치하지 않는 트래픽을 거부하도록 default intrazone action과 실제 profile 적용을 확인합니다. interface 활성화만으로 차단 정책이 완성됐다고 보지 않습니다. [S20]

### Fortinet: GENEVE interface와 정책을 함께 검토

Fortinet post-deployment 가이드는 같은 AZ의 GWLB interface IPv4 주소를 GENEVE remote로 사용하고, 유입 GENEVE interface로 반환하도록 egress route를 구성합니다. 장비 측 원격 주소를 관리 IP나 애플리케이션 IP로 임의 치환하지 않습니다. 필요한 encapsulation metadata와 선택 모드의 지원도 배포 가이드에서 확인합니다. [S22] [S23]

GENEVE interface가 있어도 허용·거부 firewall policy와 검사 profile이 빠지면 목표 검사가 적용됐다고 판단할 수 없습니다. 별도의 FGCP HA 구성과 독립 GWLB target fleet도 같은 것으로 간주하지 않습니다. 제조사 HA·세션 공유의 지원 모드를 선택한 후 검증합니다.

## 3. 관리면은 보호하는 장비 자신도 보호해야 한다

```mermaid
flowchart TB
    M["승인된 관리 경로 + 관리자 인증"] --> C["Panorama / FortiManager 등"]
    M --> F["장비 관리 인터페이스"]
    C --> F
    G["GWLB 데이터 경로 UDP 6081"] --> P["장비 검사 인터페이스"]
    F -. "구성 변경" .-> P
    F --> L["외부 감사·로그 저장"]
    P --> L
```

이 그림은 논리적 책임 분리를 나타내며 실제 ENI·subnet 개수는 선택한 제품 template에 따릅니다.

관리면의 운영 기준으로 다음을 제안합니다.

- 장비·중앙 manager의 HTTPS/SSH/API를 승인된 관리 네트워크와 소스로 제한합니다.
- 관리자별 계정·최소 권한·지원 MFA와 별도 복구 계정을 관리합니다.
- 자동화 token·SSO·중앙 관리 권한에도 동일한 계정 생성·정책 변경 감사를 적용합니다.
- public IP·EIP·공인 listener·대체 관리 포트·다른 ENI의 실제 노출을 점검합니다.
- 장비 외부에 로그와 configuration revision을 보존하고 시간 동기화를 확인합니다.
- 지원 브랜치·hotfix·signature·manager 호환성을 자산에 기록합니다.

PAN-OS 경보는 관리 접근을 trusted internal IP로 제한하도록 안내합니다. 2026 RCE는 인증된 공격자도 포함하므로 소스 제한과 관리자 인증을 함께 검토합니다. [S03] [S04]

수동 배포 가이드의 관리 ENI EIP 할당은 예시 구성 단계입니다. 이를 운영의 기본 공인 노출 요구로 해석하지 않고, 실제 접근을 경보의 trusted internal source 제한과 일치시킵니다. [S20] [S03] [S04]

FortiCloud SSO 사고는 다른 계정의 로그인과 administrator/VPN 설정 변경을 포함했습니다. 공식 정정은 제3자 SAML IdP·FortiAuthenticator를 해당 문제에서 제외합니다. 모든 SSO 방식이 동일하게 영향받았다고 적지 않습니다. [S05] [S06]

## 4. TLS 가시성: 어디서 무엇이 보이는가

| 검사 위치 | 기본적으로 볼 수 있는 것 | payload 검사에 필요한 검토 |
|---|---|---|
| HTTPS 종료 전 NGFW | 패킷·연결과 노출되는 TLS metadata | 지원 decryption 방식·키/인증서·client 호환성 |
| WAF가 연결된 CloudFront/ALB | 연결 리소스에서 WAF에 제공하는 요청 부분 | body·gRPC·oversize 한계 |
| ALB→Pod 재암호화 구간의 NGFW | 해당 구간의 TLS 연결 | 별도 decryption 또는 endpoint 계층 검사 |
| service mesh mTLS 구간 | 피어/전송 metadata의 관측 가능 부분 | mesh의 신뢰·인가·지원 검사 위치 |

GWLB는 GENEVE encapsulation을 수행하며 TLS 종료를 제공하지 않습니다. GENEVE도 암호화가 아닙니다. Network Firewall의 TLS inspection 역시 별도 정책·certificate 설정이 필요한 기능입니다. 장비가 경로에 있다는 사실과 복호화가 된 사실을 구분합니다. [S24] [S31] [S35]

복호화 PoC에는 TLS 버전·cipher·HTTP/2·gRPC·WebSocket·mTLS·certificate pinning·신뢰 CA 배포·규제 예외를 포함할 것을 제안합니다. 복호화 제외 트래픽의 보완 통제를 기록하고, “SSL inspection on”이라는 이름으로 모든 encrypted payload가 검사됐다고 주장하지 않습니다.

ALB에서 target group을 HTTPS로 선택하는 것은 backend certificate 신뢰 검증의 증거가 아닙니다. AWS 문서는 ALB가 target certificate를 검증하지 않는다고 명시합니다. 앱에서 요구하는 서버 신원 검증은 별도로 설계합니다. [S38]

### 2026년 12월 업데이트: 도메인 규칙의 Resolved IP 검증

도메인 규칙은 보통 client가 주장하는 이름, 즉 TLS SNI나 HTTP `Host` header에 맞춥니다. [2026년 10월 21일][S86]부터 AWS Network Firewall은 연결의 목적지 IP를 VPC의 Route 53 Resolver가 실제로 돌려줬는지도 확인할 수 있습니다. 허용된 SNI나 `Host` 값을 보내면서 엉뚱한 IP로 접속하는 틈이 막히고, SFTP·SSH처럼 도메인 필드가 없는 프로토콜에도 도메인 기반 규칙을 쓸 수 있습니다. [S86] [S87]

- **정책 수준**(resolved IP validation): 어떤 도메인이든 Resolver가 목적지를 해석했는지 확인하고, 실패한 연결에 enforcement action을 적용하는 firewall policy 설정입니다. 단독으로 쓸 수 있습니다.
- **규칙 수준**(resolved-domain 규칙): `AWS_ROUTE_53_RESOLVED_DOMAIN` domain list target type이나 `aws_route_53_resolved_domain` Suricata 키워드로 특정 도메인을 맞춥니다. 정책 수준 설정이 있어야 합니다.

발표는 Network Firewall과 Route 53 Resolver DNS Firewall이 제공되는 모든 상용 리전을 밝히며 추가 요금이 없습니다. 제조사의 SNI·URL 필터링과 비교할 때는, 검사가 VPC Resolver의 응답을 기준으로 정의되므로 다른 곳에서 이름을 해석하는 client(사용자 resolver, DNS over HTTPS, 하드코딩한 주소)를 PoC에 넣습니다. [S86] [S87]

## 5. NAT·원본 IP·Pod 식별

다음 정보를 한 세션의 관측 기록에 묶는 것을 제안합니다.

| 구간 | 기록할 정보 |
|---|---|
| 앱·Pod | workload/namespace, 요청 ID, Pod·node IP, 관측 시각 |
| 노드·CNI | SNAT 여부와 적용 모드, 적용 NetworkPolicy |
| 검사 장비 | 관측 5-tuple, 적용 정책/profile, action, decryption 결과 |
| NAT Gateway·외부 | 변환 후 주소, 목적지, 응답·재시도 |
| TGW·GWLBE | attachment·AZ·route table·endpoint ID |

노드 SNAT 후에는 장비가 Pod IP 대신 노드 IP를 볼 수 있습니다. EKS 문서는 VPC CNI의 기본 IPv4 외부 통신에서 VPC CIDR 밖으로 나갈 때 노드 primary IP로 변환한다고 설명합니다. 실제 external-SNAT·OS·라우팅 설정을 확인하며 모든 구성에 일반화하지 않습니다. [S44]

Pod IP가 보이더라도 Pod 교체 시 바뀔 수 있어 영구 신원이 되지 않습니다. 방화벽 IP 정책과 Kubernetes label/identity 정책을 구분하고 CNI·IPAM 관측과 연관합니다. [S33]

동일 흐름의 request/response가 다른 장비나 서로 다른 tuple로 들어가면 stateful inspection이 실패할 수 있습니다. stickiness, NAT 위치, TGW appliance mode와 장비의 선택 배포 모드를 함께 검증합니다. TGW appliance mode에는 5-tuple이 필요하며 2/3-tuple은 지원되지 않습니다. 기본 투명 GWLB 설계에 임의 SNAT를 넣지 않습니다. [S25] [S29] [S30]

### 2026년 12월 업데이트: Network Firewall의 container 속성 필터

AWS Network Firewall [container association][S90]은 실행 중인 Amazon EKS Pod나 Amazon ECS task의 IP를 lifecycle 이벤트로 받아 동적 IP set으로 유지하고, rule group은 하드코딩한 주소 대신 이 set을 참조합니다. 위의 Pod 식별 문제에 대한 AWS 쪽 답이지만 같은 한계를 물려받습니다. IP 주소로 맞추며, **Amazon EKS에서는 SNAT를 꺼야** 합니다. 켜져 있으면 트래픽이 노드 IP로 방화벽에 도착해 규칙이 맞지 않습니다. [S90] [S44]

- [와일드카드][S88] (10월 8일)로 `app=payments-*` 같은 값을 필터 하나에 쓸 수 있습니다. [S88]
- [논리 연산자][S89] (12월 14일)는 `AttributeFilterGroups`로 OR와 NOT을 더합니다. 그룹은 최대 10개, 그룹마다 필터 1~10개이고, container는 적어도 한 그룹의 모든 필터에 맞아야 하며, `"Negated": true`는 일치를 제외합니다. 필터의 key가 없는 container는 그 필터에도, 그 부정에도 맞지 않습니다. 하나의 monitoring configuration은 `AttributeFilters`와 `AttributeFilterGroups` 중 하나만 씁니다. [S89] [S90]
- association 하나에 monitoring configuration은 최대 5개이며, 각각 같은 리전·계정의 cluster 하나를 가리킵니다. [S90]
- rule group은 일반 IP set(최대 5개)과 container association(최대 30개) 중 한 종류만 참조합니다. Next Generation 정책의 **firewall** rule group은 container association 참조를 지원하지 않고, **IPS** rule group은 지원합니다. [S90]

```json
{
  "ClusterArn": "arn:aws:eks:REGION:ACCOUNT:cluster/CLUSTER",
  "AttributeFilterGroups": [
    { "AttributeFilters": [
        { "Key": "namespace", "Value": "payments" },
        { "Key": "tier", "Value": "debug", "Negated": true } ] },
    { "AttributeFilters": [
        { "Key": "app", "Value": "checkout" } ] }
  ]
}
```

AWS 예시를 옮긴 이 monitoring configuration은 `payments` namespace에서 `tier` label이 `debug`가 아닌 Pod와, 어느 namespace든 `app=checkout` label을 가진 Pod를 추적합니다. `tier` label이 없는 `payments` Pod는 첫 번째 그룹에 맞지 않으며, `app=checkout` label도 있어 두 번째 그룹에 맞을 때만 추적됩니다. 제조사의 Kubernetes tag·label 연동과 비교할 때는 새 Pod IP를 얼마나 빨리 반영하는지, 방금 재사용된 IP를 어떻게 다루는지를 비교합니다. [S90]

## 6. 세션·스케일·라이선스·용량

GWLB는 target 선택·health·flow failover를 제공하지만 독립 장비 간 세션 상태 복제를 자동 제공하지 않습니다. Target 추가·해제, `rebalance`, 장비 reboot, AZ 손실 각각에서 **기존 세션과 새 세션**을 따로 시험합니다. 제조사 HA/세션 공유가 필요하면 해당 모드의 지원 범위와 실패 조건을 확인합니다. [S25]

실측 계획에 다음을 포함할 것을 제안합니다.

| 측정 | 함께 고정할 조건 |
|---|---|
| 처리량·packet rate | packet 크기, 양방향 비율, 작은 packet·큰 body |
| 새 연결·동시 세션 | TCP/UDP, keepalive, 장시간 gRPC/WebSocket |
| 검사 활성 처리량 | IPS·malware·URL·logging·TLS decryption 실제 profile |
| p50/p95/p99·오류 | 앱 처리, 장비, TGW, AZ 경로와 정상 기준 |
| N-1·AZ 손실 | 남은 장비의 license/instance/CPU/memory와 정책 상태 |
| 유지보수·스케일 | 등록 준비, drain, signature·정책 반영, 세션 끊김 |

제품 데이터시트 수치를 동일 조건의 비교 실험으로 간주하지 않습니다. 포트·CPU·암호화 처리·license/구독의 병목을 기록합니다. 총비용은 appliance EC2·EBS·license·GWLB/GWLBE·TGW·NAT·AZ 전송·로그·운영을 포함해 실제 Region 가격으로 별도 산정합니다. 이번 조사에는 비용 견적이나 성능 측정이 없습니다.

## 7. 패치와 침해 제거의 완료 조건

| 상태 | 확인할 항목 |
|---|---|
| 영향 확인 | 제품·브랜치·hotfix·활성 기능·노출, 제조사 advisory 수정 시각 |
| 패치 완료 | 실제 배포된 fixed release, manager·template·signature 호환 |
| 침해 제거 | 관리자·VPN·system/config 변조·관련 비밀 사용 조사 |
| 복구 검증 | 검사와 정상 업무, 관리면 접근 거부, 기존/신규 세션, 외부 로그 |

Fortinet의 2025 분석은 기존 SSL-VPN 취약점 패치 후에도 읽기 접근이 남을 수 있음을 설명합니다. 2026 SSO 분석도 확인된 침해 시 설정 감사·정상 설정 복구와 관련 자격 증명 교체를 안내합니다. 버전만 최신이면 침해 제거가 끝났다는 판단은 피합니다. [S07] [S05]

당시 symbolic link 문제에 대한 안내는 7.6.2·7.4.7·7.2.11·7.0.17·6.4.16으로 업그레이드하면 link를 제거한다고 명시하면서 설정 검토도 요구했습니다. 이 값은 과거 조치의 근거이며 2026년 운영 권장 버전이 아닙니다. [S07]

PAN-OS의 fixed release·ETA 표는 브랜치별로 바뀔 수 있습니다. 고정된 “권장 패치 버전”을 이 장에서 배포 지시로 만들지 않고 실제 변경 시 제조사 경보를 다시 확인합니다. [S03]

## 8. PoC 수용 기준

아래는 제조사 공통 수용 기준 제안입니다. 필수 항목을 통과한 뒤 관리 편의·운영비·성능을 비교합니다.

1. 실제 지원 image·license·브랜치와 공식 integration이 일치합니다.
2. 관리면 접근 제한과 administrator/configuration 변경 기록을 확인합니다.
3. 허용·거부 세션의 request/response·tuple·profile을 연관할 수 있습니다.
4. 복호화 대상·예외와 정상 client 호환성을 설명할 수 있습니다.
5. 모든 unhealthy·한 target 실패·AZ 실패·scale-in·upgrade를 기존/신규 세션으로 검증합니다.
6. N-1 용량과 앱 latency/error SLO를 실측합니다.
7. 제조사 경보 확인부터 patch·침해 제거·rollback까지 담당자와 증거가 있습니다.

## 다음 학습

- [GWLB·GENEVE 검사 경로](./16-gwlb-geneve-inspection.md)
- [WAF·origin 보호](./14-waf-edge-api-security.md)
- [침해 대응](./13-defense-in-depth-incident-response.md)
- [이 장의 퀴즈](../quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)

## 참고 자료와 조사 기준

아래 공식 자료는 2026-10-15에 조회했고, S79~S90은 2026-12-15에, S91~S95는 2026-12-16에 조회했습니다. 변경 시 해당 제품·브랜치의 최신 경보와 제약을 다시 확인합니다.

- [S03: Palo Alto: CVE-2026-0322][S03]
- [S04: Palo Alto: CVE-2025-0108][S04]
- [S05: Fortinet: Analysis of SSO abuse on FortiOS][S05]
- [S06: CISA: Known Exploited Vulnerabilities Catalog][S06]
- [S07: Fortinet: Analysis of threat actor activity][S07]
- [S19: VM-Series: GWLB integration][S19]
- [S20: VM-Series: Manual GWLB integration][S20]
- [S21: VM-Series: Enable GWLB integration][S21]
- [S22: FortiGate: GWLB post-deployment configuration][S22]
- [S23: FortiGate: Security inspection with GWLB integration][S23]
- [S24: AWS: Gateway Load Balancers][S24]
- [S25: AWS GWLB: Target group attributes][S25]
- [S26: AWS GWLB: Health checks][S26]
- [S29: AWS: Centralized inspection with GWLB and TGW][S29]
- [S30: AWS: NAT Gateway scenarios][S30]
- [S31: RFC 8926: GENEVE][S31]
- [S33: EKS: Network security][S33]
- [S35: AWS Network Firewall: TLS inspection configurations][S35]
- [S38: ALB: Target groups][S38]
- [S42: AWS GWLB: Target groups][S42]
- [S44: EKS: Outbound internet access and SNAT][S44]
- [S79: AWS What's New: Network Firewall 차세대 방화벽 정책(2026-11-10)][S79]
- [S80: AWS Network Firewall: Next Generation policies][S80]
- [S81: AWS What's New: Network Firewall의 Agentic Offensive Frameworks 탐지(2026-12-14)][S81]
- [S82: AWS Network Firewall: Active threat defense][S82]
- [S83: AWS What's New: Network Firewall explicit proxy와 NAT Gateway 연결(2026-11-19)][S83]
- [S84: AWS What's New: Network Firewall 자동 인터넷 방화벽 preview(2026-11-20)][S84]
- [S85: AWS What's New: VPC IPAM 정책의 자동 인터넷 방화벽 지원(2026-11-20)][S85]
- [S86: AWS What's New: Network Firewall Route 53 Resolved IP Validation(2026-10-21)][S86]
- [S87: AWS Network Firewall: Resolved IP validation][S87]
- [S88: AWS What's New: Network Firewall container 속성 필터 와일드카드(2026-10-08)][S88]
- [S89: AWS What's New: Network Firewall container 속성 필터 논리 연산자(2026-12-14)][S89]
- [S90: AWS Network Firewall: Container associations][S90]
- [S91: AWS 권장 가이드: VPC peering과 Transit Gateway][S91]
- [S92: AWS Knowledge Center: VPC peering 연결 문제][S92]
- [S93: AWS 블로그: IP 대역이 겹치는 네트워크 연결][S93]
- [S94: AWS Direct Connect: allowed prefixes 동작][S94]
- [S95: AWS Direct Connect: virtual private gateway association][S95]

[S03]: https://security.paloaltonetworks.com/CVE-2026-0322
[S04]: https://security.paloaltonetworks.com/CVE-2025-0108
[S05]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-sso-abuse-on-fortios
[S06]: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json
[S07]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-threat-actor-activity
[S19]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer
[S20]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/manually-integrate-the-vm-series-with-a-gateway-load-balancer
[S21]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/enabling-vm-series-integration-with-a-gwlb
[S22]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/337773/post-deployment-configuration
[S23]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/571235/security-inspection-with-gateway-load-balancer-integration
[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S25]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html
[S26]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/health-checks.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S31]: https://www.rfc-editor.org/info/rfc8926/
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S35]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/tls-inspection-configurations.html
[S38]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html
[S42]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/target-groups.html
[S44]: https://docs.aws.amazon.com/eks/latest/userguide/external-snat.html
[S79]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-launches-ngfw-policy/
[S80]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/firewall-policies-v2.html
[S81]: https://aws.amazon.com/about-aws/whats-new/2026/12/aws-network-firewall-agentic-offensive-frameworks/
[S82]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/aws-managed-rule-groups-atd.html
[S83]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-proxy-nat-gateway/
[S84]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-automated-internet/
[S85]: https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-ipam-policies-firewall-lambda/
[S86]: https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/
[S87]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation.html
[S88]: https://aws.amazon.com/about-aws/whats-new/2026/10/aws-network-firewall-container-attributes-wildcard/
[S89]: https://aws.amazon.com/about-aws/whats-new/2026/12/network-firewall-logical-operators/
[S90]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/container-associations.html
[S91]: https://docs.aws.amazon.com/prescriptive-guidance/latest/secure-outbound-network-traffic/vpc-region-communication.html
[S92]: https://repost.aws/knowledge-center/vpc-peering-connectivity
[S93]: https://aws.amazon.com/blogs/networking-and-content-delivery/connecting-networks-with-overlapping-ip-ranges/
[S94]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/allowed-to-prefixes.html
[S95]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/virtualgateways.html
