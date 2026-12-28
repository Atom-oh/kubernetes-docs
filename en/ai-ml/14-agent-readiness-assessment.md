# Assessing and Verifying Readiness for AI Agent API Calls

> **re:Invent 2026 Series · Part 31**\
> **Test environment**: Seoul Region, AWS Transform CLI `atx ct` 3.27.0, `agentic-readiness-analysis` (Early access), a Python order API (18 files, 794 lines)\
> **Measured**: December 26–27, 2026\
> **Last Updated**: December 28, 2026

This grade asks about **safety when an agent calls a running system**. Whether a coding agent works well in the repository is a different question.

## 1. Grading rule

Findings from 43 questions are shown as High/Medium/Low, and the grade depends **only on the number of BLOCKER and RISK-SAFETY** items, both under High. Any number of Medium or Low findings does not count.

```json
"classification": {
  "tier": "Agent-Ready",
  "blocker_count": 0, "risk_safety_count": 0,
  "risk_quality_count": 6, "info_count": 4,
  "rule_matched": "0 BLOCKER, 0 RISK-SAFETY → Agent-Ready"
}
```

## 2. Running it

```bash
atx ct source add --name shop --provider local --path /work
atx ct discovery scan --source shop
atx ct analysis run --type agentic-readiness --source shop --repo shop::orders-api --wait --json
```

The command runs locally but the model is in AWS, so **the code it reads is sent there**. The run executed tests and check scripts, so isolate it:

```mermaid
flowchart LR
  R[Mount only the repository under test] --> C[Non-root, capabilities dropped, IMDS blocked container]
  K[2-hour temporary credentials, least-privilege role] --> C
  C --> A[AWS Transform]
```

Check the cross-region inference and service improvement terms first (opting out uses an AWS Organizations AI opt-out policy). `ATXCT_DO_NOT_LEARN=1` does not replace that opt-out.

## 3. Results on an example with a known answer

| Version | Result |
|---|---|
| Three defects (API spec removed, rate limit removed, hardcoded fake key) | All three found at the expected question and severity; `Pilot-Ready` → `Pilot-Ready (Safety Concerns)` |
| Run instructions, test guide and AGENTS.md removed | No related finding, same grade |
| High finding fixed | `Agent-Ready`, while findings rose from 4–5 to 10 |

The Agent-Ready code still had this bug (reported as Medium):

```python
waits = data.get("draft") is True or data["quantity"] > APPROVAL_ABOVE["orders:write"]
```

Sending `"draft": "true"` (a string) skips the approval wait and confirms the order with no error. A wrongly typed value should be rejected with 422.

## 4. Run-to-run variation

Two runs on the original gave the same grade but shared only 3 of 6 questions. The `draft` bug was reported in 2 of 5 runs, and the self-approval issue was missed once in 4 runs on identical code. **No finding does not mean no problem.** The verification was done by the authoring agent alone, so it may lean toward confirming.

## 5. Order of fixing

1. Run twice and merge findings.
2. Reproduce each with one request and keep it as a test.
3. Anything missing approval or authorization (regardless of severity)
4. Anything that cannot be stopped or undone: rate limit, key revocation, cancel
5. Differences between the spec and behavior
6. Metrics, events, documentation

Checks without the tool: a read key gets 403 on write, one key can be disabled, duplicate requests are idempotent, 429 with retry guidance, approvers can read what they approve, self-approval is rejected, `"true"` in place of `true` is rejected, values the spec allows are accepted, and undo with an audit record.

## 6. Cost and limits

The price is USD 0.035 per agent minute; one run on the small repository cost USD 1.68–2.08 (calculated). Each elapsed minute used 5–7.25 agent minutes, so budget a time limit at 8. It is one small API, only the original was repeated (twice), and nothing was deployed. The definition is Early access and may change.

## References

- [What the AI agent readiness grade measures (Korean)](https://blog.atomai.click/ai-agent-readiness-grade/) · [scripts and reports](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-agent-readiness-grade)
- [AWS Transform continuous modernization](https://docs.aws.amazon.com/transform/latest/userguide/continuous-modernization.html)
- [Published scoring criteria](https://github.com/aws-samples/sample-agentic-readiness-analysis-orchestrator)

[Quiz](../quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
