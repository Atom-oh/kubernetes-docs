# GuardDuty From Detection to Alert: Latency, Aggregation and Gap Checks Quiz

1. One role disabled logging on 5 buckets. What must you not assume from alerts?
   - A) That the named buckets are all of them
   - B) That a finding is created
   - C) That CloudTrail records it
   - D) That severity is Low

<details>
<summary>Show Answer</summary>

**Answer: A) That the named buckets are all of them**

**Explanation:**
Updates of an aggregated finding show only part.

</details>

2. With only `severity >= 4`, what happens to the Public Access Block finding?
   - A) It is Low and does not arrive
   - B) It is upgraded to High
   - C) It arrives at once
   - D) No finding is created

<details>
<summary>Show Answer</summary>

**Answer: A) It is Low and does not arrive**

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
   - A) Update delay and whether a bucket is scanned
   - B) Rule-to-receiver connection
   - C) Alert wording
   - D) The EventBridge path

<details>
<summary>Show Answer</summary>

**Answer: A) Update delay and whether a bucket is scanned**

**Explanation:**
Repeated samples arrive immediately.

</details>

5. An action produced no finding. Correct conclusion?
   - A) Only that it was not observed under these conditions
   - B) GuardDuty can never detect it
   - C) The action failed
   - D) GuardDuty can be disabled

<details>
<summary>Show Answer</summary>

**Answer: A) Only that it was not observed under these conditions**

**Explanation:**
It depends on conditions and learned baselines.

</details>

[Back to the document](../../security/28-guardduty-detection-alerting.md)
