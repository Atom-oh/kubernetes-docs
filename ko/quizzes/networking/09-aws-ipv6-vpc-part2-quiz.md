# AWS IPv6와 VPC 연결 Part 2 퀴즈: VPC의 IPv6

> **마지막 업데이트**: 2026년 12월 30일

[장](../../networking/09-aws-ipv6-vpc-part2.md)으로 돌아갑니다. 문항마다 답 하나를 고릅니다.

1. VPC와 IPv6에 대한 설명으로 맞는 것은?
   - A) VPC를 IPv6 전용으로 만들 수 있다
   - B) IPv6 CIDR을 연결하면 IPv4 route가 IPv6에도 적용된다
   - C) VPC에는 IPv4 CIDR이 있어야 하고 subnet은 IPv6-only로 만들 수 있다
   - D) subnet은 반드시 dual-stack이어야 한다

<details>
<summary>정답 보기</summary>

**정답: C) VPC에는 IPv4 CIDR이 있어야 하고 subnet은 IPv6-only로 만들 수 있다**

**설명:** VPC 수준에서 IPv4는 끌 수 없지만 subnet은 IPv4-only, dual-stack, IPv6-only 중에서 고릅니다.

</details>

2. private subnet에서 IPv6 internet으로 outbound만 허용하려면 `::/0`의 target은?
   - A) Egress-only internet gateway
   - B) Internet gateway
   - C) NAT gateway
   - D) Virtual private gateway

<details>
<summary>정답 보기</summary>

**정답: A) Egress-only internet gateway**

**설명:** egress-only internet gateway는 stateful이며 internet에서 시작하는 연결을 막습니다. NAT gateway는 `64:ff9b::/96`(NAT64)에 씁니다.

</details>

3. IPv6-only subnet의 workload가 A record만 있는 대상에 접속하는 구성은?
   - A) egress-only internet gateway만 추가
   - B) subnet DNS64 + `64:ff9b::/96`을 NAT gateway로 route
   - C) IPv4 route를 internet gateway로 추가
   - D) private IPv6(ULA) 할당

<details>
<summary>정답 보기</summary>

**정답: B) subnet DNS64 + `64:ff9b::/96`을 NAT gateway로 route**

**설명:** DNS64가 AAAA를 합성하고 NAT gateway가 NAT64를 수행합니다. 둘 다 필요합니다.

</details>

4. private IPv6(ULA 또는 private GUA) 주소에 대한 설명은?
   - A) egress-only internet gateway로 internet에 나갈 수 있다
   - B) Amazon 제공 `/56`이 이에 해당한다
   - C) VPC 생성 화면에서 임의로 입력한다
   - D) IPAM에서 할당하며 IGW 경계에서 drop되어 internet으로 routing되지 않는다

<details>
<summary>정답 보기</summary>

**정답: D) IPAM에서 할당하며 IGW 경계에서 drop되어 internet으로 routing되지 않는다**

**설명:** private IPv6는 IPAM을 통해서만 쓰고 AWS가 internet에 광고하지 않습니다.

</details>

5. 기존 NACL rule을 수정한 default NACL이 있는 VPC에 IPv6 CIDR을 연결하면?
   - A) IPv6 전체 허용 rule이 항상 추가된다
   - B) IPv4 rule이 IPv6에도 적용된다
   - C) IPv6 허용 rule이 자동 추가되지 않을 수 있어 직접 확인해야 한다
   - D) NACL이 삭제된다

<details>
<summary>정답 보기</summary>

**정답: C) IPv6 허용 rule이 자동 추가되지 않을 수 있어 직접 확인해야 한다**

**설명:** default NACL의 inbound(또는 outbound) rule을 수정한 경우 해당 방향의 IPv6 허용 rule은 추가되지 않습니다.

</details>

6. VPC Flow Logs에서 ICMPv6 record를 찾는 `protocol` 값은?
   - A) 1
   - B) 58
   - C) 41
   - D) 6

<details>
<summary>정답 보기</summary>

**정답: B) 58**

**설명:** ICMPv6의 protocol number는 58입니다. 1은 ICMPv4입니다.

</details>

7. 보조 주소로 온 트래픽의 원래 destination을 남기려면 custom format에 넣을 field는?
   - A) `pkt-dstaddr`
   - B) `dstport`
   - C) `az-id`
   - D) `log-status`

<details>
<summary>정답 보기</summary>

**정답: A) `pkt-dstaddr`**

**설명:** `pkt-dstaddr`는 packet의 원래 destination입니다. 기본 format의 `dstaddr`는 primary 주소로 표시될 수 있습니다(현재 문서의 설명은 IPv4 기준).

</details>

8. security group 점검 query가 `0.0.0.0/0`만 검사합니다. 문제는?
   - A) IPv4 규칙을 두 번 센다
   - B) egress rule만 검사한다
   - C) IPv6 CIDR은 security group에 없다
   - D) `::/0` inbound를 놓친다

<details>
<summary>정답 보기</summary>

**정답: D) `::/0` inbound를 놓친다**

**설명:** IPv4와 IPv6 rule은 별개 항목입니다. `CidrIpv6`도 검사해야 합니다.

</details>
