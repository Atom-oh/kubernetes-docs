# Concurrency, Global State and Cost in Lambda Web Functions Quiz

1. What does the per-environment cap of 64 mean?
   - A) An upper bound; Lambda sets the effective limit
   - B) Always takes 64
   - C) A minimum of 64
   - D) A cap on environments

<details>
<summary>Show Answer</summary>

**Answer: A) An upper bound; Lambda sets the effective limit**

**Explanation:**
The dynamic limit starts low on new functions.

</details>

2. When did the global-variable bug hide in testing?
   - A) With high CPU
   - B) Many live environments spread the requests
   - C) With one environment
   - D) With await

<details>
<summary>Show Answer</summary>

**Answer: B) Many live environments spread the requests**

**Explanation:**
Right after 200 requests, 40 users spread over 40 environments.

</details>

3. What is billed after requests finish?
   - A) Request fee
   - B) Nothing
   - C) Memory until the environment is gone
   - D) CPU time

<details>
<summary>Show Answer</summary>

**Answer: C) Memory until the environment is gone**

**Explanation:**
Memory is billed for the environment lifetime.

</details>

4. What is a 503 without the `lambda-web-error-type` header?
   - A) A configuration error; never retry
   - B) An auth failure
   - C) A deleted function
   - D) Lambda load shedding; retry with backoff

<details>
<summary>Show Answer</summary>

**Answer: D) Lambda load shedding; retry with backoff**

**Explanation:**
Per the documentation.

</details>

5. How should the endpoint be authenticated?
   - A) IamAuth with CloudFront OAC and a distribution ARN condition
   - B) ApplicationManaged
   - C) No auth
   - D) An IP allow list only

<details>
<summary>Show Answer</summary>

**Answer: A) IamAuth with CloudFront OAC and a distribution ARN condition**

**Explanation:**
Do not create public endpoints.

</details>

[Back to the document](../../serverless/01-lambda-web-functions-concurrency.md)
