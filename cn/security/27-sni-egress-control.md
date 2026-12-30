# 使用 Route 53 解析 IP 验证阻止网络防火墙中的 SNI 欺骗

> **re:Invent 2026 系列 · 第 14 篇**\
> **测试环境**：首尔区域、AWS Network Firewall（严格顺序、Classic 策略）、AWS CLI 2.44.8、`jq`、Amazon Linux 2023 (arm64)\
> **测量日期**：2026 年 12 月 27 日\
> **最后更新**：2026 年 12 月 28 日

基于域名的出站防火墙通常会检查 TLS ClientHello 中的 SNI。SNI 由客户端填写，因此**它与目标 IP 并不绑定**。本文介绍如何通过[Route 53 解析 IP 验证](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html)（[2026 年 10 月](https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/)）缩小这一差距、合法连接何时会中断，以及还有哪些风险未被封堵。

## 1. 两个检查点

VPC Resolver 返回的 IP 会被记录，防火墙会将目标 IP 与这些记录进行比较。

```mermaid
flowchart TB
    D[DNS lookup] -->|record answered IPs| R[(lookup records)]
    S[SYN] --> P{policy check<br/>was this IP ever resolved}
    P --> H[ClientHello] --> Q{rule condition<br/>SNI, and IP resolved<br/>for that name}
    R -.-> P
    R -.-> Q
```

| 设置 | 问题 |
|---|---|
| 策略 `Route53ResolvedIPValidation` | 是否在**任意名称**下解析过？ |
| 规则 `aws_route_53_resolved_domain` | 是否在**此名称**下解析过？（需要策略设置） |

```json
"Route53ResolvedIPValidation": {
  "Action": "REJECT",
  "DNSFirewallRuleGroupId": "<rule-group-id>",
  "DNSExpiryExceptionPolicy": "CONTINUE"
}
```

```text
pass tls $HOME_NET any -> any 443 (tls.sni; content:"example.com"; nocase; startswith; endswith; aws_route_53_resolved_domain:"example.com"; flow:to_server,established; sid:20;)
```

域名列表规则组使用 `"TargetTypes": ["TLS_SNI", "AWS_ROUTE_53_RESOLVED_DOMAIN"]`。DNS Firewall 规则组仅用于提供查询记录的通道：它可以为空，但必须与 VPC 关联。

## 2. 结果

将 SNI 设为允许的域名，同时连接到另一台服务器（60 次尝试）。

| 设置 | 通过次数 |
|---|---|
| 仅 SNI | 60/60 |
| SNI + 策略检查，目标名称从未解析过 | 0/30 |
| SNI + 策略检查，先解析一次目标的真实名称 | **30/30** |
| SNI + 规则中的名称条件 | 0/60 |

单独使用策略检查只能防范**硬编码 IP 连接**；名称条件规则才能阻止 SNI 欺骗。仅使用 IP 条件而不检查 SNI，会让共享同一 IP 的其他名称也通过（例如 CDN）。与规则组关联的每个 VPC 都会[共享](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html)查询记录。告警日志中的 `route53_resolved_ip: true` 表示“曾在某个名称下解析过”，而不是“合法”。设置为 `REJECT` 后，即使连接不是 TLS，目标 IP 从未被查询过也会被拒绝；即使有放行规则，发往 `8.8.8.8` 的 UDP 53 查询仍会被阻止。

## 3. 会中断的合法连接

| 情况 | 结果 | 解决方法 |
|---|---|---|
| 启用前已解析过 IP | 15/15 被阻止 | 先启用 `ALERT` 以建立记录 |
| 来自其他解析器的 S3 IP（`8.8.8.8`） | 24/50 被阻止（间歇性） | 使用 VPC 默认 DNS |
| 服务器所在 AZ 与防火墙不同 | 20/20 被阻止 | 每个 AZ 部署一个防火墙端点（记录按 AZ 区分） |
| 规则只列出了 CNAME 目标 | 10/10 被阻止 | 列出**程序实际查询的名称** |

这些条件是为触发故障而特意选择的，并不代表生产环境中的误报率。对于 S3 等 IP 会轮换的服务，在查询后立即连接，以及在 `CONTINUE` 下超过 TTL 后继续复用 IP 3 小时，都没有被阻止（原因尚未确定）。

## 4. 仍未封堵的情况

