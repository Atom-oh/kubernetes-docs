# DNS 조회를 통한 데이터 유출의 차단과 탐지 퀴즈

1. Outbound security group 규칙을 모두 지우면 VPC 기본 DNS 조회도 막힙니까?
   - A) 아니다, DNS Firewall로 거른다
   - B) 그렇다
   - C) NACL만 추가하면 막힌다
   - D) route table로 막는다

<details>
<summary>정답 보기</summary>

**정답: A) 아니다, DNS Firewall로 거른다**

**설명:**
Security group과 NACL은 Resolver 트래픽을 거르지 않습니다.

</details>

2. 차단 규칙 앞 번호에 `ALERT` 규칙을 추가하면?
   - A) 일치한 조회가 경고만 남기고 통과한다
   - B) 경고 후 다음 차단 규칙도 평가한다
   - C) 둘 다 차단한다
   - D) 규칙이 거부된다

<details>
<summary>정답 보기</summary>

**정답: A) 일치한 조회가 경고만 남기고 통과한다**

**설명:**
첫 일치에서 평가가 끝납니다.

</details>

3. 허용 목록에 `*.partner.example`처럼 넓게 적을 때의 위험은?
   - A) 하위 이름 조회를 통한 유출이 통과할 수 있다
   - B) 조회가 모두 실패한다
   - C) 비용이 0이 된다
   - D) CNAME이 무시된다

<details>
<summary>정답 보기</summary>

**정답: A) 하위 이름 조회를 통한 유출이 통과할 수 있다**

**설명:**
허용한 domain 아래는 통과합니다.

</details>

4. 터널링 LOW 경고가 0건일 때 옳은 결론은?
   - A) 유출이 없다고 말할 수 없다
   - B) 유출이 없다
   - C) 규칙을 삭제해도 된다
   - D) 탐지율 100%다

<details>
<summary>정답 보기</summary>

**정답: A) 유출이 없다고 말할 수 없다**

**설명:**
탐지는 일부를 놓치며 앞선 규칙이 조회를 가로챌 수 있습니다.

</details>

5. Query log 분석에서 상위에 온 domain은 무엇을 뜻합니까?
   - A) 먼저 확인할 후보
   - B) 확정된 유출
   - C) 정상 확정
   - D) 자동 차단 대상

<details>
<summary>정답 보기</summary>

**정답: A) 먼저 확인할 후보**

**설명:**
정상적으로 이름이 많은 domain도 상위에 옵니다.

</details>

[본문으로 돌아가기](../../security/26-dns-exfiltration-firewall.md)
