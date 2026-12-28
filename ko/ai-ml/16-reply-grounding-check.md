# AI 고객 답변의 문장별 근거 검사

> **re:Invent 2026 시리즈 · 34편**\
> **측정 환경**: 서울·도쿄 리전 Amazon Bedrock, Claude Haiku 5.5(`jp`)·Opus 5.5(서울 in-Region), Bedrock Guardrails contextual grounding, boto3 1.45.8, 합성 설명서 50문장·문의 50개\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

"답이 맞는가"를 묻지 않고, **문장마다 근거 문장 번호**를 model이 표로 만들게 한 뒤 **코드가 판정**합니다. 기준은 설명서 하나이며, 설명서가 틀리면 틀린 답도 통과합니다.

```mermaid
flowchart LR
  R[답변] --> S[코드가 문장 분리] --> M[model: 문장별 kind/verdict/evidence] --> D{코드 판정}
  D -->|pass| H[상담원 검토 후 발송]
  D -->|block| F[수정·재작성]
  D -->|error| F
```

## 1. 요청 구성

규칙과 설명서는 `system`, 답은 `messages`에 두고 `cachePoint`로 나눕니다. 출력은 structured output의 JSON schema로 강제합니다.

```python
r = client.converse(
    modelId=model, system=[{"text": RULES + listing}, {"cachePoint": {"type": "default"}}],
    messages=[{"role": "user", "content": [{"text": "답변:\n" + "\n".join(f"A{i} {s}" for i, s in enumerate(sentences(reply), 1))}]}],
    inferenceConfig={"maxTokens": max_tokens}, additionalModelRequestFields={"output_config": {"effort": "low"}},
    outputConfig={"textFormat": {"type": "json_schema", "structure": {"jsonSchema": {"name": "rows", "schema": json.dumps(schema(manual))}}}})
```

`evidence`의 `enum`에 설명서 번호를 넣어 없는 번호를 만들 수 없게 합니다. 설명서 문장을 더하거나 빼면 새 schema가 되고 첫 compile은 최대 약 90초 걸릴 수 있으므로, read timeout을 120초 이상으로 두고 변경 뒤 한 번 미리 호출합니다. "문장당 정확히 한 줄"은 schema로 강제하지 않으므로 코드가 확인합니다.

판정 순서: ① 문장 번호가 정확히 한 번씩 있는가 ② 근거 번호가 존재하는가 ③ 주장 아님 표시가 타당한가 ④ 주장인데 `supported`가 아니면 block ⑤ `supported`라도 문장의 메뉴 이름이 설명서에 없으면 block.

```python
if not parts or sorted(r["n"] for r in rows) != list(range(1, len(parts) + 1)):
    return result("error", ["표에 빠지거나 겹친 문장이 있음"])
```

## 2. 결과

| 검사 (틀린 답 50 / 맞는 답 50) | 막은 틀린 답 | 잘못 막은 맞는 답 |
|---|---:|---:|
| 코드만(메뉴 이름·숫자) | 22 | 5 |
| 문장별 대조, Haiku | 48 (95% CI 87~99%) | 2 |
| 문장별 대조, Opus | 50 (93~100%) | 1 |
| Guardrails Classic | 28 | 15 |
| Guardrails Standard | 37 | 13 |

코드만으로는 "있는 메뉴를 엉뚱하게 안내"한 답 10개 중 하나도 못 막았습니다. 그러나 AI가 설명서를 보고 쓴 맞는 답 393개 중 Haiku는 94개(+확인 불가 8), Opus는 105개를 막았습니다. 까닭은 주로 설명서의 빈칸과 덧붙인 말이었습니다. 설명서에 두 문장을 더하자 Opus 105 → 74, Haiku 94 → 78이 됐지만 **Opus에서는 전에 통과하던 18개가 새로 막혔습니다**. 같은 답의 판정은 재검사에서 바뀔 수 있습니다.

