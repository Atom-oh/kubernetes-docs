# Recall, Latency and Cost of DynamoDB Vector Search and S3 Vectors Quiz

1. How is the ground truth for recall@10 built?
   - A) The service's first response
   - B) Ten arbitrary human picks
   - C) 10% of the index
   - D) Brute-force comparison of all stored vectors

<details>
<summary>Show Answer</summary>

**Answer: D) Brute-force comparison of all stored vectors**

**Explanation:**
ANN results are compared to the exhaustive result.

</details>

2. What was observed with a narrow inline filter?
   - A) Fewer than TopK results with no error
   - B) An exception
   - C) Always filled TopK
   - D) Switched to partition key automatically

<details>
<summary>Show Answer</summary>

**Answer: A) Fewer than TopK results with no error**

**Explanation:**
Check the result count yourself.

</details>

3. Which is true about the partition key?
   - A) Indexes items missing the key
   - B) It is not a security boundary; the application must isolate
   - C) It isolates tenants without IAM
   - D) Searches several partitions at once

<details>
<summary>Show Answer</summary>

**Answer: B) It is not a security boundary; the application must isolate**

**Explanation:**
The documentation states this.

</details>

4. What are the cost figures here?
   - A) Guaranteed AWS prices
   - B) Market averages
   - C) Estimates from unit prices and processed bytes
   - D) Measured bills

<details>
<summary>Show Answer</summary>

**Answer: C) Estimates from unit prices and processed bytes**

**Explanation:**
They were not checked against a bill.

</details>

5. How do you change index dimensions?
   - A) Modify with UpdateTable
   - B) Converted automatically
   - C) Switch the table to provisioned
   - D) Create a new index

<details>
<summary>Show Answer</summary>

**Answer: D) Create a new index**

**Explanation:**
It cannot be changed after creation.

</details>

[Back to the document](../../database/02-vector-search-recall.md)
