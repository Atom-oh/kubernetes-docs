# AI로 옮긴 legacy 코드의 출력 동등성 검증

> **re:Invent 2026 시리즈 · 30편**\
> **측정 환경**: 392줄 COBOL 원본(GnuCOBOL 3.2), Java 21 대상, Antigravity CLI 1.6.4의 Gemini Helium(low 10회/방법, medium 5회/방법)\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

요구사항 문서를 먼저 쓰는 방식이든 바로 변환하는 방식이든, 동등성의 기준은 **원본을 실행한 출력**입니다. 문서와 코드를 서로 견주면 둘이 같은 오류를 공유할 때 통과합니다.

```mermaid
flowchart LR
  I[고정한 입력] --> O[원본 COBOL 실행] --> G[정답 파일 + exit code]
  I --> N[변환한 Java 실행<br/>network 차단 container] --> C[byte 단위 비교]
  G --> C
```

## 1. 정답 만들기

운영과 **같은 compiler와 옵션**의 출력을 정답으로 씁니다. 이 실험은 다음을 사용했습니다.

```bash
cobc -x -std=ibm -fno-arithmetic-osvs -fbinary-truncate -fsign=ebcdic
```

채점 입력 48건(평범 20, 경계 28)은 agent가 접근할 수 없게 두고, 생성 파일 3개의 모든 byte와 exit code가 같아야 일치로 셌습니다. IBM compiler의 overflow 동작은 다를 수 있습니다.

## 2. 문법 밖의 규칙: field의 모양

| 원본 | 흔한 오역 |
|---|---|
| `PIC 9`(부호 없음)에 `0 - 1` → 1 | -1 |
| `COMPUTE WS-DAYS(PIC 9(3)) = a - b` → `abs(a-b) % 1000` | `a - b` |
| `WRITE NEW-REC FROM ACCT-REC`: 안 바꾼 field는 byte 그대로 | 숫자로 parse 후 다시 format(`…4`와 `…D`가 모두 `D`) |
| 일곱 자리 report field는 상위 자리가 잘림 | 전체 출력 |

```java
BigDecimal wsDaily = wsRate.divide(BigDecimal.valueOf(wsYearDays), 8, RoundingMode.DOWN); // PIC 9V9(8)
wsDays = Math.abs(wsTxnDay - wsLastDay) % 1000;                                          // PIC 9(3), unsigned
```

읽은 80 byte record를 보관하고 **바뀐 field만 덮어쓰면** byte 차이를 막을 수 있습니다.

## 3. 측정 결과 (low, 방법당 10회)

| 방법 | 평범한 입력 | 경계 입력 평균(28) | 시간 | 생성 token |
|---|---|---:|---:|---:|
| 바로 변환 | 200/200 | 23.4 (21~27) | 60초 | 11.8k |
| 문서 먼저 | 200/200 | 24.5 (22~27) | 91초 | 19.0k |
| 변환 후 재검토 | 200/200 | 24.8 (23~26) | 73초 | 14.9k |
| 문서만 보고 | 180/200 | 22.5 (16~26) | 57초 | 10.9k |

- "문서만 보고"의 시간과 token에는 문서를 쓴 몫이 들어 있지 않습니다.
- "문서 먼저"와 "바로"의 차이 1.1건은 permutation test에서 p=25%로 사전 기준(2.5%)에 못 미쳤습니다. 차이가 **없다**는 증명은 아닙니다.
- 원본을 본 세 방법은 평범한 입력만 시험했다면 모두 통과했을 것입니다. 이 세 방법 30회의 실패 113건 대부분은 업무 규칙이 아니라 COBOL의 숫자 저장 방식이었습니다.
- medium으로 올리면 네 방법 평균이 27.2~27.4였습니다. 사전 질문이 아니었고 한 모델의 관찰입니다.

## 4. 코드로 옮겨진 문서의 오류

문서 10벌의 280칸 중 246칸이 맞고 32칸이 빠지고 2칸이 틀렸습니다. 두 벌이 출금 횟수 underflow를 `9`라고 단정했고, 두 문서에서 각각 두 개씩 나온 Java 네 개가 `(cnt + 9) % 10`으로 같은 오류를 냈습니다(원본은 1). 문서 검토만으로는 찾을 수 없고, **출금 없이 취소부터 있는 입력**이 있어야 드러납니다. 문서 없이 변환한 쪽도 10회 중 2회 같은 오류가 있었습니다.

규칙 문장마다 원본 실행으로 확인한 입력을 하나씩 붙이고, 확인하지 못한 문장은 "원본 실행 확인 필요"로 표시합니다. 작은 규칙 변경(5쌍)에서는 문서 유무가 결과 Java를 바꾸지 않았고, 1회는 코드만 고치고 문서를 남겨 뒀습니다.

## 5. 검증 절차

1. 원본을 실행해 입력·출력 쌍을 보관합니다(개인정보는 가립니다).
2. field마다 0, max, max+1, 음수, 날짜 역순·윤년·연말, 빈 파일, 순서 섞기를 입력에 넣습니다.
3. agent에게는 연습 입력 한 건과 그 예시 정답만 주고 채점 입력과 정답은 숨깁니다. sandbox 밖 파일은 읽지 못하게 막습니다.
4. byte와 exit code를 비교합니다.
5. 차이마다 원인을 기록하고 code와 문서를 함께 고칩니다.

```bash
# 4장의 틀린 Java 예시. Java 21, Python 3 필요(COBOL compiler 불필요)
git clone --depth 1 https://github.com/Atom-oh/tech-blog.git
cd tech-blog/assets/data/cobol-spec-migration
mkdir -p ~/cobol-lab/java ~/cobol-lab/new
javac -d ~/cobol-lab/java measured/runs/low/spec-01/Intpost.java
cp cases/boundary/b04-reversal-first/*IN ~/cobol-lab/new
java -cp ~/cobol-lab/java Intpost ~/cobol-lab/new
python3 scripts/compare-output.py cases/boundary/b04-reversal-first/ACCTOUT ~/cobol-lab/new/ACCTOUT \
  --lrecl 80 --fields 계좌:1:8,잔액:21:11   # 같으면 0, 다르면 1, 비교 불가면 2
```

## 6. 한계

프로그램 1개(392줄), 모델 1개의 결과이고 대규모 system, database, 화면, 다른 모델에 옮길 수 없습니다. Kiro의 spec 기능이나 property test는 시험하지 않았습니다. 문서 채점은 AI 판정을 사람이 아닌 작성 agent가 부분 재검토한 것이라 246칸은 후한 값입니다.

## 참고 자료

- [AI에게 옛 COBOL을 옮기게 할 때](https://blog.atomai.click/cobol-spec-migration/) · [원본, 지시문, script, 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/cobol-spec-migration)
- [GnuCOBOL](https://gnucobol.sourceforge.io/) · [Kiro Specs](https://kiro.dev/docs/specs/)

[퀴즈](../quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
