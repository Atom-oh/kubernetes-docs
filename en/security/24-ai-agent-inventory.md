# AI Agent Inventory and Ownership Management

> **re:Invent 2026 Series · Part 9**\
> **Test environment**: Tokyo Region (Seoul is not a supported Agent Registry Region), Amazon Nova 2 Lite and gpt-oss-20b, AWS CLI 2.44.8, boto3 1.45.8\
> **Measured on**: December 26, 2026\
> **Last Updated**: December 28, 2026

Answering "how many AI agents run in the organization and who owns each" requires comparing an **auto-detected registry** with **call records**. This page reports what both lists cover and miss against known targets, plus ownership management and quarantine.

## 1. What counts as an agent

A function that calls a model once and returns is not an agent. There must be a **loop in which the model chooses the next action (tool)** (re:Invent 2026 SEC398 uses the same criterion).

```python
for turn in range(4):
    r = c.converse(modelId=MODEL, messages=msgs, toolConfig=tools, inferenceConfig={"maxTokens": 300})
    m = r["output"]["message"]; msgs.append(m)
    calls = [b["toolUse"] for b in m["content"] if "toolUse" in b]
    if not calls:
        return {"model_calls": turn + 1, "tool_calls": used}
    used += len(calls)
    msgs.append(...)   # append tool results and call again
```

In CloudTrail both an agent and a one-shot function appear as `Converse`, so **records alone cannot separate them**.

## 2. Coverage of the two lists

| | AWS Agent Registry | CloudTrail |
|---|---|---|
| Content | Registered and [auto-detected](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html) resources (GA August 31, 2026) | Roles that called a model (plus function for Lambda) |
| Scope | Supported resource types only | `Converse`, `ConverseStream`, `InvokeModel`, `InvokeModelWithResponseStream` on `bedrock-runtime` for [90 days without setup](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html) |
| Misses | Unsupported Lambda, server cron jobs and so on | [Bidirectional streaming and async calls](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-using-cloudtrail.html), [`bedrock-mantle`](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-cloudtrail-mantle.html) (data events), external models |

```mermaid
flowchart LR
    R[Agent Registry] --> J{compare}
    T[CloudTrail records] --> J
    J --> A[calls only: unregistered]
    J --> B[both: registered]
    J --> C[registry only: never called or other path]
    J --> D[neither: ask people]
```

## 3. Results

10 agents and 3 non-agents (a translation function, an MCP tool server, a Gateway) were built with [judging criteria fixed first](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-agent-inventory/plan.md).

- The Registry showed 3 of 10 agents, CloudTrail 6, together 7. The 4 found only in CloudTrail are unregistered; 3 appeared in neither.
- Only AgentCore Runtime and Gateway appeared in the Registry, including a Runtime that was never invoked.
- **The owner field was empty in every auto-created record.** Ownership written in tags or descriptions was not carried over.
- The MCP tool server appeared as `recordType: AGENT`, `serverProtocol: MCP` (documented; a person can change it to `MCP`).
- Grouping CloudTrail by role alone turns 6 agents into 5 rows (two functions share a role). Group by session and function too.

| Measure (median, min–max) | Time |
|---|---|
| Runtime created to visible in Registry (5 runs) | 77s (35–145) |
| Runtime deleted to removed (5 runs) | 93s (23–134) |
| Model call to visible in CloudTrail (7 targets, 3 rounds) | 85s (30–110) |

3 resources that existed before auto-detection was enabled appeared together **only after 22 minutes** (observed once). An empty list right after enabling is not "none".

## 4. Finding who created it

Read `userIdentity.sessionContext.sessionIssuer.userName` (role) and `userIdentity.inScopeOf.credentialsIssuedTo` (function ARN) from the `Converse` event.

```bash
aws cloudtrail lookup-events --region ap-northeast-1 --no-paginate --max-results 1 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=Converse \
  --query 'Events[0].CloudTrailEvent' --output text |
jq '{eventTime, eventName,
     role: .userIdentity.sessionContext.sessionIssuer.userName,
     function: .userIdentity.inScopeOf.credentialsIssuedTo,
     model: .requestParameters.modelId}'
```

Do not trust an AgentCore Runtime session name just because it starts with `AgentCore-` (it can be imitated). Count it as a Runtime call only when the role, session name and issue time of an `AssumeRole` record with `invokedBy == "bedrock-agentcore.amazonaws.com"` all match. Creators come from `CreateFunction*` events, which last 90 days, and a deployment tool shows the tool name. **The creator is the first person to ask, not necessarily the owner.**

