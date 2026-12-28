# Sentence-Level Grounding Check for AI Customer Replies Quiz

1. Who makes the pass decision in the sentence-level check?
   - A) The model overall opinion
   - B) The model that wrote the reply
   - C) The Guardrails score alone
   - D) Code that reads the table the model produced

<details>
<summary>Show Answer</summary>

**Answer: D) Code that reads the table the model produced**

**Explanation:**
The model finds evidence; code decides.

</details>

2. How do you catch a check that was silently skipped?
   - A) Require proof that the check ran
   - B) Only wrap it in try/except
   - C) Raise the timeout
   - D) Lower the temperature

<details>
<summary>Show Answer</summary>

**Answer: A) Require proof that the check ran**

**Explanation:**
`source="INPUT"` raised no error and returned no scores.

</details>

3. What do you check after editing the manual?
   - A) Nothing needs re-measuring
   - B) Re-measure both false blocks and caught wrong replies
   - C) Only caught wrong replies
   - D) Only latency

<details>
<summary>Show Answer</summary>

**Answer: B) Re-measure both false blocks and caught wrong replies**

**Explanation:**
Blocks fell from 105 to 74 but with Opus 18 were newly blocked.

</details>

4. What matters when the processing Region must be constrained?
   - A) Classic is optimized for Korean
   - B) Structured output requires cross-Region
   - C) Guardrails Standard requires a cross-Region profile
   - D) Standard stays in the calling Region

<details>
<summary>Show Answer</summary>

**Answer: C) Guardrails Standard requires a cross-Region profile**

**Explanation:**
Standard requests may be processed in another APAC Region.

</details>

[Back to the document](../../ai-ml/16-reply-grounding-check.md)
