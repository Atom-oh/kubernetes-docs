# AI Agent Inventory and Ownership Management Quiz

1. Can `Converse` records alone separate a one-shot translation function from an agent?
   - A) By Region
   - B) No, they cannot
   - C) By `modelId`
   - D) By call time

<details>
<summary>Show Answer</summary>

**Answer: B) No, they cannot**

**Explanation:**
Both are `Converse`; you must check for a loop in the code.

</details>

2. Auto-detection lists 3. Which report is correct?
   - A) The rest were deleted
   - B) CloudTrail is unnecessary
   - C) 3 among supported types; other paths need separate checks
   - D) The company has 3 agents

<details>
<summary>Show Answer</summary>

**Answer: C) 3 among supported types; other paths need separate checks**

**Explanation:**
Agents on Lambda and servers did not appear.

</details>

3. Why are `bedrock-mantle` calls absent from default CloudTrail history?
   - A) The call failed
   - B) Different Region
   - C) Older than 90 days
   - D) They are data events that need configuration

<details>
<summary>Show Answer</summary>

**Answer: D) They are data events that need configuration**

**Explanation:**
Per the documentation they are recorded as data events.

</details>

4. New calls are rejected right after quarantine. What is correct?
   - A) Running work may continue; check state and outputs
   - B) All work has stopped
   - C) Role permissions were revoked
   - D) The record was deleted

<details>
<summary>Show Answer</summary>

**Answer: A) Running work may continue; check state and outputs**

**Explanation:**
Work continued to 82–84s, and role permissions remain.

</details>

5. Why not trust an AgentCore session name prefix alone?
   - A) The Registry overwrites it
   - B) Anyone who can assume the role can imitate it
   - C) Session names are empty
   - D) CloudTrail does not record it

<details>
<summary>Show Answer</summary>

**Answer: B) Anyone who can assume the role can imitate it**

**Explanation:**
Match against an `AssumeRole` record carrying `invokedBy`.

</details>

[Back to the document](../../security/24-ai-agent-inventory.md)
