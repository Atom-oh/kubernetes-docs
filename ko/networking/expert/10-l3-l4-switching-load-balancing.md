# 10. L3 스위치와 L4 스위치: 포워딩 하드웨어와 로드 밸런싱

> **마지막 업데이트**: 2026년 12월 15일
> **실습 경계**: 책상 연습만 합니다. 매핑 시트와 이전 계획을 문서로 작성할 뿐이며, 이 워크북은 스위치나 로드 밸런서를 설정하지 않고 AWS 자원이나 Kubernetes 객체를 만들지 않으며 어떤 시스템에도 트래픽을 보내지 않습니다.
> **검증 상태**:
>
> - **확인한 자료:**
>   - AWS: Network·Application·Gateway Load Balancer 사용 설명서, ELB API 참조, Amazon VPC 사용 설명서(소스/대상 확인), AWS Transit Gateway 안내서, AWS Load Balancer Controller 문서(Service 어노테이션과 NLB 안내서. GitHub의 컨트롤러 문서 소스 `main`에서 읽음).
>   - 표준: RFC 2991, RFC 2992, RFC 9568, RFC 7239, PROXY protocol 명세.
>   - Linux와 HAProxy: Linux Virtual Server 문서, `ipvsadm(8)`, Linux 커널 `ip-sysctl`·`ipvs-sysctl` 문서, DPVS 문서, HAProxy 3.0 설정 매뉴얼.
>   - 벤더: Cisco NX-OS 안내서(스위칭 모드, ACL TCAM 영역, CoPP, vPC), Cisco CEF 스위칭 경로·CEF polarization·Nexus 9000 CRC 추적 기술 노트, Cisco Catalyst 4500 TCAM 문서, Junos 아키텍처 개요와 Junos 방화벽 필터 문제 해결 문서, F5 SNAT 자료(자격 시험 학습 가이드와 BIG-IP 11.6 매뉴얼의 한 장이며 현행 제품 안내서가 아님).
> - **검증하지 않은 것:**
>   - 플랫폼별 버퍼 크기와 마이크로버스트 동작.
>   - 특정 플랫폼이 경로 테이블을 TCAM에 두는지 여부.
>   - 벤더별 L7·TLS 세션의 페일오버 미러링.
>   - MAC 에이징 기본값(숫자를 적지 않았습니다).
>   - 목적지만 변환하는 NAT를 "half NAT"로 부르는 명칭.
>   - 벤더 인용 없이 일반 설명으로 쓴 내용: TCAM의 비교 방식과 비용이 큰 이유, L3 스위치와 라우터 비교표, 섀시형과 스택의 정의, 7절 구간표의 MAC·TTL 열, 장비마다 자기 MAC으로 VIP를 옮기는 제품의 gratuitous ARP 동작, 페일오버 표의 DSR 행.
>   - 측정값: 아무것도 설정하거나 측정하지 않았으며 과제의 숫자는 풀이용 시나리오입니다.

이 워크북을 마치면 다음을 할 수 있어야 합니다.

- L3 스위치 안에서 ASIC과 CPU가 각각 하는 일을 설명합니다.
- 라우팅되는 프레임 하나를 MAC 테이블, TCAM, FIB, adjacency 재작성 순서로 따라갑니다.
- 로드 밸런서의 세 가지 고전적 포워딩 모드에서 출발지와 목적지 주소가 어떻게 바뀌는지 추적합니다.
- 로드 밸런서 페일오버 뒤에 어떤 클라이언트 세션이 살아남는지 말합니다.
- 온프레미스 "L4 스위치"의 VIP를 EKS 앞의 internal NLB 또는 ALB로 옮길 때 무엇이 바뀌는지 목록으로 만듭니다.

