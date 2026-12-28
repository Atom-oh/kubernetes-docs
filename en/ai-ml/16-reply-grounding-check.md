# Sentence-Level Grounding Check for AI Customer Replies

> **re:Invent 2026 Series · Part 34**\
> **Test environment**: Amazon Bedrock in the Seoul and Tokyo Regions, Claude Haiku 5.5 (`jp`) and Opus 5.5 (in-Region Seoul), Bedrock Guardrails contextual grounding, boto3 1.45.8, a synthetic 50-sentence manual and 50 questions\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

Do not ask "is this reply correct". Have the model build a table of **the evidence sentence for each sentence** and let **code decide**. The only reference is the manual; a wrong manual lets wrong replies through.

```mermaid
flowchart LR
  R[Reply] --> S[Code splits sentences] --> M[Model: kind/verdict/evidence per sentence] --> D{Code decides}
  D -->|pass| H[Agent reviews and sends]
  D -->|block| F[Fix or rewrite]
  D -->|error| F
```

## 1. Building the request

Put rules and manual in `system` and the reply in `messages`, separated by a `cachePoint`. Force the output with a structured output JSON schema.

The string literals below are translated from the Korean source code.

```python
r = client.converse(
    modelId=model, system=[{"text": RULES + listing}, {"cachePoint": {"type": "default"}}],
    messages=[{"role": "user", "content": [{"text": "Reply:\n" + "\n".join(f"A{i} {s}" for i, s in enumerate(sentences(reply), 1))}]}],
    inferenceConfig={"maxTokens": max_tokens}, additionalModelRequestFields={"output_config": {"effort": "low"}},
    outputConfig={"textFormat": {"type": "json_schema", "structure": {"jsonSchema": {"name": "rows", "schema": json.dumps(schema(manual))}}}})
```

Putting the manual IDs in the `enum` of `evidence` prevents invented IDs. Adding or removing a manual sentence creates a new schema whose first compilation can take about 90 seconds, so set the read timeout to 120 seconds or more and make one warm-up call after each change. "Exactly one row per sentence" is not enforced by the schema, so code checks it.

Decision order: (1) every sentence number appears exactly once; (2) every evidence ID exists; (3) a "not a claim" label is plausible; (4) block a claim that is not `supported`; (5) block even a `supported` sentence whose menu name is not in the manual.

```python
if not parts or sorted(r["n"] for r in rows) != list(range(1, len(parts) + 1)):
    return result("error", ["a sentence is missing or duplicated in the table"])
```

## 2. Results

| Check (50 wrong / 50 correct replies) | Wrong replies blocked | Correct replies blocked |
|---|---:|---:|
| Code only (menu names, numbers) | 22 | 5 |
| Sentence check, Haiku | 48 (95% CI 87–99%) | 2 |
| Sentence check, Opus | 50 (93–100%) | 1 |
| Guardrails Classic | 28 | 15 |
| Guardrails Standard | 37 | 13 |

Code alone blocked none of the ten replies that misdirected to an existing menu. But of 393 correct replies written by AI from the manual, Haiku blocked 94 (plus 8 "cannot verify") and Opus 105, mostly because of gaps in the manual and added remarks. Adding two sentences to the manual took Opus from 105 to 74 and Haiku from 94 to 78, **yet with Opus 18 previously passing replies were newly blocked**. The verdict for the same reply can change on re-check.

The **original rules**, fixed before measuring, verify against the manual only the sentences the model labels as claims. The **revised rules**, added after seeing results, also block a sentence labeled "does not know" that is neither a negation nor a greeting, and a greeting-labeled sentence containing a menu or number absent from the manual. The table uses the original rules; the 393-reply figures above use the revised rules (under which Haiku blocks 49 wrong replies). On the same 393, Guardrails Standard blocked 44, but it passed 24 of 168 wrong replies written without the manual, all of which Haiku blocked.

## 3. Gaps and rule changes

Haiku labeled an unsupported date sentence as a "does not know" statement, and code that checked only claims passed it. A model-assigned label is outside the trust boundary too. After every rule change, re-measure **both** wrong replies blocked and correct replies blocked. Word-based rules still have gaps.

## 4. Fail closed

```python
if check_claims(client, model, manual, reply)["status"] == "pass":
    to_reviewer(reply)
else:            # both 'block' and 'error' stop
    to_rewrite(reply)
```

A check can be skipped without an error. Sending a reply to Guardrails with `source="INPUT"` returned "no action" with no scores, and a table missing a sentence raises nothing. Require **proof that it was checked** (a row for every sentence, or both scores). Timeouts, truncation by `maxTokens` (`stopReason` not `end_turn`) and `AccessDeniedException` are errors. Alarm on the error count.

## 5. Choosing Guardrails or a sentence check

| | Classic | Standard |
|---|---|---|
| Korean | Not supported | Supported |
| Processing location | Calling Region | Cross-Region profile required (may use another APAC Region) |

The score covers the whole reply and does not say which sentence is wrong. Use the sentence check when processing Region must be constrained or per-sentence reasons are needed; use Standard when you want no prompt to maintain, fast responses, and cross-Region processing is acceptable. Tune the threshold on your own data.

| Check | p50 | p95 | Per 1,000 (calculated) |
|---|---:|---:|---:|
| Haiku check | 0.82 s | 3.11 s | USD 0.12 |
| Opus check | 1.31 s | 3.45 s | USD 3.69 |
| Standard | 0.40 s | 0.47 s | USD 0.23 |

Values assume the cache stays warm. Without a call within 5 minutes you pay only cache writes, which costs more.

## 6. Limits

One synthetic app and 50 questions, with no human scoring (600 AI replies were scored by answer-key rules; a sample of 120 was rechecked by Claude). Generation, checking and review were all Claude, so shared blind spots are possible. Long manuals, wrong manuals, inputs that try to deceive the checking model and real customer questions were not measured. For input attack checks see [prompt injection detection](./10-prompt-injection-detection.md), and for execution approval [tool call control](./11-agent-tool-call-authorization.md).

## References

- [Grounding check before sending AI replies (Korean)](https://blog.atomai.click/ai-reply-grounding-check/) · [scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-reply-grounding-check)
- [Contextual grounding check](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-contextual-grounding-check.html) · [Structured output](https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html) · [Prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)

[Quiz](../quizzes/ai-ml/16-reply-grounding-check-quiz.md)
