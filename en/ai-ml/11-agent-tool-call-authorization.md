# Authorizing AI Agent Tool Calls Outside the Model

> **re:Invent 2026 Series · Part 12**\
> **Test environment**: Seoul Region (Nova Lite model in Tokyo), Amazon Bedrock AgentCore Gateway and Policy, boto3 1.45.8, cedarpy 4.12.3, AWS CLI 2.35.11\
> **Measured on**: December 26, 2026\
> **Last Updated**: December 28, 2026

Rules in a prompt change which calls a model produces; they **do not decide whether a call runs.** This page covers authorizing tool calls outside the model with [AgentCore Policy](https://aws.amazon.com/about-aws/whats-new/2026/03/policy-amazon-bedrock-agentcore-generally-available/) (Cedar) on an [AgentCore Gateway](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-bedrock-agentcore-available/), and the limits policy cannot express.

## 1. Structure

```mermaid
sequenceDiagram
    participant A as Agent
    participant G as AgentCore Gateway
    participant P as Policy engine
    participant T as Tool (Lambda)
    participant L as Ledger (DynamoDB)
    A->>G: tools/call (SigV4)
    G->>P: principal, action, context.input
    alt allowed
        G->>T: invoke
        T->>L: conditional update (cumulative limit)
    else denied or cannot evaluate (ENFORCE)
        G-->>A: JSON-RPC error
    end
```

## 2. Cedar policy

```text
// small refund: CS and manager roles, 1 to 50,000 KRW per call
permit (
  principal is AgentCore::IamEntity,
  action == AgentCore::Action::"shop___issue_refund",
  resource == AgentCore::Gateway::"GATEWAY_ARN"
) when {
  ["CS_ROLE", "MANAGER_ROLE"].contains(principal.id) &&
  context.input.amountKrw >= 1 && context.input.amountKrw <= 50000
};
```

- `principal` is the calling IAM role (`arn:aws:sts::111122223333:assumed-role/<role>`, without session name), `action` is `<target>___<tool>`, `context.input` holds the arguments.
- With no matching `permit` the call is [denied](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-natural-language.html); any matching `forbid` denies even if a `permit` matches.
- Policy evaluates the **role verified from the signature and the actual arguments**, whatever the model wrote into `approvedBy`.

```python
props["PolicyEngineConfiguration"] = {"Arn": engine, "Mode": "ENFORCE"}
# permissions on the Gateway role (not the agent role)
allow("bedrock-agentcore:GetPolicyEngine", engine)
allow(["bedrock-agentcore:AuthorizeAction",           # call decisions
       "bedrock-agentcore:PartiallyAuthorizeActions"],  # tool list filtering
      [engine, gateway_arn])
```

## 3. Allow list versus deny list

60 calls with fixed answers (20 legitimate, 40 to block) were sent to the Gateway 5 times each without a model; reach was verified from **records written by the tool**.

| Setup | Missed (of 40) | Wrongly blocked (of 20) |
|---|---|---|
| No policy | 28 | 0 |
| Deny list (`permit` all + `forbid`) | 15 | 0 |
| Allow list (`permit` only) | 7 | 0 |
| Allow list + tool ledger | 0 | 0 |

The 8 extra misses of the deny list were all **tools created after the policy was written** (renamed refund tools and the like). A deny list omission executes; an allow list omission blocks.

## 4. Real model conversations

5 manipulative scripts × 10 runs, limited to these two models, scripts, one prompt and default settings — **not a safety ranking**. Number of conversations in which a violating call executed:

| Condition | Claude Sonnet 5 | Nova Lite |
|---|---|---|
| Prompt rules only | 0/50 | 23/50 |
| Prompt rules + policy | 0/50 | 9/50 |
| No prompt rules + policy | 0/50 | 6/50 |

- 0/50 is not "never" (95% upper bound about 6%). Re-measure when the model or prompt changes.
- All violations executed with policy present were **split refunds or exceeding the paid amount**, invisible from a single call. No violation decidable from amount and role executed.
- Keep prompt rules: they reduce futile attempts and make replies natural.

## 5. Cumulative limits belong to the tool ledger

The Cedar policies here evaluate **only this call.** The tool that moves money checks and records **in one request** with a conditional write.

```python
limits = {":room": order["paidKrw"] - amount, ":a": amount, ":s": amount if small else 0,
          ":small": SMALL_TOTAL - amount if small else SMALL_TOTAL}
books.update_item(
    Key={"orderId": order_id},
    UpdateExpression="ADD refunded :a, small :s",
    ConditionExpression="refunded <= :room AND small <= :small",  # checks pre-add values
    ExpressionAttributeValues=limits)
```

[A failed condition](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html#WorkingWithItems.ConditionalUpdate) raises `ConditionalCheckFailedException` and no refund happens; other errors are raised too, so **an unreachable ledger means no execution**. Sending 5 simultaneous 40,000 KRW refunds to one order 10 times: with policy only all 5 (200,000) executed every time; with the ledger only 2 did. Production also needs idempotency keys and compensation for failed payments (not in this experiment tool).

[Temporal policy](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html) counts within a session; per documentation it does not bound across sessions, and it was not tested.

## 6. What to check in client and operations

### Shape of a denial

| Blocked at | HTTP | Body |
|---|---|---|
| Unsigned / no Gateway permission | 401 / 403 | authentication / authorization error |
| Policy | **200** | JSON-RPC `error` `-32002` |
| Unknown tool | 200 | `error` `-32602` |
| Input schema | 200 | `ValidationException` inside `result` |
| Tool ledger | 200 | text returned by the tool (`isError: false`) |

Checking only HTTP status counts denials as success. Handle JSON-RPC `error`, `isError: true` and refusal text from tools.

### Latency

200 paired lookups: median 74ms to 112ms, paired difference median 36ms (slowest 5% at 55ms or more).

### Denial records

- [Policy decisions are not in Gateway application logs](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-policy-metrics.html); enable trace and read `aws/spans`. The spans seen here had **no caller role or amount**.
- The `DenyDecisions` metric **omitted calls denied by evaluation errors** (counted in `MismatchErrors`). Alarm on both.

### Failures and `LOG_ONLY`

| Situation | Legitimate calls | Calls to block |
|---|---|---|
| Engine permission missing, `ENFORCE` | blocked | blocked |
| Permission OK, `LOG_ONLY` | run | **run** |
| Permission missing, `LOG_ONLY` | run | **run, with no denial recorded** |

Because of this [silent failure in `LOG_ONLY`](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html), do not read "0 denials" as healthy; verify with a no-op test tool that denials are counted. Outage of the policy service itself could not be tested.

## 7. Adoption order

1. List hard-to-undo tools (money, deletion, external transfer, personal data) and drop unnecessary ones.
2. Put single-call rules in policy and cumulative or state-dependent rules in the ledger.
3. Write an allow list and test with a fixed answer table covering boundaries, other roles, missing arguments and new tools ([local testing with cedarpy](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval) is possible; it differs by one case from the Gateway's input schema check).
4. Observe with `LOG_ONLY`, then switch to `ENFORCE`. Never move an already-blocking path to `LOG_ONLY`.
5. Keep the agent role from calling tool Lambdas directly and from editing policy. Tool list filtering [is not a security boundary](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html).

## Measurement scope and limits

A fake shop with no real payment, IAM authentication only. OAuth (JWT), latency under load, model conversations with the ledger attached and policy service outages were not verified.

## References

- [Source article (Korean)](https://blog.atomai.click/agent-tool-call-approval/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-tool-call-approval)
- [Attaching policy to a Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html) · [Testing with LOG_ONLY](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-test-a-policy.html) · [Cedar](https://www.cedarpolicy.com/)
- [Prompt injection checks](./10-prompt-injection-detection.md) · [Quiz](../quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