## 5. Owner management

Making owner a required field in the Registry's `customMetadataSchemaConfiguration` `defaultSchema` lets you list only records that lack it.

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

Register Lambda functions that are not auto-detected with `create_registry_record` (`recordType="CUSTOM"`), `submit_registry_record_for_approval` and `update_registry_record_status(status="APPROVED")`; registrar and approver permissions can be separated (not tested). Only AWS writes `provenance`. `find-agents.py` gives that AWS-written value precedence over a human-entered `source_arn` (the Registry itself does not enforce this). Lambda has no such protection, so approvers verify ARN and owner.

## 6. Running it in your account

[find-agents.py](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory) is read-only and works without a Registry.

```bash
python3 find-agents.py --region ap-northeast-1 --hours 24 --role-prefix re-09- \
  --registry-id $REGISTRY_ID --leavers leavers.txt
```

`--role-prefix` restricts the run to the experiment's resources; drop it for real use. `LookupEvents` allows [2 calls per second](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html) at 50 per page, so 100,000 events cost about 18 minutes of waiting alone (computed).

Suggested order: (1) run per Region without a Registry first (`--hours 2160` for quarterly jobs); (2) ask of each row "does the model choose the next action"; (3) create a Registry and enable [auto-detection](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection.html) (creates a Config recorder and service-linked role); (4) assign and approve owners for unregistered rows; (5) compare again monthly.

### What neither list shows

| Case | How to find it (documentation or advice, untested) |
|---|---|
| A quarterly job not yet called | Widen the window; review roles allowed to call models |
| `bedrock-mantle` calls | Enable CloudTrail data events (billed) |
| Models outside AWS | External API key ledger, invoices, outbound traffic |

Agents in other accounts, Regions, clouds or on laptops are not included either. EKS is [auto-detected](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-auto-detection-resource-types.html) only for Deployments carrying a label on the Deployment itself (documented, untested).

```yaml
metadata:
  labels:
    agent-registry.amazonaws.com/workload-type: AGENT
```

## 7. Quarantining an ownerless agent

Do not delete immediately; stop it reversibly. AgentCore Runtime supports [quarantine](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/registry-quarantining-records.html).

```bash
aws agent-registry-control quarantine-registered-workload --region ap-northeast-1 \
  --registry-id $REGISTRY_ID --record-id $RECORD_ID --reason "owner lookup" \
  --query quarantineStatus --output text
```

| After the command answers (3 runs) | Observation |
|---|---|
| Immediately | `QUARANTINING`; calls still succeed |
| 6.8–7.2s | New calls rejected (`ValidationException: The agent runtime endpoint is not available for invocation.`) |
| 82–84s | Last streaming chunk and last worker-thread write |
| 263–266s | State `QUARANTINED` |

- **Work in progress continued for over 80 seconds.** The documentation says full effect can take more than 5 minutes; check state and outputs.
- With boto3, a cut stream ended **like a normal completion, with no error**, and the rejection does not mention quarantine. Tell callers.
- `StopRuntimeSession` cut streams at 9.6–9.8s, but calling the same session again answered at once (it ends, it does not block).
- **The IAM role permissions remain.** Revoke them if compromise is suspected. Quarantine works only for auto-detected AgentCore Runtimes; for Lambda the documented method is [reserved concurrency 0](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html) (untested).

## Measurement scope and limits

This is a small setup. Organization-wide auto-detection, hundreds of resources, data events and other clouds were not verified; the external model was a fake model inside the code and the cron job was imitated by borrowing the role from a workstation. `find-agents.py` was written for this experiment and does not guarantee completeness elsewhere. [AWS Continuum for agents](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/) (gated preview, not in Seoul or Tokyo) was not tested.

## References

- [Source article (Korean)](https://blog.atomai.click/ai-agent-inventory/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-inventory)
- [Agent Registry GA](https://aws.amazon.com/about-aws/whats-new/2026/08/aws-agent-registry-generally-available/) · [Custom metadata](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-agent-registry-custom-metadata-registry-records/) · [Supported Regions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
- [IAM policy auto-approval](./23-iam-policy-auto-approval.md) · [Quiz](../quizzes/security/24-ai-agent-inventory-quiz.md)
