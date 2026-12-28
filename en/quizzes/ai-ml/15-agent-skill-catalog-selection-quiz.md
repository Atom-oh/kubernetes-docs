# Agent Skill Catalog Size and Selection Accuracy Quiz

1. What do you check first when top-k search fails?
   - A) Whether the answer was in the list
   - B) The model temperature
   - C) The response length
   - D) The Region name

<details>
<summary>Show Answer</summary>

**Answer: A) Whether the answer was in the list**

**Explanation:**
If it is not listed, no model can pick it.

</details>

2. How do you handle invented skill names?
   - A) Shuffle the list
   - B) Check in code that the name is in the shown list
   - C) Delete the descriptions
   - D) Raise the effort

<details>
<summary>Show Answer</summary>

**Answer: B) Check in code that the name is in the shown list**

**Explanation:**
Treat a failed check as `NONE`.

</details>

3. Why does a role list benefit from caching?
   - A) Outputs are shorter
   - B) The model is smaller
   - C) It is byte-identical across requests
   - D) It uses search

<details>
<summary>Show Answer</summary>

**Answer: C) It is byte-identical across requests**

**Explanation:**
A search list changes per question.

</details>

4. What goes wrong if you sum only `usage.inputTokens`?
   - A) Output is counted twice
   - B) Cost becomes zero
   - C) Regional pricing changes
   - D) Cache read and write tokens are missed

<details>
<summary>Show Answer</summary>

**Answer: D) Cache read and write tokens are missed**

**Explanation:**
Total input is the sum of the three values.

</details>

[Back to the document](../../ai-ml/15-agent-skill-catalog-selection.md)
