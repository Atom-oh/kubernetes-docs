# Amazon S3 Files 挂载：同步时序、读取路径、并发写入与成本

> **re:Invent 2026 系列 · 第 17 和第 18 部分**\
> **测试环境**：首尔区域，EC2 `m7g.xlarge`（Amazon Linux 2023 arm64，内核 6.18，amazon-efs-utils 4.0.2），Lambda Python 3.13（arm64）\
> **测量日期**：2026年12月26日\
> **最后更新**：2026年12月28日

[S3 Files](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-s3-files/)（[Lambda 支持](https://aws.amazon.com/about-aws/whats-new/2026/04/aws-lambda-amazon-s3/)）会将 S3 存储桶挂载为文件系统。存储桶是事实来源；**高性能存储**层保存近期文件的副本，以及尚未导出的更改。本文不讨论与 EKS 的集成。

## 1. 结构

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

[挂载](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-mounting.html)采用 `hard` 模式，因此连接中断时，`read()` 会**挂起**而不是报错（[nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html)）；请在应用程序中设置超时。加密和 IAM 身份验证无法关闭。

## 2. 读取路径

1. 尚未导出的已修改文件，无论大小如何，都会从文件系统读取。
2. 如果文件不在高性能存储中，则会从 S3 读取。
3. 即使文件已存在，**单次读取请求达到或超过 1 MiB 时也会转到 S3**（[性能](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-performance.html)）。

默认情况下，首次访问目录时会导入小于 128 KiB 的文件。

```yaml
ImportDataRules:
  - {Prefix: "", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 131072}
  - {Prefix: "tuned/", Trigger: ON_DIRECTORY_FIRST_ACCESS, SizeLessThan: 209715200}
ExpirationDataRules: [{DaysAfterLastAccess: 1}]   # default 30 days
```

| 读取（20 次的中位数；随机 4 KiB 行为 100 次；已清除缓存） | 文件夹 | 直接访问 S3 |
|---|---|---|
| 64 KiB 首次 / 第二次 | 218 ms / 12.5 ms | 28 ms |
| 1 MiB 第二次 | 84 ms | 36 ms |
| 100 MiB 第二次 | 387 ms | 1,054 ms（单次），335 ms（10 路并行） |
| 从 100 MiB 中随机读取 4 KiB（默认 / 调优后） | 25 ms / 3.8 ms | 29 ms |

- 首次读取 64 KiB 较慢，是因为要导入目录中的小文件；执行 `ls` 后，读取时间为 12.5 ms。
- 通过文件夹读取约 1 MiB 的单个文件可能更慢。128 KiB 到 1 MiB 之间仅测量了 1,000,000 字节的情况，因此请测试自己的文件。
- 如果不执行 `echo 3 > /proc/sys/vm/drop_caches`，测量到的就是页缓存（100 MiB 用时 9 ms）。

## 3. 可见性延迟

| 路径 | 观测结果 |
|---|---|
| 文件夹到 S3 | **空闲 60 秒后**导出；16 KiB 文件从关闭到在 S3 可见需 61.2–66.0 秒 |
| 在另一台服务器的文件夹中编辑现有文件 | 2–26 ms |
| S3 到文件夹 | 通常为 1–2 秒 |
| 对该名称执行 `ls`/`stat` 后，S3 到文件夹 | **最长 60.1 秒** |

- 一个每 50 秒重写一次的文件在 S3 中有 5 分钟不可见（[同步](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-synchronization.html)）。请将追加写入的日志轮换到新文件中。
- NFS 客户端也会缓存“没有此名称”的结果，直到目录属性过期（30–60 秒）。请通过列出目录来检查文件是否存在，而不要使用 `os.path.exists()`。

```python
while "result.txt" not in os.listdir(folder):
    time.sleep(1)
```

使用 `noac,lookupcache=none` 后，耗时为 0.9–1.5 秒，但请求数会增加（`noac` 会让写入同步执行）。

- 首次导出和永久性故障会通过扩展属性显示（可自动重试的故障不会显示）。

```bash
getfattr --only-values -n "user.s3files.status;$(date -u +%s)" memo.txt
```

请监控 CloudWatch 指标 [`PendingExports`, `ExportAge`, `ExportFailures`, `LostAndFoundFiles`](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-monitoring-cloudwatch.html)。重命名文件夹在 S3 中会按对象逐个执行复制和删除，因此可用标记文件通知 S3 消费方（建议，未经测量）。

## 4. 并发写入

**不使用锁时，如果两台服务器修改同一个文件，而第一个版本在导出前（约一分钟）就被覆盖，该版本将无法恢复**：它既不在版本记录中，也不在 `lost+found` 中。

| 情况（每种情况运行 10 次；计数器测试 5 组） | 结果 |
|---|---|
| 文件夹中尚未导出的更改 + S3 更改 | S3 版本胜出；文件夹版本移至 `.s3files-lost+found-*`（不会导出，但会产生存储费用） |
| 两台服务器相隔 2 秒保存 | 只有较晚的版本保留下来，较早的版本没有版本记录 |
| 计数器递增到 100（2 台服务器 x 50 次，5 组） | 无锁时为 32–52；使用 `flock` 时为 100 |

```python
with open("count.txt.lock", "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    n = int(open("count.txt").read())
    with open("count.txt", "w") as f:      # closed before the lock is released
        f.write(str(n + 1))
```

由于 NFS 的 close-to-open 语义，**请在解锁前关闭文件，并在加锁后再打开文件**，同时使用单独的锁文件。`flock` 是建议性锁，不会阻止直接写入 S3 的写入方，因此请[确保每个路径只有一个写入方](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-best-practices.html)。

## 5. Lambda

1 GiB 文件，1,769 MB：

| 方法 | 完整读取 |
|---|---|
| 文件夹，顺序读取 | 31.4 s |
| 文件夹，8 路并行 `os.pread` | 14.3 s |
| 直接访问 S3 | 14.5 s |
| 下载到 `/tmp` | 15.2 s |

对于 1 GiB 文件中的 1 MiB，使用文件夹进行部分读取（0.09 s）或 S3 范围 GET（0.10 s）都比下载（13.1 s）快。在 512 MB 时，并行读取和直接读取耗时大致相同；顺序读取耗时达到 96 s。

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

**请授予 `s3:ListBucket`。** 如果只授予 `GetObject`/`GetObjectVersion`，如 [Lambda 文档示例](https://docs.aws.amazon.com/lambda/latest/dg/configuration-filesystem-s3files.html)所示，读取虽可正常工作，但挂载辅助程序的探测会收到 403，且看起来直接 S3 读取已被禁用：同一测试中，S3 Files 读取费用从约 0.2 美元升至 30 美元（每 1,000 次运行）。512 MB 以下的函数需要将 `DirectS3Read` 设为 `ENABLED`（未经测量）。请检查 CloudWatch 的 `DataReadBytes`，确保仅读取大文件时该值接近 0。

## 6. 成本

[最低计费量](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-metering.html)：每次读取或写入按 32 KiB 计，每个文件元数据按 4 KiB 计，每个文件存储按 10 KiB 计。因此，一个 4 KiB 文件的读写费用按 8 倍计算，存储费用按 2.5 倍计算。以下是在首尔价格基础上**计算得出**的结果（未核对账单）：

| 100 万个 4 KiB 文件 | S3 Files | 直接访问 S3 |
|---|---|---|
| 从 S3 首次导入 | USD 2.75 | 不适用 |
| 导入后读取一次 | USD 1.14 | USD 0.35 |
| 写入一次（包括导出） | USD 8.05 | USD 4.50 |
| 每月存储费用 | S3 + USD 3.15 | USD 0.10 |

读取大小达到或超过 1 MiB 时，不会产生 S3 Files 数据读取费用（S3 GET 加 4 KiB 元数据）。

## 7. 如何选择

| 选项 | 适用场景 | 不适用场景 |
|---|---|---|
| S3 Files | 多台服务器以文件夹形式读取和编辑 S3 文件，且可以接受 1 分钟的导出延迟 | 保存后需要立即从 S3 读取；两端都要编辑同一个文件 |
| S3 API | 需要立即在 S3 中可见（[一致性](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html#ConsistencyModel)） | 只接受路径作为输入的程序 |
| [Mountpoint for S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mountpoint.html)（未经测量） | 大量读取，写入新文件 | 编辑文件、使用锁 |
| [EFS](https://docs.aws.amazon.com/efs/latest/ug/whatisefs.html)（未经测量） | 需要共享编辑，但不需要 S3 | 也需要通过 S3 使用数据 |

挂载目标的安全组应仅允许来自计算安全组的 2049 端口流量。

## 限制

尚未验证 `lookupcache=pos`、实际账单、包含数百万个文件的目录、数十台并发主机、其他服务器上新文件的可见性，以及持续写入超过 5 分钟的情况。

## 参考资料

- [源文章（韩文）](https://blog.atomai.click/s3-files-mount/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/s3-files-mount)
- [IAM 前提条件](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-prereq-policies.html) · [STG303](https://youtu.be/xH2zxbHAUxw)
- [测验](../quizzes/storage/02-s3-files-mount-quiz.md)
