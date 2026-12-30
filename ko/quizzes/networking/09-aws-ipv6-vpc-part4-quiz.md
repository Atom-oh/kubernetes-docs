# AWS IPv6와 VPC 연결 Part 4 퀴즈: EKS IPv6 cluster

> **마지막 업데이트**: 2026년 12월 30일

[장](../../networking/09-aws-ipv6-vpc-part4.md)으로 돌아갑니다. 문항마다 답 하나를 고릅니다.

1. 기존 IPv4 EKS cluster를 IPv6로 전환하는 방법은?
   - A) VPC CNI 설정 변경
   - B) add-on 업그레이드
   - C) IPv6 family로 새 cluster를 만들어 이전
   - D) Service에 `ipFamilyPolicy` 추가

<details>
<summary>정답 보기</summary>

**정답: C) IPv6 family로 새 cluster를 만들어 이전**

**설명:** IP family는 cluster 생성 시에만 정합니다.

</details>

2. IPv6 cluster의 ClusterIP 대역은?
   - A) EKS가 `fc00::/7`에서 자동으로 정한다
   - B) subnet의 `/64`에서 직접 지정한다
   - C) `serviceIpv4Cidr`를 쓴다
   - D) `2001:db8::/32`를 지정한다

<details>
<summary>정답 보기</summary>

**정답: A) EKS가 `fc00::/7`에서 자동으로 정한다**

**설명:** Service는 ULA 대역에서 주소를 받고 대역은 직접 지정할 수 없습니다.

</details>

3. IPv6 cluster의 Pod가 internet의 IPv4 전용 API를 호출할 때의 경로는?
   - A) DNS64·NAT64가 반드시 필요
   - B) egress-only internet gateway
   - C) Pod에 public IPv4 할당
   - D) host-local IPv4 → node primary ENI IPv4로 SNAT → subnet의 IPv4 route

<details>
<summary>정답 보기</summary>

**정답: D) host-local IPv4 → node primary ENI IPv4로 SNAT → subnet의 IPv4 route**

**설명:** node SNAT가 있어 DNS64·NAT64 없이 접속합니다. node subnet의 IPv4 route는 필요합니다.

</details>

4. IPv6 cluster의 NetworkPolicy에 대해 맞는 것은?
   - A) IPv4 보조 interface에도 자동 적용된다
   - B) IPv4 보조 interface 트래픽에는 적용되지 않는다
   - C) IPv6 cluster에서는 policy를 쓸 수 없다
   - D) node SNAT 후의 주소에 적용된다

<details>
<summary>정답 보기</summary>

**정답: B) IPv4 보조 interface 트래픽에는 적용되지 않는다**

**설명:** 필요 없다면 `ENABLE_V4_EGRESS` 또는 Auto Mode의 `enableV4Egress`를 `false`로 설정합니다.

</details>

5. AWS Load Balancer Controller로 IPv6 Pod를 등록하는 방식은?
   - A) instance target mode
   - B) NodePort 고정
   - C) IP target mode
   - D) Classic Load Balancer

<details>
<summary>정답 보기</summary>

**정답: C) IP target mode**

**설명:** IPv6 Pod는 IP mode만 지원합니다. controller 2.3.1 이상이 필요합니다.

</details>

6. IPv6 cluster의 VPC CNI가 ENI에 붙이는 Pod용 prefix 크기는?
   - A) `/80`
   - B) `/64`
   - C) `/108`
   - D) `/28`

<details>
<summary>정답 보기</summary>

**정답: A) `/80`**

**설명:** IPv6는 `/80` prefix, IPv4 prefix delegation은 `/28`입니다.

</details>

7. IPv6 cluster에서 지원하지 않는 것은?
   - A) Fargate
   - B) security groups for Pods
   - C) Nitro 기반 Linux node
   - D) custom networking

<details>
<summary>정답 보기</summary>

**정답: D) custom networking**

**설명:** custom networking과 Windows 등은 IPv6 cluster에서 지원하지 않습니다.

</details>

8. 배포 후 readiness probe가 실패합니다. IPv6 cluster에서 먼저 볼 것은?
   - A) Service의 `externalName`
   - B) application이 `::`에서 listen하는지
   - C) node의 DNS64 설정
   - D) Pod의 public IPv4

<details>
<summary>정답 보기</summary>

**정답: B) application이 `::`에서 listen하는지**

**설명:** `0.0.0.0`에만 bind한 application은 IPv6 주소로 오는 probe를 받지 못합니다.

</details>