**처음 규칙**(측정 전에 고정)은 model이 주장으로 표시한 문장만 설명서 근거를 확인합니다. **고친 규칙**(결과를 본 뒤 추가)은 여기에 더해, "모른다"로 표시됐지만 부정 표현도 인사도 아닌 문장과, 인사로 표시됐지만 설명서에 없는 메뉴·숫자가 든 문장을 막습니다. 표는 처음 규칙의 결과이고, 위 393개 수치는 고친 규칙의 결과입니다(고친 규칙에서 Haiku는 틀린 답 49개를 막습니다). 같은 393개에서 Guardrails Standard는 44개를 막았지만, 설명서 없이 쓴 틀린 답 168개 중 Haiku가 모두 막은 것을 24개 통과시켰습니다.

## 3. 구멍과 규칙 변경

Haiku는 근거 없는 날짜 문장을 "모른다는 문장"으로 표시했고 주장만 검사하던 코드를 통과했습니다. model이 붙인 label도 신뢰 경계 밖입니다. 규칙을 고칠 때마다 **틀린 답 차단 수와 맞는 답 오차단 수를 다시** 잽니다. 낱말 기반 규칙에는 남는 구멍이 있습니다.

## 4. Fail-closed

```python
if check_claims(client, model, manual, reply)["status"] == "pass":
    to_reviewer(reply)
else:            # 'block'과 'error' 모두 멈춤
    to_rewrite(reply)
```

오류 없이 검사가 빠지는 경우가 있습니다. Guardrails에 답을 `source="INPUT"`으로 보내면 점수 없이 "조치 없음"이 왔고, 표에서 문장이 빠져도 예외가 없습니다. **검사했다는 증거**(모든 문장의 행, 두 점수)를 요구합니다. timeout, `maxTokens` 잘림(`stopReason`이 `end_turn` 아님), `AccessDeniedException`은 error입니다. error 수에 alarm을 겁니다.

## 5. Guardrails와의 선택

| | Classic | Standard |
|---|---|---|
| 한국어 | 지원 안 함 | 지원 |
| 처리 위치 | 호출 Region | cross-Region profile 필수(다른 APAC Region 가능) |

점수는 답 전체에 하나라 어느 문장이 문제인지 알 수 없습니다. 처리 Region을 제한해야 하거나 문장별 사유가 필요하면 문장별 대조를, prompt 관리를 피하고 빠른 응답이 필요하며 cross-Region이 허용되면 Standard를 씁니다. threshold는 자기 데이터로 맞춥니다.

| 검사 | p50 | p95 | 1,000개당(계산) |
|---|---:|---:|---:|
| Haiku 대조 | 0.82초 | 3.11초 | USD 0.12 |
| Opus 대조 | 1.31초 | 3.45초 | USD 3.69 |
| Standard | 0.40초 | 0.47초 | USD 0.23 |

cache가 유지될 때의 값입니다. 5분 안에 다시 호출하지 않으면 cache write만 발생해 더 비쌉니다.

## 6. 한계

합성 app 1개, 문의 50개이고 사람이 채점하지 않았습니다(AI 답 600개는 정답표 규칙, 표본 120개만 Claude 재검토). 생성·검사·검토가 모두 Claude 계열이라 함께 놓치는 오류가 있을 수 있습니다. 긴 설명서, 잘못된 설명서, 검사 model을 속이는 입력, 실제 고객 문의는 재지 않았습니다. 입력 공격 검사는 [prompt injection 탐지](./10-prompt-injection-detection.md), 실행 승인은 [tool call 통제](./11-agent-tool-call-authorization.md)를 참고합니다.

## 참고 자료

- [AI 답변을 내보내기 전의 근거 검사](https://blog.atomai.click/ai-reply-grounding-check/) · [scripts와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-reply-grounding-check)
- [Contextual grounding check](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-contextual-grounding-check.html) · [Structured output](https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html) · [Prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)

[퀴즈](../quizzes/ai-ml/16-reply-grounding-check-quiz.md)
