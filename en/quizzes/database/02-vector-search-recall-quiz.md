# Recall, Latency and Cost of DynamoDB Vector Search and S3 Vectors Quiz

1. How is the ground truth for recall@10 built?
   - A) Brute-force comparison of all stored vectors
   - B) The service's first response
   - C) Ten arbitrary human picks
   - D) 10% of the index

<details>
<summary>Show Answer</summary>

**Answer: A) Brute-force comparison of all stored vectors**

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
   - A) It is not a security boundary; the application must isolate
   - B) It isolates tenants without IAM
   - C) Searches several partitions at once
   - D) Indexes items missing the key

<details>
<summary>Show Answer</summary>

**Answer: A) It is not a security boundary; the application must isolate**

**Explanation:**
The documentation states this.

</details>

4. What are the cost figures here?
   - A) Estimates from unit prices and processed bytes
   - B) Measured bills
   - C) Guaranteed AWS prices
   - D) Market averages

<details>
<summary>Show Answer</summary>

**Answer: A) Estimates from unit prices and processed bytes**

**Explanation:**
They were not checked against a bill.

</details>

5. How do you change index dimensions?
   - A) Create a new index
   - B) Modify with UpdateTable
   - C) Converted automatically
   - D) Switch the table to provisioned

<details>
<summary>Show Answer</summary>

**Answer: A) Create a new index**

**Explanation:**
It cannot be changed after creation.

</details>

[Back to the document](../../database/02-vector-search-recall.md)