- **允许域名下的其他租户**：通过允许的 S3 端点请求他人的存储桶时，请求仍会到达 S3。应使用基于存储桶/账户的控制措施，例如 [S3 VPC 端点策略](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html)。
- **ECH（加密客户端问候）**：明文 SNI 是提供商的外层名称，因此允许该名称会隐藏后续访问的站点。不要将外层名称加入允许列表；应在受管服务器和浏览器上禁用 ECH。
- 阻止外部 DNS 和 DoH 出站流量，并配合使用 [DNS 允许列表](./26-dns-exfiltration-firewall.md)。

## 5. 推出

请使用当前版本的 AWS CLI。较旧版本（2.35.11）不识别此设置，而 `update-firewall-policy` 会覆盖整个策略，可能将此设置一并清除。还要检查 IaC 工具是否支持该设置。

1. **预检查**：检查 FLOW 和 ALERT 日志、策略和规则组是否共享（`NumberOfAssociations`），以及所有进行解析的 VPC。首次启用或禁用时，[引擎可能会重启](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-policy-setting.html)；现有流量遵循 [`StreamExceptionPolicy`](https://docs.aws.amazon.com/network-firewall/latest/developerguide/stream-exception-policy.html)（API 默认值为 `DROP`），因此应安排维护窗口。严格顺序需要设置默认丢弃和告警操作。
2. 将一个空的 DNS Firewall 规则组与 VPC 关联（如果 DNS Firewall 未返回响应，[默认会阻止查询](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html)）。
3. 将策略设为 `ALERT` 并[观察约 24 小时](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-recommendations.html)。

```bash
# destinations never resolved = sources to fix
find fwlogs -path '*flow*' -name '*.gz' -exec zcat {} + \
  | jq -r '.event | select(.netflow.route53_resolved_ip == false)
      | [.src_ip, .dest_ip, .dest_port, .proto] | @tsv' | sort | uniq -c | sort -rn
```

4. 先确认 CloudWatch 中的 `DnsAzUnavailableFlows` 为 0：在不受支持的 AZ 中，即使策略处于 `ALERT` 状态，名称规则仍会丢弃流量。然后在规则中添加名称条件。**即使策略处于 `ALERT` 状态，规则也会立即阻止流量。**
5. 将策略切换为 `REJECT`，并使用真实连接进行验证；更改后的几秒内，旧行为和新行为可能会同时出现。
6. 如需回滚，**先移除规则中的名称条件**，再移除该设置。

`BypassDestinationValidationIPRanges`（要跳过检查的目标）和 `SourceIPRanges`（要检查的来源）的含义相反，而 `SourceIPRanges: []` [表示不检查任何内容](https://docs.aws.amazon.com/network-firewall/latest/APIReference/API_Route53ResolvedIPValidation.html)（只验证了该设置能够被保存）。如果未指定 `SourceIPRanges`，只会验证防火墙所在 VPC 及已附加 VPC 的 CIDR，因此集中式 Transit Gateway 防火墙必须列出所有客户端范围以及自身的范围。请对 `DnsUnresolvedFlows` 设置告警。被策略检查在 SYN 阶段阻止的连接不会留下告警日志，而流日志的出现延迟超过了 10 分钟。只读脚本 [`check-egress.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress) 可查找仅信任名称的规则。

## 6. 运营示例

在 re:Invent 2026 的 [SEC364](https://youtu.be/N22qT-aULaE) 演讲中，Coupang 介绍了如何通过 Transit Gateway 将多个账户的出站流量汇集到一个检查 VPC，采用默认拒绝并允许特定域名，将 `alert` 与 `pass` 配合使用，以及通过 PR 和 CI/CD 自动处理允许请求。文档指出，集中式架构需要将[防火墙附加到 Transit Gateway](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html)，以传递 AZ 信息（未测试；这并非对其架构的复现）。

## 成本与限制

此功能不额外收费。在首尔区域，防火墙费用为每个端点每小时 0.395 美元，每 GB 0.065 美元（[定价](https://aws.amazon.com/network-firewall/pricing/)，核对日期：2026 年 12 月 27 日）。记录过期行为、DoH、集中式架构、IPv6/QUIC、Next Generation 策略以及生产环境中的误报率均未验证。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/sni-spoofing-egress/) · [原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress)
- [AWS 安全博客](https://aws.amazon.com/blogs/security/introducing-route-53-resolved-ip-validation-for-aws-network-firewall/) · [故障排查](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-troubleshooting.html) · [SNI，RFC 6066](https://www.rfc-editor.org/rfc/rfc6066#section-3)
- [阻止 DNS 数据外传](./26-dns-exfiltration-firewall.md) · [测验](../quizzes/security/27-sni-egress-control-quiz.md)
