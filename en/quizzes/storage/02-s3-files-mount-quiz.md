# Amazon S3 Files Mounts: Sync, Read Path, Concurrency and Cost Quiz

1. Two servers save the same file 2 s apart without locks. The first content?
   - A) It is unrecoverable, not even in versions
   - B) It is in lost+found
   - C) It is an S3 version
   - D) A conflict error is raised

<details>
<summary>Show Answer</summary>

**Answer: A) It is unrecoverable, not even in versions**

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
   - A) S3
   - B) High-performance storage
   - C) Page cache only
   - D) /tmp

<details>
<summary>Show Answer</summary>

**Answer: A) S3**

**Explanation:**
The rule is by request size.

</details>

4. How to avoid up to 60 s delay when waiting for a new S3 object?
   - A) List the directory
   - B) Repeat `os.path.exists()`
   - C) Take an flock
   - D) Add sleep 75

<details>
<summary>Show Answer</summary>

**Answer: A) List the directory**

**Explanation:**
Negative lookups are cached.

</details>

5. Observed effect of missing `s3:ListBucket` on Lambda?
   - A) No error; direct S3 reads appeared off and cost rose
   - B) Mount failed
   - C) All reads returned 403
   - D) Reads became 10x slower

<details>
<summary>Show Answer</summary>

**Answer: A) No error; direct S3 reads appeared off and cost rose**

**Explanation:**
Latency was similar, so it is easy to miss.

</details>

[Back to the document](../../storage/02-s3-files-mount.md)
