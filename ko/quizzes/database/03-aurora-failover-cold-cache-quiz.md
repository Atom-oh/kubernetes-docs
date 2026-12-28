# Aurora PostgreSQL 장애 조치 후 buffer cache와 Cluster Cache Management 퀴즈

1. Failover 훈련에서 쓰기 성공만 확인하면 놓치는 것은?
   - A) storage 용량
   - B) IAM 정책
   - C) parameter group 이름
   - D) cache가 식어 생기는 지연과 실패 요청

<details>
<summary>정답 보기</summary>

**정답: D) cache가 식어 생기는 지연과 실패 요청**

**설명:**
쓰기는 0.5초에 돌아와도 p50은 118초 걸렸습니다.

</details>

2. CCM의 designated reader 조건은?
   - A) tier 0 reader 한 대와 writer와 같은 class·size
   - B) reader 여러 대 모두 tier 0
   - C) 더 작은 instance
   - D) tier 15

<details>
<summary>정답 보기</summary>

**정답: A) tier 0 reader 한 대와 writer와 같은 class·size**

**설명:**
문서의 조건입니다.

</details>

3. `shared_buffers`가 조금 작을 때 관측된 현상은?
   - A) CCM이 tier를 바꾼다
   - B) 채우지 않았는데 상태 비율이 100%로 보일 수 있다
   - C) cluster가 중지된다
   - D) 자동으로 맞춰진다

<details>
<summary>정답 보기</summary>

**정답: B) 채우지 않았는데 상태 비율이 100%로 보일 수 있다**

**설명:**
reader의 pg_buffercache를 직접 봅니다.

</details>

4. h⁸ 계산에서 p50 회복에 필요한 hit ratio는 대략?
   - A) 75%
   - B) 99.99%
   - C) 91.7%
   - D) 50%

<details>
<summary>정답 보기</summary>

**정답: C) 91.7%**

**설명:**
h⁸ = 0.5의 해입니다.

</details>

5. 다른 table을 읽던 reader에서 CCM을 켠 결과는?
   - A) 즉시 회복
   - B) failover 실패
   - C) writer가 바뀌지 않음
   - D) 처음 충격은 작지만 회복 시간은 거의 줄지 않았다

<details>
<summary>정답 보기</summary>

**정답: D) 처음 충격은 작지만 회복 시간은 거의 줄지 않았다**

**설명:**
회복이 느린 원인은 확인하지 못했습니다. cache 자리 경쟁은 reader cache가 73%만 차 있던 이유로 보입니다.

</details>

[본문으로 돌아가기](../../database/03-aurora-failover-cold-cache.md)
