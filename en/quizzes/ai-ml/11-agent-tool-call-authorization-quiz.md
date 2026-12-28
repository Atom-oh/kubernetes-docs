# Authorizing AI Agent Tool Calls Outside the Model Quiz

1. In an allow-list policy, what happens to a newly added refund tool?
   - A) Denied until a permit is added
   - B) Runs immediately
   - C) The model decides
   - D) Switches to LOG_ONLY

<details>
<summary>Show Answer</summary>

**Answer: A) Denied until a permit is added**

**Explanation:**
No matching permit means default deny.

</details>

2. Can a 50,000 per-call policy stop three 40,000 refunds?
   - A) No, the tool ledger must count cumulative totals
   - B) Yes, Cedar remembers totals
   - C) Yes, via the prompt
   - D) Yes, the Gateway sums automatically

<details>
<summary>Show Answer</summary>

**Answer: A) No, the tool ledger must count cumulative totals**

**Explanation:**
Policy evaluates only the current call.

</details>

3. What HTTP status does a policy denial usually carry?
   - A) 200, so check the JSON-RPC error
   - B) 403
   - C) 500
   - D) 429

<details>
<summary>Show Answer</summary>

**Answer: A) 200, so check the JSON-RPC error**

**Explanation:**
Status alone counts denials as success.

</details>

4. How does the ledger handle concurrent requests safely?
   - A) A conditional update that checks and records in one request
   - B) Read, check, then write
   - C) Ask the model to order calls
   - D) Increase the timeout

<details>
<summary>Show Answer</summary>

**Answer: A) A conditional update that checks and records in one request**

**Explanation:**
Separate steps let both read the same value and pass.

</details>

5. With `LOG_ONLY` showing 0 denials, what is right?
   - A) Verify with a harmless test tool that denials are counted
   - B) Conclude all is fine
   - C) Delete the policy
   - D) Remove permissions

<details>
<summary>Show Answer</summary>

**Answer: A) Verify with a harmless test tool that denials are counted**

**Explanation:**
Without engine permission calls run with no record.

</details>

[Back to the document](../../ai-ml/11-agent-tool-call-authorization.md)
