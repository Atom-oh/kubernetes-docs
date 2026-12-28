# Chunked File Storage on S3 and DynamoDB Quiz

1. Which method keeps most chunks after inserting one byte at the front?
   - A) A whole-file hash
   - B) 8MiB multipart
   - C) Content-defined chunking
   - D) Fixed 64KiB splitting

<details>
<summary>Show Answer</summary>

**Answer: C) Content-defined chunking**

**Explanation:**
Boundaries are decided by content.

</details>

2. What does `IfNoneMatch="*"` prevent?
   - A) Duplicate transfer
   - B) All request charges
   - C) Garbage collection
   - D) Storing the same key twice

<details>
<summary>Show Answer</summary>

**Answer: D) Storing the same key twice**

**Explanation:**
Rejected requests still send the body and are billed.

</details>

3. Why can gc break a file being uploaded?
   - A) New chunks are not yet reachable from any name
   - B) S3 is eventually consistent
   - C) DynamoDB is slow
   - D) Chunks are encrypted

<details>
<summary>Show Answer</summary>

**Answer: A) New chunks are not yet reachable from any name**

**Explanation:**
Chunks are written before the name.

</details>

4. Which order of processing removes the benefit?
   - A) Chunking an uncompressed log
   - B) Client-side encryption, then chunking
   - C) Chunking, then per-chunk compression
   - D) S3 server-side encryption

<details>
<summary>Show Answer</summary>

**Answer: B) Client-side encryption, then chunking**

**Explanation:**
Encryption turns identical content into different bytes.

</details>

[Back to the document](../../storage/04-chunked-file-storage.md)
