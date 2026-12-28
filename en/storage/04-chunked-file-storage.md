# Chunked File Storage on S3 and DynamoDB

> **re:Invent 2026 Series · Part 33**\
> **Test environment**: Seoul Region, `c8gn.2xlarge`, Python 3.9.25, boto3 1.42.97, NumPy 2.0.2, Amazon Linux 2023 (arm64), a purpose-built sample (not a reproduction of Lore)\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

Split a file into content-addressed chunks plus a **manifest** (the chunk list). After an edit only changed chunks are uploaded, and a copy just adds a name pointing at the manifest.

```mermaid
flowchart LR
  F[File] -->|content-defined chunking| C[Chunk: S3 key = SHA-256]
  C --> M[Manifest in S3]
  N[DynamoDB: name → root hash] --> M
```

## 1. Chunk boundaries

With fixed sizes, inserting one byte at the front changes every later chunk. Cutting where a gear hash of the last 32 bytes is small (FastCDC style) makes boundaries follow the content.

```python
h = (h << 1) + GEAR[b]   # 32-bit
if h < limit:
    cut_here()
```

With a 64KiB target, 16KiB minimum and 256KiB maximum the real mean was 73.3KiB (1GiB = 14,296 chunks). Long runs of one byte value cut only at the maximum. Files whose length never changes are fine with fixed sizes.

## 2. Re-upload (1GiB file, 1KiB change, median of 3)

| Change | Whole object | Fixed size | Content-defined |
|---|---|---|---|
| Insert at front | 1.0GiB | 1.0GiB | 180KiB |
| Insert in middle | 1.0GiB | 591MiB | 193KiB |
| Overwrite in middle | 1.0GiB | 128KiB | 156KiB |

- Less is sent, but finding boundaries **reads the whole file**. On a fast server a middle insert took 1.7 s either way. On a 100Mbps link the transfer alone would be 86 s against 0.02 s (calculated; boundary search and hashing excluded).
- Chunk the manifest too. The chunk list for 1GiB is 503KiB. On a middle insert, the total sent including new chunks is 587KiB with a whole manifest and 151KiB with a chunked one (median of 20 calculated runs).
- S3 `UploadPartCopy` can also send only 5MiB, but you must know the edit position and it took 10.3 s.

## 3. Name copy and concurrency

`TransactWriteItems` writes the new name while checking the source root. A 1TiB copy took 0.02 s; an S3 object copy with 128MiB parts at 256 concurrency took 1 min 2 s.

```python
self.write(("ConditionCheck", {"Key": {"name": {"S": name}}, "ConditionExpression": "root = :root",
                               "ExpressionAttributeValues": {":root": {"B": ref["root"]}}}),
           ("Put", {"Item": self.item(new, ref), "ConditionExpression": "attribute_not_exists(#n)",
                    "ExpressionAttributeNames": {"#n": "name"}}))
```

Chunk uploads use `IfNoneMatch="*"` and `ChecksumSHA256`. A conditional write **stops duplicate storage, not duplicate transfer**, and 412 responses are billed. Retry `TransactionConflict` with backoff; do not retry `ConditionalCheckFailed`.

Replacing an existing name also needs a `root = :old` condition; in the test exactly one of 10 concurrent writers won each time. It only stops overlapping uploads, not overwriting a colleague's change with a file pulled earlier.

## 4. Delete and garbage collection

- Deleting chunks with their source breaks copies with `NoSuchKey`. `rm` removes only the name, and `gc` removes **only chunks unreachable from every name**.
- `gc` during an upload deletes new chunks that have no name yet. Put a condition on one gate item for mutual exclusion.

```python
self.gate("ADD pushers :me", "attribute_not_exists(gc)", **{":me": me})          # push
self.gate("SET gc = :t", "attribute_not_exists(gc) AND attribute_not_exists(pushers)")  # gc (values omitted)
```

A service with constant uploads needs mark-then-delayed-delete on top. A multi-tenant service must separate access so that a hash alone cannot fetch or probe another tenant's chunk (not in the sample).

## 5. Cost, and when the benefit disappears

The first PUT charge for 1GiB at 64KiB chunks, 6.4 cents, equals about 2.6 months of storage, and reading took 25.0 s (2.1 s for one object). The sample, limited to one CPU, issued only 500–600 requests per second; 1MiB chunks took 3.2 s. Some storage classes bill objects under 128KB as 128KB. All prices are calculated, not taken from a bill.

| File (1KiB insert and so on) | Share uploaded again |
|---|---:|
| Uncompressed log | 0.04% |
| Gzip then chunk (insert at the 10% position, share of the compressed file) | 90% |
| Encrypt then chunk | 100% |
| Linux kernel patch release `tar` | 65% |

**Chunk first and compress per chunk**; client-side encryption removes the benefit (S3 server-side encryption does not). Scattered changes (1,000 places in 1GiB) re-upload 7.6% at 64KiB and 69% at 1MiB. Measure with two versions of your own file first.

```bash
python3 measure_diff.py tar yesterday.pak today.pak
```

Run it in the [scripts folder](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy/scripts) after `pip install boto3 numpy`. `tar` is only the subcommand name for comparing two files of any format. `chunk_bytes` ÷ `size` in the output is the share you would upload again.

## 6. Limits

No performance comparison with Lore, no real game files, no read or gc of a 1TiB set of distinct chunks and no other Region. The sample loads whole files into memory and is for experiments.

## References

- [Editing and copying large files without re-uploading (Korean)](https://blog.atomai.click/chunked-file-copy/) · [scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy)
- [S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) · [DynamoDB transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
- [Lore](https://github.com/EpicGames/lore) · [FastCDC](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia)

[Quiz](../quizzes/storage/04-chunked-file-storage-quiz.md)
