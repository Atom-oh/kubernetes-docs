# Amazon S3 Files Mounts: Sync, Read Path, Concurrency and Cost Quiz

1. Two servers save the same file 2 s apart without locks. The first content?
   - A) It is in lost+found
   - B) It is an S3 version
   - C) A conflict error is raised
   - D) It is unrecoverable, not even in versions

<details>
<summary>Show Answer</summary>

**Answer: D) It is unrecoverable, not even in versions**

**Explanation:**
It was overwritten before export.

</details>

2. A file rewritten every 50 s for 5 minutes appears in S3 when?
   - A) About a minute after writing stops
   - B) Every 50 s
   - C) Every 60 s
   - D) Immediately

<details>
<summary>Show Answer</summary>

**Answer: A) About a minute after writing stops**

**Explanation:**
It needs 60 idle seconds.

</details>

3. Where does a read of 1 MiB or more come from?
   - A) /tmp
   - B) S3
   - C) High-performance storage
   - D) Page cache only

<details>
<summary>Show Answer</summary>

**Answer: B) S3**

**Explanation:**
The rule is by request size.

</details>

4. How to avoid up to 60 s delay when waiting for a new S3 object?
   - A) Take an flock
   - B) Add sleep 75
   - C) List the directory
   - D) Repeat `os.path.exists()`

<details>
<summary>Show Answer</summary>

**Answer: C) List the directory**

**Explanation:**
Negative lookups are cached.

</details>

5. Observed effect of missing `s3:ListBucket` on Lambda?
   - A) Mount failed
   - B) All reads returned 403
   - C) Reads became 10x slower
   - D) No error; direct S3 reads appeared off and cost rose

<details>
<summary>Show Answer</summary>

**Answer: D) No error; direct S3 reads appeared off and cost rose**

**Explanation:**
Latency was similar, so it is easy to miss.

</details>

[Back to the document](../../storage/02-s3-files-mount.md)
