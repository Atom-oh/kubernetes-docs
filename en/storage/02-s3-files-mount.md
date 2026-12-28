# Amazon S3 Files Mounts: Sync Timing, Read Path, Concurrent Writes and Cost

> **re:Invent 2026 Series · Parts 17 and 18**\
> **Test environment**: Seoul Region, EC2 `m7g.xlarge` (Amazon Linux 2023 arm64, kernel 6.18, amazon-efs-utils 4.0.2), Lambda Python 3.13 (arm64)\
> **Measured on**: December 26, 2026\
> **Last Updated**: December 28, 2026

[S3 Files](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-s3-files/) ([Lambda support](https://aws.amazon.com/about-aws/whats-new/2026/04/aws-lambda-amazon-s3/)) mounts an S3 bucket as a file system. The bucket is the source of truth; a **high-performance storage** layer holds copies of recent files and changes not yet exported. EKS integration is out of scope here.

## 1. Structure

```mermaid
flowchart LR
    P[Program] --> K[Linux NFS 4.2 client<br/>127.0.0.1] --> E[efs-proxy<br/>TLS and IAM] --> H[High-performance storage]
    E --> S[(S3 bucket)]
    H <-->|sync| S
```

```bash
mount -t s3files fs-0123456789abcdef0:/ /mnt/s3files
echo "demo" > /mnt/s3files/demo/memo.txt     # appears as an S3 object after about a minute
```

The [mount](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-mounting.html) is `hard`, so on connection loss `read()` **hangs** instead of failing ([nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html)); set timeouts in the application. Encryption and IAM authentication cannot be turned off.

## 2. Read path

1. A modified file not yet exported is read from the file system regardless of size.
2. If not in high-performance storage, it is read from S3.
3. Even if present, **a single read request of 1 MiB or more goes to S3** ([performance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-performance.html)).

By default files under 128 KiB are imported on first directory access.

```yaml
ImportDataRules:
  - {Prefix: "", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 131072}
  - {Prefix: "tuned/", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 209715200}
ExpirationDataRules: [{DaysAfterLastAccess: 1}]   # default 30 days
```

| Read (median of 20, 100 for the random 4 KiB row, caches dropped) | Folder | Direct S3 |
|---|---|---|
| 64 KiB first / second | 218 ms / 12.5 ms | 28 ms |
| 1 MiB second | 84 ms | 36 ms |
| 100 MiB second | 387 ms | 1,054 ms (single), 335 ms (10 parallel) |
| Random 4 KiB of 100 MiB (default / tuned) | 25 ms / 3.8 ms | 29 ms |

- The slow first 64 KiB read is the import of the directory's small files; after `ls` it is 12.5 ms.
- A single file around 1 MiB can be slower through the folder. Between 128 KiB and 1 MiB only 1,000,000 bytes was measured, so test your files.
- Without `echo 3 > /proc/sys/vm/drop_caches` you measure the page cache (100 MiB in 9 ms).

## 3. Visibility delays

| Path | Observation |
|---|---|
| Folder to S3 | Exported **after 60 idle seconds**; 16 KiB close-to-S3 61.2–66.0 s |
| Edit of existing file to another server's folder | 2–26 ms |
| S3 to folder | usually 1–2 s |
| S3 to folder after `ls`/`stat` of that name | **up to 60.1 s** |

- A file rewritten every 50 s was absent from S3 for 5 minutes ([synchronization](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html)). Rotate appended logs into new files.
- The NFS client also caches "no such name" until the directory attributes expire (30–60 s). Check existence by listing the directory rather than `os.path.exists()`.

```python
while "result.txt" not in os.listdir(folder):
    time.sleep(1)
```

With `noac,lookupcache=none` it took 0.9–1.5 s, at the cost of more requests (`noac` makes writes synchronous).

- First export and permanent failure are exposed as an extended attribute (self-retrying failures are not shown).

```bash
getfattr --only-values -n "user.s3files.status;$(date -u +%s)" memo.txt
```

Watch CloudWatch [`PendingExports`, `ExportAge`, `ExportFailures`, `LostAndFoundFiles`](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-monitoring-cloudwatch.html). A folder rename is per-object copy and delete in S3, so signal S3 consumers with a marker file (suggestion, not measured).

## 4. Concurrent writes

**Without locks, if two servers change one file and the first version is overwritten before export (about a minute), it is unrecoverable**: not in versions and not in `lost+found`.

| Case (10 runs each; counter test 5 sets) | Result |
|---|---|
| Unexported folder change + S3 change | S3 wins; folder version moves to `.s3files-lost+found-*` (not exported, billed for storage) |
| Two servers save 2 s apart | Only the later survives, no version of the earlier |
| Counter to 100 (2 servers x 50, 5 sets) | no lock 32–52, `flock` 100 |

```python
with open("count.txt.lock", "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    n = int(open("count.txt").read())
    with open("count.txt", "w") as f:      # closed before the lock is released
        f.write(str(n + 1))
```

Because of NFS close-to-open, **close before unlock and open after lock**, and use a separate lock file. `flock` is advisory and does not stop writers that write to S3 directly, so [give each path one writer](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-best-practices.html).

## 5. Lambda

1 GiB file, 1,769 MB:

| Method | Full read |
|---|---|
| Folder, sequential | 31.4 s |
| Folder, 8 parallel `os.pread` | 14.3 s |
| Direct S3 | 14.5 s |
| Download to `/tmp` | 15.2 s |

For 1 MiB of 1 GiB, a folder partial read (0.09 s) or S3 range GET (0.10 s) beats downloading (13.1 s). At 512 MB parallel and direct reads were about the same; sequential reads reached 96 s.

```python
import os
from concurrent.futures import ThreadPoolExecutor

MIB = 1 << 20
fd = os.open(path, os.O_RDONLY)
def piece(at):
    n = 0
    while n < 8 * MIB and (b := os.pread(fd, MIB, at + n)):
        n += len(b)
    return n

with ThreadPoolExecutor(8) as ex:
    total = sum(ex.map(piece, range(0, os.fstat(fd).st_size, 8 * MIB)))
```

**Grant `s3:ListBucket`.** With only `GetObject`/`GetObjectVersion`, as in the [Lambda documentation example](https://docs.aws.amazon.com/lambda/latest/dg/configuration-filesystem-s3files.html), reads work but the mount helper's probe received 403 and direct S3 reads appeared to be disabled: S3 Files read charges in the same test went from about USD 0.2 to 30 (per 1,000 runs). Functions under 512 MB need `DirectS3Read` `ENABLED` (not measured). Check CloudWatch `DataReadBytes` is near 0 for large-file-only reads.

## 6. Cost

[Minimums](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-metering.html): 32 KiB per read or write, 4 KiB metadata, 10 KiB storage per file, so a 4 KiB file is billed 8x for reads and writes and 2.5x for storage. **Computed** at Seoul prices (no invoice checked):

| 1 million x 4 KiB | S3 Files | Direct S3 |
|---|---|---|
| First import from S3 | USD 2.75 | n/a |
| One read after import | USD 1.14 | USD 0.35 |
| One write (including export) | USD 8.05 | USD 4.50 |
| Storage per month | S3 + USD 3.15 | USD 0.10 |

Reads of 1 MiB or more incurred no S3 Files data read charge (S3 GET plus 4 KiB metadata).

## 7. Choosing

| Option | Fits | Does not fit |
|---|---|---|
| S3 Files | Several servers read and edit S3 files as folders, 1 minute export delay is fine | Reading from S3 right after save; editing one file from both sides |
| S3 API | Immediate S3 visibility ([consistency](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html#ConsistencyModel)) | Programs that only take paths |
| [Mountpoint for S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mountpoint.html) (not measured) | Heavy reads, writing new files | Editing files, locks |
| [EFS](https://docs.aws.amazon.com/efs/latest/ug/whatisefs.html) (not measured) | Shared edits without S3 | Data also needed through S3 |

The mount target security group should allow only port 2049 from the compute security group.

## Limits

`lookupcache=pos`, actual invoices, directories with millions of files, dozens of concurrent hosts, visibility of new files on other servers and continuous writes longer than 5 minutes were not verified.

## References

- [Source article (Korean)](https://blog.atomai.click/s3-files-mount/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/s3-files-mount)
- [IAM prerequisites](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-prereq-policies.html) · [STG303](https://youtu.be/xH2zxbHAUxw)
- [Quiz](../quizzes/storage/02-s3-files-mount-quiz.md)
