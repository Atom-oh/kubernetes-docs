# Criteria for Auto-Approving IAM Policy Changes Quiz

1. Why not auto-approve a change that `ValidatePolicy` raises no warning for?
   - A) It checks grammar and best practice, not your approved scope
   - B) It always returns fail
   - C) The call is paid
   - D) It cannot read trust policies

<details>
<summary>Show Answer</summary>

**Answer: A) It checks grammar and best practice, not your approved scope**

**Explanation:**
Even `s3:*` on everything raised no security warning.

</details>

2. Why can removing a Deny return `PASS` when only the changed document is compared?
   - A) The allow scope of that document did not grow and other policies are not seen
   - B) Deny is never checked
   - C) The API version is old
   - D) Roles cannot carry Deny

<details>
<summary>Show Answer</summary>

**Answer: A) The allow scope of that document did not grow and other policies are not seen**

**Explanation:**
Prefix both with the same allow-all and compare only the Denies.

</details>

3. What should the default verdict of the decision function be?
   - A) Human review
   - B) Auto-approve
   - C) Reject
   - D) Random

<details>
<summary>Show Answer</summary>

**Answer: A) Human review**

**Explanation:**
Approve only when every required check passes; unknown states go to review.

</details>

4. `s3:ListAllMyBuckets`, in the low-risk list, was over-blocked. What appears to be the reason?
   - A) `Resource: *` was judged to include the critical resource
   - B) A 429 error
   - C) A missing condition key
   - D) The policy `Version`

<details>
<summary>Show Answer</summary>

**Answer: A) `Resource: *` was judged to include the critical resource**

**Explanation:**
Not every `*` is caught; `sqs:ListQueues` passed in the same test.

</details>

5. Where should the low-risk list and check script come from?
   - A) A protected branch the requester cannot edit
   - B) Files inside the change request
   - C) The requester machine
   - D) The PR description

<details>
<summary>Show Answer</summary>

**Answer: A) A protected branch the requester cannot edit**

**Explanation:**
If they travel with the request, the requester can widen the list and approve themselves.

</details>

[Back to the document](../../security/23-iam-policy-auto-approval.md)
