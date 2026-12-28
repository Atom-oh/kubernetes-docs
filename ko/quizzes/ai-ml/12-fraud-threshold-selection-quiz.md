# 오류 비용 기반의 사기 탐지 기준값 선택 퀴즈

1. 사기가 매우 드문 데이터에서 정확도가 쓸모없는 이유는?
   - A) 모두 통과시켜도 99.88%가 되어 구분이 안 된다
   - B) 정확도는 계산할 수 없다
   - C) threshold와 무관하게 0이다
   - D) 항상 50%다

<details>
<summary>정답 보기</summary>

**정답: A) 모두 통과시켜도 99.88%가 되어 구분이 안 된다**

**설명:**
놓친 사기와 잘못 막은 정상을 따로 셉니다.

</details>

2. `C_miss / C_block`이 커지면 cost 최소 기준값은?
   - A) 항상 0.5다
   - B) 낮아진다(더 많이 막는다)
   - C) 높아진다
   - D) 변하지 않는다

<details>
<summary>정답 보기</summary>

**정답: B) 낮아진다(더 많이 막는다)**

**설명:**
1배 0.960에서 1,000배 0.0002였습니다.

</details>

3. model을 새로 배포할 때 threshold는?
   - A) 0.5로 되돌린다
   - B) 자동으로 맞으므로 두지 않는다
   - C) model과 한 쌍으로 versioning한다
   - D) 이전 값을 고정한다

<details>
<summary>정답 보기</summary>

**정답: C) model과 한 쌍으로 versioning한다**

**설명:**
seed만 달라도 0.095~0.160이었습니다.

</details>

4. 사람 확인 단계의 이득을 판단하려면 먼저?
   - A) model의 tree 수 증가
   - B) GPU 추가
   - C) accuracy 재계산
   - D) reviewer의 정답률 측정

<details>
<summary>정답 보기</summary>

**정답: D) reviewer의 정답률 측정**

**설명:**
90% 가정만으로 이득이 거의 사라졌습니다.

</details>

[본문으로 돌아가기](../../ai-ml/12-fraud-threshold-selection.md)
