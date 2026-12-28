# Break-Even for Lambda Managed Instances Quiz

1. Which figure should the break-even use?
   - A) Peak memory only
   - B) Average concurrency
   - C) Slot utilization only
   - D) Number of functions

<details>
<summary>Show Answer</summary>

**Answer: B) Average concurrency**

**Explanation:**
Calls per second times duration.

</details>

2. What happens to a 512 MB function that moves?
   - A) Nothing changes
   - B) No management fee
   - C) Break-even moves away because of the 2 GB minimum
   - D) Cost drops to a quarter

<details>
<summary>Show Answer</summary>

**Answer: C) Break-even moves away because of the 2 GB minimum**

**Explanation:**
About 15.9 concurrent executions were needed.

</details>

3. What ran out first for CPU-bound functions?
   - A) Slots
   - B) Disk
   - C) IP addresses
   - D) CPU

<details>
<summary>Show Answer</summary>

**Answer: D) CPU**

**Explanation:**
429s appeared at 34% handler utilization.

</details>

4. On which error should you spill over?
   - A) Only 429 (TooManyRequestsException)
   - B) Every error
   - C) Timeouts
   - D) Permission errors

<details>
<summary>Show Answer</summary>

**Answer: A) Only 429 (TooManyRequestsException)**

**Explanation:**
Other errors may have already executed.

</details>

5. Where is request state safe when requests share an environment?
   - A) A module-level current user
   - B) A handler-local variable
   - C) A global
   - D) A fixed-name /tmp file

<details>
<summary>Show Answer</summary>

**Answer: B) A handler-local variable**

**Explanation:**
Other requests interleave at await.

</details>

[Back to the document](../../serverless/02-lambda-managed-instances-break-even.md)
