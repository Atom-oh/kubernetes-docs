# GuardDuty 从检测到告警：延迟、聚合与缺口检查

> **re:Invent 2026 系列 · 第 15 篇**\
> **测试环境**：俄亥俄区域（us-east-2），现有检测器未作更改（已启用 S3 和 Lambda 保护，调查结果发布频率为 6 小时）\
> **测量日期**：2026年12月27日\
> **最后更新**：2026年12月28日

启用 GuardDuty 和收到告警是两回事。本页通过无害操作测量检测和告警所需的时间，展示告警中哪些信息会丢失，以及如何进行检查。有关运行时监控，请参阅[运行时安全](./08-runtime-security.md)。

## 1. 流程

```mermaid
flowchart LR
    E[CloudTrail, S3 data events,<br/>Lambda network logs, S3 object scan] --> D[Detector<br/>per Region]
    D --> F[Finding]
    F --> B[EventBridge rule] --> T[SNS, SQS, tickets]
```

- **没有 EventBridge 规则，就没有告警**（Security Hub CSPM 和 S3 导出是单独的路径）。
- 输入项在不同范围内启用：CloudTrail 管理事件[始终开启](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_data-sources.html)，S3 数据事件需要启用 S3 保护，**S3 对象内容扫描需要为每个存储桶配置 [Malware Protection 计划](https://docs.aws.amazon.com/guardduty/latest/ug/gdu-malware-protection-s3.html)**。

## 2. 结果

每项操作以 12 分钟为间隔运行 5 次（测试文件是 [EICAR](https://www.eicar.org/download-anti-malware-testfile/) 标准字符串；记录操作时间、`CreatedAt` 和 SQS 到达时间）。

| 操作 | 调查结果类型（严重性） | 调查结果创建时间，中位数（最小值–最大值） | 告警到达时间 |
|---|---|---|---|
| 上传 EICAR 文件 | `Object:S3/MaliciousFile` (8.0) | 1.1s (0.8–1.5) | 26.2s |
| 禁用 Public Access Block | `Policy:S3/BucketBlockPublicAccessDisabled` (2.0) | 8m58s (7:32–9:28) | 9m6s |
| 禁用服务器访问日志记录 | `Stealth:S3/ServerAccessLoggingDisabled` (2.0) | 8m55s (7:18–9:28) | 9m7s（第 1 轮） |

AWS 表示，[基于日志的检测大约需要 15 分钟](https://aws.amazon.com/blogs/security/get-to-know-amazon-guardduty-runtime-monitoring-for-amazon-ec2/)，且不提供 SLA。以上是一天内的样本。

**最终状态相同，结果却不同。** 对于曾关闭日志记录的存储桶，检测率为 5/5；对于从未启用日志记录的存储桶，检测率为 0/5。在计划创建之前上传的文件，或上传到未配置计划的存储桶中的文件，检测率也为 0/5。调查结果描述的是**操作**：使用 [Security Hub CSPM 的 S3 控制项](https://docs.aws.amazon.com/securityhub/latest/userguide/s3-controls.html)或 AWS Config 检查现有错误配置，并使用[按需扫描](https://docs.aws.amazon.com/guardduty/latest/ug/malware-protection-s3-on-demand.html)检查现有对象。

## 3. 调查结果聚合

当一个角色禁用了 5 个存储桶的日志记录时，只有第一个存储桶触发了新告警；其余存储桶的调查结果都[合并到了现有调查结果中](https://docs.aws.amazon.com/guardduty/latest/ug/finding-aggregation.html)（`Count` 为 5）。有一次更新在[预定时间](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html)到达，但**只列出了最后一个存储桶**。存储桶 2–4 没有出现在任何告警中。不同类型的聚合条件各不相同。

因此，没有告警不代表事情就此结束：应查询 CloudTrail，查找每一次此类调用。

```bash
aws cloudtrail lookup-events --region us-east-2 --start-time 2026-12-27T03:10:00Z \
  --lookup-attributes AttributeKey=EventName,AttributeValue=PutBucketLogging \
  --query 'Events[].CloudTrailEvent' --output json |
jq -r '.[] | fromjson
  | select(.errorCode == null and .requestParameters.BucketLoggingStatus.LoggingEnabled == null)
  | [.eventTime, .requestParameters.bucketName,
     .userIdentity.sessionContext.sessionIssuer.userName // .userIdentity.arn] | @tsv'
```

发布频率可以设为 15 分钟或 1 小时；[Detective 文档](https://docs.aws.amazon.com/detective/latest/userguide/detective-recommendations.html)建议设为 15 分钟（不会影响 GuardDuty 成本；本文未作更改）。

```bash
# not run. In Organizations only the administrator account can change it
aws guardduty update-detector --detector-id <detector-id> --finding-publishing-frequency FIFTEEN_MINUTES
```

## 4. 严重性筛选条件

使用[文档中的示例](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html) `"severity": [{"numeric": [">=", 4]}]` 时，低严重性存储桶配置调查结果不会送达。排除这些调查结果是合理的，但“没有告警”不等于“什么都没发生”。不要按严重性丢弃，而应进行**路由**：高严重性及以上的告警发送到紧急通知渠道，低和中严重性的告警发送到每日汇总渠道。

## 5. 未产生调查结果的操作

新角色执行批量读取和删除、来自 VPC 外部 Lambda 的测试域名查询，以及连接到包含文档保留地址的威胁列表条目，这些操作在 5 次运行中均未产生调查结果。**这并不意味着 GuardDuty 无法检测到这些操作**。异常调查结果会与已学习的行为进行比较（[S3 类型](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_finding-types-s3.html)）；[Lambda 保护](https://docs.aws.amazon.com/guardduty/latest/ug/lambda-protection.html)目前读取流日志；威胁列表[仅适用于可公开路由的地址](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_upload-lists.html)。不要将 EC2 测试流程用于 Lambda。re:Invent 2026 的 [SEC501](https://youtu.be/OJh5UYolGPM) 说明，恶意事件很罕见时，即便检测器准确率很高，也大多会产生误报，因此告警针对的是**事件簇**，而非单个事件。

## 6. 检查你的账户

[`check-gaps.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing)（只读，使用 Python 和 boto3）可查找已禁用的保护、未扫描的存储桶，以及没有告警路由的严重性级别。退出代码为 0/10/30（正常/存在缺口/读取失败）。检测器按区域设置，因此应逐个区域运行；脚本仅读取默认事件总线，不检查接收端。其输出为韩语。

```bash
python3 check-gaps.py --region us-east-2 --bucket <bucket-name>
```

最简告警配置包括一个 SNS 主题、一项通过 `aws:SourceArn` 限制只有该规则才能发布消息的主题策略，以及一个包含 `detail.service.count` 的输入转换器。如果 `count` 增加了，请在 CloudTrail 中查找重复调用。

### 样例调查结果的局限

`create-sample-findings` 只能证明规则与接收端已连接。API 和 EventBridge 标题中都没有 `[SAMPLE]`，因此应检查 `service.additionalInfo.sample`。重复的样例会同时到达，因此**无法复现更新延迟**，也无法复现扫描覆盖范围或检测时间。

## 建议的操作顺序

1. 检查每个已使用区域中是否存在检测器和告警方面的缺口。
2. 在上传存储桶上启用 Malware Protection 计划，[确认状态为 `ACTIVE`](https://docs.aws.amazon.com/guardduty/latest/ug/how-malware-protection-for-s3-gdu-works.html)，然后进行测试（[成本](https://aws.amazon.com/guardduty/pricing/)）。
3. 决定发布频率。
4. 使用 Security Hub CSPM 或 Config 查找现有错误配置。
5. 对于组织特定的禁止操作，请查看[自定义检测规则](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html)（未测试）。

## 局限

共测试 11 项操作，每项 5 次（Lambda 的重复运行并非彼此独立），覆盖一个区域，等待时间至少为 180 分钟。更新到达时间和重复样例告警各只观察了一次。未验证会触发异常调查结果的条件、包含公共地址的威胁列表，以及[预览功能](https://docs.aws.amazon.com/guardduty/latest/ug/what-is-guardduty.html)（Investigation）。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/guardduty-detection-gaps/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing)
- [IND3350 Visa 专题演讲](https://youtu.be/U-u1nGpLzyY) · [测验](../quizzes/security/28-guardduty-detection-alerting-quiz.md)
