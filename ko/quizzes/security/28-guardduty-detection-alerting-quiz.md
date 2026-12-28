# GuardDuty 탐지에서 알림까지의 지연, 집계, 누락 점검 퀴즈

1. 같은 role이 bucket 5개의 logging을 껐습니다. 알림에서 무엇을 가정하면 안 됩니까?
   - A) CloudTrail에 기록이 남는다는 것
   - B) 심각도가 Low라는 것
   - C) 알림에 적힌 bucket이 전부라는 것
   - D) finding이 생성된다는 것

<details>
<summary>정답 보기</summary>

**정답: C) 알림에 적힌 bucket이 전부라는 것**

**설명:**
집계된 finding의 갱신 알림은 일부만 보여 줍니다.

</details>

2. `severity >= 4` filter만 두면 bucket public access 해제 finding은?
   - A) High로 승격된다
   - B) 즉시 도착한다
   - C) finding이 생성되지 않는다
   - D) Low라 도착하지 않는다

<details>
<summary>정답 보기</summary>

**정답: D) Low라 도착하지 않는다**

**설명:**
측정한 bucket 설정 finding은 2.0이었습니다.

</details>

3. 처음부터 logging이 꺼져 있던 bucket은 어떻게 확인합니까?
   - A) Security Hub CSPM이나 Config 같은 상태 점검
   - B) GuardDuty finding을 기다린다
   - C) sample finding을 생성한다
   - D) EventBridge 규칙을 늘린다

<details>
<summary>정답 보기</summary>

**정답: A) Security Hub CSPM이나 Config 같은 상태 점검**

**설명:**
GuardDuty finding은 변경 행동을 봅니다.

</details>

4. Sample finding으로 확인할 수 없는 것은?
   - A) EventBridge 경로
   - B) 갱신 알림 지연과 bucket의 scan 대상 여부
   - C) 규칙과 수신처 연결
   - D) 알림 문구

<details>
<summary>정답 보기</summary>

**정답: B) 갱신 알림 지연과 bucket의 scan 대상 여부**

**설명:**
반복 sample은 바로 도착합니다.

</details>

5. 어떤 행동에 finding이 없었습니다. 옳은 결론은?
   - A) 행동이 실패했다
   - B) 비활성화해도 된다
   - C) 이 조건에서 관찰되지 않았을 뿐이다
   - D) GuardDuty가 절대 탐지할 수 없다

<details>
<summary>정답 보기</summary>

**정답: C) 이 조건에서 관찰되지 않았을 뿐이다**

**설명:**
조건과 학습 상태에 따라 다릅니다.

</details>

[본문으로 돌아가기](../../security/28-guardduty-detection-alerting.md)
