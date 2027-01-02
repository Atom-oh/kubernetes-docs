# 基于 S3 和 DynamoDB 的分块文件存储

> **re:Invent 2026 系列 · 第 33 篇**\
> **测试环境**：首尔区域，`c8gn.2xlarge`、Python 3.9.25、boto3 1.42.97、NumPy 2.0.2、Amazon Linux 2023 (arm64)，专门构建的示例（并非 Lore 的复现）\
> **测量时间**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

将文件拆分为按内容寻址的分块，并生成一份**清单**（分块列表）。编辑文件后，只需上传有变化的分块；复制文件时，只需添加一个指向清单的名称。

```mermaid
flowchart LR
  F[File] -->|content-defined chunking| C[Chunk: S3 key = SHA-256]
  C --> M[Manifest in S3]
  N[DynamoDB: name → root hash] --> M
```

## 1. 分块边界

使用固定大小时，在文件开头插入一个字节就会改变后续所有分块。采用 FastCDC 风格，在最后 32 个字节的 gear 哈希值较小时进行切分，边界便会随内容而定。

```python
h = (h << 1) + GEAR[b]   # 32-bit
if h < limit:
    cut_here()
```

目标大小为 64KiB、最小值为 16KiB、最大值为 256KiB 时，实际平均大小为 73.3KiB（1GiB = 14,296 个分块）。连续出现同一个字节值的长串只会在达到最大值时才切分。长度从不变化的文件适合使用固定大小的分块。

## 2. 重新上传（1GiB 文件，修改 1KiB，3 次测试的中位数）

| 修改方式 | 整个对象 | 固定大小 | 按内容定义 |
|---|---|---|---|
| 在开头插入 | 1.0GiB | 1.0GiB | 180KiB |
| 在中间插入 | 1.0GiB | 591MiB | 193KiB |
| 覆盖中间部分 | 1.0GiB | 128KiB | 156KiB |

- 传输的数据更少，但查找边界时**需要读取整个文件**。在速度较快的服务器上，无论哪种方式，在中间插入都耗时 1.7 秒。在 100Mbps 链路上，仅传输就需要 86 秒，而不是 0.02 秒（计算值；不包括查找边界和计算哈希的时间）。
- 清单也要分块。1GiB 文件的分块列表大小为 503KiB。在中间插入时，包含新分块在内的总传输量为：使用完整清单时 587KiB，使用分块清单时 151KiB（20 次计算运行的中位数）。
- S3 `UploadPartCopy` 也可以只传输 5MiB，但你必须知道编辑位置，而且这需要 10.3 秒。

## 3. 名称复制与并发

`TransactWriteItems` 会写入新名称，同时检查源根哈希。复制 1TiB 耗时 0.02 秒；使用 128MiB 分块、并发数为 256 进行 S3 对象复制，则耗时 1 分 2 秒。

```python
self.write(("ConditionCheck", {"Key": {"name": {"S": name}}, "ConditionExpression": "root = :root",
                               "ExpressionAttributeValues": {":root": {"B": ref["root"]}}}),
           ("Put", {"Item": self.item(new, ref), "ConditionExpression": "attribute_not_exists(#n)",
                    "ExpressionAttributeNames": {"#n": "name"}}))
```

上传分块时使用 `IfNoneMatch="*"` 和 `ChecksumSHA256`。条件写入**可以阻止重复存储，但不能阻止重复传输**，而且 412 响应会计费。遇到 `TransactionConflict` 时使用退避策略重试；不要重试 `ConditionalCheckFailed`。

替换已有名称时还需要 `root = :old` 条件；测试中，每次有 10 个并发写入者时，恰好只有一个成功。这只能阻止上传操作彼此重叠，不能阻止你用较早拉取的文件覆盖同事的更改。

## 4. 删除与垃圾回收

- 删除分块时若连同其源文件一起删除，会导致副本出现 `NoSuchKey`。`rm` 只删除名称，而 `gc` 只删除**所有名称都无法访问的分块**。
- 上传期间运行 `gc` 会删除尚未关联任何名称的新分块。在一个门控项上设置条件，以实现互斥。

```python
self.gate("ADD pushers :me", "attribute_not_exists(gc)", **{":me": me})          # push
self.gate("SET gc = :t", "attribute_not_exists(gc) AND attribute_not_exists(pushers)")  # gc (values omitted)
```

对于持续不断上传的服务，还需要在此基础上采用先标记、延迟删除的机制。多租户服务必须隔离访问权限，避免仅凭哈希就能获取或探测其他租户的分块（示例中未实现）。

## 5. 成本，以及何时不再有优势

对于 1GiB 文件，使用 64KiB 分块时，首次 PUT 费用为 6.4 美分，相当于约 2.6 个月的存储费用；读取耗时 25.0 秒（单个对象耗时 2.1 秒）。受限于只使用一个 CPU，该示例每秒只能发出 500–600 个请求；使用 1MiB 分块时耗时 3.2 秒。有些存储类别会将小于 128KB 的对象按 128KB 计费。所有价格均为计算值，并非来自账单。

| 文件（插入 1KiB 等） | 再次上传的比例 |
|---|---:|
| 未压缩日志 | 0.04% |
| 先用 Gzip 压缩，再分块（在 10% 位置插入；占压缩后文件的比例） | 90% |
| 加密后再分块 | 100% |
| Linux 内核补丁发行版 `tar` | 65% |

**先分块，再逐块压缩**；客户端加密会抵消这项优势（S3 服务器端加密不会）。如果更改分散在多处（1GiB 文件中的 1,000 个位置），使用 64KiB 分块时需要重新上传 7.6%，使用 1MiB 分块时则需要重新上传 69%。先用自己文件的两个版本进行测量。

```bash
python3 measure_diff.py tar yesterday.pak today.pak
```

在安装 `boto3 numpy` 后，在 [scripts 文件夹](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy/scripts)中运行。`tar` 只是比较任意格式两个文件时使用的子命令名称。输出中的 `chunk_bytes` ÷ `size` 就是需要重新上传的比例。

## 6. 限制

未与 Lore 进行性能比较，未使用真实游戏文件，未对由不同分块组成的 1TiB 数据集进行读取或垃圾回收，也未测试其他区域。该示例会将整个文件载入内存，仅供实验使用。

## 参考资料

- [编辑和复制大型文件，无需重新上传（韩语）](https://blog.atomai.click/chunked-file-copy/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/chunked-file-copy)
- [S3 条件写入](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) · [DynamoDB 事务](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)
- [Lore](https://github.com/EpicGames/lore) · [FastCDC](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia)

[测验](../quizzes/storage/04-chunked-file-storage-quiz.md)
