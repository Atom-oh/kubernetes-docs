# Assessing and Verifying Readiness for AI Agent API Calls

> **re:Invent 2026 Series · Part 31**\
> **Sources**: the published scoring criteria, AWS documentation and the configuration described in the series post\
> **Scope**: AWS documentation marks the `agentic-readiness-analysis` definition **Early access**, so the post's run results (grades, finding counts, time and cost measurements) are not reproduced here.\
> **Last Updated**: December 28, 2026

The grade from the AWS Transform CLI (`atx ct`) check asks about **safety when an agent calls a running system**. Whether a coding agent works well in the repository is a different question.

## 1. Grading rule

Findings from the criteria questions are shown as High/Medium/Low, and the grade depends **only on the number of BLOCKER and RISK-SAFETY** items, both under High. Any number of Medium or Low findings does not count.

| Grade | BLOCKER | RISK-SAFETY |
|---|---:|---:|
| Agent-Ready | 0 | 0 |
| Pilot-Ready | 0 | 1–2 |
| Pilot-Ready (Safety Concerns) | 0 | 3+ |
| Remediation Required | 1–2 | any |
| Not Agent-Integrable | 3+ | any |

The question count differs by source: 43 in the public grading criteria, 56 in the AWS user guide.

## 2. Running it

```bash
atx ct source add --name shop --provider local --path /work
atx ct discovery scan --source shop
atx ct analysis run --type agentic-readiness --source shop --repo shop::orders-api --wait --json
```

The command runs locally but the model is in AWS, so **the code it reads is sent there**. A run may execute the repository's tests and check scripts, so isolate it:

```mermaid
flowchart LR
  R[Mount only the repository under test] --> C[Non-root, capabilities dropped, IMDS blocked container]
  K[2-hour temporary credentials, least-privilege role] --> C
  C --> A[AWS Transform]
```

Check the cross-region inference and service improvement terms first (opting out uses an AWS Organizations AI opt-out policy). `ATXCT_DO_NOT_LEARN=1` does not replace that opt-out.

## 3. What the grade does not answer

- Medium and Low findings do not count. If input handling that changes state without approval is classed Medium, the grade does not move.
- The published criteria have no question about run or test instructions or AGENTS.md. Check coding-agent readiness separately: from an empty environment, run the tests using only the documented commands.
- No finding is not proof of no problem.

For example, with the code below, sending `"draft": "true"` (a string) makes `is True` false, so an order whose quantity is at or below the approval limit is confirmed without waiting for approval. Reject a wrongly typed value with 422.

```python
waits = data.get("draft") is True or data["quantity"] > APPROVAL_ABOVE["orders:write"]
```

## 4. Verifying findings

Do not fix from the report text alone; **reproduce each finding with a request**. Keep the request as a test, and after the fix check that its response changed, not the grade.

```mermaid
flowchart LR
  F[Finding] --> R[Reproduce with a request] --> T[Failing test] --> X[Fix] --> V[Replay the request]
```

## 5. Order of fixing

1. Run the check at least twice and merge findings.
2. Reproduce each with one request and keep it as a test.
3. Anything missing approval or authorization (regardless of severity)
4. Anything that cannot be stopped or undone: rate limit, key revocation, cancel
5. Differences between the spec and behavior
6. Metrics, events, documentation

Checks without the tool: a read key gets 403 on write, one key can be disabled, duplicate requests are idempotent, 429 with retry guidance, approvers can read what they approve, self-approval is rejected, `"true"` in place of `true` is rejected, values the spec allows are accepted, and undo with an audit record.

## 6. Cost and limits

Billing is per agent minute; see the [pricing page](https://aws.amazon.com/transform/pricing/) for the rate. Time of concurrent agents is summed, so look at one run's usage before deciding how many to run. The definition is Early access, so questions and rules may change.

## References

- [What the AI agent readiness grade measures (Korean)](https://blog.atomai.click/ai-agent-readiness-grade/) · [scripts and reports](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-readiness-grade)
- [AWS Transform continuous modernization](https://docs.aws.amazon.com/transform/latest/userguide/continuous-modernization.html)
- [Published scoring criteria](https://github.com/aws-samples/sample-agentic-readiness-analysis-orchestrator)

[Quiz](../quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
