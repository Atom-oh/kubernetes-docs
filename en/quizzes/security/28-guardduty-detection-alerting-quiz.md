# GuardDuty From Detection to Alert: Latency, Aggregation and Gap Checks Quiz

1. One role disabled logging on 5 buckets. What must you not assume from alerts?
   - A) That CloudTrail records it
   - B) That severity is Low
   - C) That the named buckets are all of them
   - D) That a finding is created

<details>
<summary>Show Answer</summary>

**Answer: C) That the named buckets are all of them**

**Explanation:**
Updates of an aggregated finding show only part.

</details>

2. With only `severity >= 4`, what happens to the Public Access Block finding?
   - A) It is upgraded to High
   - B) It arrives at once
   - C) No finding is created
   - D) It is Low and does not arrive

<details>
<summary>Show Answer</summary>

**Answer: D) It is Low and does not arrive**

**Explanation:**
The measured bucket finding was 2.0.

</details>

3. How do you find a bucket that never had logging?
   - A) State checks such as Security Hub CSPM or Config
   - B) Wait for a GuardDuty finding
   - C) Create a sample finding
   - D) Add EventBridge rules

<details>
<summary>Show Answer</summary>

**Answer: A) State checks such as Security Hub CSPM or Config**

**Explanation:**
GuardDuty findings describe changes.

</details>

4. What can sample findings not verify?
   - A) The EventBridge path
   - B) Update delay and whether a bucket is scanned
   - C) Rule-to-receiver connection
   - D) Alert wording

<details>
<summary>Show Answer</summary>

**Answer: B) Update delay and whether a bucket is scanned**

**Explanation:**
Repeated samples arrive immediately.

</details>

5. An action produced no finding. Correct conclusion?
   - A) The action failed
   - B) GuardDuty can be disabled
   - C) Only that it was not observed under these conditions
   - D) GuardDuty can never detect it

<details>
<summary>Show Answer</summary>

**Answer: C) Only that it was not observed under these conditions**

**Explanation:**
It depends on conditions and learned baselines.

</details>

[Back to the document](../../security/28-guardduty-detection-alerting.md)
