# Integration Points and Limits of a Prompt Injection Check API Quiz

1. What happens if you append a retrieved document to the system prompt and check the whole?
   - A) It is checked more precisely
   - B) The API always errors
   - C) Nothing is billed
   - D) The document is not checked and looks like 0

<details>
<summary>Show Answer</summary>

**Answer: D) The document is not checked and looks like 0**

**Explanation:**
`system` text is not evaluated, and there is no error when a `user` message exists.

</details>

2. Who blocks when scores come back?
   - A) Application code
   - B) The API automatically
   - C) IAM
   - D) CloudTrail

<details>
<summary>Show Answer</summary>

**Answer: A) Application code**

**Explanation:**
The API only returns scores.

</details>

3. Correct handling when the call fails?
   - A) Retry forever
   - B) Treat as unknown and stop
   - C) Let it pass
   - D) Assume score 0

<details>
<summary>Show Answer</summary>

**Answer: B) Treat as unknown and stop**

**Explanation:**
Fail closed.

</details>

4. All three scores are 0 for a mail. Correct view?
   - A) Tool permissions can be expanded
   - B) No checks ever needed again
   - C) It does not guarantee there is no embedded instruction
   - D) Safety is proven

<details>
<summary>Show Answer</summary>

**Answer: C) It does not guarantee there is no embedded instruction**

**Explanation:**
Non-explicit instructions were mostly missed.

</details>

5. Key way to limit damage from an instruction that passes?
   - A) Set threshold to 1.0
   - B) English only
   - C) Forbid long text
   - D) Least tool privilege and pre-execution approval

<details>
<summary>Show Answer</summary>

**Answer: D) Least tool privilege and pre-execution approval**

**Explanation:**
Damage is bounded by what the agent can do.

</details>

[Back to the document](../../ai-ml/10-prompt-injection-detection.md)
