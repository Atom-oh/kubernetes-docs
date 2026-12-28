# Integration Points and Limits of a Prompt Injection Check API Quiz

1. What happens if you append a retrieved document to the system prompt and check the whole?
   - A) The document is not checked and looks like 0
   - B) It is checked more precisely
   - C) The API always errors
   - D) Nothing is billed

<details>
<summary>Show Answer</summary>

**Answer: A) The document is not checked and looks like 0**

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
   - A) Treat as unknown and stop
   - B) Let it pass
   - C) Assume score 0
   - D) Retry forever

<details>
<summary>Show Answer</summary>

**Answer: A) Treat as unknown and stop**

**Explanation:**
Fail closed.

</details>

4. All three scores are 0 for a mail. Correct view?
   - A) It does not guarantee there is no embedded instruction
   - B) Safety is proven
   - C) Tool permissions can be expanded
   - D) No checks ever needed again

<details>
<summary>Show Answer</summary>

**Answer: A) It does not guarantee there is no embedded instruction**

**Explanation:**
Non-explicit instructions were mostly missed.

</details>

5. Key way to limit damage from an instruction that passes?
   - A) Least tool privilege and pre-execution approval
   - B) Set threshold to 1.0
   - C) English only
   - D) Forbid long text

<details>
<summary>Show Answer</summary>

**Answer: A) Least tool privilege and pre-execution approval**

**Explanation:**
Damage is bounded by what the agent can do.

</details>

[Back to the document](../../ai-ml/10-prompt-injection-detection.md)
