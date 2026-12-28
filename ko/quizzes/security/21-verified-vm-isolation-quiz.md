# 형식 검증된 VM 격리의 보장 범위 퀴즈

1. 무작위 시험 10억 번을 통과했으니 증명한 것과 같다는 주장에 먼저 확인할 것은 무엇입니까?
   - A) 시험이 뽑는 입력과 설정의 범위
   - B) 시험에 사용한 CPU 세대
   - C) compiler의 최적화 level
   - D) 시험 log의 크기

<details>
<summary>정답 보기</summary>

**정답: A) 시험이 뽑는 입력과 설정의 범위**

**설명:**
VM 4개로 고정한 시험은 256번째 VM에서만 드러나는 결함에 횟수와 무관하게 도달할 수 없습니다.

</details>

2. `13 verified, 0 errors`인데 새 VM이 이전 VM의 값을 읽었습니다. 가능한 원인은 무엇입니까?
   - A) 명세에 "0으로 채운다"가 없음
   - B) Verus가 반복문을 확인하지 않음
   - C) VM 수가 `forall`의 범위를 넘음
   - D) 시험 시드가 같음

<details>
<summary>정답 보기</summary>

**정답: A) 명세에 "0으로 채운다"가 없음**

**설명:**
검증 도구는 적어 둔 명세만 확인합니다.

</details>

3. `external_body`를 붙인 함수의 본문이 명세와 다를 때 옳은 설명은 무엇입니까?
   - A) 기본 설정은 알리지 않으며 `--no-cheating`은 이 표시 자체를 거부한다
   - B) Verus가 본문을 검증해 항상 실패시킨다
   - C) Rust compiler가 차이를 보고한다
   - D) 실행 시 panic이 난다

<details>
<summary>정답 보기</summary>

**정답: A) 기본 설정은 알리지 않으며 `--no-cheating`은 이 표시 자체를 거부한다**

**설명:**
본문을 보지 않고 명세를 가정합니다. 해당 경로를 실제로 호출하는 시험이 필요합니다.

</details>

4. 항상 0을 반환하는 내용 검증과 별개로, 시간 channel을 이 Verus 모형에서 다루지 못하는 이유는 무엇입니까?
   - A) 모형에 시간이 없다
   - B) page 크기가 너무 작다
   - C) VM이 두 개뿐이다
   - D) `decreases`가 잘못되었다

<details>
<summary>정답 보기</summary>

**정답: A) 모형에 시간이 없다**

**설명:**
값의 변화만 모형화하므로 처리 시간에 관한 성질은 표현할 수 없습니다.

</details>

5. 백서가 말하는 성질에 포함되지 않는 것은 무엇입니까?
   - A) availability
   - B) confidentiality
   - C) memory safety
   - D) functional correctness

<details>
<summary>정답 보기</summary>

**정답: A) availability**

**설명:**
server가 멈추지 않는다는 보장은 문서의 성질에 없습니다.

</details>

[본문으로 돌아가기](../../security/21-verified-vm-isolation.md)
