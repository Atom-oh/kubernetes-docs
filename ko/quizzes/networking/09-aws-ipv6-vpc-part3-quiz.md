# AWS IPv6와 VPC 연결 Part 3 퀴즈: VPC 간·hybrid·서비스 연결

> **마지막 업데이트**: 2026년 12월 30일

[장](../../networking/09-aws-ipv6-vpc-part3.md)으로 돌아갑니다. 문항마다 답 하나를 고릅니다.

1. IPv4 CIDR은 겹치고 IPv6 CIDR은 겹치지 않는 두 VPC를 IPv6 전용으로 peering하려면?
   - A) IPv6 route만 추가하면 된다
   - B) peering을 만들 수 없으므로 다른 방식이 필요하다
   - C) DNS64를 켠다
   - D) inter-Region으로 만들면 된다

<details>
<summary>정답 보기</summary>

**정답: B) peering을 만들 수 없으므로 다른 방식이 필요하다**

**설명:** CIDR이 하나라도 겹치면 IPv6만 쓰려 해도 peering connection을 만들 수 없습니다.

</details>

2. Transit Gateway VPC attachment의 IPv6 support를 `disable`로 두면?
   - A) IPv6 packet이 모두 차단된다
   - B) static IPv6 route도 만들 수 없다
   - C) IPv4도 함께 중단된다
   - D) ENI IPv6 주소와 route 전파가 없지만 packet filter 역할은 하지 않는다

<details>
<summary>정답 보기</summary>

**정답: D) ENI IPv6 주소와 route 전파가 없지만 packet filter 역할은 하지 않는다**

**설명:** 이 설정은 ENI 주소와 propagation만 제어합니다. 차단은 route, NACL, SG로 합니다.

</details>

3. IPv6 inner packet을 쓰는 Site-to-Site VPN에 대한 설명은?
   - A) Transit Gateway 또는 Cloud WAN에 종단해야 한다
   - B) virtual private gateway에서 가능하다
   - C) 한 connection이 IPv4와 IPv6 inner를 동시에 나른다
   - D) 기존 IPv4 connection의 설정만 바꾸면 된다

<details>
<summary>정답 보기</summary>

**정답: A) Transit Gateway 또는 Cloud WAN에 종단해야 한다**

**설명:** virtual private gateway는 IPv6를 지원하지 않고, 두 address family에는 connection 두 개가 필요합니다.

</details>

4. Direct Connect VIF의 IPv6 BGP peer 주소는?
   - A) 고객이 ULA를 지정한다
   - B) IPv4 peer 주소에서 변환한다
   - C) AWS가 `/125`를 자동 할당한다
   - D) link-local을 직접 지정한다

<details>
<summary>정답 보기</summary>

**정답: C) AWS가 `/125`를 자동 할당한다**

**설명:** IPv6 peer 주소는 지정할 수 없습니다. IPv4와 IPv6 BGP session을 각각 둡니다.

</details>

5. interface endpoint의 IP address type `ipv6`를 고를 수 있는 조건은?
   - A) VPC에 IPv6 CIDR만 있으면 된다
   - B) 선택한 subnet이 모두 IPv6-only일 때
   - C) dual-stack subnet이 하나 있을 때
   - D) 서비스 지원과 무관하다

<details>
<summary>정답 보기</summary>

**정답: B) 선택한 subnet이 모두 IPv6-only일 때**

**설명:** `ipv6`는 IPv6-only subnet, `dualstack`은 IPv4·IPv6를 모두 가진 subnet이 필요하며 서비스도 IPv6를 지원해야 합니다.

</details>

6. backend를 IPv4로 둔 채 client에 IPv6를 제공하는 가장 간단한 ELB 구성은?
   - A) Classic Load Balancer를 dualstack으로 변경
   - B) IPv6 target group을 `ipv4` load balancer에 연결
   - C) DNS64를 load balancer에 적용
   - D) dualstack ALB, 또는 TCP/TLS listener의 NLB + IPv4 target group

<details>
<summary>정답 보기</summary>

**정답: D) dualstack ALB, 또는 TCP/TLS listener의 NLB + IPv4 target group**

**설명:** client 쪽 IP type과 target group IP type은 별개입니다. dualstack NLB의 UDP listener에는 IPv4 target group을 쓸 수 없습니다. `ipv6` target group은 dualstack load balancer가 필요합니다.

</details>

7. Transit Gateway가 Packet Too Big을 생성해 PMTUD를 지원하는 ingress attachment는?
   - A) VPC와 Connect attachment
   - B) VPN attachment
   - C) Direct Connect attachment
   - D) peering attachment

<details>
<summary>정답 보기</summary>

**정답: A) VPC와 Connect attachment**

**설명:** VPN, Direct Connect, peering attachment에서는 PMTUD를 지원하지 않습니다.

</details>

8. ELB를 가리키는 Route 53 record를 IPv6 client에도 제공하려면?
   - A) CNAME을 zone apex에 만든다
   - B) `PTR` record를 추가한다
   - C) alias `A`와 alias `AAAA`를 모두 만든다
   - D) IPv4 주소를 `AAAA`에 넣는다

<details>
<summary>정답 보기</summary>

**정답: C) alias `A`와 alias `AAAA`를 모두 만든다**

**설명:** dualstack load balancer라도 `AAAA` record가 있어야 IPv6 client가 주소를 얻습니다.

</details>
