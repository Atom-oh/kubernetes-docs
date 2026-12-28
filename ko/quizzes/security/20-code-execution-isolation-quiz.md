# 신뢰할 수 없는 코드의 실행 격리 경계 선택 퀴즈

1. MicroVM 10대의 boot ID가 두 값뿐이었습니다. 설계에 주는 의미는 무엇입니까?
   - A) image build 시점에 만든 secret은 VM끼리 공유되므로 `/run` hook에서 생성해야 한다
   - B) VM이 실제로는 격리되지 않는다
   - C) region을 바꿔야 한다
   - D) suspend를 사용할 수 없다

<details>
<summary>정답 보기</summary>

**정답: A) image build 시점에 만든 secret은 VM끼리 공유되므로 `/run` hook에서 생성해야 한다**

**설명:**
VM은 같은 snapshot에서 이어 실행합니다.

</details>

2. Sandbox Pod의 network가 0.11Gbps에 머뭅니다. 먼저 확인할 것은 무엇입니까?
   - A) 기본 throttle annotation(대역폭과 packet/s 모두)
   - B) CPU request
   - C) Pod의 `terminationGracePeriodSeconds`
   - D) image digest

<details>
<summary>정답 보기</summary>

**정답: A) 기본 throttle annotation(대역폭과 packet/s 모두)**

**설명:**
100Mbps와 1,500pps의 token bucket이 따로 적용되며 annotation은 Pod 생성 시에만 읽습니다.

</details>

3. 같은 Pod Identity role의 세 Pod 중 KMS `Decrypt`가 성공한 경우는 무엇입니까?
   - A) confidential-sandbox의 attestation 포함 요청
   - B) 일반 Pod의 요청
   - C) isolated-sandbox의 attestation 포함 요청
   - D) confidential-sandbox의 attestation 없는 요청

<details>
<summary>정답 보기</summary>

**정답: A) confidential-sandbox의 attestation 포함 요청**

**설명:**
key policy가 PCR17을 요구하며 isolated Pod는 고정값으로 측정됩니다.

</details>

4. container의 `docker pause` 결과를 MicroVM suspend와 비교할 때 옳은 설명은 무엇입니까?
   - A) pause는 host memory를 계속 점유한다
   - B) pause는 compute와 memory를 모두 해제한다
   - C) suspend는 memory를 잃는다
   - D) 두 방식 모두 kernel을 분리한다

<details>
<summary>정답 보기</summary>

**정답: A) pause는 host memory를 계속 점유한다**

**설명:**
unpause는 빠르지만 memory가 host에 남습니다.

</details>

5. kernel 버전 번호가 일반 Pod와 sandbox Pod에서 같을 때 내릴 수 있는 결론은 무엇입니까?
   - A) 버전만으로는 같은 kernel인지 알 수 없어 build, boot ID, uptime을 확인한다
   - B) 반드시 같은 kernel이다
   - C) sandbox가 적용되지 않았다
   - D) node가 재부팅됐다

<details>
<summary>정답 보기</summary>

**정답: A) 버전만으로는 같은 kernel인지 알 수 없어 build, boot ID, uptime을 확인한다**

**설명:**
측정에서 버전은 같았지만 build와 boot ID가 달랐습니다.

</details>

[본문으로 돌아가기](../../security/20-code-execution-isolation.md)
