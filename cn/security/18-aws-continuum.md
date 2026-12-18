# AWS Continuum：面向 EKS 团队的经验证暴露面管理

> **评审依据**：AWS Continuum 用户指南、AWS Continuum API 和 AWS CLI 参考、AWS Security Agent 用户指南、AWS Continuum 产品、常见问题和定价页面、AWS News Blog 上关于代码漏洞的发布博文，以及 2026 年 6 月 17 日至 12 月 1 日的 AWS What's New 博文。未采用媒体报道。
> **最后更新**：2026年12月15日
> **实验边界**：仅为桌面演练。本章不会创建 Continuum 环境、采集器、集成、渗透测试、IAM 角色、EKS 访问条目、负载均衡器或安全组，也不会向任何系统发送流量。下文引用的命令和清单仅供阅读。
> **验证状态**：已于 2026年12月15日完整阅读“参考资料”中列出的页面，或阅读其中引用的章节（CI/CD 管道指南和 EKS 接入页面等较长页面仅阅读了部分内容）；并已通过 AWS 区域服务 API 目录检查区域可用性（Continuum 代码 API 列在 `us-east-1`；AWS Security Agent API（包括 `ResumePentestJob`）列在 `ap-northeast-2`）。**未验证**：代码漏洞功能是否存在 Enforce 模式的配置项（API 参考中没有，见[第 1 节](#what-is-continuum)）；采集器能否为代码漏洞功能尚未提供服务的区域中的工作负载提供 AWS 上下文；Continuum for agents 如何发现 EKS 上的代理；运行时容器镜像和 OpenAI Daybreak 集成所在的区域；每次软件包评估会消耗多少推理单位。未部署或测量任何内容。

AWS Continuum 是一项安全服务，可发现、确定优先级、验证并修复暴露面。它不会取代你已在运行的检测器，而是接收这些检测器的发现结果以及自身的扫描结果，检查哪些问题在你的环境中可被利用，根据业务影响对它们排序，并提出修复方案。本章将说明该服务的模式，记录截至 2026年12月15日普遍可用的功能及其提供区域，并介绍与 EKS 平台相关的部分如何融入本课程的其他内容：[镜像安全](./07-image-security.md)、[运行时安全](./08-runtime-security.md)、[纵深防御与事件响应](./13-defense-in-depth-incident-response.md)以及[工作负载身份](./17-eks-workload-identity-migration.md)。

## 1. Continuum 是什么，以及它如何组织 {#what-is-continuum}

AWS 于[2026年6月17日](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/)宣布推出 Continuum，当时代码漏洞功能处于受限预览阶段。在同一公告中，AWS Security Agent 渗透测试和代码扫描更名为 Continuum 渗透测试和 Continuum 代码扫描（预览版），威胁建模也开始进入预览阶段。[用户指南](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html)目前介绍了三项有文档说明的功能（代码漏洞、预览版的软件供应链和渗透测试）；[产品页面](https://aws.amazon.com/continuum/)还加入了代理、威胁和 Web 应用，这些功能都处于预览阶段。

对于代码漏洞功能，[API 和 CLI 参考](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html)定义了六种资源：

| 术语 | 在 Continuum 中的含义 | 本课程中最接近的概念 |
| --- | --- | --- |
| Environment（环境） | 分析单元：你选择的代码源、用于控制扫描和补丁创建的运行策略，以及 Continuum 的工作状态 | 有明确范围的应用边界，例如一个命名空间加上其代码仓库 |
| Integration（集成） | 与源代码提供方的连接。用户指南列出了 GitHub、GitLab 和 Amazon S3 | 用于读取代码仓库的凭证 |
| Collector（采集器） | 在你的账户中注册 AWS Config，并将基础设施状态转发给关联的环境 | 清单数据源，可与 Security Hub 读取的数据相比较 |
| Scan（扫描） | 构建所选源并对其进行分析 | CI 安全扫描 |
| Finding（发现项） | 报告的一项漏洞，Continuum 会验证其是否可利用 | 扫描器结果 |
| Issue（问题） | 已确认的发现项，升级为包含严重性、验证证据和补丁的工作项 | 附有证明材料的问题单 |

渗透测试使用自己的资源。在 AWS Security Agent 控制台中，测试属于一个代理空间；在 Continuum 控制台中，测试属于一个环境。两个控制台各自保留数据，因此[应在同一个控制台中管理同一应用的测试](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)。

“模式”一词出现在四个互不相关的地方。编写操作手册时，请将它们区分开来：

| 所在位置 | 模式 | 源文档中的说明 |
| --- | --- | --- |
| 代码漏洞 | Learn，然后是 Enforce | [2026年10月22日公告](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)称，Continuum 初始处于 Learn 模式，提出修复方案供你批准；当你信任其准确性后，可切换到 Enforce 模式。同日发布的[发布博文](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)称，每项修复都需要人工批准，并表示选择自主操作的功能将在“未来”推出。[`update-environment` 参考](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html)提供 `patchCreationPolicy`（`ENABLED` 或 `DISABLED`）、`focusMode`、`issueBudget` 和网络允许列表，但没有 Enforce 设置。应将 Enforce 视为已公告的功能，而非可配置项 |
| Threats（受限预览） | 针对每种响应类型分别设置 learn mode 和 enforce mode | 每种响应类型初始都处于 learn mode，每项操作都需要人工批准（[2026年12月1日公告](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)） |
| Software supply chain（预览版） | 针对每条规则设置 `AUDIT` 或 `ENFORCE` | `AUDIT` 会报告哪些操作本会被阻止，但不会实际阻止。恶意软件包基线始终以 `ENFORCE` 模式运行（[概念](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)） |
| GuardDuty Runtime Monitoring 的可选威胁检测规则（Custom Detection Rules；不属于 Continuum） | Dry run 或 live | 详见[第 13 章](./13-defense-in-depth-incident-response.md#detection-evidence) |

## 2. 功能状态和区域 {#capability-status}

截至 2026年12月15日的状态。“未列出”表示公告或用户指南列出了提供区域，但其中没有亚太地区（首尔）。

| 功能 | 状态和日期 | 区域 | 亚太地区（首尔） |
| --- | --- | --- | --- |
| 按需渗透测试（原 AWS Security Agent） | 已正式发布。2026年9月30日新增六个区域（[公告](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/)）。2026年12月1日推出新的 Continuum 控制台体验（[公告](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/)） | 通过 AWS Security Agent 控制台和 API 提供，覆盖 15 个区域（[列表](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)）。Continuum 控制台体验：美国东部（弗吉尼亚北部）和美国西部（俄勒冈） | **可用**，但仅限 AWS Security Agent 控制台和 API |
| 来自 CI/CD 的持续渗透测试 | 2026年10月5日进入公开预览（[公告](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/)）；2026年12月1日正式发布 | 15 个渗透测试区域 | **可用**，但仅限 AWS Security Agent 控制台。[对比页面](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)将其列为 Continuum 控制台中不可用 |
| 威胁建模（STRIDE） | 2026年6月17日进入预览阶段；2026年12月1日正式发布 | 15 个渗透测试区域 | **可用**，通过 AWS Security Agent 控制台和 API 提供 |
| 暂停和恢复测试运行 | 2026年11月19日（[公告](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/)） | 所有渗透测试区域 | **可用**，通过 AWS Security Agent Web 应用以及 `StopPentestJob` 和 `ResumePentestJob` API 提供；Continuum 控制台中不可用。用户指南区分了可以恢复的 **Pause run** 和无法恢复的 **Stop run** |
| 运行前估算任务小时数 | 2026年11月20日（[公告](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/)） | 所有渗透测试区域 | **可用**，但仅限 AWS Security Agent 控制台 |
| 代码漏洞 | 2026年6月17日进入受限预览阶段；2026年10月22日[正式发布](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) | 根据[发布博文](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)，提供于美国东部（弗吉尼亚北部）和美国西部（俄勒冈） | **不可用**（Continuum 代码 API 未列在 `ap-northeast-2`） |
| 代码扫描（原 AWS Security Agent 代码扫描） | 2026年6月17日进入预览阶段 | 对比页面将代码审查列为 AWS Security Agent 控制台中的预览功能，并列为 Continuum 控制台中不可用 | 公告未说明；AWS Security Agent 代码审查 API 列在 `ap-northeast-2` |
| 通过 OpenAI Daybreak 提供的代码漏洞功能 | 2026年12月1日（[公告](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/)） | 公告指向 AWS 区域表 | 未说明 |
| 软件供应链：软件包阻止 | 2026年12月1日进入公开预览阶段（[公告](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/)） | 美国东部（弗吉尼亚北部）、美国西部（俄勒冈）、欧洲（法兰克福） | 未列出 |
| 软件供应链：安全设计运行时容器镜像 | 2026年12月1日进入受限预览阶段 | 公告未说明 | 未说明 |
| Agents（代理） | 2026年12月1日进入受限预览阶段（[公告](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)） | 美国东部（弗吉尼亚北部）、美国西部（俄勒冈）、欧洲（法兰克福）、欧洲（爱尔兰） | 未列出 |
| Threats（威胁） | 2026年12月1日进入受限预览阶段（[公告](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)） | 美国东部（弗吉尼亚北部）、美国西部（俄勒冈）、欧洲（法兰克福） | 未列出 |
| Web app（Web 应用） | 2026年12月1日进入受限预览阶段（[公告](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/)） | 美国东部（弗吉尼亚北部）、美国西部（俄勒冈）、欧洲（法兰克福）、欧洲（爱尔兰） | 未列出 |

9 月 30 日的博文对新增区域的命名不一致（例如，一段中称“美国东部（哥伦布）”，下一段却称“美国东部（俄亥俄）”）。请以 [AWS Security Agent 弹性页面](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)中的区域列表为准，该列表包含 `ap-northeast-2`。

受限预览意味着你需要通过 [Continuum 预览页面](https://pages.awscloud.com/continuum-Preview.html)申请访问权限，由 AWS 决定是否批准。不要将生产控制规划建立在受限预览功能之上。

截至 2026年12月15日，[定价页面](https://aws.amazon.com/continuum/pricing/)所示价格（美元）：渗透测试按每任务小时 50 美元收费，按秒计量；持续测试和威胁建模也适用相同费率。并行任务的任务小时数会累加，因此通常高于实际经过的时间。代码漏洞功能按受保护代码行数收取月度上下文费用（前 1000 万行每百万行 200 美元），另加每个 Continuum 推理单位 10 美元的推理费用。供应链阻止按每次软件包评估收费，使用相同的推理单位计量。页面还列出：新渗透测试客户可享受 2 个月免费试用（每个试用月最多 400 个任务小时）；供应链功能则提供每个账户 30 天的免费试用。制定预算前请查看页面。

## 3. Continuum 与 EKS 平台的连接点 {#eks-integration}

### 3.1 AWS 上下文：采集器和只读 EKS 连接

Continuum 会根据攻击者可能从某项发现到达的目标来确定其优先级，因此需要了解你的基础设施。你可以在代码运行所在的账户和区域启用一个[采集器](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html)（[配额](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html)为每个账户、每个区域一个采集器）。它会收集 AWS Config 资源，包括 EKS 集群、Fargate profile 和节点组、IAM 角色和 OIDC 提供方、Elastic Load Balancing 侦听器和目标组、CloudFront 分配、AWS WAF Web ACL 以及 GuardDuty 检测器。它还会收集 Lambda 数据、EKS Kubernetes 对象和 ECR 容器镜像。只有在你关联采集器，并传入一个信任 `continuum.amazonaws.com` 且通过 `aws:SourceAccount` 和 `aws:SourceArn` 条件加以限制的客户管理角色之后，环境才会使用这些清单数据。跨账户采集还需要在采集器的资源策略中授予权限。

用户指南对可达性结果的含义作了谨慎说明：Continuum 会依据安全组、路由和负载均衡器配置进行分析，并且“不会执行形式化的网络可达性证明”。请将其视为确定优先级的信号。若要证明某条路径是否暴露，请保留[第 13 章](./13-defense-in-depth-incident-response.md#traffic-inventory)中的测试。

若要查看集群内部情况，请[连接 EKS 集群](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html)。其设计符合[第 02 章](./02-kubernetes-auth-authz.md)介绍的最小权限模式：

| 要素 | 内容 | 检查事项 |
| --- | --- | --- |
| Reader IAM 角色 | `ContinuumKubernetesReader-<collector-id>`，由控制台创建，仅配置信任，不附加权限策略 | 每个账户一个。删除该角色即可撤销访问权限 |
| EKS 访问条目 | 将该角色映射到 Kubernetes 组 `continuum:readers`。集群必须使用 `API` 或 `API_AND_CONFIG_MAP` 身份验证模式 | 从 `CONFIG_MAP` 切换后无法切回 |
| ClusterRole `continuum-reader` | 对 Pods、工作负载、Services、EndpointSlices、Ingress、Gateway API、NetworkPolicies、RBAC、准入 Webhook，以及 Cilium、Calico、Istio、Envoy Gateway、kgateway、NGINX Gateway Fabric 和 Kyverno ClusterPolicies 的 CRD 执行 `get`、`list`、`watch` | 不含写入动词，不含 Secrets |
| 指定名称的 ConfigMaps | 始终对 `kube-system` 中的 `amazon-vpc-cni` 执行 `get`；如果你运行 Cilium、Istio、ingress-nginx 或 Envoy Gateway，也会对相应的 ConfigMap 执行 `get` | 采集器只能按名称读取这些 ConfigMap，并且只保留控制流量路由的设置；Envoy Gateway 设置文件除外，该文件会被完整保留。请使用 `valueFrom` 引用 Secrets；切勿将凭证作为字面值写入其中 |

Continuum 通过 Amazon EKS 集群通信服务访问集群：“无需公共端点、无需 VPC 对等连接，也无需安装代理”。仅限私有网络的集群仍会保持私有；只有在首次应用 RBAC 时，才需要一台能够访问私有端点的主机。用户指南中的映射步骤如下：

```bash
# From the user guide. Read only; this chapter does not run it.
aws eks create-access-entry \
    --region region \
    --cluster-name cluster \
    --principal-arn arn:aws:iam::account-id:role/ContinuumKubernetesReader-collector-id \
    --kubernetes-groups continuum:readers \
    --type STANDARD
```

由于 Reader 可以读取 NetworkPolicies、网格 AuthorizationPolicies 和 Kyverno ClusterPolicies，Continuum 在评估可达性时可以考虑[第 04 章](./04-network-policies.md)、[服务网格章节](../service-mesh/istio/README.md)和[第 01 章](./01-kyverno-policy-management.md)中的控制措施。如果你的 CNI 并未强制执行某项 NetworkPolicy，该策略仍会显示在清单中，因此请按照第 04 章的说明验证其是否实际生效。

对于首尔地区的用户，这一点很重要：采集器应部署在代码运行所在的区域，而代码漏洞功能仅在弗吉尼亚北部和俄勒冈提供。用户指南没有说明采集器能否为仅在首尔运行的工作负载提供上下文。

### 3.2 在 EKS 上运行的代理（受限预览）

根据[2026年12月1日公告](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)，Continuum for agents 可以发现 AWS、Microsoft Azure 和 Google Cloud 上的 AI 代理，“包括无人登记的影子代理”，且无需添加标签、登记或更改代码。它会显示每个代理的身份、权限、模型和工具，并提供证据。在 Amazon EKS 上运行的代理会发布到 AWS Agent Registry，这是 Amazon Bedrock AgentCore 的一项功能，所有者可以认领这些代理。

对于 EKS 团队来说，值得关注的是权限栏：如果代理 Pod 仍依赖节点 IAM 角色，那么它的有效 AWS 权限就是该节点角色的权限。按照[第 17 章](./17-eks-workload-identity-migration.md)的做法，将代理迁移到每个工作负载各自的身份，才能让这份清单真正有意义。我们阅读的资料没有说明检测方法。

### 3.3 构建管道和 AI 编码代理中的软件包及 MCP 服务器（预览版）

Continuum for software supply chain 会在安装软件包之前返回允许或拒绝决定（[用户指南](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html)）。[公告](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/)称，它会检查开源软件包**以及 MCP 服务器**，并且可以连接开发者工作站、构建管道和 AI 编码代理。文档列出的生态系统包括 cargo、gem、Go、Maven、npm、NuGet（在 Linux 上）和 pip；公告中才提到了 MCP 服务器。

根据[概念页面](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)，默认情况下会阻止哪些内容、不会阻止哪些内容：

- **恶意软件包基线**由服务管理，始终开启、始终处于 `ENFORCE` 模式，且无法关闭。Amazon 行为检测引擎会识别并阻止相应软件包；公告还补充说，Amazon Inspector 已向 OpenSSF Malicious Packages 数据库贡献了超过 195,000 份报告。
- 只有在你添加使用相关信号的规则时，已知遭利用漏洞（`KEV`）和 Inspector 严重性（`INSPECTOR_SEVERITY`）才会触发阻止。每个账户、每个区域可配置一项客户管理策略，每项策略最多五条规则。
- 例外必须提供理由，并且有效期不得超过 365 天。基线上的例外会允许安装已知恶意软件包。
- 保护范围仅限通过 Continuum 执行的安装。Continuum CLI“不是沙箱”，通过其他方式执行的安装不会受到检查。
- 如果唯一未被抑制的匹配来自 `AUDIT` 规则，决定记录的原因为 `POLICY_RULE_MATCHED`，评估操作为 `DENY`，强制执行操作为 `ALLOW`。客户端只会根据强制执行操作采取行动（[概念](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)）。
- 每项决定都会记录软件包 URL、调用方主体、决定及其证据，并保留 45 天。

这是一个安装前检查门禁。它能补充[第 07 章](./07-image-security.md)中的镜像扫描、签名和准入控制，但不能取代它们。安全设计的运行时容器镜像（Python、Node.js、Java 和 Go，基于 Amazon Linux 2027 构建）目前处于受限预览阶段，预览期间免费。

面向 Claude Code 和 Codex 的[编码代理插件](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html)允许代理使用你自己的凭证，通过 `aws continuum` 命令连接代码仓库、解释结果并准备修复方案；每项 AWS 更改和每个拉取请求都由你批准。OpenAI Daybreak 集成会将发现项及其证据带入 Codex。

### 3.4 在不暴露 EKS 应用的情况下对其进行渗透测试

渗透测试工具可以访问 AWS、本地或其他云中的应用，以及 VPC 中的私有应用（[常见问题](https://aws.amazon.com/continuum/faqs/)）。以下两种方式都符合策略要求，可用于测试 EKS Service：

1. **通过你已有的公共入口。** 在本课程中，公共入口是 CloudFront，通过 VPC origin 连接到内部 ALB。测试 CloudFront 域名可以覆盖攻击者看到的同一路径，包括 AWS WAF。不要将测试工具的安全组添加到用作 VPC origin 的内部 ALB；该 ALB 只允许来自 CloudFront VPC origin 的流量。
2. **在 VPC 内测试仅供内部使用的 Service。** 对于[私有目标](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html)，你需要选择 VPC、子网和一个安全组，测试会从这些子网中的资源发起。该安全组需要能够向目标发送出站流量。如果设计中只允许具名安全组，目标的入站规则还必须允许该安全组：请按照第 13 章的建议，将其记录为有责任人且有时限的例外，并在测试结束后移除。切勿为了测试而向 `0.0.0.0/0` 开放目标。

无论采用哪种方式，你都必须先通过 DNS TXT 记录或验证文件证明对目标域名的所有权（[AWS Security Blog](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)）。对于 CI/CD 门禁，[管道集成](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html)会在部署后运行，并且可以根据达到或超过严重性阈值的发现项阻止晋级。它通过 OIDC 联合身份验证使用 IAM 角色；切勿在该角色的信任策略中对 `sub` 声明的代码仓库部分使用通配符，这与第 17 章 IRSA 信任策略中的 `sub` 条件遵循相同原则。CI/CD 运行无法暂停或恢复，因为管道会针对每项变更启动新的运行；手动运行则可以在[创建后 7 天内恢复](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html)。

### 3.5 Security Hub、GuardDuty 和 Inspector

6 月 17 日和 10 月 22 日的公告称，Continuum 会“与 GuardDuty 和 Security Hub 协同工作”。以下是资料实际描述的内容：

| 服务 | 职责 | 与 Continuum 的关系 |
| --- | --- | --- |
| AWS Security Hub | 汇总发现项、关联暴露面，并根据资源关键性确定优先级 | Continuum Web 应用（受限预览）会合并 Continuum 发现项和 Security Hub 发现项。截至 2026 年 12 月的 Security Hub 变化见[第 13 章](./13-defense-in-depth-incident-response.md#detection-evidence) |
| Amazon GuardDuty | 威胁检测，包括 EKS Runtime Monitoring（[第 08 章](./08-runtime-security.md)） | Continuum for threats（受限预览）会集成 GuardDuty、CloudTrail 和 AWS Config 信号；在预览阶段，它可以隔离遭入侵的 IAM 凭证并隔离 EC2 实例。采集器会清点 GuardDuty 检测器 |
| Amazon Inspector | 对 EC2、ECR 和 Lambda 进行漏洞管理 | 供应链规则可以匹配 `INSPECTOR_SEVERITY` 信号，即某个软件包的最高漏洞评级。Inspector 也为供应链公告中提到的恶意软件包报告作出了贡献 |

代码漏洞功能也会接收你现有工具的发现项，因此它位于扫描器之后，而不是与扫描器并列。

## 4. 哪些数据会离开你的账户 {#data-flows}

在连接任何内容之前，请列出各项功能会接收的数据。以下信息来自[数据保护页面](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html)、常见问题以及上文链接的页面。

| 数据 | 去向 | 来源说明 |
| --- | --- | --- |
| 源代码 | Continuum 通过 IAM 角色从同一账户和区域中的 GitHub、GitLab 或 S3 存储桶读取代码，并为扫描构建代码 | GitLab 仅支持私有组和项目；[GitLab 集成安全页面](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html)说明了原因：补丁会向任何能读取代码仓库的人披露漏洞 |
| AWS 和集群清单 | 采集器会将 AWS Config 资源、Lambda 数据、ECR 容器镜像，以及只读角色允许读取的 Kubernetes 对象（不含 Secrets；仅包含指定名称的 ConfigMaps，Envoy Gateway 设置文件会完整保留）发送到其获准访问的环境 | “添加 AWS 上下文”和 EKS 接入页面 |
| 构建时网络访问 | 环境的 `allowedDomains` 列表（最多 50 个）控制进行依赖解析时可访问的域名 | `update-environment` 参考 |
| 漏洞利用验证 | Continuum 会在隔离沙箱中运行可复现的漏洞利用，并将概念验证代码和步骤附加到问题及拉取请求中 | 任何能读取该拉取请求的人都能看到证明材料 |
| 模型推理（代码漏洞、渗透测试） | 在你的地理区域内跨区域进行推理；来自美国的请求会留在美国。渗透测试始终启用该功能，SCP 不会改变路由 | 在亚太地区（孟买）、亚太地区（首尔）、亚太地区（新加坡）和南美洲（圣保罗），AWS Security Agent 使用**全球**跨区域推理，可能路由到任何商业区域（[弹性页面](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)）。请将此情况与 9 月 30 日博文对数据驻留的表述一并权衡 |
| 渗透测试日志 | 存储在你账户中的 CloudWatch | 常见问题 |
| 软件包决定 | 软件包 URL、调用方主体、决定和证据，保留 45 天 | 供应链功能不会使用内容训练模型 |
| 服务改进 | Continuum 当前不会为改进服务收集内容；对于代码漏洞功能，你可以提前通过 AWS Organizations 的 AI 服务选择退出策略选择退出 | 数据保护页面 |

## 5. 桌面演练：一个发现项如何经过 Learn 模式 {#desk-exercise}

该情景为虚构情景。不会创建任何资源，也不会发送任何流量。

**场景。** `orders-api` 运行在美国西部（俄勒冈）的 EKS 集群中，其前端是 CloudFront、VPC origin 和内部 ALB。其 Pods 使用 EKS Pod Identity 角色，该角色可以读取一个存储订单导出文件的 S3 存储桶。节点 IMDS hop limit 为 1。代码仓库托管在私有 GitHub 仓库中，集群已按照第 3.1 节所述配置只读连接。

**步骤 1：发现项。** 现有扫描器在 `orders-api` 的图像代理处理程序中报告了一个服务器端请求伪造漏洞。Continuum 将其作为发现项接收。记下：文件和行号、CWE、扫描器给出的严重性，以及该处理程序是否无需身份验证即可访问。

**步骤 2：上下文。** 根据清单追踪路径：CloudFront -> VPC origin -> internal ALB -> 目标组绑定 -> Pods。然后分析影响范围：Pod 的角色可以访问导出存储桶；Pod 无法访问 IMDS；NetworkPolicy 将出站流量限制为支付服务和 S3 端点。这些事实中哪些会提高或降低优先级？其中哪些只是 Continuum 据以分析的配置声明，而不是经过证明的路径？

**步骤 3：验证。** Continuum 会分配一个证据级别；如果能够复现问题，就会在沙箱中运行漏洞利用。请决定团队在审查修复方案之前需要哪些证据：静态证明、已复现的漏洞利用，还是通过 CloudFront 对已部署路径进行渗透测试。

**步骤 4：问题和补丁。** 该发现项会升级为一个问题，其中包含严重性、证据和以拉取请求形式交付的补丁。在 Learn 模式下，由人员审查并合并补丁；Continuum 会跟踪该拉取请求；当最新修复运行生成的所有拉取请求都合并到目标分支后，它会停止将该问题作为新发现项报告。你的审查清单：补丁是否通过主机允许列表而非拒绝列表来添加限制？是否通过现有测试？是否更改了任何 Kubernetes 清单、安全组或负载均衡器设置？补丁不得引入面向互联网的负载均衡器、公共 IP 或 `0.0.0.0/0` 规则。

**步骤 5：考虑转向 Enforce 前设置防护措施。** 填写下表。左侧两列的信息来自 API 参考；其余内容由你制定策略。

| 防护措施 | 当前可用的控制项 | 你的决定 |
| --- | --- | --- |
| 此环境完全不创建补丁 | `patchCreationPolicy: DISABLED` | |
| 只处理严重性较高的发现项 | `focusMode: FOCUSED`（默认值为 `COMPREHENSIVE`） | |
| 限制每次扫描的工作量 | `issueBudget.maxIssuesPerScan`（1 到 1000；0 表示取消上限） | |
| 限制构建时的出站流量 | `network.allowedDomains` | |
| 每次合并都需要人工批准 | 代码托管服务中的分支保护（不是 Continuum 设置） | |
| 哪些类别的修复可以在无人值守时运行 | 当前 API 中不可配置；发布博文将测试覆盖率、范围界限和历史成功率列为未来的置信度门槛 | |
| 回滚负责人和时间限制 | 流程控制 | |

**步骤 6：哪些数据会离开账户。** 针对该场景，根据第 4 节列出适用的数据项：源代码、沙箱漏洞利用、推理位置、日志。连接代码仓库之前，请判断它们是否有任何一项与你的数据处理规则冲突。

**步骤 7：闭环验证。** 合并后，你如何证明暴露面已经消除？请指出重新扫描，以及通过 CloudFront 运行的渗透测试。另行确认 Security Hub Network Scanning 仍未报告任何可达端口发现项，这可以表明补丁没有打开新的公共路径；但它本身不会测试 CloudFront 路径（[第 13 章](./13-defense-in-depth-incident-response.md#traffic-inventory)）。

讨论要点。步骤 2：内部 ALB 和 NetworkPolicy 降低了可达范围，但 CloudFront 路径仍使该处理程序可从互联网访问，而对存储桶的访问才是真正的影响。步骤 5：在本课程中，一个合理的答案是保持 `patchCreationPolicy` 启用、保留分支保护，并且在尚未积累已合并且未回滚的 Continuum 补丁的测量历史之前，不允许任何类别的修复无人值守运行。

## 6. 需要牢记的限制 {#limits}

- 代码漏洞、供应链、代理、威胁和 Web 应用功能均未在亚太地区（首尔）提供。渗透测试可通过 AWS Security Agent 控制台和 API 使用。
- 截至 2026年12月15日，代码漏洞功能的 Enforce 模式虽已公告，但 API 参考中没有相应设置。
- 可达性是根据配置进行分析的，并非经过证明。
- 供应链阻止仅适用于通过它路由的安装；若要根据 KEV 和严重性进行阻止，必须由你自行添加规则。
- 代理、威胁和 Web 应用处于受限预览阶段：需要申请访问权限，且功能行为可能会改变。

## 继续学习

- [镜像安全](./07-image-security.md)
- [运行时安全](./08-runtime-security.md)
- [纵深防御与事件响应](./13-defense-in-depth-incident-response.md)
- [将 EKS 节点 IAM 权限迁移到 IRSA 和 Pod Identity](./17-eks-workload-identity-migration.md)
- [章节测验](../quizzes/security/18-aws-continuum-quiz.md)

## 参考资料

以下页面均于 2026年12月15日阅读。

- [什么是 AWS Continuum？](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html)
- [代码漏洞](https://docs.aws.amazon.com/continuum/latest/userguide/code-vulnerabilities.html)
- [添加 AWS 上下文](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html)
- [将 Amazon EKS 集群连接到 AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html)
- [在 AWS Continuum 中使用编码代理](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html)
- [软件供应链](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html)和[概念](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)
- [AWS Continuum 中 GitLab 集成的安全性](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html)
- [对比 Continuum 渗透测试和 AWS Security Agent](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)
- [AWS Continuum 中的数据保护](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html)
- [AWS Continuum 配额](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html)
- [AWS CLI：continuum](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html)和[update-environment](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html)
- [AWS Security Agent：弹性（区域列表）](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)、[创建渗透测试](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html)、[CI/CD 管道](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html)、[暂停和恢复](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html)
- [AWS Continuum 产品页面](https://aws.amazon.com/continuum/)、[常见问题](https://aws.amazon.com/continuum/faqs/)、[定价](https://aws.amazon.com/continuum/pricing/)
- [AWS Security Blog：AWS Security Agent 按需渗透测试现已正式发布](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)
- [AWS News Blog：AWS Continuum 代码漏洞功能现已正式发布](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)
- What's New：[6月17日](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/)、[9月30日](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/)、[10月5日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/)、[10月22日](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)、[11月19日](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/)、[11月20日](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/)、12月1日：[持续渗透测试和威胁建模正式发布](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/)、[OpenAI Daybreak](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/)、[软件供应链](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/)、[代理](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)、[威胁](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)、[Web 应用](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/)
