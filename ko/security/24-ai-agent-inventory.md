# AI agent inventory와 책임자 관리

> **re:Invent 2026 시리즈 · 9편**\
> **측정 환경**: 도쿄 리전(Agent Registry 지원 리전에 서울이 없음), Amazon Nova 2 Lite와 gpt-oss-20b, AWS CLI 2.44.8, boto3 1.45.8\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

"조직에서 실행 중인 AI agent가 몇 개이며 누가 책임지는가"에 답하려면 **자동 발견 등록 목록**과 **호출 기록**을 대조해야 합니다. 이 문서는 정답을 아는 대상으로 두 목록의 범위와 누락을 측정한 결과, 책임자 관리와 격리 절차를 정리합니다.

## 1. agent의 기준

모델을 한 번 호출해 응답하는 함수는 agent가 아닙니다. 모델이 **다음 행동(tool)을 스스로 고르는 반복**이 있어야 합니다(re:Invent 2026 SEC398도 같은 기준을 설명).

```python
for turn in range(4):
    r = c.converse(modelId=MODEL, messages=msgs, toolConfig=tools, inferenceConfig={"maxTokens": 300})
    m = r["output"]["message"]; msgs.append(m)
    calls = [b["toolUse"] for b in m["content"] if "toolUse" in b]
    if not calls:
        return {"model_calls": turn + 1, "tool_calls": used}
    used += len(calls)
    msgs.append(...)   # tool 결과를 붙여 다시 호출
```

CloudTrail에는 agent와 단발 함수가 모두 `Converse`로 남으므로 **기록만으로 구분할 수 없습니다.**

## 2. 두 목록의 범위

| | AWS Agent Registry | CloudTrail |
|---|---|---|
| 내용 | 등록·[자동 발견](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html)된 자원(2026-08-31 GA) | 모델을 호출한 role(Lambda면 함수) |
| 범위 | 지원하는 resource 종류만 | `bedrock-runtime`의 `Converse`, `ConverseStream`, `InvokeModel`, `InvokeModelWithResponseStream`은 [설정 없이 90일](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html) |
| 빠지는 것 | 지원 밖의 Lambda, server cron 등 | [양방향 streaming·비동기 호출](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-using-cloudtrail.html), [`bedrock-mantle`](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-cloudtrail-mantle.html)(data event), 외부 모델 |

```mermaid
flowchart LR
    R[Agent Registry<br/>등록 목록] --> J{대조}
    T[CloudTrail<br/>호출 기록] --> J
    J --> A[호출만: 미등록]
    J --> B[둘 다: 등록됨]
    J --> C[등록만: 호출 없음 또는 다른 경로]
    J --> D[어느 쪽에도 없음: 사람에게 확인]
```

## 3. 측정 결과

agent 10개와 agent가 아닌 3개(번역 함수, MCP tool server, Gateway)를 만들고 [판정 기준을 먼저 고정](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-agent-inventory/plan.md)했습니다.

- Registry는 agent 10개 중 3개, CloudTrail은 6개, 합쳐 7개를 보였습니다. CloudTrail에만 있던 4개가 미등록, 3개는 어느 쪽에도 없었습니다.
- Registry에 나타난 것은 AgentCore Runtime과 Gateway뿐이었습니다. 호출하지 않은 Runtime도 올라옵니다.
- 자동 생성 record의 **책임자 항목은 모두 비어 있었습니다.** tag와 설명에 적은 담당 정보도 반영되지 않았습니다.
- MCP tool server가 `recordType: AGENT`, `serverProtocol: MCP`로 올랐습니다(문서화된 동작, 사람이 `MCP`로 변경 가능).
- CloudTrail을 role로만 묶으면 6개가 5줄이 됩니다(함수 2개가 role 공유). session, 함수까지 묶어야 합니다.

| 항목(중앙값, 최소~최대) | 시간 |
|---|---|
| Runtime 생성 → Registry 노출(5회) | 77초 (35~145) |
| Runtime 삭제 → 목록에서 제거(5회) | 93초 (23~134) |
| 모델 호출 → CloudTrail 노출(7개×3회) | 85초 (30~110) |

자동 발견을 켜기 전부터 있던 3개는 **22분 뒤에야** 한꺼번에 나타났습니다(1회 관찰). 켠 직후 빈 목록을 "없음"으로 판단하지 않습니다.

## 4. 만든 사람 추적

`Converse` event의 `userIdentity.sessionContext.sessionIssuer.userName`(role)과 `userIdentity.inScopeOf.credentialsIssuedTo`(함수 ARN)를 읽습니다.

```bash
aws cloudtrail lookup-events --region ap-northeast-1 --no-paginate --max-results 1 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=Converse \
  --query 'Events[0].CloudTrailEvent' --output text |
jq '{eventTime, eventName,
     role: .userIdentity.sessionContext.sessionIssuer.userName,
     function: .userIdentity.inScopeOf.credentialsIssuedTo,
     model: .requestParameters.modelId}'
```

AgentCore Runtime 호출은 `AgentCore-`로 시작하는 session name만으로 판정하지 않습니다(흉내 낼 수 있음). `invokedBy == "bedrock-agentcore.amazonaws.com"`인 `AssumeRole` record의 role, session name, 발급 시각이 모두 같아야 Runtime 호출로 판정합니다. 만든 사람은 `CreateFunction*` event에서 찾되, 기록은 90일까지이며 배포 도구가 만들었다면 도구 이름이 나옵니다. **만든 사람은 책임자가 아니라 물어볼 첫 사람**입니다.

## 5. 책임자 관리

Registry `customMetadataSchemaConfiguration`의 `defaultSchema`에 책임자를 필수 항목으로 넣으면 빈 record만 골라낼 수 있습니다.

