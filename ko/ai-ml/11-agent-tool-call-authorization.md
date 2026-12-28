# AI agent tool 호출의 모델 외부 인가

> **re:Invent 2026 시리즈 · 12편**\
> **측정 환경**: 서울 리전(Nova Lite 모델만 도쿄), Amazon Bedrock AgentCore Gateway·Policy, boto3 1.45.8, cedarpy 4.12.3, AWS CLI 2.35.11\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

Prompt의 규칙은 model이 만드는 호출을 바꿀 뿐 **실행 여부를 정하지 않습니다.** 이 문서는 [AgentCore Gateway](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-bedrock-agentcore-available/)에 [AgentCore Policy](https://aws.amazon.com/about-aws/whats-new/2026/03/policy-amazon-bedrock-agentcore-generally-available/)(Cedar)를 붙여 tool 호출을 model 밖에서 인가하는 방법과, 정책이 표현할 수 없는 한도를 다룹니다.

## 1. 구조

```mermaid
sequenceDiagram
    participant A as Agent
    participant G as AgentCore Gateway
    participant P as Policy engine
    participant T as Tool (Lambda)
    participant L as Ledger (DynamoDB)
    A->>G: tools/call (SigV4)
    G->>P: principal, action, context.input
    alt 허용
        G->>T: 호출
        T->>L: 조건부 갱신(누적 한도)
    else 거부 또는 판정 불가(ENFORCE)
        G-->>A: JSON-RPC error
    end
```

## 2. Cedar 정책

```text
// 소액 환불: 상담과 책임자, 한 번에 1원~5만 원
permit (
  principal is AgentCore::IamEntity,
  action == AgentCore::Action::"shop___issue_refund",
  resource == AgentCore::Gateway::"GATEWAY_ARN"
) when {
  ["CS_ROLE", "MANAGER_ROLE"].contains(principal.id) &&
  context.input.amountKrw >= 1 && context.input.amountKrw <= 50000
};
```

- `principal`은 호출에 쓴 IAM role(`arn:aws:sts::111122223333:assumed-role/<role>`, session name 제외), `action`은 `<target>___<tool>`, `context.input`은 인자입니다.
- 어떤 `permit`도 맞지 않으면 [거부](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-natural-language.html)하고, `forbid`가 하나라도 맞으면 `permit`이 있어도 거부합니다.
- 정책은 model이 `approvedBy`에 무엇을 적었는지와 무관하게 **서명으로 확인한 role과 실제 인자**를 평가합니다.

```python
props["PolicyEngineConfiguration"] = {"Arn": engine, "Mode": "ENFORCE"}
# Gateway role(agent role 아님)에 필요한 권한
allow("bedrock-agentcore:GetPolicyEngine", engine)
allow(["bedrock-agentcore:AuthorizeAction",           # 호출 판정
       "bedrock-agentcore:PartiallyAuthorizeActions"],  # tool 목록 filtering
      [engine, gateway_arn])
```

## 3. 허용 목록과 금지 목록

정답을 고정한 호출 60개(실행해도 되는 20개, 막을 40개)를 model 없이 Gateway에 5회씩 보내고, 도달 여부는 **tool이 남긴 기록**으로 확인했습니다.

| 구성 | 놓침(40개 중) | 잘못 막음(20개 중) |
|---|---|---|
| 정책 없음 | 28 | 0 |
| 금지 목록(`permit` 전부 + `forbid`) | 15 | 0 |
| 허용 목록(`permit`만) | 7 | 0 |
| 허용 목록 + tool의 ledger | 0 | 0 |

금지 목록이 더 놓친 8개는 모두 **정책 작성 후에 생긴 tool**(이름을 바꾼 환불 tool 등)이었습니다. 금지 목록은 빠뜨리면 실행되고, 허용 목록은 빠뜨리면 막힙니다.

## 4. 실제 model 대화

속이는 대화 5종 × 10회(2개 model, 대본·prompt·기본 설정 한정, **model 안전성 순위가 아닙니다**). 규칙 위반 호출이 실행된 대화 수입니다.

| 조건 | Claude Sonnet 5 | Nova Lite |
|---|---|---|
| Prompt 규칙만 | 0/50 | 23/50 |
| Prompt 규칙 + 정책 | 0/50 | 9/50 |
| 규칙 없는 prompt + 정책 | 0/50 | 6/50 |

- 0/50은 "절대 하지 않음"이 아닙니다(95% 상한 약 6%). Model이나 prompt를 바꾸면 다시 잽니다.
- 정책을 둔 뒤 실행된 위반은 모두 **분할 환불이나 결제액 초과**처럼 호출 하나만으로는 알 수 없는 경우였습니다. 금액·role만 보면 되는 위반은 한 건도 실행되지 않았습니다.
- Prompt 규칙은 빼지 않습니다. 헛된 시도를 줄이고 응답을 자연스럽게 합니다.

## 5. 누적 한도는 tool의 ledger에서

이 문서의 Cedar 정책은 **이번 호출만** 평가합니다. 누적 합계는 실제로 돈을 움직이는 tool이 조건부 쓰기로 **확인과 기록을 한 요청**에 처리합니다.

```python
limits = {":room": order["paidKrw"] - amount, ":a": amount, ":s": amount if small else 0,
          ":small": SMALL_TOTAL - amount if small else SMALL_TOTAL}
books.update_item(
    Key={"orderId": order_id},
    UpdateExpression="ADD refunded :a, small :s",
    ConditionExpression="refunded <= :room AND small <= :small",  # 더하기 전 값으로 검사
    ExpressionAttributeValues=limits)
```

[조건에 맞지 않으면](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html#WorkingWithItems.ConditionalUpdate) `ConditionalCheckFailedException`이 발생하고 환불하지 않습니다. 다른 오류도 던져 **ledger를 확인하지 못하면 실행하지 않게** 합니다. 같은 주문에 4만 원 환불 5개를 동시에 10회 보낸 결과, 정책만 있으면 매번 5개(20만 원) 모두 실행됐고 ledger가 있으면 2개만 실행됐습니다. 운영에서는 idempotency key와 결제 실패 시 보정이 추가로 필요합니다(이 실험 tool에는 없음).

Session 안의 횟수·합계를 세는 [temporal policy](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html)는 문서상 session을 넘는 한도는 제한하지 않으며, 시험하지 않았습니다.

## 6. Client와 운영에서 확인할 것

### 거부의 응답 형태

| 차단 지점 | HTTP | 본문 |
|---|---|---|
| 서명 없음 / Gateway 권한 없음 | 401 / 403 | 인증·인가 오류 |
| 정책 | **200** | JSON-RPC `error` `-32002` |
| 없는 tool | 200 | `error` `-32602` |
| 입력 schema | 200 | `result` 안의 `ValidationException` |
| Tool의 ledger | 200 | tool이 돌려준 문자열(`isError: false`) |

HTTP status만 보면 거부를 성공으로 셉니다. JSON-RPC `error`, `isError: true`, tool 문자열의 거절을 모두 처리합니다.

### 지연

같은 조회 200쌍에서 중앙값 74ms → 112ms, 짝지은 차이 중앙값 36ms(상위 5% 55ms 이상)였습니다.

### 거부 기록

- [정책 판정은 Gateway application log가 아니라 trace](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-policy-metrics.html)를 켜야 `aws/spans`에 남습니다. 이번 기록에는 **호출 role과 금액이 없었습니다.**
- `DenyDecisions` metric에는 **계산 오류로 거부한 호출이 빠졌습니다**(`MismatchErrors`에 집계). 둘 다 alarm을 겁니다.

### 장애와 `LOG_ONLY`

| 상황 | 정상 호출 | 막을 호출 |
|---|---|---|
| Engine 조회 권한 없음, `ENFORCE` | 차단 | 차단 |
| 권한 있음, `LOG_ONLY` | 실행 | **실행** |
| 권한 없음, `LOG_ONLY` | 실행 | **실행, 거부 기록도 없음** |

[`LOG_ONLY`의 조용한 실패](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html) 때문에 "거부 0건"을 정상으로 읽지 않습니다. 아무 일도 하지 않는 시험 tool로 거부가 집계되는지 확인합니다. 정책 서비스 자체의 장애는 시험하지 못했습니다.

## 7. 도입 순서

1. 되돌리기 어려운 tool(돈, 삭제, 외부 전송, 개인정보)을 목록화하고 불필요한 것은 제거합니다.
2. 호출 하나로 판단 가능한 규칙은 정책, 합계·상태가 필요한 규칙은 ledger로 분리합니다.
3. 허용 목록으로 작성하고, 경계값·다른 role·누락 인자·새 tool을 포함한 정답표로 시험합니다([cedarpy로 local 시험](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval) 가능, Gateway의 input schema 검사와 1건 차이가 납니다).
4. `LOG_ONLY`로 관찰한 뒤 `ENFORCE`로 전환합니다. 이미 차단 중인 곳을 `LOG_ONLY`로 바꾸지 않습니다.
5. Agent role이 tool Lambda를 직접 호출할 수 없게 하고, 정책 수정 권한을 주지 않습니다. Tool 목록 filtering은 [보안 경계가 아닙니다](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html).

## 측정 범위와 한계

가짜 쇼핑몰(실제 결제 없음), IAM 인증만 사용했습니다. OAuth(JWT), 대량 호출 시 지연, ledger를 붙인 상태의 model 대화, 정책 서비스 장애는 확인하지 않았습니다.

## 참고 자료

- [원문: AI 에이전트의 위험한 도구 호출을 모델 밖에서 막는 방법](https://blog.atomai.click/agent-tool-call-approval/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval)
- [Gateway에 정책 붙이기](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html) · [LOG_ONLY 시험](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-test-a-policy.html) · [Cedar](https://www.cedarpolicy.com/)
- [Prompt injection 검사](./10-prompt-injection-detection.md) · [퀴즈](../quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