이 장은 [네트워크 기초 Part 5](../../basics/06-network-fundamentals-part5.md)를 바탕으로 하며 그 내용을 다시 가르치지 않습니다. 장비 역할([1절](../../basics/06-network-fundamentals-part5.md#device-roles)), VLAN·802.1Q·router-on-a-stick([2절](../../basics/06-network-fundamentals-part5.md#vlan-trunk)), STP·LACP·VRRP/HSRP([3절](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)), 캠퍼스 계층과 스파인-리프([4절](../../basics/06-network-fundamentals-part5.md#lan-topologies)), NAT·PAT·포트 고갈([5절](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)), 그리고 첫 번째 AWS 대응표(같은 문서 [7절](../../basics/06-network-fundamentals-part5.md#cloud-mapping))는 그 문서에 있습니다. RIB, BGP, 라우팅 테이블과 커널 포워딩 테이블의 구분은 [워크북 02](./02-routing-policy-convergence.md) 2절에, 패브릭의 VXLAN/EVPN과 IRB는 [워크북 03](./03-datacenter-evpn.md) 1절과 2절에 있습니다. VPN 위의 Transit Gateway ECMP는 [워크북 07](./07-wan-hybrid-connectivity.md) 3절과 5절에 있습니다. AWS Load Balancer Controller의 Kubernetes 쪽 어노테이션은 [AWS Load Balancer Controller](../03-aws-lb-controller.md)에, GENEVE 검사 경로는 [GWLB와 GENEVE](../../security/16-gwlb-geneve-inspection.md)에 있습니다. 관리형 Envoy 로드 밸런서는 [ELB for Envoy](../08-elb-for-envoy.md)에서, WAF 규칙 작성은 [워크북 11](./11-waf-rule-engineering.md)에서 다룹니다.

**준비 조건:** 텍스트 편집기와 위 문서만 있으면 됩니다. AWS 계정도 네트워크 장비도 필요 없습니다. AWS 쪽을 직접 구축하면 로드 밸런서, 데이터 전송, EKS 요금이 발생하며 **그 비용과 정리 책임은 학습자 본인**에게 있습니다.

## 1. 질문을 정하고 읽기

| 읽을 자료 | 자기 말로 답할 질문 |
|---|---|
| [Cisco NX-OS: Configuring Control Plane Policing](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_010111.html), [Junos OS 아키텍처 개요](https://networkingdocs.hpe.com/documentation/us/en/software/junos/junos-overview/topics/concept/junos-software-architecture.html) | 스위치 CPU는 어떤 트래픽을 보게 되며, 그 트래픽은 왜 속도를 제한해야 하는가? |
| [Cisco: How to Choose the Best Router Switching Path](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/13706-20.html) | 도달성 정보(FIB)와 MAC 재작성 정보(adjacency)를 왜 따로 저장하는가? |
| [RFC 2991](https://www.rfc-editor.org/rfc/rfc2991.html), [RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html), [Cisco: CEF polarization](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/116376-technote-cef-00.html) | ECMP 다음 홉 하나가 빠지면 플로가 얼마나 옮겨 가며, 왜 모든 계층의 스위치가 같은 링크를 고를 수 있는가? |
| [LVS: VS/NAT](http://www.linuxvirtualserver.org/VS-NAT.html), [VS/DR](http://www.linuxvirtualserver.org/VS-DRouting.html), [ARP 문제](http://www.linuxvirtualserver.org/docs/arp.html), [`ipvsadm(8)`](https://git.kernel.org/pub/scm/utils/kernel/ipvsadm/ipvsadm.git/plain/ipvsadm.8) | 모드마다 로드 밸런서는 어떤 헤더 필드를 고쳐 쓰고, 응답은 어느 길로 돌아가는가? |
| [NLB 대상 그룹 속성](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html), [How Elastic Load Balancing works](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html) | NLB 대상은 언제 클라이언트 주소를 보고, 언제 로드 밸런서 주소를 보는가? |

읽은 뒤 종이에 L3 스위치 하나와 로드 밸런서 이중화 쌍 하나를 그리고, 3절과 6절의 테이블마다 어디에 있는지(ASIC, CPU, 또는 둘 다) 표시합니다.

<a id="switch-planes"></a>

## 2. 한 장비 안의 세 평면: 제어, 데이터, 관리

Cisco NX-OS 보안 안내서는 스위치를 세 평면으로 나눕니다. **데이터 평면**은 "모든 데이터 트래픽"(all the data traffic)을, **제어 평면**은 "모든 라우팅 프로토콜 제어 트래픽"(all routing protocol control traffic)을 처리하며, **관리 평면**은 장비 관리용 구성 요소(SSH, SNMP 등)를 실행합니다.

| 평면 | 실행 위치 | 만들거나 쓰는 것 | 고장 양상 |
|---|---|---|---|
| 데이터(포워딩) | 라인 카드나 고정형 스위치의 포워딩 ASIC 또는 네트워크 프로세서 | 하드웨어에 프로그래밍된 MAC 테이블, TCAM 엔트리, FIB, adjacency 테이블을 사용 | 엔트리가 틀리거나 없음, 큐가 차서 드롭 |
| 제어 | CPU(슈퍼바이저, 라우팅 엔진) | OSPF, BGP, STP, LACP, ARP를 실행하고 RIB를 만든 뒤 FIB를 하드웨어로 내려보냄 | 수렴 지연, 펀트된 트래픽으로 CPU 과부하 |
| 관리 | CPU | SSH, SNMP, API, 로깅 | 접속 불가, 가시성 상실(포워딩은 계속될 수 있음) |

Juniper도 같은 구분을 씁니다. Routing Engine은 "라우팅 업데이트와 시스템 관리를 제어"하고, Packet Forwarding Engine은 "L2와 L3 패킷 스위칭, 경로 조회, 패킷 포워딩"을 수행합니다. Routing Engine은 "포워딩 테이블이라 부르는 활성 경로 테이블"(a table of active routes, called the forwarding table)을 만들어 Packet Forwarding Engine으로 복사하며, Juniper는 이 테이블을 "라우터의 포워딩을 중단하지 않고" 갱신할 수 있다고 설명합니다.

**CPU에 닿는 트래픽.** 스위치 자신에게 오는 트래픽(라우팅 프로토콜, 자기 주소에 대한 ARP, SSH)과 하드웨어가 처리하지 못하는 예외뿐입니다. Cisco 스위칭 경로 문서는 두 번째 경우를 **펀트(punt)**라 부릅니다. CEF가 "이 패킷을 스위칭할 수 없을 때" 더 느린 소프트웨어 경로로 넘깁니다. 펀트된 패킷 때문에 CPU가 바빠지면 스위치 자신의 BGP나 LACP keepalive를 놓칠 수 있으며, 그래서 4절에서 제어 평면 폴리싱을 더합니다.

**L3 스위치와 라우터의 차이.** "라우터는 라우팅하고 스위치는 스위칭한다"는 이제 쓸모 있는 기준이 아닙니다. 둘 다 FIB로 IP 패킷을 전달합니다. 실제 차이는 설계 강조점이므로 가진 플랫폼의 데이터시트를 읽어야 합니다.

| 특성 | 일반적인 L3 스위치 | 일반적인 라우터 |
|---|---|---|
| 포트 밀도 | 한두 가지 속도의 이더넷 포트 다수 | 포트 수가 적고 종류가 섞임 |
| 포워딩 | 지원 기능에 대해 회선 속도로 동작하는 고정 기능 ASIC 파이프라인 | 패킷당 더 많은 기능을 지원하는 네트워크 프로세서나 소프트웨어 경로 |
| 기능 | VLAN, SVI, ACL, QoS, ECMP. NAT·터널·VPN 규모는 제한적 | 큰 경로 테이블, NAT, IPsec, MPLS, 풍부한 정책 |
| WAN 인터페이스 | 보통 없음 | 시리얼, 통신사 이더넷, 경우에 따라 광·셀룰러 모듈 |
| 버퍼 | 얕고 포트끼리 공유하는 경우가 많음 | WAN 속도 차이를 고려해 더 깊은 경우가 많음 |

이 워크북은 버퍼나 테이블 크기를 적지 않습니다. 플랫폼과 소프트웨어 릴리스마다 다르기 때문입니다. 설계가 어떤 숫자에 의존한다면 그 플랫폼 문서에서 가져와 출처를 남깁니다.

<a id="forwarding-tables"></a>

## 3. 포워딩 테이블: MAC 테이블, TCAM, FIB, adjacency

### MAC(CAM) 테이블

[Part 5 1절](../../basics/06-network-fundamentals-part5.md#device-roles)의 L2 조회는 (VLAN, MAC)을 키로 하는 정확 일치 테이블입니다. 각 프레임의 출발지 MAC을 수신 포트에 **학습**하고, 설정된 에이징 시간 동안 보이지 않은 엔트리는 **에이징**으로 지우며, 목적지를 모르는 프레임(그리고 브로드캐스트)은 VLAN의 모든 포트로 **플러딩**합니다. 정확 일치는 일반적인 이진 CAM이나 해시 테이블로 충분하므로 MAC 테이블을 흔히 CAM 테이블이라 부릅니다. 에이징이나 토폴로지 변경 직후 잠깐의 unknown unicast 플러딩은 정상입니다. 계속되는 플러딩은 증상이며, 한쪽 방향 트래픽이 MAC 엔트리를 갱신하지 않는 비대칭 경로가 흔한 원인입니다.

### TCAM: ACL, QoS, 정책을 위한 3진 일치

**3진(ternary)** CAM은 비트마다 0, 1, "don't care"를 저장합니다. Cisco Catalyst 4500 문서는 출발지 IP 주소 32비트 전체를 "Match"로, 나머지 필드를 모두 "Don't care"로 두는 ACL 엔트리 예를 보여 주며, 이 플랫폼이 "TCAM을 사용해 회선 속도 ACL과 QoS 기능을 지원"한다고 설명합니다. TCAM 조회 한 번은 패킷을 모든 엔트리와 동시에 비교해 우선순위가 가장 높은 일치를 돌려주므로, 엔트리가 많은 ACL도 하나짜리 ACL과 패킷당 시간이 같습니다. 같은 구조가 QoS 분류와 정책 기반 라우팅(PBR)에 쓰이며, 플랫폼에 따라 경로 테이블의 최장 접두사 일치에도 씁니다.

TCAM이 귀한 이유는 매 조회마다 모든 엔트리를 병렬로 비교해 칩 면적과 전력을 많이 쓰기 때문입니다. 그래서 벤더는 기능별 영역으로 나누고 크기를 조정하게 합니다.

- Cisco NX-OS: 하드웨어의 ACL TCAM 영역 크기를 바꿀 수 있습니다. 안내서에 따르면 기본인 atomic 업데이트에서는 TCAM 자원이 부족하면 장비가 오류를 보고하고 ACL 업데이트가 실패하며, non-atomic 업데이트는 "ACL 업데이트가 끝날 때까지 모든 트래픽을 드롭"합니다.
- Cisco Catalyst 4500: "TCAM이 고갈되면 패킷이 CPU 경로로 전달될 수 있으며, 그 패킷의 성능이 떨어질 수 있습니다."
- Junos(QFX): 필터가 사용 가능한 TCAM을 넘으면 "필터는 적용되지 않지만 방화벽 필터 설정의 commit은 CLI에서 완료"됩니다.

세 플랫폼의 세 가지 서로 다른 실패 방식이 핵심입니다. commit이 됐다고 하드웨어에 들어갔다는 증거가 되지 않습니다. 증거는 running configuration이 아니라 플랫폼의 하드웨어 자원 또는 ACL 프로그래밍 출력입니다.

### FIB와 adjacency 테이블

제어 평면은 경로를 골라 RIB에 넣습니다([워크북 02 2절](./02-routing-policy-convergence.md)은 BGP 테이블, 라우팅 테이블, 포워딩 테이블을 구분합니다). 포워딩 평면에는 더 작은 구조 두 개가 필요합니다. Cisco CEF 문서는 "도달성 정보(CEF 테이블)와 포워딩 정보(adjacency 테이블)의 분리"를 설명합니다. FIB는 "이 접두사의 다음 홉은 무엇인가"에 답하고, adjacency는 "특정 인접 호스트나 라우터에 닿기 위한 MAC 헤더 재작성 문자열과 출력 인터페이스"를 담습니다. 둘 다 "라우팅 테이블과 ARP 캐시의 정보로 미리 만들어" 둡니다. 많은 접두사가 adjacency 하나를 공유하므로 다음 홉의 MAC이 바뀌면 수천 개가 아니라 엔트리 하나만 고칩니다.

<a id="worked-lookup"></a>

### 풀이 예: SVI를 거쳐 VLAN 10에서 VLAN 20으로

L3 스위치 하나에 SVI VLAN 10 `10.0.10.1/24`와 SVI VLAN 20 `10.0.20.1/24`가 있고, 둘 다 스위치의 라우터 MAC `SW-MAC`을 씁니다. 액세스 포트 1의 호스트 A(`10.0.10.5`, `MAC-A`)가 액세스 포트 7의 호스트 B(`10.0.20.7`, `MAC-B`)로 보냅니다. A는 이미 게이트웨이 `10.0.10.1`을 `SW-MAC`으로 해석했습니다.

| 단계 | 조회 테이블 | 결과 | 이 단계 뒤 프레임과 패킷 |
|---|---|---|---|
| 1. 포트 1 수신(액세스, VLAN 10) | MAC 테이블: (VLAN 10, `MAC-A`) → 포트 1 학습 | 목적지 `SW-MAC`이 라우터 MAC이므로 L2 조회가 아니라 L3 단계로 감 | dst `SW-MAC`, src `MAC-A`, VLAN 10. IP `10.0.10.5` → `10.0.20.7`, TTL 64 |
| 2. SVI 10의 입력 ACL | TCAM | 허용(또는 라우팅 전에 여기서 드롭) | 변화 없음 |
| 3. 경로 조회 | FIB, 최장 접두사 일치 | VLAN 20에 연결된 `10.0.20.0/24`. `10.0.20.7`의 adjacency | 변화 없음 |
| 4. adjacency 재작성 | adjacency 테이블(ARP로 구성) | 재작성 문자열: dst `MAC-B`, src `SW-MAC`, 출력 VLAN 20 | dst `MAC-B`, src `SW-MAC`, VLAN 20. IP 그대로, **TTL 63**, 헤더 체크섬 재계산 |
| 5. 출력 L2 조회 | MAC 테이블: (VLAN 20, `MAC-B`) → 포트 7 | 알려진 유니캐스트, 포트 하나 | 같음 |
| 6. 출력 ACL과 큐 | TCAM, 이어서 포트의 출력 큐 | 허용. 액세스 포트로 태그 없이 송신 | 같음 |

4단계에서 `10.0.20.7`의 ARP 엔트리가 없으면 하드웨어에 재작성 문자열이 아직 없으므로 패킷은 CPU로 펀트되고 CPU가 ARP 요청을 보냅니다. 그 사이에 도착한 패킷을 잡아 두는지 버리는지는 플랫폼마다 다릅니다. [Part 5의 router-on-a-stick](../../basics/06-network-fundamentals-part5.md#vlan-trunk)과 비교하면, TTL과 MAC 재작성은 같지만 트렁크를 오르내리지 않고 스위치 ASIC 안에서 일어납니다. IP 주소는 바뀌지 않습니다. 주소를 바꾸는 것은 NAT뿐이며, 7절에서 로드 밸런서가 그 일을 합니다.

<a id="l3-features"></a>

## 4. L3 스위치 기능과 한계

### SVI, 라우티드 포트, 서브인터페이스

| 인터페이스 | 정체 | 대표 용도 |
|---|---|---|
| SVI(VLAN 인터페이스) | VLAN 전체를 위한 가상 L3 인터페이스. VLAN의 어느 포트에서나 닿음 | 액세스 포트 호스트의 기본 게이트웨이, VLAN 간 라우팅 |
| 라우티드 포트 | L2 스위칭에서 빼내 IP 주소를 준 물리 포트 | 라우티드(스파인-리프) 패브릭의 지점 간 업링크. 그 링크에는 STP가 없음 |
| 서브인터페이스 | 라우티드 포트 위에서 802.1Q 태그마다 하나씩 두는 L3 인터페이스 | router-on-a-stick, 링크 하나로 여러 VRF나 고객과 피어링 |

<a id="ecmp-hashing"></a>

### ECMP와 해싱

비용이 같은 다음 홉이 여러 개면 스위치는 한 플로의 패킷 순서를 뒤섞지 않으면서 트래픽을 나눠야 합니다. 그래서 플로를 식별하는 필드(흔히 5-tuple: 프로토콜, 출발지·목적지 IP, 출발지·목적지 포트)를 해시해 결과를 다음 홉에 대응시키며, 한 플로는 항상 경로 하나를 탑니다. [RFC 2991](https://www.rfc-editor.org/rfc/rfc2991.html)과 [RFC 2992](https://www.rfc-editor.org/rfc/rfc2992.html)는 다음 홉이 추가되거나 빠질 때 옮겨 가는 플로의 비율로 대응 방식을 비교합니다.

| 방식 | 다음 홉 선택 | N개 중 하나가 바뀔 때 영향받는 플로 |
|---|---|---|
| Modulo-N | 해시 mod N | (N−1)/N, 가장 큼 |
| Hash-threshold | 다음 홉마다 해시 공간의 같은 크기 구간을 맡음 | 1/4에서 1/2 사이 |
| HRW(highest random weight) | 다음 홉마다 해시로 가중치를 구해 가장 큰 것을 고름 | 1/N. 대신 조회당 작업량이 약 N배 |

두 가지 결과가 따라옵니다. 첫째, 큰 플로 하나는 경로를 둘 이상 쓰지 못합니다. LAG에서 플로 하나가 링크 하나만 쓰는 것과 같은 한계입니다([Part 5 3절](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)). 둘째, **polarization**입니다. Cisco는 CEF polarization을 "해시 알고리즘이 특정 경로를 고르는 효과"로 정의하며, 원인은 연속된 계층에서 "같은 해시 알고리즘과 같은 해시 입력"을 쓰는 것입니다. 1계층이 왼쪽 업링크로 보낸 플로 집합은 이미 걸러진 상태로 2계층에 도착하고, 2계층이 똑같이 해시하면 그 플로를 모두 자기 왼쪽 업링크로 보내 나머지 링크는 놉니다. Cisco의 해결책은 계층마다 해시 입력을 다르게 하거나, "계층마다 ECMP 링크 수를 짝수와 홀수로 번갈아" 두거나, 해시에 라우터별 값("universal ID")을 더하는 것입니다. AWS 쪽 대응인 VPN 터널 위 Transit Gateway ECMP는 [워크북 07](./07-wan-hybrid-connectivity.md) 3절에 있습니다.

### 하드웨어 ACL

ACL은 TCAM 엔트리로 컴파일됩니다(3절). 한계는 TCAM 용량, 일부 기능(포트 범위, 객체 그룹)이 엔트리 여러 개로 늘어나는 방식, 변경 시 업데이트 동작입니다. 상태 없는 하드웨어 ACL은 패킷 하나만 보고 판단하므로 응답 트래픽에도 별도 허용이 필요합니다. [Part 5 7절](../../basics/06-network-fundamentals-part5.md#cloud-mapping)의 VPC 네트워크 ACL과 같은 교훈입니다. 상태 기반 방화벽이나 로드 밸런서는 대신 세션 테이블을 유지합니다.

### 제어 평면 폴리싱(CoPP)

Cisco는 "CoPP가 제어 평면을 보호하고 데이터 평면과 분리한다"고 설명합니다. CoPP가 다루는 위협은 "보통 슈퍼바이저 모듈이나 CPU로 향하는 높은 속도의 트래픽"이며, 두 가지 수단은 "폴리싱과 속도 제한"입니다. 장비는 "슈퍼바이저 모듈이 압도되지 않도록 패킷을 폴리싱"합니다. NX-OS에서는 설정 시 아무 옵션도 고르지 않으면 "strict 폴리싱을 적용"합니다(`copp-system-p-policy-strict` 정책). 운영상 결과는 두 가지입니다. 지나치게 엄격한 CoPP 클래스는 버스트 때 정상 ARP나 BGP를 버려 프로토콜 플랩처럼 보이게 하고, 스위치 자기 주소로 보내는 `ping`은 포워딩 경로가 아니라 CPU 경로를 잽니다.

### Store-and-forward와 cut-through

Cisco Nexus 9000 안내서가 두 모드를 정의합니다. **Cut-through**(이 플랫폼의 기본값)는 "패킷 헤더의 목적지 정보를 읽자마자" 전달을 시작하고, **store-and-forward**는 "전달하기 전에 프레임마다 CRC 오류를 검사"하며 이 모드에서는 "FCS 오류가 있는 패킷은 드롭"됩니다. 또한 "포트가 과다 구독되어 입력 속도가 출력 포트의 스위칭 용량보다 크다고 판단하면" 그 포트에서 store-and-forward가 "자동으로 활성화"됩니다(예: 10G 입력, 1G 출력). 그래서 손상된 프레임이 cut-through 스위치를 지나 더 멀리 갈 수 있습니다. Cisco의 Nexus 9000 CRC 추적 기술 노트가 그 과정을 설명합니다. 스위치는 전달 전에 FCS를 검사할 수 없으므로 CRC를 일부러 잘못된 값으로 바꾸고(CRC "stomping"), 프레임의 나머지를 전달하며, 자기 수신 인터페이스의 입력 오류나 CRC 오류 카운터를 올립니다. 다음 cut-through 장비도 이 stomped 프레임을 다시 세므로, 오류를 보고하는 스위치가 반드시 원인은 아닙니다. NX-OS 10.2(1)부터는 별도의 stomped CRC 카운터로 두 경우를 구분합니다. 한 홉씩 거슬러 올라가 오류가 stomped가 아닌 첫 수신 포트를 찾고, 그 링크를 점검합니다.

### 버퍼와 마이크로버스트

여러 입력 포트가 같은 순간 하나의 출력 포트로 보내면 스위치는 패킷을 큐에 쌓습니다. **마이크로버스트**는 이런 과부하가 마이크로초에서 밀리초 단위로만 지속되는 현상입니다. 큐가 넘쳐 패킷이 드롭되는데도 1분 평균 사용률 그래프에서는 링크가 한가해 보입니다. 증거는 사용률 그래프가 아니라 그 포트의 출력 discard 또는 큐 드롭 카운터입니다. 버퍼 구조와 크기는 플랫폼마다 다르며 여기서 검증하지 않았습니다.

<a id="mlag-vpc"></a>

## 5. 섀시형, 고정형, 스태킹, MLAG

**섀시형** 스위치에는 슈퍼바이저 모듈(제어 평면, 흔히 이중화), 라인 카드(포트와 포워딩 ASIC), 카드 사이의 스위칭 패브릭이 있고, **고정형** 스위치는 이 모두가 한 장비에 들어 있습니다. **스택**은 고정형 스위치 여러 대를 스태킹 링크로 묶어 제어 평면 하나를 가진 스위치 한 대처럼 동작하게 하며, 그래서 소프트웨어 결함이나 업그레이드 하나가 모든 멤버에 영향을 줄 수 있습니다.

**MLAG**(멀티 섀시 링크 집선. Cisco의 구현은 vPC)는 제어 평면을 두 개로 유지하면서 아래 장비에는 LACP 상대 하나로 보이게 합니다. 그래서 서버나 액세스 스위치가 두 스위치로 가는 링크를 묶을 수 있고([Part 5의 LACP](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)) STP가 아무것도 막지 않습니다. Cisco NX-OS 안내서에 따르면 vPC는 Nexus 9000 스위치 두 대에 물리적으로 연결된 링크를 제3의 장비가 하나의 포트 채널로 보게 합니다. **피어 링크**는 "vPC 피어 장비 간 상태를 동기화하는 링크"이고, **peer-keepalive** 링크는 "vPC 피어의 생존을 감시"하며 "이 링크로는 데이터나 동기화 트래픽이 흐르지 않습니다". keepalive로 상대가 살아 있음을 확인한 상태에서 피어 링크가 끊어지면 "secondary vPC 장비가 루프와 트래픽 유실·플러딩을 막기 위해 자기 장비의 vPC 포트를 모두 비활성화"합니다. 이 규칙이 스플릿 브레인, 즉 두 스위치가 서로 다른 MAC·ARP 상태로 각자 전달하는 상황을 막습니다.

로드 밸런서 이중화 쌍(9절)도 같은 문제를 같은 방식으로 풉니다. 별도의 하트비트 경로를 두고, 둘이 합의하지 못할 때 어느 쪽이 멈출지 규칙을 정합니다.

<a id="slb-vocabulary"></a>

## 6. "L4 스위치"의 용어

한국의 기업·금융 데이터센터에서 **L4 스위치**는 서버 로드 밸런서(SLB) 어플라이언스를 가리키는 현장 용어이고, HTTP까지 다루는 장비는 "L7 스위치" 또는 ADC(application delivery controller)라고 부릅니다. F5, Citrix(NetScaler), Radware(Alteon), A10 Networks, 파이오링크(Piolink) 같은 벤더 제품이 이 역할을 합니다. 명령 문법은 제품마다 다르므로 이 워크북은 벤더 중립 용어를 쓰고, 구체적인 참조 구현이 필요할 때는 문서가 공개된 Linux IPVS(LVS)와 HAProxy를 씁니다.

| 용어 | 뜻 | 참조 구현 |
|---|---|---|
| VIP(가상 IP)와 서비스 포트 | 클라이언트가 접속하는 주소와 포트. 예: `10.0.200.100:443` | IPVS 가상 서비스 `-t host:port` |
| 리얼 서버, 풀(그룹) | VIP 뒤의 서버들. 서버마다 IP, 포트, 가중치를 가짐 | IPVS 리얼 서버, HAProxy `server` 줄 |
| 헬스 체크 | 실패한 리얼 서버를 빼는 프로브. **L3**(ICMP echo. 호스트가 응답한다는 것만 증명), **L4**(TCP 연결. 무언가 대기 중임을 증명), **L7**(기대 상태 코드나 내용이 있는 HTTP 요청. 애플리케이션이 응답함을 증명) | HAProxy `check`는 "연결을 맺을 수 있으면" 서버를 사용 가능으로 보고, `option httpchk`를 쓰면 "2xx와 3xx 응답을 정상"으로 봄 |
| 스케줄링 | 새 연결이 서버를 고르는 방법: 라운드 로빈, 가중 라운드 로빈, 최소 연결, 가중 최소 연결, 출발지·목적지 해시 | IPVS `rr`, `wrr`, `lc`, `wlc`(기본값), `sh`, `dh`, `mh`(Maglev 해싱) |
| 지속성(persistence, stickiness) | 같은 클라이언트의 이후 연결을 같은 서버로 보냄. **출발지 IP** 기준(모든 프로토콜, 하지만 NAT 하나 뒤의 많은 사용자에게는 깨짐) 또는 삽입한 **쿠키** 기준(HTTP만) | IPVS `-p [timeout]`, 기본 300초. HAProxy `cookie <name> insert`는 "클라이언트에게 쿠키가 아직 없으면" 삽입 |
| 세션(연결) 테이블 | 연결별 상태: 클라이언트 IP:포트, VIP:포트, 선택된 서버, NAT 매핑, TCP 상태, 타이머 | IPVS는 연결 해시 테이블을 두고 연결이 "종료되거나 타임아웃되면" 엔트리를 지움 |

**지속성 테이블**은 세션 테이블과 별개입니다. 지속성 테이블은 클라이언트(예: 출발지 IP)를 지속성 타임아웃 동안 서버 하나에 연결 단위를 넘어 대응시키고, 세션 엔트리는 연결 하나가 살아 있는 동안만 존재합니다.

<a id="lb-forwarding-modes"></a>

## 7. 포워딩 모드와 헤더 추적

세 가지 고전적 모드는 **로드 밸런서가 무엇을 고쳐 쓰는가**가 다르고, 그래서 **응답이 어느 길로 돌아오는가**가 다릅니다. IPVS는 이름을 그대로 붙입니다. `-m` masquerading(NAT), `-g` gatewaying(direct routing, `ipvsadm`의 기본값), `-i` IP-in-IP 터널링입니다.

주소: 사용자 LAN의 클라이언트 `10.1.20.50`(라우터를 거쳐 데이터센터에 닿음), 임시 포트 `51000`.

### 인라인 NAT(목적지만 변환, 게이트웨이 모드)

로드 밸런서가 두 서브넷 **사이**에 있습니다. 앞쪽에 VIP `10.0.100.10:443`, 뒤쪽에 `8443`으로 대기하는 리얼 서버 `10.0.200.11`과 `10.0.200.12`가 있고, 로드 밸런서 뒤쪽 주소 `10.0.200.1`이 **리얼 서버의 기본 게이트웨이**입니다. LVS 문서는 이 조건을 "리얼 서버의 기본 경로는 가상 서버여야 한다"고 적습니다. LVS는 이 모드를 VS/NAT(`ipvsadm -m`)라고 부르고, half NAT라고 부르는 자료도 있습니다. DPVS가 말하는 full NAT(FNAT)와는 다릅니다. FNAT는 두 주소를 모두 바꾸며, DPVS 문서는 "Fullnat 포워딩 모드에서는 원래 클라이언트 주소가 DPVS의 로컬 주소로 대체된다"고 적습니다. 이것이 아래의 원암 SNAT입니다. "원암"은 토폴로지를, "full NAT"는 변환 방식을 가리킵니다.

| 구간 | 출발지 IP:포트 | 목적지 IP:포트 | 누가 무엇을 고쳤나 | L2와 TTL |
|---|---|---|---|---|
| 클라이언트 → LB | `10.1.20.50:51000` | `10.0.100.10:443` | 아직 없음 | src MAC = 마지막 라우터, dst MAC = LB 앞쪽. TTL은 지나온 라우터마다 이미 줄어 있음 |
| LB → 서버 | `10.1.20.50:51000` | `10.0.200.11:8443` | LB: 목적지(DNAT), 세션 엔트리 생성 | src MAC = LB 뒤쪽, dst MAC = 서버. TTL −1(LB가 라우팅함) |
| 서버 → LB(응답, 기본 게이트웨이 경유) | `10.0.200.11:8443` | `10.1.20.50:51000` | 없음. 서버는 **실제 클라이언트 주소**를 봄 | src MAC = 서버, dst MAC = LB 뒤쪽(서버의 게이트웨이). TTL은 서버가 정함 |
| LB → 클라이언트 | `10.0.100.10:443` | `10.1.20.50:51000` | LB: 세션 엔트리로 출발지를 VIP로 되돌림 | src MAC = LB 앞쪽, dst MAC = 클라이언트 쪽 다음 라우터. TTL −1 |

### 원암 SNAT(one-armed 구성)

로드 밸런서가 L3 스위치의 VLAN 하나에 서버와 같은 세그먼트로 붙어 있고, 서버는 L3 스위치 `10.0.200.1`을 게이트웨이로 그대로 씁니다. VIP는 `10.0.200.100:443`, 로드 밸런서의 변환 주소는 `10.0.200.5`입니다.

| 구간 | 출발지 IP:포트 | 목적지 IP:포트 | 누가 무엇을 고쳤나 | L2와 TTL |
|---|---|---|---|---|
| 클라이언트 → LB | `10.1.20.50:51000` | `10.0.200.100:443` | 아직 없음 | L3 스위치가 라우팅: src MAC = 스위치 SVI, dst MAC = LB. 스위치에서 TTL −1 |
| LB → 서버 | `10.0.200.5:40001` | `10.0.200.11:8443` | LB: 목적지**와** 출발지(자기 주소로 SNAT, 새 포트) | 같은 VLAN: src MAC = LB, dst MAC = 서버. TTL은 제품에 따름(NAT 포워더는 줄이고, 풀 프록시는 자기 TTL로 새 패킷을 보냄) |
| 서버 → LB | `10.0.200.11:8443` | `10.0.200.5:40001` | 없음. 응답의 목적지가 LB이므로 서버 게이트웨이와 상관없이 LB로 돌아감 | 같은 서브넷이라 게이트웨이를 거치지 않음: src MAC = 서버, dst MAC = LB. TTL은 서버가 정함 |
| LB → 클라이언트 | `10.0.200.100:443` | `10.1.20.50:51000` | LB: 세션 엔트리로 두 주소를 모두 되돌림 | src MAC = LB, dst MAC = 스위치 SVI(LB의 게이트웨이). TTL은 LB → 서버 구간과 같은 규칙 |

F5 교육 자료는 SNAT를 "원암 구성의 핵심 요소로, 서버가 클라이언트에게 직접 응답하는 것을 막는다"고 설명하고, 클러스터링 안내서는 SNAT Auto Map을 켜면 "각 서버 응답이 원래 장비를 거쳐 돌아온다"고 적습니다. 대가는 **서버가 클라이언트가 아니라 `10.0.200.5`를 본다**는 점입니다. L7에서는 로드 밸런서가 `X-Forwarded-For`를 붙일 수 있지만, L4에서는 서버가 PROXY protocol 헤더(8절)를 받지 않는 한 클라이언트 주소가 사라집니다. 변환 주소는 16비트 포트를 쓰는 PAT 풀이기도 하므로 서버 포트 하나로 동시 연결이 아주 많으면 고갈됩니다([Part 5 5절](../../basics/06-network-fundamentals-part5.md#nat-pat-cgnat)).

<a id="dsr"></a>

### DSR(direct server return, direct routing)

로드 밸런서와 서버가 L2 세그먼트 하나를 공유합니다. VIP `10.0.200.100`을 로드 밸런서**와** 각 서버의 루프백(또는 dummy 인터페이스)에 설정합니다. 로드 밸런서는 서버를 고른 뒤, LVS 설명에 따르면 "데이터 프레임의 MAC 주소만 선택한 서버의 것으로 바꿔 LAN에 다시 내보냅니다".

| 구간 | 출발지 IP:포트 | 목적지 IP:포트 | L2와 TTL |
|---|---|---|---|
| 클라이언트 → LB | `10.1.20.50:51000` | `10.0.200.100:443` | L3 스위치가 라우팅: src MAC = 스위치 SVI, dst MAC = LB. 스위치에서 TTL −1 |
| LB → 서버 | `10.1.20.50:51000` | `10.0.200.100:443`(그대로) | LB: src MAC = LB, dst MAC = 서버 1의 MAC. IP 헤더는 손대지 않으므로 TTL도 그대로 |
| 서버 → 클라이언트(직접, `10.0.200.1` 경유) | `10.0.200.100:443` | `10.1.20.50:51000` | 서버가 루프백의 VIP로 응답: src MAC = 서버, dst MAC = 스위치 SVI. TTL은 서버가 정함 |

조건 세 가지가 따라옵니다.

- **ARP 억제.** 서버가 VIP에 대한 ARP에 응답하면 "VIP로 가는 패킷이 어떤 때는 로드 밸런서로, 어떤 때는 리얼 서버로" 가서 연결이 깨집니다. 로드 밸런서만 응답해야 합니다. Linux에서 `arp_ignore=1`은 "대상 IP가 수신 인터페이스에 설정된 로컬 주소일 때만" 응답하므로 `lo`의 VIP를 `eth0`에서 알리지 않고, `arp_announce=2`는 자기 ARP 요청의 출발지로 "항상 그 대상에 가장 알맞은 로컬 주소"를 쓰게 해 VIP를 광고하지 않습니다([커널 ip-sysctl](https://docs.kernel.org/networking/ip-sysctl.html)).
- **같은 L2 세그먼트.** MAC만 바꾸므로 LVS 문서는 로드 밸런서와 각 서버가 "끊김 없는 하나의 LAN 세그먼트로 직접 연결"되어야 한다고 요구합니다. IPVS 터널링 모드(`-i`)는 패킷을 서버로 캡슐화해 이 제약을 없앱니다.
- **L7 불가.** 로드 밸런서는 응답을 보지 못합니다. LVS는 DR과 TUN에서 "LinuxDirector는 클라이언트에서 서버로 가는 반쪽 연결에만 있다"고 적습니다. 로드 밸런서는 TCP 연결의 종단점이 아닙니다. TCP 핸드셰이크를 마치는 쪽은 서버이므로 로드 밸런서는 HTTP 요청이 생기기 전인 SYN 시점에 서버를 고릅니다. 그래서 요청 내용으로 라우팅하지 못하고, 쿠키나 헤더를 넣지 못하고, TLS를 오프로드하지 못하고, 응답 코드도 보지 못합니다. DSR의 장점은 보통 더 큰 방향인 응답 대역폭이 로드 밸런서를 거치지 않는다는 것입니다.

<a id="return-symmetry"></a>

### 복귀 경로 대칭

| | 인라인 NAT(목적지만 변환) | 원암 SNAT | DSR |
|---|---|---|---|
| LB가 고쳐 쓰는 것 | 들어올 때 목적지 IP(와 포트), 나갈 때 출발지 | 양방향 모두 출발지와 목적지 | 목적지 MAC만 |
| 서버 게이트웨이 조건 | 로드 밸런서여야 함 | 무엇이든 됨(응답 목적지가 LB) | 아무 라우터. LB가 아님 |
| 서버가 클라이언트 IP를 봄 | 예 | 아니요(XFF나 PROXY protocol 필요) | 예 |
| LB가 응답을 봄 | 예 | 예 | 아니요 |
| L7 기능 | 제품이 프록시하면 가능 | 제품이 프록시하면 가능 | 불가 |

인라인 NAT 모드는 **복귀 경로가 비대칭이면 깨집니다**. 서버가 다른 라우터를 거쳐 사용자 LAN으로 가는 두 번째 경로를 얻었다고 합시다(새 관리용 기본 경로, 장애 처리 중 추가한 정적 경로, 로드 밸런서를 건너뛰는 ECMP). 그러면 응답은 출발지 `10.0.200.11:8443`으로 나가 로드 밸런서를 지나지 않으므로 아무도 VIP로 되돌려 주지 않습니다. 클라이언트 TCP 스택은 접속한 적 없는 주소에서 온 SYN-ACK을 받아 자기 연결과 대응시키지 못하고, 연결은 재시도하다 실패합니다. 그동안 로드 밸런서의 세션 엔트리는 응답을 받지 못한 채 타임아웃됩니다. 원암 SNAT는 구조상 이 문제가 없으므로, 로드 밸런서가 서버 게이트웨이가 되면 안 될 때 흔히 고릅니다. 같은 대칭 규칙은 GWLB 뒤 검사 어플라이언스를 포함한 모든 상태 기반 중간 장비에 적용됩니다([GWLB와 GENEVE](../../security/16-gwlb-geneve-inspection.md) 3절).

<a id="l4-vs-l7"></a>

## 8. L4와 L7: 연결 분리, TLS, 클라이언트 IP

NAT나 DSR 모드의 **L4** 로드 밸런서는 클라이언트 패킷을 전달합니다. TCP 연결은 클라이언트에서 서버까지 하나이며, 로드 밸런서는 헤더를 고쳐 쓰고 상태만 추적합니다. **L7** 로드 밸런서는 **프록시**입니다. 클라이언트의 TCP(보통 TLS까지) 연결을 종단(terminate)하고 서버로 별도 연결을 열므로, 시퀀스 번호, 윈도, 타임아웃이 다른 연결 두 개가 생깁니다. 많은 L4 스위치 제품은 VIP마다 둘 중 하나를 고를 수 있으며, 고른 모드가 가능한 기능을 정합니다.

| 기능 | L4 전달 | L7 프록시 |
|---|---|---|
| 판단 입력 | 연결 시작 시 5-tuple | 요청마다 호스트, 경로, 헤더, 쿠키 |
| TCP 연결 | 종단 간 하나 | 둘(클라이언트 쪽, 서버 쪽). 서버 쪽은 여러 클라이언트가 재사용할 수 있음 |
| TLS | 그대로 통과. 인증서는 서버에 있음 | LB에서 종료(오프로드), 필요하면 서버로 다시 암호화 |
| 지속성 | 출발지 IP(또는 출발지 해시) | 쿠키 삽입이나 애플리케이션 쿠키, 그리고 출발지 IP |
| 서버가 보는 클라이언트 IP | 모드가 보존하면 패킷 출발지(인라인 NAT, DSR) | 패킷 수준에서는 사라짐. 헤더로 전달 |

**클라이언트 주소 전달.** 프록시는 `X-Forwarded-For`를 붙일 수 있습니다. 이 헤더는 표준이 아니며, 같은 목적의 `Forwarded` 헤더를 [RFC 7239](https://www.rfc-editor.org/rfc/rfc7239.html)가 표준화했습니다. AWS ALB 문서는 `X-Forwarded-For` 항목이 "네트워크 안에서 적절히 보호된 시스템이 추가한 경우에만 신뢰할 수 있다"고 경고합니다. 클라이언트도 자기 값을 보낼 수 있으므로 서버는 첫 항목이 아니라 마지막 신뢰할 수 있는 프록시가 추가한 항목을 읽어야 합니다.

HTTP가 아닌 프로토콜이나 로드 밸런서가 복호화하지 않는 TLS 스트림에서는 **PROXY protocol**이 주소를 전달합니다. 명세는 "연결 시작자가 각 연결의 맨 앞에 두는" 헤더에 출발지·목적지 주소와 포트를 담도록 정의합니다. 버전 1은 사람이 읽을 수 있는 텍스트이고, 버전 2는 이진 형식이며 "프로토콜 서명을 담은 고정 12바이트 블록으로 시작"합니다. 이 프로토콜은 "의도적으로 상태가 없어서" 송신자가 수신자를 기다리지 않습니다. 그래서 헤더를 기대하지 않는 서버는 그것을 애플리케이션 데이터로 읽어 요청을 실패시킵니다. 헬스 체크를 포함해 양쪽을 함께 켜야 합니다(10절).

<a id="lb-ha"></a>

## 9. 이중화 쌍: VIP 페일오버, 세션 동기화, 살아남는 것

L4 스위치는 거의 언제나 VIP를 공유하는 **액티브-스탠바이 쌍**으로 배치합니다. 1차 홉 이중화 프로토콜과 같은 발상입니다([Part 5의 VRRP](../../basics/06-network-fundamentals-part5.md#stp-lacp-fhrp)). 제품에 따라 VRRP 자체를 쓰거나 전용 하트비트 링크 위의 벤더 프로토콜을 씁니다.

1. **장애 탐지.** 스탠바이가 탐지 시간 동안 하트비트를 받지 못합니다. VRRPv3([RFC 9568](https://www.rfc-editor.org/rfc/rfc9568.html))에서는 `Active_Down_Interval`이며, Part 5가 계산한 기본값으로 약 3.61초입니다.
2. **주소 인수.** 새 액티브 노드가 VIP와, VRRP라면 가상 MAC을 가져갑니다. RFC 9568은 Active가 되는 라우터가 IPv4 주소마다 "가상 라우터 MAC 주소를 담은 gratuitous ARP 메시지를 브로드캐스트"하도록 요구합니다. VRRP의 가상 MAC을 쓰면 IP와 MAC의 대응이 바뀌지 않으므로, 이 메시지는 주로 학습 스위치가 그 MAC을 새 포트에서 다시 학습하게 하는 역할을 합니다. RFC 9568도 "Active 라우터로 전환한 직후 MAC 학습을 갱신하는 메시지를 보내도록" 요구합니다. 장비마다 자기 MAC으로 VIP를 옮기는 제품은 다릅니다. L3 스위치를 포함한 모든 ARP 캐시가 새 대응을 받아들여야 합니다.
3. **기존 연결 유지.** 여기에는 **상태 동기화**가 필요합니다. IPVS에는 커널 안의 동기화 데몬이 있습니다. "주 로드 밸런서의 master 데몬이 연결 변경을 주기적으로 멀티캐스트하고, backup 데몬이 받아 대응하는 연결을 만듭니다". 그래서 인수 뒤 backup은 "거의 모든 연결의 상태"를 갖습니다. LVS 문서는 연결마다 보내야 할 정보로 `<Protocol, CIP:CPort, VIP:VPort, RIP:RPort, Flags, State>`를 듭니다.

**페일오버 뒤 살아남는 것:**

| 세션 종류 | 연결 동기화가 있을 때 | 동기화가 없을 때 |
|---|---|---|
| 인라인 NAT나 원암 SNAT를 거치는 L4 연결 | 대개 계속됨. backup에 변환 엔트리가 있음. 마지막 동기화 메시지 이후 바뀐 연결은 깨질 수 있음("거의 모든") | 깨짐. backup에는 중간 패킷을 위한 변환이 없으므로 클라이언트가 다시 연결해야 함 |
| DSR의 L4 연결 | backup이 다음 패킷을 같은 서버로 보내면 계속됨(동기화된 엔트리 또는 결정적 해시) | backup의 해시가 같은 서버를 고를 때만 살아남음 |
| L7 또는 TLS를 종료하는 연결 | 로드 밸런서 자체가 TCP·TLS 종단이므로 테이블 엔트리만으로는 소켓과 TLS 상태가 옮겨 가지 않음. 벤더가 완전 미러링을 문서화하지 않았다면 깨진다고 봄(여기서 검증하지 않음) | 깨짐 |
| 지속성 기록(출발지 IP → 서버) | 제품이 지속성 테이블도 동기화할 때만 살아남음. 확인 필요. IPVS는 동기화함: `sync_persist_mode` 0(기본값)은 "모든 유형의 연결"을 동기화하고, 1은 지속성 서비스의 일반 연결을 건너뛰고 "지속성 템플릿만" 동기화함([커널 ipvs-sysctl](https://docs.kernel.org/networking/ipvs-sysctl.html)) | 사라짐. 다음 연결이 다른 서버로 갈 수 있음 |
| HTTP 쿠키 지속성 | 살아남음. 서버 정보가 클라이언트 쿠키에 있음 | 살아남음 |

이 표에서 실무 시험 두 가지가 나옵니다. 새 요청만이 아니라 오래 유지되는 연결(파일 전송이나 WebSocket)로 페일오버를 재고, 장비마다 자기 MAC으로 VIP를 옮기는 제품이라면 gratuitous ARP가 실제로 L3 스위치의 ARP 엔트리를 갱신했는지 확인합니다. 그곳의 오래된 ARP 엔트리는 "스탠바이가 넘겨받았는데 몇 분 동안 아무것도 안 된다"의 전형적인 원인입니다.

<a id="aws-mapping"></a>

## 10. AWS와 EKS에 대응시키기

[Part 5 7절](../../basics/06-network-fundamentals-part5.md#cloud-mapping)은 이미 기본 게이트웨이와 SVI를 VPC 라우터와 라우팅 테이블에, FHRP를 "직접 구성하지 않음"에, 상태 기반 방화벽을 보안 그룹에, 라우터 ACL을 네트워크 ACL에 대응시켰습니다. 아래 표는 이 워크북의 스위칭과 로드 밸런싱 개념을 더합니다. 이 과정의 로드 밸런서는 모두 **internal**이며 노드는 "사설 IP 주소만" 가집니다. 인터넷 사용자가 서비스에 닿아야 한다면 공개 진입점은 CloudFront에서 VPC 오리진을 거쳐 internal ALB로 가는 경로 하나뿐입니다([워크북 08](./08-cdn-edge-delivery.md#edge-origin-path)).

| 온프레미스 개념 | AWS 대응 | 다른 점(AWS 문서 기준) |
|---|---|---|
| 서브넷 게이트웨이인 SVI, 하드웨어 FIB | VPC 라우터, 서브넷 라우팅 테이블 | 직접 관리하는 ARP 상의 게이트웨이가 없음. [Part 5 7절](../../basics/06-network-fundamentals-part5.md#cloud-mapping) 참고 |
| 업링크 ECMP | VPN 연결의 Transit Gateway ECMP | VPN ECMP 지원 옵션과 동적 라우팅이 필요. "서로 다른 연결 유형 사이에서는 ECMP를 지원하지 않고", AS-path relax도 지원하지 않음. 자세한 내용은 [워크북 07](./07-wan-hybrid-connectivity.md) |
| L4 스위치 VIP | internal **NLB** | VIP가 DNS 이름이 됨. ELB가 "가용 영역마다 네트워크 인터페이스"를 만들고 각자 고정 사설 IP를 가지며, DNS 레코드 TTL은 60초 |
| L4 스케줄링 | NLB 플로 해시 | 고를 알고리즘이 없음. "프로토콜", 출발지 IP와 포트, 목적지 IP와 포트, "TCP 시퀀스 번호"에 대한 플로 해시를 쓰고, TCP 연결 하나는 "연결이 끝날 때까지" 대상 하나에 머묾 |
| 출발지 IP 지속성 | NLB `stickiness.type` = `source_ip` | TLS·QUIC 리스너는 지원하지 않음. NAT 하나 뒤의 클라이언트는 모두 대상 하나로 감. 대상 상태나 구성이 바뀌면 로드 밸런서가 "고정 세션을 초기화할 수 있음" |
| 서버가 보는 클라이언트 IP | NLB `preserve_client_ip.enabled` | 기본값: instance 대상은 켜짐, UDP를 쓰는 IP 대상은 켜짐, TCP·TLS를 쓰는 IP 대상은 **꺼짐**. "대상에 transit gateway를 거쳐 닿는" 경우는 지원하지 않음. 켜져 있으면 NAT 루프백(대상이 자기 NLB로 접속)을 지원하지 않음 |
| L4 VIP의 PROXY protocol | NLB `proxy_protocol_v2.enabled` | NLB가 v2 헤더를 앞에 붙이고 기존 헤더를 지우지 않으므로 대상이 여러 개를 받을 수 있음. 헬스 체크 연결에도 헤더가 붙음(클라이언트 정보 없이) |
| L7 ADC(쿠키 삽입, XFF, TLS 오프로드) | internal **ALB** | 우선순위 순서로 리스너 규칙 평가. `X-Forwarded-For` 처리 모드 기본값 `append`. 대상 쪽 연결 다중화. 기간 기반 쿠키 `AWSALB`(로드 밸런서 생성) 또는 애플리케이션 기반 쿠키. 고정 세션에는 교차 영역 로드 밸런싱이 필요 |
| L7 스케줄링 | ALB `load_balancing.algorithm.type` | `round_robin`(기본값), `least_outstanding_requests`, `weighted_random` |
| L3·L4·L7 헬스 체크 | 대상 그룹 헬스 체크 | NLB: 기본 TCP, 간격 30초, healthy 임곗값 5, unhealthy 2, HTTP 매처 `200-399`. ALB: 기본 HTTP `GET`, 경로 `/`, 타임아웃 5초, 간격 30초, 매처 `200`. ICMP 옵션 없음. 모든 대상이 실패하면 둘 다 **fail open**으로 모든 대상에 보냄 |
| 연결 드레이닝 | 등록 취소 지연(deregistration delay) | 기본 300초(범위 0~3600) |
| 세션 테이블 타임아웃 | NLB TCP 유휴 타임아웃 | 기본 350초(TCP 리스너는 변경 가능, TLS 리스너는 고정) |
| 인라인 보안 체인(LB와 서버 사이 방화벽, IPS) | GWLB 엔드포인트와 **GWLB** | L3에서 동작하고 모든 포트를 수신하며, 5-tuple(기본값), 3-tuple, 2-tuple로 플로 고정을 유지하고, 어플라이언스와 "포트 6081의 GENEVE 프로토콜"로 통신. [GWLB와 GENEVE](../../security/16-gwlb-geneve-inspection.md) 참고 |
| 액티브-스탠바이 쌍, VIP 페일오버 | 여러 AZ의 로드 밸런서 노드 | gratuitous ARP도 VIP 이동도 없음. NLB는 대상 그룹에 정상 대상이 없는 영역의 IP를 DNS에서 뺌. ALB는 최소 두 AZ가 필요. 교차 영역 로드 밸런싱은 ALB는 켜짐, NLB는 기본 꺼짐 |
| 페일오버 시 세션 동기화 | 사용자에게 보이는 대응 없음 | NLB 대상이 비정상이 되면 fail open이 아닌 한 그 대상의 클라이언트 연결에 "TCP RST를 보냄"(연결 종료 속성 기본값 `true`) |
| DSR | 문서화된 것 없음 | 이 워크북은 ELB 문서에서 DSR 모드를 찾지 못했고, VPC는 브로드캐스트를 지원하지 않으므로([Part 5 7절](../../basics/06-network-fundamentals-part5.md#cloud-mapping)) DSR이 기대는 공유 세그먼트의 ARP 동작을 쓸 수 없음. 또 EC2의 소스/대상 확인은 기본으로 켜져 있어 인스턴스가 "보내거나 받는 모든 트래픽의 출발지나 목적지여야" 하므로, 네트워크 인터페이스가 소유하지 않은 VIP를 출발지로 한 응답은 이 확인을 끄지 않는 한 통과하지 못함. 응답이 로드 밸런서 경로로 돌아온다고 보고 설계 |

**EKS 쪽.** [AWS Load Balancer Controller](../03-aws-lb-controller.md)는 `Ingress`를 ALB로, `LoadBalancer` 타입 `Service`를 NLB로 만들지만, 자신이 조정(reconcile)하는 Service만 처리합니다. NLB 안내서에 따르면 이런 Service는 기본적으로 `kube-controller-manager`나 `cloud-controller-manager`의 in-tree 컨트롤러가 조정하고, `spec.loadBalancerClass`가 `service.k8s.aws/nlb`일 때 컨트롤러가 맡습니다. 이 과정은 컨트롤러를 `enableServiceMutatorWebhook: false`로 설치하므로([AWS Load Balancer Controller](../03-aws-lb-controller.md)의 Helm values) 클래스를 대신 넣어 주는 것이 없습니다. NLB Service마다 직접 지정합니다. 아래 어노테이션 이름은 컨트롤러 어노테이션 참조에서 가져왔습니다. `service.beta.kubernetes.io/aws-load-balancer-scheme`(기본값 `internal`), `service.beta.kubernetes.io/aws-load-balancer-nlb-target-type`(`ip`면 Pod IP로 직접 보냄), `service.beta.kubernetes.io/aws-load-balancer-target-group-attributes`(예: `stickiness.enabled=true,stickiness.type=source_ip` 또는 `preserve_client_ip.enabled=true`), `service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol`과 `-healthcheck-path`, ALB는 `alb.ingress.kubernetes.io/scheme`, `alb.ingress.kubernetes.io/target-type`, `alb.ingress.kubernetes.io/target-group-attributes`입니다.

**보안 함정.** 같은 참조 문서에 따르면 따로 지정하지 않을 때 컨트롤러는 로드 밸런서의 프런트엔드 보안 그룹을 `0.0.0.0/0`에 엽니다(`service.beta.kubernetes.io/load-balancer-source-ranges`와 `alb.ingress.kubernetes.io/inbound-cidrs`의 기본값). internal 스킴이면 VPC로 라우팅되는 네트워크에서만 닿지만, 이 과정은 `0.0.0.0/0` 인바운드 규칙을 절대 받아들이지 않습니다. 대신 직접 만든 보안 그룹을 컨트롤러에 넘깁니다. 아래 조각에서 `sg-0aaaexample`은 별도로 만든 보안 그룹이며 인바운드 규칙은 11절 시나리오의 온프레미스 클라이언트 대역 `10.1.0.0/16`과 `10.9.0.1/32`에서 오는 TCP 443뿐입니다.

```yaml
# Service의 일부이며 완전한 매니페스트가 아닙니다. 보안 그룹
# sg-0aaaexample은 10.1.0.0/16과 10.9.0.1/32(온프레미스 클라이언트)의
# TCP 443만 허용합니다. HTTPS 헬스 체크는 트래픽 포트(8443)를 씁니다.
metadata:
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-scheme: "internal"
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: "ip"
    service.beta.kubernetes.io/aws-load-balancer-security-groups: "sg-0aaaexample"
    service.beta.kubernetes.io/aws-load-balancer-manage-backend-security-group-rules: "true"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-protocol: "https"
    service.beta.kubernetes.io/aws-load-balancer-healthcheck-path: "/health"
    service.beta.kubernetes.io/aws-load-balancer-target-group-attributes: "preserve_client_ip.enabled=true,stickiness.enabled=true,stickiness.type=source_ip"
spec:
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
```

컨트롤러 참조에 따르면 `aws-load-balancer-security-groups`를 지정하면 `manage-backend-security-group-rules`도 명시해야 하며 그렇지 않으면 기본값이 `false`가 되고, 이때 `load-balancer-source-ranges`는 무시됩니다. 출발지 범위는 클라이언트 IP 보존이 꺼져 있을 때(IP 대상의 기본값)도 무시되므로, 직접 만든 보안 그룹에 기대야 할 이유가 하나 더 있습니다. ALB에서도 `alb.ingress.kubernetes.io/security-groups`가 `inbound-cidrs`를 대신합니다.

<a id="vip-migration-exercise"></a>

## 11. 과제: L4 스위치 쌍의 VIP를 EKS로 옮기기

책상 연습입니다. 매핑 시트와 전환 계획을 만들 뿐 아무것도 구축하지 않습니다. 결과물에는 **측정값이 아닌 풀이 시나리오**라고 표시합니다.

**시나리오.** 사내 여신 심사 애플리케이션을 지금은 L4 스위치 쌍이 서비스합니다.

| 항목 | 현재 값 |
|---|---|
| VIP | `10.0.200.100:443`, DNS 이름 `loan.corp.example`(TTL 300초) |
| 모드 | 원암 SNAT. 변환 주소 `10.0.200.5`. TLS는 서버까지 그대로 통과(오프로드 없음) |
| 리얼 서버 | `10.0.200.11`~`.14`의 VM 4대, 포트 `8443` |
| 스케줄링 | 가중 최소 연결 |
| 지속성 | 출발지 IP, 타임아웃 30분 |
| 헬스 체크 | 5초마다 포트 `8443`(TLS 트래픽 포트)으로 HTTPS `GET /health`, `200` 기대. 3번 실패하면 서버 제외 |
| 이중화 | 연결 동기화가 있는 액티브-스탠바이 |
| 클라이언트 | `10.1.0.0/16`의 직원 1,800명(본사, 라우팅됨), 지점 NAT 주소 `10.9.0.1` 하나 뒤의 콜센터 직원 400명 |
| 로깅 | 애플리케이션 로그에는 클라이언트로 `10.0.200.5`만 남음. 감사팀이 이제 실제 클라이언트 IP를 요구 |

목표는 기존 VPC의 EKS이며, 온프레미스에서는 현재 하이브리드 연결로 닿고, Pod를 `ip` 대상으로 씁니다.

**과제 1: 매핑 시트 채우기.**

| 항목 | 안 A: internal NLB(TCP 443, IP 대상) | 안 B: internal ALB(HTTPS, ALB에서 TLS 종료) | 증명할 증거 |
|---|---|---|---|
| VIP | DNS 이름, AZ마다 사설 IP 하나 | DNS 이름, 확장에 따라 바뀌는 노드 IP | |
| 포워딩 | 플로 해시 | 리스너 규칙, 이어서 라운드 로빈 또는 least outstanding requests | |
| 지속성 | `source_ip` | `AWSALB` 쿠키 또는 애플리케이션 쿠키 | |
| 헬스 체크 프로토콜과 포트 | | | |
| 헬스 체크 주기와 매처 | | | |
| Pod가 보는 클라이언트 IP | | | |
| 이중화와 드레이닝 | | | |
| 접근 제어 | | | |

**과제 2: 무엇이 바뀌는지 예측하기.** 안마다 다음이 어떻게 되는지 적습니다.

- **클라이언트 IP 가시성.** 지금 서버는 `10.0.200.5`를 봅니다. 안 A에서 `preserve_client_ip.enabled=true`면 NLB와 Pod가 같은 VPC에 있으므로 Pod는 패킷에서 `10.1.x.x`나 `10.9.0.1`을 봅니다. 문서화된 제약은 transit gateway를 거쳐 닿는 대상에 관한 것이며 transit gateway로 들어오는 클라이언트를 설명하지 않으므로, 기대기 전에 테스트 클라이언트로 실제 출발지 주소를 확인합니다. 클라이언트 IP 보존이 켜져 있으면 패킷이 클라이언트 주소로 Pod에 닿으므로 Pod 보안 그룹이 이를 허용해야 합니다. NLB 보안 그룹 문서에 따르면 대상 쪽에 NLB 자신의 보안 그룹을 참조하는 규칙을 두면 "클라이언트 IP 보존을 켜더라도" 대상이 NLB에서 온 트래픽을 받습니다. NLB에 보안 그룹이 없다면 대상에 클라이언트 대역을 직접 나열해야 합니다. 안 B에서 Pod는 ALB 주소를 보고 `X-Forwarded-For`를 읽습니다. 애플리케이션이 어느 항목을 신뢰할지 정합니다.
- **지속성.** 콜센터 400명은 모두 `10.9.0.1`을 공유하므로 지금 출발지 IP 지속성은 이들을 Pod 하나로 보내며, NLB에서도 마찬가지입니다. Pod가 4개일 때 그 Pod의 부하 비율을 계산합니다. ALB 쿠키는 이들을 나눌 수 있지만 TLS를 ALB에서 종료해야 하므로 인증서가 서버에서 떠납니다.
- **헬스 체크.** 현재 체크(간격 5초, 실패 3회)는 약 15초 만에 장애를 탐지합니다. 기본값(간격 30초, unhealthy 임곗값 2)으로 NLB와 ALB의 탐지 시간을 계산하고 복구 목표를 지키는 값을 고릅니다. NLB의 기본 HTTP 매처(`200-399`)는 현재 체크가 실패로 보는 리다이렉트를 정상으로 받아들인다는 점도 적습니다.
- **페일오버.** VIP 이동이 없습니다. 헬스 체크에 실패한 Pod의 NLB 연결은 리셋되고, 정상 대상이 없는 NLB 영역은 DNS에서 빠집니다. 어느 쪽이든 열린 세션은 끊기므로 받아들일 수 있는지 기록합니다.

**과제 3: 전환 전후에 모을 증거 목록.** L4 스위치의 피크 시간대 세션·지속성 테이블 수, 지난 한 달의 헬스 체크 실패, 애플리케이션의 클라이언트 주소 로그(지금은 `10.0.200.5`뿐), 대상 그룹의 대상 상태와 사유 코드, 알려진 테스트 클라이언트 하나에 대해 Pod 쪽에서 본 출발지 주소, 콜센터 NAT 주소의 Pod별 부하입니다.

**과제 4: 전환 절차와 롤백 조건 작성.** 전환은 `loan.corp.example`을 VIP에서 로드 밸런서 이름으로 바꾸는 DNS 변경입니다. 적어도 기존 TTL(300초) 한 번 전에 레코드 TTL을 60초로 낮추고, 관찰 기간에는 L4 스위치 VIP와 서버를 건드리지 않습니다. 롤백 조건에는 측정 가능한 임곗값, 시간 창, 책임자, 정확한 조치가 들어가야 합니다. 예: "`loan.corp.example`의 HTTP 5xx 비율이 7일 기준선보다 1%p 넘게 높은 상태가 10분 연속 이어지거나, 어느 대상 그룹이든 정상 대상이 2개 미만이 되거나, 합성 로그인 체크가 두 번 연속 실패하면, 당직 네트워크 엔지니어가 DNS 레코드를 `10.0.200.100`으로 되돌리고 변경을 기록한다." 클라이언트는 캐시한 TTL이 끝날 때까지 이전 응답을 쓴다는 점도 적습니다.

**과제 5: 결정.** 안 A와 B 중 하나를 고르고, 감사 요구와 콜센터 NAT를 언급하며 이유를 두 문장으로 적습니다.

**검토 기준:**

- 시트의 모든 AWS 동작이 10절의 행이나 AWS 문서를 인용합니다.
- 지속성 예측에 공유 NAT 주소에 대한 계산이 들어 있습니다.
- 보안 그룹은 온프레미스 사설 대역만 허용하고 `0.0.0.0/0`은 절대 허용하지 않으며, 로드 밸런서 스킴은 internal입니다.
- 작성자가 아닌 사람도 롤백 조건을 판정할 수 있습니다.

## 12. 장애와 복구를 관찰하는 방법

이 표는 **어떤 증거가 각 진단을 확정하는가**를 연습하는 표입니다. 나중에 승인된 환경에서 시나리오를 재현한다면 바로 이 증거를 모읍니다.

| 장애 | 예상 동작 | 증거 | 그 증거가 증명하지 않는 것 |
|---|---|---|---|
| ACL 변경 뒤 TCAM 영역이 가득 참 | 변경은 commit되지만 하드웨어에 (전부) 들어가지 않거나 트래픽이 CPU 경로로 감 | 플랫폼의 ACL·TCAM 자원 출력, CPU와 CoPP 드롭 카운터 | running configuration이 하드웨어와 같다는 것 |
| ECMP polarization | 업링크 하나만 사용률이 높고 나머지는 놂 | 두 계층의 멤버별 인터페이스 카운터 | 어떤 플로가 큰지 |
| 인라인 NAT 모드에서 서버가 두 번째 경로를 얻음 | 새 연결 실패. LB에는 응답 없는 세션이 보임 | 클라이언트 캡처: VIP가 아니라 `10.0.200.11`에서 온 SYN-ACK | LB 자체가 정상이라는 것 |
| DSR 서버가 VIP에 대한 ARP에 응답 | 클라이언트에 따라 간헐적 리셋 | L3 스위치 ARP 테이블에서 VIP가 서버 MAC으로 보임 | 어느 서버의 `arp_ignore` 설정이 틀렸는지 |
| 동기화 없는 LB 페일오버 | 오래 유지되는 연결은 리셋, 새 연결은 정상 | 새 액티브 노드의 세션 수가 0 근처에서 시작 | gratuitous ARP가 동작했다는 것(따로 시험) |
| 한쪽에서만 PROXY protocol을 켬 | 헬스 체크 실패, 또는 서버에서 HTTP 400 | 대상 상태 사유 코드, 이진 서명이 찍힌 서버 오류 로그 | 클라이언트 트래픽은 동작했을 것이라는 점 |
| NLB 헬스 체크가 리다이렉트를 정상으로 받음 | 사용자는 오류를 받는데 대상은 정상 | 헬스 체크 설정의 매처 `200-399`, 애플리케이션이 `/health`에 `302` 응답 | 애플리케이션이 정상이라는 것 |

## 13. 산출물과 완료 기준

| 산출물 | 완료 기준 |
|---|---|
| 스위치 테이블 지도 | L3 스위치 하나에 대해 모든 테이블(MAC, TCAM, FIB, adjacency, ARP)을 하드웨어나 CPU에 배치하고, 그것을 보여 주는 명령이나 문서를 적음 |
| 풀이 예 | 3절의 조회를 자기 주소 체계로 다시 풀고 TTL과 MAC 재작성을 포함 |
| 포워딩 모드 표 | 인라인 NAT, 원암 SNAT, DSR의 모든 구간에서 출발지와 목적지, 그리고 인라인 NAT의 복귀 경로 장애 |
| 페일오버 표 | 사용하는 L4 스위치 제품에서 살아남는 세션, 벤더 문서 인용 |
| 매핑 시트와 전환 계획 | 11절 과제 완료, 롤백 조건과 보안 그룹 규칙 포함 |

출처를 들어 다음을 설명할 수 있으면 끝입니다. commit된 ACL이 하드웨어에 없을 수 있는 이유, ECMP 다음 홉이 사라질 때 옮겨 가는 플로의 양, 로드 밸런서 모드마다 서버가 보는 주소, DSR에서 L7 기능을 쓸 수 없는 이유, NLB와 ALB가 gratuitous ARP 페일오버 대신 하는 일, 컨트롤러의 기본 출발지 범위를 반드시 덮어써야 하는 이유. [Part 5의 장비 기초](../../basics/06-network-fundamentals-part5.md)와 [AWS Load Balancer Controller](../03-aws-lb-controller.md) 어노테이션을 다시 보고 [퀴즈](../../quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md)를 풉니다.

## 참고 자료

표준과 명세

- [RFC 2991: Multipath Issues in Unicast and Multicast Next-Hop Selection](https://www.rfc-editor.org/rfc/rfc2991.html) (modulo-N, hash-threshold, HRW)
- [RFC 2992: Analysis of an Equal-Cost Multi-Path Algorithm](https://www.rfc-editor.org/rfc/rfc2992.html) (hash-threshold의 영향 1/4~1/2)
- [RFC 9568: Virtual Router Redundancy Protocol (VRRP) Version 3](https://www.rfc-editor.org/rfc/rfc9568.html) (Active가 될 때 gratuitous ARP)
- [RFC 7239: Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html)
- [The PROXY protocol, versions 1 and 2](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt)
- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) (예시 주소)

벤더 문서(스위칭 하드웨어)

- [Cisco Nexus 9000 NX-OS Security Configuration Guide 9.3(x): Configuring IP ACLs](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_01010.html) (ACL TCAM 영역, atomic 업데이트)
- [Cisco Nexus 9000 NX-OS Security Configuration Guide 9.3(x): Configuring Control Plane Policing](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x/b-cisco-nexus-9000-nx-os-security-configuration-guide-93x_chapter_010111.html) (세 평면, CoPP, 기본 strict 정책)
- [Cisco Nexus 9000 Layer 2 Switching Configuration Guide 9.2(x): Configuring Switching Modes](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/Layer-2_switching/configuration/guide/b-cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-92x/b-cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-92x_chapter_01000.pdf) (cut-through, store-and-forward, 자동 전환)
- [Cisco: Identify and Trace Nexus 9000 Cloud Scale ASIC CRC](https://www.cisco.com/c/en/us/support/docs/switches/nexus-9000-series-switches/216239-nexus-9000-cloud-scale-asic-crc-identifi.html) (stomped CRC, 수신 카운터, 추적 절차)
- [Cisco Nexus 9000 NX-OS Interfaces Configuration Guide 10.2(x): Configuring vPCs](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/interfaces/cisco-nexus-9000-nx-os-interfaces-configuration-guide-102x/b-cisco-nexus-9000-nx-os-interfaces-configuration-guide-93x_chapter_01000.html)
- [Cisco: How to Choose the Best Router Switching Path for Your Network](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/13706-20.html) (CEF 테이블, adjacency 테이블, 펀트)
- [Cisco: CEF Polarization](https://www.cisco.com/c/en/us/support/docs/ip/express-forwarding-cef/116376-technote-cef-00.html)
- [Cisco: ACL and QoS TCAM Exhaustion Avoidance on Catalyst 4500 Switches](https://www.cisco.com/c/en/us/support/docs/switches/catalyst-4000-series-switches/66978-tcam-cat-4500.html)
- [Junos OS Architecture Overview](https://networkingdocs.hpe.com/documentation/us/en/software/junos/junos-overview/topics/concept/junos-software-architecture.html), [Troubleshooting Firewall Filters (QFX)](https://networkingdocs.hpe.com/documentation/us/en/software/junos/routing-policy/topics/topic-map/firewall-filter-troubleshooting-qfx-series.html)

로드 밸런서 구현

- [Linux Virtual Server: VS/NAT](http://www.linuxvirtualserver.org/VS-NAT.html), [VS/DR](http://www.linuxvirtualserver.org/VS-DRouting.html), [VS/TUN](http://www.linuxvirtualserver.org/VS-IPTunneling.html), [ARP 문제](http://www.linuxvirtualserver.org/docs/arp.html), [지속성](http://www.linuxvirtualserver.org/docs/persistence.html), [연결 동기화](http://www.linuxvirtualserver.org/docs/sync.html)
- [`ipvsadm(8)`](https://git.kernel.org/pub/scm/utils/kernel/ipvsadm/ipvsadm.git/plain/ipvsadm.8) (포워딩 방식, 스케줄러, `-p` 기본 300초, 동기화 데몬)
- [Linux 커널: IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html) (`arp_ignore`, `arp_announce`), [IPVS sysctl](https://docs.kernel.org/networking/ipvs-sysctl.html) (`sync_persist_mode`)
- [DPVS: Client Address Conservation in Fullnat](https://github.com/iqiyi/dpvs/blob/master/doc/client-address-conservation-in-fullnat.md) (FNAT는 클라이언트 주소를 바꿈)
- [HAProxy 3.0 설정 매뉴얼](https://www.haproxy.org/download/3.0/doc/configuration.txt) (`check`, `option httpchk`, `cookie ... insert`, `send-proxy-v2`)
- [F5 301a 자격 시험 학습 가이드(커뮤니티 교육 자료): SNAT](https://clouddocs.f5.com/training/community/f5cert/html/class7/modules/module1.html), [BIG-IP 11.6 매뉴얼, clustering with ECMP: SNAT Auto Map](https://techdocs.f5.com/kb/en-us/products/big-ip_ltm/manuals/product/bigip-system-ecmp-clustering-11-6-0/3.html)

AWS 문서

- [How Elastic Load Balancing works](https://docs.aws.amazon.com/elasticloadbalancing/latest/userguide/how-elastic-load-balancing-works.html) (AZ 노드, 교차 영역 기본값, 라우팅 알고리즘, NLB 플로 해시, GWLB GENEVE 6081, 스킴)
- [Edit target group attributes for your Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/edit-target-group-attributes.html) (클라이언트 IP 보존, 등록 취소 지연, Proxy Protocol v2, 고정 세션)
- [Health checks for Network Load Balancer target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/target-group-health-checks.html), [Update the TCP idle timeout](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/update-idle-timeout.html)
- [Edit target group attributes for your Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html) (라우팅 알고리즘, 고정 세션), [Health checks for ALB target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html), [HTTP headers and Application Load Balancers](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/x-forwarded-headers.html)
- [ELB API reference: TargetGroupAttribute](https://docs.aws.amazon.com/elasticloadbalancing/latest/APIReference/API_TargetGroupAttribute.html) (`stickiness.type` 값, 기본값)
- [What is a Gateway Load Balancer?](https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/introduction.html)
- [How AWS Transit Gateway works: Equal Cost Multipath routing](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html)
- [Amazon VPC: NAT instances, disable source/destination checks](https://docs.aws.amazon.com/vpc/latest/userguide/work-with-nat-instances.html)
- [Update the security groups for your Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-security-groups.html) (NLB 보안 그룹을 참조하는 대상 규칙)
- [AWS Load Balancer Controller: Network Load Balancer](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/nlb/) (`loadBalancerClass`), [Service annotations](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/service/annotations/), [Ingress annotations](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/ingress/annotations/) (컨트롤러 GitHub 저장소 `main` 브랜치의 문서 소스에서 읽음)
