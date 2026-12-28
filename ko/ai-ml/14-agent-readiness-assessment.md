# AI agent의 API 호출 준비도 평가와 검증

> **re:Invent 2026 시리즈 · 31편**\
> **근거**: 공개 채점 기준, AWS 공식 문서, 시리즈 글의 구성 설명\
> **범위**: `agentic-readiness-analysis` 정의는 AWS 문서에서 **Early access**이므로, 글의 검사 실행 결과(등급, 지적 수, 시간, 비용 측정)는 싣지 않습니다.\
> **마지막 업데이트**: 2026년 12월 28일

AWS Transform CLI(`atx ct`) 검사의 등급은 **실행 중인 시스템을 agent가 호출할 때의 안전**을 묻습니다. 코딩 agent가 저장소에서 일하기 좋은지는 다른 질문입니다.

## 1. 등급 규칙

공개 채점 기준의 질문별 지적은 High/Medium/Low로 표시되며, 등급은 High에 속하는 **BLOCKER와 RISK-SAFETY의 개수**만으로 정해집니다. Medium·Low는 몇 개든 반영되지 않습니다.

| 등급 | BLOCKER | RISK-SAFETY |
|---|---:|---:|
| Agent-Ready | 0 | 0 |
| Pilot-Ready | 0 | 1~2 |
| Pilot-Ready (Safety Concerns) | 0 | 3 이상 |
| Remediation Required | 1~2 | 무관 |
| Not Agent-Integrable | 3 이상 | 무관 |

질문 수는 공개 채점 기준이 43개, AWS 사용 설명서가 56개로 다르게 적고 있습니다.

## 2. 실행 구성

```bash
atx ct source add --name shop --provider local --path /work
atx ct discovery scan --source shop
atx ct analysis run --type agentic-readiness --source shop --repo shop::orders-api --wait --json
```

명령은 local에서 돌지만 판단 model은 AWS에 있으므로 **읽은 코드가 전송됩니다**. 검사는 저장소의 test와 확인 코드를 실행할 수 있습니다. 따라서 다음처럼 격리합니다.

```mermaid
flowchart LR
  R[검사 대상 저장소 하나만 mount] --> C[non-root, capabilities drop, IMDS 차단 container]
  K[2시간 임시 자격 증명, 최소 권한 role] --> C
  C --> A[AWS Transform]
```

cross-region inference와 service improvement 사용(거부는 AWS Organizations AI opt-out policy) 조건을 먼저 확인합니다. `ATXCT_DO_NOT_LEARN=1`은 그 opt-out을 대신하지 않습니다.

## 3. 등급이 답하지 않는 것

- Medium·Low 지적은 등급에 반영되지 않습니다. 승인 없이 상태가 바뀌는 입력 처리 같은 문제가 Medium으로 분류되면 등급은 그대로입니다.
- 실행·test 방법 문서나 AGENTS.md를 묻는 질문은 공개 채점 기준에 없습니다. 코딩 agent가 일할 준비는 빈 환경에서 문서의 명령만으로 test가 실행되는지 따로 확인합니다.
- 지적이 없다는 것은 문제가 없다는 증명이 아닙니다.

예를 들어 다음과 같은 코드는 `"draft": "true"`(문자열)를 보내면 `is True`가 거짓이 되어, 수량이 승인 기준 이하인 주문은 승인 대기 없이 확정됩니다. 형식이 틀린 값은 422로 거절해야 합니다.

```python
waits = data.get("draft") is True or data["quantity"] > APPROVAL_ABOVE["orders:write"]
```

## 4. 검사 결과의 검증

지적은 문서만 보고 고치지 않고 **요청으로 재현**합니다. 재현한 요청은 test로 남기고, 수정 뒤에는 등급이 아니라 그 요청의 응답이 바뀌었는지를 봅니다.

```mermaid
flowchart LR
  F[지적] --> R[요청으로 재현] --> T[실패하는 test] --> X[수정] --> V[같은 요청 재실행]
```

## 5. 고치는 순서

1. 검사를 두 번 이상 실행해 지적을 합칩니다.
2. 요청 하나로 재현하고 test로 남깁니다.
3. 승인·권한이 빠지는 것(심각도와 무관)
4. 멈추거나 되돌릴 수 없는 것: rate limit, key 정지, 취소
5. 명세와 동작의 불일치
6. 지표, event, 문서

도구 없이도 확인할 항목: 읽기 key의 쓰기 403, key 단위 정지, 중복 요청의 idempotency, 429와 retry 안내, 승인자가 내용을 읽을 수 있는지, 자기 승인 거절, `true` 자리의 `"true"` 거절, 명세가 허용하는 값의 수용, 되돌리기와 audit 기록.

## 6. 비용과 한계

과금 단위는 agent minute이며 단가는 [요금 페이지](https://aws.amazon.com/transform/pricing/)에서 확인합니다. 여러 agent가 동시에 일하면 시간이 합산되므로 처음 1회의 사용량을 본 뒤 횟수를 정합니다. 정의는 Early access라 질문과 규칙이 바뀔 수 있습니다.

## 참고 자료

- [AI 에이전트 준비도 등급이 재는 것](https://blog.atomai.click/ai-agent-readiness-grade/) · [scripts와 보고서](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-readiness-grade)
- [AWS Transform continuous modernization](https://docs.aws.amazon.com/transform/latest/userguide/continuous-modernization.html)
- [공개 채점 기준](https://github.com/aws-samples/sample-agentic-readiness-analysis-orchestrator)

[퀴즈](../quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
