# 使用 CVSS、EPSS 和 KEV 确定漏洞修补优先级

> **re:Invent 2026 系列 · 第 10 篇**\
> **数据**：CISA KEV 发布于 2026年12月23日，18 份每月 1 日发布的 EPSS 文件（2025年7月至2026年12月），NVD 镜像\
> **收集日期**：2026年12月26日\
> **最后更新**：2026年12月28日

本文基于 18 个月的公开数据，评估仅按严重性排序（主要依据 CVSS）会遗漏哪些问题，然后给出重新排序的步骤。未使用任何 AWS 资源。

## 1. 各数据源回答的问题

| 数据源 | 问题 | 形式 |
|---|---|---|
| [CVSS](https://www.first.org/cvss/v4-0/specification-document) | 漏洞被利用时有多严重 | 0–10（9.0+ 为严重，7.0 为高危，4.0 为中危） |
| [EPSS](https://www.first.org/epss/) | 未来 30 天内观察到利用活动的概率 | 0–100%，每日更新 |
| [KEV](https://www.cisa.gov/known-exploited-vulnerabilities) | 是否确认存在漏洞利用 | 是否由 CISA 列出 |

CVSS 用户指南指出，[不应仅依据基础分数判断风险](https://www.first.org/cvss/v4-0/user-guide)。分数按 CVE 计算，因此也无法说明**一个漏洞是否会与同一服务器上的另一个漏洞形成攻击链**。在 2025 年 7 月的 SharePoint 攻击中，CISA 将两个漏洞（按 Microsoft 的评分，这两个漏洞都低于 9.0）描述为[被组合利用](https://www.cisa.gov/news-events/alerts/2025/07/20/update-microsoft-releases-guidance-exploitation-sharepoint-vulnerabilities)；直到列入 KEV 的当天（7 月 22 日），它们的 [EPSS 仍低于 1%](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)。

## 2. 评分方法

为避免“优先修复 KEV，因此能很好地命中 KEV”这种循环论证，将时间划分开来。

```mermaid
flowchart LR
    A[CVSS and EPSS<br/>as of the 1st] --> B[drop existing KEV]
    B --> C[take top k by CVSS<br/>or by EPSS]
    C --> D[score against CVEs added<br/>to KEV before the next 1st]
```

- 共 18 轮，每轮对 280,000 至 410,000 个 CVE 排名。`k` 是当天严重级别（Critical）CVE 的数量（约占全部 CVE 的 14%）。评分目标是新增的 494 条 KEV 中，在排名当天已发布的 243 条；随机选择预计能命中 34 条。
- 分数取自**当天的数据**。NVD [会优先分析 KEV 条目](https://www.nist.gov/news-events/news/2026/04/nist-updates-nvd-operations-address-record-cve-growth)，因此当前分数包含事后信息。
- 在查看结果之前，已将规则[固定在文件中](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)。同分时按随机选择的期望值计入（2025 年 7 月 1 日有 25,490 个 CVE 的评分为 9.8）。

## 3. 结果

- **1,867 条 KEV 中有 214 条**（11.5%）的评分低于 7.0，而所有 CVE 中这一比例为 47.3%。CVSS 并非毫无用处，但把所有低于 7 分的漏洞都往后排，会漏掉约九分之一已被利用的漏洞。
- 在 243 个评分目标中，“仅处理严重级别（Critical）”命中了 112 条，**漏掉了 131 条**（99 条高危、30 条低于 7 分、2 条无评分）。

| 条件（CVSS 与 EPSS，提前命中数） | 结果 | 结论 |
|---|---|---|
| 18 个月，按严重级别（Critical）数量设定预算 | 112 vs 101 | 无法断言存在差异（McNemar p=0.33） |
| 最近 6 个月（EPSS v5），按严重级别（Critical）数量设定预算 | 52 vs 29 | CVSS 领先（p=0.0008） |
| 前 12 个月（EPSS v4），取前 10% | 36 vs 65 | EPSS 领先 |

在较小的预算（1–5%）下，EPSS 在整个时期内命中更多，但在最近的模型时期内未能证实这一点。按严重级别（Critical）数量设定预算时，只有 54 条是两者都命中的，因此只依赖其中一种，会漏掉另一种命中的 47–58 条。

**比排序更大的差距**：新加入 KEV 的 494 个 CVE 中，**251 个（51%）在排序当天尚未发布**。29% 在发布后 1 天内列入，44% 在 7 天内列入，59% 在 30 天内列入；中位数为 12 天（在查看结果后计算）。无论排序方式如何，每月更新一次都太迟了。

## 4. 建议的处理顺序

以下内容是根据测量结果和官方指导得出的**作者判断**。

1. **优先处理 KEV 条目**，即使其评分较低（[FIRST 也建议无论 EPSS 如何都优先处理](https://www.first.org/epss/using-epss)）。例外情况：若一个非 KEV 漏洞暴露在互联网中、可自动化利用，且利用后可获得完全控制权，则应排在内部服务器上、截止期限为 14 天的 KEV 条目前面。
2. 在这些条目中，**优先处理暴露在互联网中的服务器**。
3. 对其余条目，**交替采用** CVSS 排序和 EPSS 排序。额外计算在按严重级别（Critical）数量设定的预算下命中了 115 条，不低于单一数据源命中的 112 条（在 1% 的预算下，单独使用 EPSS 更好：38 vs 34）。
4. 对暴露在互联网中的服务器，在同一次镜像替换或重启时修复中危项目（效果未测量）。
5. **每天重新检查**是否有新的 KEV 条目。如果暂时无法修补，请先阻止访问或禁用相关功能。

关于截止期限，CISA 的 [BOD 26-04](https://www.cisa.gov/news-events/directives/bod-26-04-prioritizing-security-updates-based-risk)（对美国联邦机构具有约束力）可作为实用的起点。它要求考虑暴露情况、KEV 状态、是否可自动化利用以及是否能获得完全控制权。

| 位置 | 在 KEV 中 | 不在 KEV 中 |
|---|---|---|
| 暴露在互联网中 | 3 天（若不可自动化利用且影响有限，则为 14 天） | 若可自动化利用且影响为完全控制，则为 3 天；满足其中一项则为 14 天；两者都不满足则为 60 天 |
| 内部 | 若可自动化利用且影响为完全控制，则为 3 天，否则为 14 天 | 若可自动化利用，则为 60 天，否则在下次系统升级时处理 |

## 5. 应用于你的列表

[`patch_order.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order) 可在 Python 3.9+ 上运行，无需额外安装包。运行前请先阅读。

```bash
curl -fsSLO https://blog.atomai.click/assets/data/patch-order/scripts/patch_order.py
python3 patch_order.py cves.txt              # one CVE per line
python3 patch_order.py inspector-report.csv  # Amazon Inspector CSV report
```

脚本会输出韩文表头。行内容如下所示（排名、分组、CVE、KEV 日期、EPSS、CVSS）：

```text
1     KEV   CVE-2025-4123    2026-12-16    98.81%   6.1
...
6     다음  CVE-2023-38545   -             78.32%   9.8
```

`다음` 的意思是“下一个”，指非 KEV 分组。

- 它会下载完整的 KEV 和 EPSS 文件，并在本地进行匹配，而不是逐个 CVE 查询，因此**你的漏洞列表不会离开这台机器**。
- 如果无法获取数据，脚本会报告“未知”（`확인 불가`），而不是“未列出”，并以退出代码 2 结束。没有 CVE 的项目（例如 `GHSA-`）只会计数。
- 脚本无法获知服务器的暴露情况，因此第 2 步需由你自行处理。Inspector 输入仅使用根据有文档说明的 [CSV 报告](https://docs.aws.amazon.com/inspector/latest/user/findings-managing-exporting-reports.html)列名构建的示例文件进行了测试。

交替排序会将两个已排序列表合并，并跳过已选取的 CVE；同分时依次按另一个分数和 CVE ID 排序，因此输出可复现。

## 6. 指标

与其统计发现项数量，不如测量从**开始**（列入 KEV 的时间，或若已列入则为首次检测时间）到**结束**（重新扫描确认问题已消失）的时长，并报告**仍未解决时间最长的项目**，而不是平均值。部署补丁并不代表问题已结束：旧内核可能仍在运行。

## 局限

- 这些数据无法测量漏洞形成攻击链的频率；它们只能说明低严重性漏洞也会被利用。
- KEV 只涵盖部分已知利用活动，而且可能滞后。EPSS [根据利用情况的观察数据进行学习](https://www.first.org/epss/how-it-works)，并预测更广义的活动，因此这不是对 EPSS 的评估。
- McNemar 检验假设 CVE 相互独立，因此 p 值可能被低估。同分密集区间则使用按月自助法的 95% 区间进行评估。
- 尚未验证单个组织的漏洞列表是否会呈现相同比例。使用 NVD 数据并不代表 NVD 为此背书；EPSS 数据来自 [FIRST](https://www.first.org/epss)。

## 参考资料

- [原文（韩文）](https://blog.atomai.click/patch-order/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)
- [CISA/FBI Ivanti CSA 公告](https://www.cisa.gov/news-events/cybersecurity-advisories/aa25-022a) · [EPSS 下载](https://www.first.org/epss/data) · [NVD](https://nvd.nist.gov/)
- [测验](../quizzes/security/25-patch-prioritization-quiz.md)
