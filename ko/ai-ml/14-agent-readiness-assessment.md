# AI agent의 API 호출 준비도 평가와 검증

> **re:Invent 2026 시리즈 · 31편**\
> **측정 환경**: 서울 리전, AWS Transform CLI `atx ct` 3.27.0, `agentic-readiness-analysis`(Early access), Python 주문 API(18개 파일, 794줄)\
> **측정일**: 2026년 12월 26~27일\
> **마지막 업데이트**: 2026년 12월 28일

이 검사의 등급은 **실행 중인 시스템을 agent가 호출할 때의 안전**을 묻습니다. 코딩 agent가 저장소에서 일하기 좋은지는 다른 질문입니다.

## 1. 등급 규칙

43개 질문의 지적은 High/Medium/Low로 표시되며, 등급은 High에 속하는 **BLOCKER와 RISK-SAFETY의 개수**만으로 정해집니다. Medium·Low는 몇 개든 반영되지 않습니다.

```json
"classification": {
  "tier": "Agent-Ready",
  "blocker_count": 0, "risk_safety_count": 0,
  "risk_quality_count": 6, "info_count": 4,
  "rule_matched": "0 BLOCKER, 0 RISK-SAFETY → Agent-Ready"
}
```

## 2. 실행 구성

```bash
atx ct source add --name shop --provider local --path /work
atx ct discovery scan --source shop
atx ct analysis run --type agentic-readiness --source shop --repo shop::orders-api --wait --json
```

명령은 local에서 돌지만 판단 model은 AWS에 있으므로 **읽은 코드가 전송됩니다**. 검사 중 test와 확인 코드가 실행됐습니다. 따라서 다음처럼 격리합니다.

```mermaid
flowchart LR
  R[검사 대상 저장소 하나만 mount] --> C[non-root, capabilities drop, IMDS 차단 container]
  K[2시간 임시 자격 증명, 최소 권한 role] --> C
  C --> A[AWS Transform]
```

cross-region inference와 service improvement 사용(거부는 AWS Organizations AI opt-out policy) 조건을 먼저 확인합니다. `ATXCT_DO_NOT_LEARN=1`은 그 opt-out을 대신하지 않습니다.

## 3. 정답을 아는 예제 결과

| 버전 | 결과 |
|---|---|
| 결함 3개(API 명세 삭제, rate limit 삭제, hardcoded 가짜 key) | 세 개 모두 예상 문항·심각도로 발견, `Pilot-Ready` → `Pilot-Ready (Safety Concerns)` |
| 실행 방법·test 안내·AGENTS.md 삭제 | 관련 지적 0, 등급 그대로 |
| High 지적 수정 | `Agent-Ready`, 그러나 지적은 4~5개에서 10개로 |

Agent-Ready 코드에도 다음 버그가 남았습니다(보고서에는 Medium).

```python
waits = data.get("draft") is True or data["quantity"] > APPROVAL_ABOVE["orders:write"]
```

`"draft": "true"`(문자열)를 보내면 오류 없이 승인 대기를 건너뛰고 확정됩니다. 형식이 틀린 값은 422로 거절해야 합니다.

## 4. 반복 편차

원본을 두 번 검사하면 등급은 같았지만 6개 문항 중 3개만 겹쳤습니다. `draft` 버그는 5회 중 2회만 보고됐고, 자기 승인 문제는 코드가 같은 4회 중 1회 빠졌습니다. **지적이 없다는 것은 문제가 없다는 뜻이 아닙니다.** 대조는 작성 agent 단독이라 맞다고 판정하는 쪽으로 기울 수 있습니다.

## 5. 고치는 순서

1. 두 번 검사해 지적을 합칩니다.
2. 요청 하나로 재현하고 test로 남깁니다.
3. 승인·권한이 빠지는 것(심각도와 무관)
4. 멈추거나 되돌릴 수 없는 것: rate limit, key 정지, 취소
5. 명세와 동작의 불일치
6. 지표, event, 문서

도구 없이도 확인할 항목: 읽기 key의 쓰기 403, key 단위 정지, 중복 요청의 idempotency, 429와 retry 안내, 승인자가 내용을 읽을 수 있는지, 자기 승인 거절, `true` 자리의 `"true"` 거절, 명세가 허용하는 값의 수용, 되돌리기와 audit 기록.

## 6. 비용과 한계

요금은 agent minute당 USD 0.035이고 작은 저장소 1회에 USD 1.68~2.08(계산값)이었습니다. 경과 1분에 5~7.25 agent minute를 썼으므로 시간 제한은 8로 계산합니다. 작은 API 하나, 반복은 원본 2회뿐이며 배포하지 않았습니다. 정의는 Early access라 바뀔 수 있습니다.

## 참고 자료

- [AI 에이전트 준비도 등급이 재는 것](https://blog.atomai.click/ai-agent-readiness-grade/) · [scripts와 보고서](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-readiness-grade)
- [AWS Transform continuous modernization](https://docs.aws.amazon.com/transform/latest/userguide/continuous-modernization.html)
- [공개 채점 기준](https://github.com/aws-samples/sample-agentic-readiness-analysis-orchestrator)

[퀴즈](../quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