```json
{"type": "object",
 "properties": {"owner": {"type": "string"}, "source_arn": {"type": "string"}},
 "required": ["owner"]}
```

```bash
aws agent-registry-control update-registry-record --region ap-northeast-1 \
  --registry-id $REGISTRY_ID --record-id $RECORD_ID \
  --custom-metadata '{"optionalValue": {"owner": "audit-team"}}'

aws agent-registry-control list-registry-records --region ap-northeast-1 --registry-id $REGISTRY_ID \
  --query "registryRecords[?customMetadataSchemaComplianceStatus=='NON_COMPLIANT']"
```

자동 발견되지 않는 Lambda는 `create_registry_record`(`recordType="CUSTOM"`) → `submit_registry_record_for_approval` → `update_registry_record_status(status="APPROVED")`로 직접 등록합니다. 등록자와 승인자의 권한을 분리할 수 있습니다(시험하지 않음). `provenance`는 AWS만 씁니다. `find-agents.py`는 AWS가 적은 `provenance`를 사람이 적는 `source_arn`보다 우선합니다(Registry가 강제하는 것은 아닙니다). Lambda에는 이 보호가 없으므로 승인자가 ARN과 책임자를 확인합니다.

## 6. 계정에서 실행하기

[find-agents.py](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory)는 읽기 전용이며 Registry 없이도 동작합니다.

```bash
python3 find-agents.py --region ap-northeast-1 --hours 24 --role-prefix re-09- \
  --registry-id $REGISTRY_ID --leavers leavers.txt
```

`--role-prefix`는 실험 resource만 보려는 것이니 실사용에서는 뺍니다. `LookupEvents`는 [초당 2회](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html)이고 page당 50건이므로 10만 건이면 대기만 약 18분(계산)입니다.

권장 순서: ① Registry 없이 리전별로 먼저 실행(분기 작업은 `--hours 2160`) ② 각 행에 "모델이 다음 행동을 고르는가" 확인 ③ Registry 생성과 [자동 발견](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection.html) 활성화(Config recorder와 service-linked role이 생김) ④ 미등록 행에 책임자 지정·승인 ⑤ 월 1회 재대조.

### 두 목록에 나타나지 않는 경우

| 경우 | 확인 방법(문서·권고, 미시험) |
|---|---|
| 아직 호출되지 않은 분기 작업 | 기간 확대, 모델 호출 권한이 있는 role 점검 |
| `bedrock-mantle` 호출 | CloudTrail data event 활성화(과금) |
| AWS 밖 모델 | 외부 API key 발급 대장, 청구서, outbound traffic |

다른 account, region, cloud, 직원 노트북의 agent도 포함되지 않습니다. EKS는 Deployment 자신의 label이 있어야 [자동 발견](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html)됩니다(문서 확인, 미시험).

```yaml
metadata:
  labels:
    agent-registry.amazonaws.com/workload-type: AGENT
```

## 7. 책임자 없는 agent의 격리

바로 삭제하지 말고 되돌릴 수 있는 방법으로 멈춥니다. AgentCore Runtime은 [quarantine](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-quarantining-records.html)할 수 있습니다.

```bash
aws agent-registry-control quarantine-registered-workload --region ap-northeast-1 \
  --registry-id $REGISTRY_ID --record-id $RECORD_ID --reason "owner lookup" \
  --query quarantineStatus --output text
```

| 명령 응답 후 (3회) | 관찰 |
|---|---|
| 직후 | `QUARANTINING`, 호출 성공 |
| 6.8~7.2초 | 새 호출 거절(`ValidationException: The agent runtime endpoint is not available for invocation.`) |
| 82~84초 | streaming 응답과 작업 thread의 마지막 기록 |
| 263~266초 | 상태 `QUARANTINED` |

- **하던 일은 80초 넘게 이어졌습니다.** 문서는 전체 적용에 5분 이상 걸릴 수 있다고 합니다. 상태와 산출물을 확인합니다.
- 끊긴 streaming은 boto3에서 **오류 없이 정상 종료처럼** 보였고, 거절 오류에는 격리 사유가 없습니다. 호출 측에 알립니다.
- `StopRuntimeSession`은 streaming 9.6~9.8초에 끊었지만 같은 session을 다시 부르면 바로 응답했습니다(차단이 아니라 종료).
- **IAM role 권한은 남습니다.** 침해 의심이면 권한도 회수합니다. 격리는 자동 발견된 AgentCore Runtime만 가능하며 Lambda는 [reserved concurrency 0](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html)이 문서의 방법입니다(미시험).

## 측정 범위와 한계

소규모 구성에서의 결과입니다. 조직 범위 자동 발견, resource 수백 개, data event 사용, 다른 cloud는 확인하지 않았고, AWS 밖 모델은 code 안의 가짜 모델, cron은 작업 PC가 role을 빌려 흉내 냈습니다. `find-agents.py`는 이 실험용이며 다른 계정의 누락 없음을 뜻하지 않습니다. [AWS Continuum for agents](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)(gated preview, 서울·도쿄 미제공)는 시험하지 않았습니다.

## 참고 자료

- [원문: 회사에서 돌고 있는 AI 에이전트의 목록](https://blog.atomai.click/ai-agent-inventory/) · [script와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory)
- [Agent Registry GA](https://aws.amazon.com/about-aws/whats-new/2026/08/aws-agent-registry-generally-available/) · [custom metadata](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-agent-registry-custom-metadata-registry-records/) · [지원 리전](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
- [IAM 정책 자동 승인](./23-iam-policy-auto-approval.md) · [퀴즈](../quizzes/security/24-ai-agent-inventory-quiz.md)
