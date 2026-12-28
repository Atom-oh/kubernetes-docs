# Network Firewall의 SNI 위조 차단과 Resolved IP Validation 퀴즈

1. SNI만 보는 허용 목록에서 SNI를 허용 domain으로 적고 다른 IP로 연결하면?
   - A) 통과한다
   - B) 항상 차단된다
   - C) DNS가 거부한다
   - D) TLS가 암호화돼 방화벽이 못 본다

<details>
<summary>정답 보기</summary>

**정답: A) 통과한다**

**설명:**
SNI는 client가 적는 값이고 IP와 묶이지 않습니다.

</details>

2. Policy 검증만 켰을 때 남는 틈은?
   - A) 어떤 이름으로든 조회된 IP면 통과한다
   - B) 조회된 적 없는 IP가 통과한다
   - C) UDP가 모두 통과한다
   - D) 로그가 사라진다

<details>
<summary>정답 보기</summary>

**정답: A) 어떤 이름으로든 조회된 IP면 통과한다**

**설명:**
"이 이름으로 조회됐나"는 rule 조건이 확인합니다.

</details>

3. Firewall endpoint가 있는 AZ와 다른 AZ의 server가 차단되는 까닭은?
   - A) 조회 기록이 AZ별이다
   - B) route table이 AZ를 못 본다
   - C) SNI가 AZ별이다
   - D) CloudWatch 지연

<details>
<summary>정답 보기</summary>

**정답: A) 조회 기록이 AZ별이다**

**설명:**
AZ마다 endpoint를 둡니다.

</details>

4. Policy가 `ALERT`인 상태에서 이름 조건 rule을 추가하면?
   - A) 맞지 않는 연결은 바로 차단된다
   - B) 모두 기록만 된다
   - C) policy가 REJECT로 바뀐다
   - D) 적용되지 않는다

<details>
<summary>정답 보기</summary>

**정답: A) 맞지 않는 연결은 바로 차단된다**

**설명:**
`ALERT`는 policy 검증에만 적용됩니다.

</details>

5. 이 기능으로 막지 못하는 것은?
   - A) 허용한 S3 endpoint를 통한 타인 bucket 접근
   - B) 조회 없이 IP로 직접 연결
   - C) 다른 이름으로 조회된 IP의 SNI 위조(이름 조건 적용 시)
   - D) UDP 53의 외부 DNS

<details>
<summary>정답 보기</summary>

**정답: A) 허용한 S3 endpoint를 통한 타인 bucket 접근**

**설명:**
이름과 IP가 진짜이므로 endpoint policy가 필요합니다.

</details>

[본문으로 돌아가기](../../security/27-sni-egress-control.md)
