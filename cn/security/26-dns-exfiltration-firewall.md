# 通过 DNS 查询阻止和检测数据外泄

> **re:Invent 2026 系列 · 第 13 部分**\
> **测试环境**：首尔区域、Route 53 Resolver DNS Firewall（包括 Advanced）、Resolver 查询日志\
> **测量日期**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

即使服务器已被移除互联网访问权限，发往 VPC 默认 DNS（[Route 53 VPC Resolver](https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html)）的查询也不会受到安全组或网络 ACL 的过滤。放在查询名称前导标签中的数据会到达该域名的权威服务器（DNS 隧道）。本文介绍如何使用 [DNS Firewall](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-overview.html) 阻止和监控这条路径，以及它的局限性。本文不讨论规避条件。

## 1. 仍然畅通的路径

在一台唯一出站规则为 VPC 内 443 端口的服务器上，`https://example.com` 和 `dig @1.1.1.1` 均超时，但通过 VPC 默认 DNS 发起的查询仍能得到响应；而一个刚刚编造出来的名称所收到的 `NXDOMAIN`，**已经传到了域名所有者的 DNS 服务器**。

| 路径 | 允许所有出站流量 | 仅允许 VPC 内部 443 |
|---|---|---|
| VPC 默认 DNS | 正常 | **正常** |
| Web（443） | 正常 | 已阻止 |
| 直接访问外部解析器（53） | 正常 | 已阻止 |
| DoH（443） | 正常 | 已阻止 |

## 2. 四层防护

```mermaid
flowchart LR
    A[1 restrict egress<br/>external DNS and DoH] --> B[2 domain allow list]
    B --> C[3 Advanced detection]
    C --> D[4 query log analysis]
```

### 1. 关闭其他路径

DNS Firewall 只能看到发往 VPC 默认 DNS 的查询。不要在安全组中允许 53 端口；DoH 使用 443 端口，因此应缩小目标范围，或使用 [Network Firewall](./27-sni-egress-control.md) 进行过滤。

### 2. 允许列表

拒绝列表只能阻止其中列出的内容。允许列表会阻止所有不熟悉的域名，但**允许域名下的名称仍会通过**，因此列表条目应尽可能具体。

```text
wide:    *.partner.example      # you do not know who receives lookups under it
narrow:  api.partner.example    # only names actually used
```

- 列表规则也会应用于私有托管区名称，因此应加入内部名称和 AWS 端点，例如 SSM、STS 和 S3。
- 默认情况下会检查 CNAME 目标，因此[这些目标也需要列入列表](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-settings.html)。
- 如果不知道自己的域名，[Automated Allowlists](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-automated-allowlists.html)（[2026 年 11 月](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-dns-firewall-auto-allowlists/)）可以生成候选项（按 Advanced 价格收费，未测试）。

### 3. Advanced 检测与规则顺序

Advanced 隧道和 DGA 检测均有置信度级别。对于作者构造的查询，测试结果如下（运行 3 次；**不代表真实攻击检测率**，且结果会随查询组合而变化）：

| 隧道规则 | 携带数据的名称形态（1,080） | 良性名称（300 个较长的随机名称 + 380 个真实服务名称） |
|---|---|---|
| HIGH | 检测到 30% | 0 个误报 |
| LOW | 检测到 61% | 300 个较长的随机名称中有 40%，380 个真实服务名称中有 1 个 |

检测不能取代允许列表。DGA 和隧道规则不能互相替代，因此如有需要，应同时启用二者。

DNS Firewall 按优先级数字从小到大进行评估，并且**在首次匹配时停止**。`ALERT` 不是“发出警告后继续”，而是[**发出警告并放行**](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-actions.html)。在阻止规则之前添加 `ALERT` 会使阻止规则失效。以下是根据文档说明提出的顺序（未测试完整配置）：

```text
10  BLOCK  tunneling HIGH      # also evaluates exfiltration shapes under allowed domains
20  ALLOW  allowed domains
30  BLOCK  *
```

先从告警开始。先准备[查询日志记录](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-query-logs.html)或 [EventBridge](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-firewall-eventbridge-integration.html)，检查现有优先级，然后再将规则组关联到其后。

```bash
aws route53resolver list-firewall-rule-group-associations --vpc-id "$VPC_ID"
G=$(aws route53resolver create-firewall-rule-group --name dns-tunnel-alert \
  --query FirewallRuleGroup.Id --output text)
aws route53resolver create-firewall-rule --firewall-rule-group-id "$G" \
  --name tunnel-low --priority 10 --action ALERT \
  --dns-threat-protection DNS_TUNNELING --confidence-threshold LOW
aws route53resolver associate-firewall-rule-group --firewall-rule-group-id "$G" \
  --vpc-id "$VPC_ID" --priority 9000 --name dns-tunnel-alert
```

- 告警事件**不包含置信度级别**；应使用不同的规则组分别统计各级别（每个规则组均按 Advanced 价格收费）。
- 已被前面的 `ALLOW` 或 `BLOCK *` 匹配的查询永远不会到达后续的 `ALERT`，因此**0 条告警并不代表安全**。
- 使用私有托管区名称测试隧道检测时不会检测到任何内容，看起来会像是“失效了”（测量中 180 个名称均未检测到，原因尚未确认）。请使用自己拥有的公有域名进行验证。
- 默认情况下，如果防火墙发生故障，查询会被阻止（故障关闭）；可在 [VPC 设置](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html)中配置此行为。

### 4. 搜索查询日志

检测遗漏的内容仍会记录在日志中。CloudWatch Logs Insights：

```text
filter ispresent(srcids.instance)
| parse query_name /(?<parent>[^.]+\.[^.]+)\.$/
| stats count_distinct(query_name) as names, count(*) as lookups by srcids.instance, parent
| sort names desc
| limit 20
```

此查询统计的是一台服务器在一个域名下查询过的**不同名称数**。排名只是检查顺序，并非嫌疑对象列表；像 `amazonaws.com` 这样包含大量名称的域名也会排在前面。对于 `co.kr` 这类域名，请扩展正则表达式。

## 3. 清理

将包含 Advanced 规则的规则组关联到 VPC，每小时费用为 **0.16 美元**。取消关联（`disassociate-firewall-rule-group`），等待操作完成，然后删除规则和规则组。请参阅源代码中的[脚本](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall)。

## 成本与限制

- 列表规则的费用为每百万次查询 0.60 美元，自定义列表的费用为每个域名每月 0.0005 美元（[定价](https://aws.amazon.com/route53/pricing/)，已于 2026 年 12 月 26 日核查）。查询日志存储费用另计。
- 未验证：真实恶意域名、双向隧道、长时间运行的查询、其他区域，以及包含 `BLOCK *` 的完整配置。条件文件未公开，因此读者无法复现这些百分比。
- 直接使用 IP 地址的连接会绕过 DNS，因此在这里不可见。

## 参考资料

- [源文章（韩语）](https://blog.atomai.click/dns-exfiltration-firewall/) · [汇总数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall)
- [Advanced 防护](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-protections.html) · [AWS 关于出站流量控制的博客](https://aws.amazon.com/blogs/security/prevent-data-exfiltration-aws-egress-controls-for-cloud-workloads/)
- [测验](../quizzes/security/26-dns-exfiltration-firewall-quiz.md)
