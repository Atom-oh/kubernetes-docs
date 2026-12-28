# CPU 목표 추적의 확장 기준을 측정으로 정하는 방법 퀴즈

1. CPU 목표값을 결정하는 조합은?
   - A) instance 가격만
   - B) vCPU 개수만
   - C) 메모리 크기
   - D) 지연 한도, 새 용량까지의 시간, 요청 증가율

<details>
<summary>정답 보기</summary>

**정답: D) 지연 한도, 새 용량까지의 시간, 요청 증가율**

**설명:**
같은 서버도 조건에 따라 49~80%였습니다.

</details>

2. Intel m7i의 vCPU는?
   - A) SMT thread
   - B) 물리 core
   - C) socket
   - D) NUMA node

<details>
<summary>정답 보기</summary>

**정답: A) SMT thread**

**설명:**
Graviton vCPU는 물리 core입니다.

</details>

3. 1분 지표에서 대기 시간의 대부분은?
   - A) 앱 build
   - B) 감지(경보) 시간
   - C) instance 부팅
   - D) DNS

<details>
<summary>정답 보기</summary>

**정답: B) 감지(경보) 시간**

**설명:**
경보 뒤 첫 응답은 12~20초였습니다.

</details>

4. 고해상도 지표에서 `INSUFFICIENT_DATA`가 된 원인은?
   - A) ASG가 비어 있음
   - B) 상세 모니터링 요금
   - C) OpenTelemetry용 지표 이름을 선택
   - D) TargetValue가 낮음

<details>
<summary>정답 보기</summary>

**정답: C) OpenTelemetry용 지표 이름을 선택**

**설명:**
경보 상태를 확인해야 합니다.

</details>

5. 부하 생성기에서 무엇을 추가로 검증해야 합니까?
   - A) 평균 응답 크기
   - B) TLS version
   - C) region 수
   - D) 요청이 예정 시각에 나갔는지

<details>
<summary>정답 보기</summary>

**정답: D) 요청이 예정 시각에 나갔는지**

**설명:**
CPU 여유만으로는 부족했습니다.

</details>

[본문으로 돌아가기](../../autoscaling/04-cpu-target-tracking-threshold.md)
