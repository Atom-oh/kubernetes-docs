# Criteria for Auto-Approving IAM Policy Changes Quiz

1. Why not auto-approve a change that `ValidatePolicy` raises no warning for?
   - A) It cannot read trust policies
   - B) It checks grammar and best practice, not your approved scope
   - C) It always returns fail
   - D) The call is paid

<details>
<summary>Show Answer</summary>

**Answer: B) It checks grammar and best practice, not your approved scope**

**Explanation:**
Even `s3:*` on everything raised no security warning.

</details>

2. Why can removing a Deny return `PASS` when only the changed document is compared?
   - A) The API version is old
   - B) Roles cannot carry Deny
   - C) The allow scope of that document did not grow and other policies are not seen
   - D) Deny is never checked

<details>
<summary>Show Answer</summary>

**Answer: C) The allow scope of that document did not grow and other policies are not seen**

**Explanation:**
Prefix both with the same allow-all and compare only the Denies.

</details>

3. What should the default verdict of the decision function be?
   - A) Auto-approve
   - B) Reject
   - C) Random
   - D) Human review

<details>
<summary>Show Answer</summary>

**Answer: D) Human review**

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
   - A) The PR description
   - B) A protected branch the requester cannot edit
   - C) Files inside the change request
   - D) The requester machine

<details>
<summary>Show Answer</summary>

**Answer: B) A protected branch the requester cannot edit**

**Explanation:**
If they travel with the request, the requester can widen the list and approve themselves.

</details>

[Back to the document](../../security/23-iam-policy-auto-approval.md)
