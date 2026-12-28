# ALB와 AWS API의 양자내성 TLS 확인 퀴즈

1. 정책을 지정하지 않고 CLI로 만든 ALB HTTPS listener의 기본 정책은?
   - A) ELBSecurityPolicy-2016-08
   - B) TLS13-1-2-Res-PQ-2025-09
   - C) TLS13-1-3-PQ
   - D) 정책이 없어 생성 실패

<details>
<summary>정답 보기</summary>

**정답: A) ELBSecurityPolicy-2016-08**

**설명:**
TLS 1.3이 없어 PQ가 불가능합니다.

</details>

2. PQ 정책을 켜면 고전 client는?
   - A) 계속 고전 방식으로 연결된다
   - B) 모두 거부된다
   - C) 자동으로 PQ가 된다
   - D) TLS 오류가 난다

<details>
<summary>정답 보기</summary>

**정답: A) 계속 고전 방식으로 연결된다**

**설명:**
PQ 정책은 PQ를 강제하지 않습니다(TLS 1.3 전용 정책은 TLS 1.2 client를 거부).

</details>

3. Backend(ALB→target) 정책은 어떻게 정해집니까?
   - A) Listener 정책들로부터 load balancer 단위로
   - B) target group마다 직접 지정
   - C) listener마다 독립적으로
   - D) client가 지정

<details>
<summary>정답 보기</summary>

**정답: A) Listener 정책들로부터 load balancer 단위로**

**설명:**
PQ listener가 하나라도 있으면 PQ backend 정책이 적용됩니다.

</details>

4. Amazon Linux 2023의 OpenSSL 3.5.8이 기본 상태에서 PQ를 제안하지 않는 까닭은?
   - A) system crypto policy에 ML-KEM이 없다
   - B) version이 너무 낮다
   - C) ALB가 거부한다
   - D) TLS 1.3이 없다

<details>
<summary>정답 보기</summary>

**정답: A) system crypto policy에 ML-KEM이 없다**

**설명:**
`DEFAULT:PQ`를 적용합니다.

</details>

5. PQ 협상 여부를 증명하는 올바른 근거는?
   - A) ALB connection log의 key exchange 필드나 CloudTrail keyExchange
   - B) TLSv1.3 표시
   - C) cipher suite 이름
   - D) HTTP 200

<details>
<summary>정답 보기</summary>

**정답: A) ALB connection log의 key exchange 필드나 CloudTrail keyExchange**

**설명:**
TLS 1.3 suite 이름에는 key exchange가 없습니다.

</details>

[본문으로 돌아가기](../../security/29-post-quantum-tls-alb.md)
