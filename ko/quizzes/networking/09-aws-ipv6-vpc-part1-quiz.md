# AWS IPv6와 VPC 연결 Part 1 퀴즈: IPv6 주소와 프로토콜

> **마지막 업데이트**: 2026년 12월 30일

[장](../../networking/09-aws-ipv6-vpc-part1.md)으로 돌아갑니다. 문항마다 답 하나를 고릅니다.

1. `2001:0db8:0000:0000:0001:0000:0000:0001`의 RFC 5952 표준 표기는?
   - A) `2001:db8::1::1`
   - B) `2001:db8::1:0:0:1`
   - C) `2001:db8:0:0:1::1`
   - D) `2001:DB8::1:0000:0000:1`

<details>
<summary>정답 보기</summary>

**정답: B) `2001:db8::1:0:0:1`**

**설명:** `::`는 한 번만 쓸 수 있고, 0 묶음 구간의 길이가 같으면 첫 구간을 줄입니다. 16진수는 소문자입니다.

</details>

2. `fe80::/10` 주소의 특징은?
   - A) internet에서 routing된다
   - B) 사설 site 전체에서 routing된다
   - C) 같은 link 안에서만 유효하고 router가 전달하지 않는다
   - D) DHCPv6 server가 있어야만 생긴다

<details>
<summary>정답 보기</summary>

**정답: C) 같은 link 안에서만 유효하고 router가 전달하지 않는다**

**설명:** link-local 주소는 모든 IPv6 interface에 있고 zone ID(`%eth0`)로 interface를 구분합니다.

</details>

3. `/56` prefix 하나에서 만들 수 있는 `/64` subnet 수는?
   - A) 256
   - B) 64
   - C) 4,096
   - D) 65,536

<details>
<summary>정답 보기</summary>

**정답: A) 256**

**설명:** `2^(64-56) = 256`입니다.

</details>

4. IPv4의 ARP 역할을 하는 IPv6 동작은?
   - A) Router Solicitation
   - B) MLD report
   - C) DHCPv6 Solicit
   - D) solicited-node multicast로 보내는 Neighbor Solicitation

<details>
<summary>정답 보기</summary>

**정답: D) solicited-node multicast로 보내는 Neighbor Solicitation**

**설명:** NS를 solicited-node multicast 주소로 보내고 NA로 link-layer 주소를 받습니다. IPv6에는 broadcast가 없습니다.

</details>

5. DHCPv6에 대한 설명으로 맞는 것은?
   - A) default router를 option으로 내려 준다
   - B) default route는 Router Advertisement에서 얻는다
   - C) UDP 67/68을 쓴다
   - D) broadcast로 server를 찾는다

<details>
<summary>정답 보기</summary>

**정답: B) default route는 Router Advertisement에서 얻는다**

**설명:** DHCPv6에는 default router option이 없습니다. port는 546/547이며 `ff02::1:2` multicast를 씁니다.

</details>

6. 작은 요청은 성공하는데 큰 응답에서 연결이 멈춥니다. 먼저 확인할 것은?
   - A) Router Advertisement 주기
   - B) DAD 실패 로그
   - C) ICMPv6 Packet Too Big(type 2)이 차단되는지
   - D) AAAA record의 TTL

<details>
<summary>정답 보기</summary>

**정답: C) ICMPv6 Packet Too Big(type 2)이 차단되는지**

**설명:** IPv6 router는 fragment하지 않으므로 Packet Too Big이 차단되면 PMTUD black hole이 생깁니다.

</details>

7. RFC 4890 기준으로 경유 firewall에서 버리면 안 되는 ICMPv6는?
   - A) Packet Too Big
   - B) 모든 Router Advertisement
   - C) Redirect를 link 밖으로 전달한 것
   - D) Node Information Query

<details>
<summary>정답 보기</summary>

**정답: A) Packet Too Big**

**설명:** Destination Unreachable, Packet Too Big, Time Exceeded code 0, Parameter Problem code 1·2 등은 버리면 안 됩니다. NDP message는 link 안에서만 씁니다.

</details>

8. AWS 문서가 설명하는 VPC instance의 IPv6 주소 전달 방식은?
   - A) instance가 SLAAC로 임의 주소를 만든다
   - B) PPP로 협상한다
   - C) user data에만 기록한다
   - D) ENI에 배정한 주소를 DHCPv6로 전달한다

<details>
<summary>정답 보기</summary>

**정답: D) ENI에 배정한 주소를 DHCPv6로 전달한다**

**설명:** ENI에 배정된 주소를 DHCPv6가 전달합니다. VPC에서 SLAAC를 지원한다는 AWS 문서는 확인하지 못했습니다.

</details>
