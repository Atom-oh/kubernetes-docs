# Agent Skill Catalog Size and Selection Accuracy

> **re:Invent 2026 Series · Part 32**\
> **Test environment**: Amazon Bedrock Converse in the Tokyo Region, Claude Haiku 5.5 and Sonnet 5.5 (`jp` inference profile, effort `low`), Cohere Embed v4, 1,000 synthetic skills and 200 questions (150 with an answer, 50 `NONE`)\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

The list of skill names and descriptions goes into the prompt **on every request**. Here a line was about 73 tokens and 1,000 skills about 73,000. Narrowing saves tokens but can drop the needed skill, so count failures separately as **not in the list** and **in the list but mis-selected**.

```mermaid
flowchart LR
  Q[Request] --> A{Narrowing}
  A -->|All| L[1,000]
  A -->|Role| R[200 in the department]
  A -->|Search| S[top-k]
  L --> M[Model: one name or NONE]
  R --> M
  S --> M
  M --> V{Is the name in the shown list?}
  V -->|No| N[Treat as NONE]
```

## 1. Results

| List | Haiku correct (of 150) | Sonnet correct (of 150) |
|---|---:|---:|
| 10 skills | 150 | 149 |
| All 1,000 | 148 | 150 |
| Search top-5 | 129 | 132 |
| Search top-20 | 140 | 140 |
| Role (right department) | 150 | 150 |
| Role (other department) | 0 | 0 |

Haiku figures are majority votes over 3 runs (5 for the full list); Sonnet was asked once. Per call, Haiku missed 22 of 750 (2.9%) with the full list and 0 of 450 with the right department.

Search failures were almost all "not in the list". Of the nine missed by top-20, eight surfaced only **siblings with the right object and the wrong action** (create vs cancel). Changing the model cannot select a skill that is not listed.

On the 50 `NONE` questions Sonnet scored 50 and Haiku 38. Haiku picked a similar sibling or invented a name (with the full list, 17 of 250 calls invented a name and another 35 picked a wrong listed skill). Verify names in code:

```python
picked = answer if answer in shown_names else "NONE"
```

That line lifts Haiku from 38 to 43 (computed afterwards). Choosing a **listed sibling** cannot be caught in code, so execution still needs approval and authorization ([tool call control](./11-agent-tool-call-authorization.md)). Another option is to state in a sibling's description what it does not do, such as "does not cancel"; its effect was not measured.

## 2. Role lists and "fall back to all"

For 150 requests from another department, Sonnet answered `NONE` to 143. Re-asking with the full list recovered 143 and a top-20 search 133 (computed by chaining the records). If a `NONE` answer triggers a re-ask with the full list, Sonnet accuracy is about 99.5% with 10% other-department requests (90% with the role list alone) and 98.6% with 30% (70%). **The first number to count is that share.**

## 3. Cost and prompt caching

Input cost for 1,000 questions (Sonnet 5.5, Tokyo price, cache kept warm): all USD 8.06, role 1.63, top-20 3.68, top-5 1.26. A role list is byte-identical and can be cached; a search list differs per question and cannot. The role figure of 1.63 omits the second call on `NONE`; including a full-list retry it is about USD 2.44 with 10% other-department requests and 4.05 with 30%. The 30% figure is above top-20 (3.68).

```python
system = [{"text": skill_list}, {"cachePoint": {"type": "default"}}]
```

- TTL is 5 minutes and refreshes on read. The minimum length for both models is 512 tokens.
- `usage.inputTokens` counts only the uncached part; add `cacheReadInputTokens` and `cacheWriteInputTokens` for the total.
- Sending parallel calls before the first completes was not measured; the script waited for the first.
- Including cache writes, a role list beats top-20 only after about 20 calls for Sonnet and 90 for Haiku.
- Haiku 5.5 costs five times more when a request exceeds 100k tokens (documentation).

## 4. How to apply

1. Measure with the full list first.
2. If cost matters, narrow by role and re-ask with all on `NONE`.
3. If roles cannot be split or caching does not apply, use search and measure k first.
4. In every case verify the returned name is in the shown list.

```bash
python3 scripts/skillcheck.py --skills skills.jsonl --questions example-questions.tsv --dry-run
```

The script is in the [raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-skill-count). It needs `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream`, and sends skill descriptions and questions to Bedrock.

## 5. Limits

Synthetic skills have tidy descriptions and are easier than real catalogs. Task success after selection, multi-turn dialogs, requests needing several skills and the tool use API were not measured. Answers were reviewed only by the author, and Sonnet was asked once per question.

## References

- [How many skills to show an agent (Korean)](https://blog.atomai.click/agent-skill-count/) · [scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/agent-skill-count)
- [Amazon Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)
- [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

[Quiz](../quizzes/ai-ml/15-agent-skill-catalog-selection-quiz.md)
