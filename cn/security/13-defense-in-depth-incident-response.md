# 纵深防御与真实事件中的事件响应

> **审查依据**：AWS、Kubernetes、Palo Alto Networks 和 Fortinet 官方文档、CISA 警报以及 NIST SP 800-61r3。发布日期与研究日期不同。
> **最后更新**：2026年12月15日

安全设计必须覆盖入口、横向移动、数据外泄和恢复。本章将边界控制和事件处理与现有的 [EKS 安全](./06-eks-security-best-practices.md)、[NetworkPolicy](./04-network-policies.md) 和[运行时安全](./08-runtime-security.md)指南联系起来。以下运行标准和执行顺序是本指南的**设计提案**，并非安装某个产品就能获得的保证。

## 1. 已核实的事件与设计经验

| 案例和发布日期/退役日期 | 一手资料确认的范围 | 设计影响 |
|---|---|---|
| ingress-nginx CVE-2025-1974，2025-03-24 | 攻击通过可从 Pod 网络访问的验证型准入控制器实施；当时的修复版本为 1.11.5 和 1.12.1 | 除外部 WAF 防护外，还要审查 Webhook 的可达性以及控制器对 Secret 的权限 |
| ingress-nginx 退役，2026-03 | Kubernetes Steering/SRC 于 2026-01-29 警告，退役后将停止提供安全更新 | 迁移到仍受维护的实现；历史 CVE 修复版本并不代表对 2026 年新版本的推荐 |
| PAN-OS CVE-2025-0108，2025-02-12 | 管理 Web 界面身份验证绕过，并观察到攻击者尝试将其与其他漏洞串联利用 | 将管理访问与公共应用路径分开 |
| PAN-OS CVE-2026-0322，2026-10-14 | 经过身份验证的管理界面可导致以 root 身份远程执行代码；观察到的利用有限；受影响产品包括 PA-Series、VM-Series 和 Panorama | 保护管理员凭证、会话和管理界面的可达性；区分不同产品系列 |
| FortiCloud SSO CVE-2026-24858，CISA KEV 于 2026-01-27 收录 | 启用 FortiCloud SSO 时存在跨账户访问问题，可更改账户/VPN；还发现一条影响已修补较早 SSO CVE 设备的新攻击路径 | 审计管理变更；仅采用 SSO 并不足够 |
| FortiGate 持续访问，2025-04-10 | 与 SSL-VPN 相关的符号链接可能在早期漏洞修补后仍保留文件读取访问权限 | 将修补漏洞与清除入侵痕迹视为两个独立的完成条件 |

证据：[Kubernetes CVE 警报][S01]、[退役声明][S02]、[PAN-OS 2025 年公告][S04]、[2026 年公告][S03]、[CISA KEV 数据][S06] 和 [Fortinet 持续访问分析][S07]。Fortinet 于 1 月 28 日修正了其 2026 年 SSO 分析：**第三方 SAML IdP 和 FortiAuthenticator 不受该问题影响**。不要重复最初范围更广的“所有 SAML”说法。[S05]

CISA 于 2026-10-14 将 CVE-2026-0322 加入目录，并于 2026-01-27 将 CVE-2026-24858 加入目录。确定优先级时，应结合供应商公布的受影响范围审查 KEV 收录情况。不要将美国联邦机构的修复期限泛化为普遍适用的法律义务。[S06]

漏洞披露并不能证明每个安装实例都已遭到入侵。应核实产品、分支、热修复、已启用功能、暴露情况和相关证据。Cloud NGFW 和 Prisma Access 不在 PAN-OS 2026 年公告的范围内；这一排除不适用于所有 CVE。预计的修补日期与已确认的版本发布时间是两回事。[S03]

## 2. 控制职责与剩余覆盖范围

| 控制 | 主要范围 | 补充控制 |
|---|---|---|
| WAF | 发往关联资源并符合已配置匹配条件的 HTTP(S) 请求 | 应用身份验证/授权、验证、上传内容检查和源站限制 |
| NGFW/IPS | 穿越设备的网络会话和已配置的安全配置文件 | TLS 可见性、管理面防护、修补和双向路由 |
| GWLB/GWLBE | 插入兼容 GENEVE 的设备并分配流量 | 设备检查策略、会话处理、容量和恢复 |
| Kubernetes NetworkPolicy | 由受支持的 CNI 强制执行的 Pod 连接 | hostNetwork/node/本地路径检查和服务身份验证 |
| mTLS/SPIFFE | 对等方身份和传输保护 | 服务授权、请求验证和访问记录 |
| 镜像/准入策略 | 已部署的镜像和工作负载配置 | 运行时检测、修补和 Secret 管理 |

[WAF 资源列表][S09]和 [GWLB 文档][S24]说明了各自的覆盖范围。NetworkPolicy 需要有能够强制执行策略的插件；其 API 不提供 TLS，也不会强制所有连接都经过同一个网关。[S34]

**设备已安装与请求已被检查，需要不同的证据**。建议采用以下验收标准：

1. **路径**：此请求是否确实经过指定的 WAF 或防火墙？
2. **策略**：应用了哪条规则、哪种特征码、哪项解密策略和哪项例外？
3. **结果**：允许/拒绝决策和应用行为是否符合预期？

## 3. 先清点流量 {#traffic-inventory}

使用以下威胁建模模板，填入实际主体、CIDR 和资源 ID，并将未经观察的路径标记为未验证。

| 流量 | 要调查的入口或出口路径 | 控制与证据 |
|---|---|---|
| 用户 → Web/API | CloudFront、ALB、其他负载均衡器/域名/NodePort | Web ACL 关联、合法请求、无害阻断金丝雀测试和直接访问源站的结果 |
| 运维人员 → 管理面 | PAN-OS/FortiGate、Panorama/FortiManager、EKS API、GitOps | 可信管理路径、身份验证、管理员/策略变更记录 |
| API 服务器 → Webhook | 控制平面和准入 Service | API 服务器访问、普通工作负载限制、证书和 RBAC |
| Pod → 外部 | 节点 SNAT、NAT Gateway、TGW、IPv4/IPv6、代理 | 允许/拒绝的目标地址、转换前后的地址以及防火墙会话 |
| Pod → Pod/数据库 | 同一节点、同一 VPC、不同 VPC | CNI 策略、数据库 SG、服务授权和双向测试 |
| Pod → AWS 服务 | PrivateLink、S3/DynamoDB 网关端点、公共端点 | IAM/资源/端点策略和观察到的连接路径 |
| CI/CD → 集群 | OIDC 角色、容器镜像仓库、GitOps 控制器 | 签名/摘要、最小权限和经审计的变更 |

集中式 TGW 检查覆盖的是**经过 TGW 路由的流量**。不要假设它也涵盖同一节点上的 Pod 流量、VPC 本地路由、对等连接或独立的端点路径。应结合检查路由和 CNI。[S29] [S30] [S34]

### 2026年12月更新：Security Hub 网络扫描会测试实际的互联网可达性

Security Hub 网络扫描于[2026年7月8日推出](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-security-hub-network-scanning/)，会从 AWS 所有、位于账户之外的 IP 地址探测资源，并将每个可达端口报告为带有证据的 OCSF 发现项：TCP banner、HTTP 元数据、TLS 证书和检测到的服务。[用户指南](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-v2-network-scanning.html)列出的资源包括具有公共 IP 的 EC2 实例、弹性 IP、NLB、ALB、CLB，以及根据[2026年11月16日公告](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-rds/)，已启用公共访问的 RDS DB 实例。该功能于[2026年11月5日](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-network-scanning-govcloud/)在 AWS GovCloud (US) 推出。公告称，新 Security Hub 客户默认启用该功能，且该功能包含在 Security Hub Essentials 中，不额外收费；用户指南则称该功能为可选择启用的功能，现有账户须单独启用，或通过配置策略启用；如果配置策略已启用该功能，成员账户便无法将其关闭。

将其作为上表的证据：

- 按照本指南的约定（CloudFront 是唯一的公共入口、负载均衡器均为内部资源、计算资源没有公共 IP），预期结果是**账户中没有可达端口发现项**。EC2 实例、EIP、负载均衡器或 RDS 实例上的可达端口，都说明清单中遗漏了一条路径。
- 它不能代替直接访问源站测试。CloudFront 分配不是受支持的资源类型，而且扫描仅针对 IPv4 地址，因此 IPv6 暴露情况需要单独检查。
- 启用功能后，现有资源会在约 24 小时内完成扫描，之后约每 12 小时重新扫描一次；可能会漏掉生命周期较短的资源。对于受支持的资源，如果没有发现项，意味着尚未扫描，而非端口已关闭。
- 为资源添加标签 `SecurityHubNetworkScanExclusion` 会停止扫描，并关闭该资源的活动发现项。应将添加此标签视为检查例外，明确负责人和到期时间（第 4 节）。

## 4. 架构职责归属

对于公共应用，请参阅[ WAF 和源站防护](./14-waf-edge-api-security.md)。对于出站和 VPC 间流量检查，请参阅 [NGFW 设计](./15-ngfw-paloalto-fortinet.md)和 [GWLB/GENEVE](./16-gwlb-geneve-inspection.md)。在 VPC 内部，将这些控制与 NetworkPolicy、安全组和 mTLS 结合起来。

职责划分示例：

| 负责人 | 建议职责 | 变更审查 |
|---|---|---|
| 应用团队 | 身份验证、授权、数据模式和上传内容 | 审查 WAF 后方应用保护的例外 |
| 平台团队 | EKS、控制器、CNI、准入和 GitOps | 审查 Webhook、Pod 和 AWS 权限边界 |
| 网络团队 | TGW、VPC 路由、GWLBE、NAT 和设备容量 | 审查请求/返回路径、可用区故障和绕过路径 |
| 安全团队 | 检查策略、特征码、调查和例外到期管理 | 审查阻断效果、检测证据和恢复 |
| 事件指挥官 | 隔离、证据和恢复决策 | 评估业务影响、凭证更换和重新测试 |

应将更改默认路径的权限与授予检查例外的权限分开。记录紧急绕过的范围、原因、到期时间和恢复负责人。这是一项组织层面的建议，并非对某个已检查 AWS 账户的发现。

## 5. 检测证据 {#detection-evidence}

| 行为 | 关联分析 | 单一来源的局限 |
|---|---|---|
| 管理员登录后创建账户/策略 | 设备身份验证/配置审计、中央管理器和管理路径记录 | 设备遭入侵后，其本地记录可能不再可靠 |
| 移除 WAF/设置例外或绕过检查 | AWS 变更、Web ACL 关联、路由/SG 变更和应用访问记录 | 阻断次数为零并不能证明防护正常 |
| 控制器遭入侵后访问 Secret | Kubernetes 审计、控制器 RBAC 和运行时行为 | Web 访问日志无法覆盖所有 Webhook 攻击 |
| 疑似数据外泄 | CNI 观测、防火墙会话、NAT 前地址和应用/AWS API 审计 | VPC Flow Logs 不包含应用有效载荷或授权结果 |
| 修补后再次入侵 | 管理员/VPN 账户、配置差异和凭证使用记录 | 版本号不能证明持续访问已被清除 |

Fortinet 说明了管理员创建和配置变更的相关情况。EKS 文档说明了 Flow Logs 的元数据属性，以及 Pod 地址变更时的归因难点。[S05] [S33]

GuardDuty 威胁检测、Inspector 漏洞管理、Security Hub 暴露/关联分析和 CSPM 配置检查各有不同用途。应先核实已在使用的服务覆盖范围，再按时间和资源标识关联网络、设备和应用记录。服务详情请参阅 [EKS 安全实践](./06-eks-security-best-practices.md)。

### 2026年12月更新：用于确定发现项优先级的运行时上下文

这些 Security Hub、Inspector 和 GuardDuty 变更有助于确定先处理哪项检测或漏洞。它们只是用于确定优先级的信号，并不能证明发生了入侵或系统是安全的。

| 变更 | 新增内容 | 在本章中的用途 | 局限 |
|---|---|---|---|
| [GuardDuty Runtime Monitoring 可选检测规则](https://aws.amazon.com/about-aws/whats-new/2026/10/guardduty-runtime-optional-detection-rules/)（2026-10-19） | 提供 50 多条规则，用于检测某个环境中可能属于常规行为、在另一个环境中却可疑的进程、文件和网络活动，例如修改 sudoers 文件或禁用审计日志。覆盖 EC2 实例、Amazon EKS 和 Amazon ECS（包括 EC2 和 Fargate）；有 13 种发现类型映射到 MITRE ATT&CK，包括新增的 `CredentialAccess:Runtime/SensitiveFileRead` 和 `Exfiltration:Runtime/SuspiciousCommand` | 对应“控制器遭入侵后访问 Secret”一行：评估运行 ingress 和准入控制器的节点上的敏感文件读取和可疑命令规则 | [Dry run](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html) 会生成 CloudWatch 指标，但不会生成发现项，且 14 天后过期。节点必须纳入 Runtime Monitoring 覆盖范围（[运行时安全](./08-runtime-security.md)） |
| [Security Hub 检测 EC2 上正在运行的易受攻击软件](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-detects-vulnerable-software/)（2026-11-16） | 新增暴露属性“EC2 实例正在运行存在已知漏洞的软件”。与未运行该软件的相同漏洞相比，此项评级更高。该功能将 GuardDuty Runtime Monitoring 与 Inspector VM Scanner 关联起来 | 确定 EC2 上 EKS 工作节点的修补顺序 | 仅适用于 EC2 实例，且仅限两种数据源都存在的情况 |
| [Inspector 对 ECR 和 EC2 提供运行时可达性信息](https://aws.amazon.com/about-aws/whats-new/2026/11/inspector-runtime-reachability/)（2026-11-23） | 容器镜像：易受攻击的软件包是否位于 `WORKDIR`、`ENTRYPOINT` 或 `CMD` 所定义的路径内。EC2：在最近一次扫描中是否观察到该软件包作为进程运行（基于代理的 Inspector VM Scanner） | 确定 EKS 工作负载的镜像修复顺序；参阅[镜像安全](./07-image-security.md) | 对镜像来说，“可能可达”是基于布局的启发式判断。新发现项会首先获得此信息；现有发现项则会随着时间逐步补充 |
| [Security Hub 根据已安装软件和使用情况推断资源关键性](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-resource-criticality/)（2026-11-17） | 将已安装软件和资源使用情况与标签、名称一起作为关键性信号，用于对暴露项排序 | 减少暴露列表中关键性为 Unknown 的资源数量 | 关键性是推断得出的；请针对业务依赖的资源进行确认 |
| [Security Hub SBOM 清单](https://aws.amazon.com/about-aws/whats-new/2026/11/security-hub-sbom-inventory/)（2026-11-06） | 根据 Inspector 为 EC2 实例、ECR 镜像和 Lambda 函数生成的 SBOM 构建全组织软件包清单，可按账户和区域筛选，也可通过 API 查询 | 完成第 6 节中的分类步骤：回答“受影响的软件包安装在哪里？” | 仅填充启用了 Inspector 的资源；Inspector 不扫描的资源不会出现在清单中 |

## 6. 对疑似入侵的响应

NIST SP 800-61r3 将检测、响应和恢复与更广泛的风险管理联系起来。以下设备/EKS 处理流程是本指南提出的运维方案。[S08]

1. **分类**：确定受影响的产品、分支、功能、暴露情况和调查范围。区分存在漏洞的资产与有入侵证据的资产。要查找包含指定软件包的 Pod，请[根据 imageID 中的摘要进行搜索](./19-image-package-records.md)。
2. **保全证据**：记录 UTC 时间、配置修订、管理员/VPN 账户、身份验证/系统/威胁日志和云端变更。如果延迟隔离会加剧危害，则应同步实施隔离；并记录决策依据。
3. **隔离**：限制受影响的管理路径和工作负载，同时识别控制平面、DNS、日志记录及获准的恢复依赖项。
4. **清除访问权限**：按照供应商流程处理未经授权的账户、设置和文件系统变更。在需要时，从经过验证的镜像和已知干净的配置重建；不要盲目恢复可疑设置。
5. **更换机密信息**：根据暴露情况，检查管理员/VPN/LDAP/AD/API/云凭证、证书和会话。仅更改一个防火墙密码并不足够。
6. **验证恢复**：重新测试管理访问是否被正确拒绝、合法业务功能、无害阻断金丝雀测试、出站流量、可用区故障和日志收集。
7. **改进**：分析原因、暴露时长、例外、检测延迟和变更权限；更新控制措施和操作手册。

Fortinet 建议在确认指标后，将系统/配置视为已遭入侵，并恢复或审计配置、轮换相关凭证。其持续访问分析还要求审查配置。[S05] [S07]

### 2026年12月更新：修复计划与 AWS Continuum

Security Hub [修复计划](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-security-hub-remediation-plans/)（2026-10-01）会将根本原因相同的暴露发现项分组，因此修复某个底层资源（例如权限过于宽泛的策略）后，多个暴露项会随之解除或降低等级。每个计划都带有严重、高、中或低优先级、影响评估以及分步说明，其中包含 AWS CLI、Terraform、CloudFormation、Python 和 CDK 示例；AI 代理也可通过 API 读取计划。在第 7 步中使用这些计划对修复项进行分组。应用自动生成的变更前，应根据本指南的约定进行审查：不使用面向互联网的负载均衡器，计算资源不分配公共 IP，不允许入站 `0.0.0.0/0` 或 `::/0`。

AWS Continuum 会验证发现项是否可被利用，并通过你的审查流程提出修补方案。Continuum for threats 目前处于受限预览阶段，开放区域为美国东部（弗吉尼亚北部）、美国西部（俄勒冈）和欧洲（法兰克福），亚太地区（首尔）未列入其中；它会调查 GuardDuty、CloudTrail 和 AWS Config 信号。根据[2026年12月1日公告](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)，它可以隔离已遭入侵的 IAM 凭证并隔离 EC2 实例，每种响应类型都先从学习模式开始，由人员批准每项操作。自动隔离不能代替证据保全（第 2 步）或机密信息更换（第 5 步）。参阅 [AWS Continuum](./18-aws-continuum.md)。

## 7. 采用顺序与完成标准

以下是可调整的执行计划，并非供应商 SLA 或事件修复期限。

| 阶段 | 工作 | 完成证据 |
|---|---|---|
| 首要工作 | 清点公共管理面、已退役的 ingress、正在被利用的 CVE 和源站绕过路径 | 资产/暴露/受影响分支/负责人记录及纠正措施 |
| 阶段 1 | 验证 WAF 日志记录/规则、管理员变更检测以及 Webhook/Pod 边界 | 允许/拒绝结果和有效策略 ID |
| 阶段 2 | 出站/VPC 间流量检查、Palo Alto/Fortinet PoC 和对称 GWLB 路径 | 请求/响应捕获记录、NAT 部署位置和故障演练 |
| 阶段 3 | 容量、升级、恢复和例外生命周期 | SLO 测量结果、恢复演练和经审查的变更流程 |

不要只看阻断百分比。应同时跟踪**检查路径覆盖率、源站绕过测试、未经授权的管理员变更、缺失日志、恢复时间和合法流量错误**。在实际测量之前，不要声称已达到任何性能或可用性指标。

## 继续学习

- [WAF、边缘和 API 安全](./14-waf-edge-api-security.md)
- [Palo Alto 和 Fortinet NGFW](./15-ngfw-paloalto-fortinet.md)
- [GWLB 和 GENEVE 检查](./16-gwlb-geneve-inspection.md)
- [AWS Continuum](./18-aws-continuum.md)
- [本章测验](../quizzes/security/13-defense-in-depth-incident-response-quiz.md)

## 参考资料与研究依据

一手资料 S01 至 S34 于 2026-10-15 查阅；2026 年 12 月更新引用的资料在正文中列出，于 2026-12-15 查阅。变更前，请针对所选产品/分支重新核对公告和限制条件。

- [S01：Kubernetes：CVE-2025-1974][S01]
- [S02：Kubernetes：ingress-nginx 退役声明][S02]
- [S03：Palo Alto：CVE-2026-0322][S03]
- [S04：Palo Alto：CVE-2025-0108][S04]
- [S05：Fortinet：FortiOS 上 SSO 滥用分析][S05]
- [S06：CISA：已知遭利用漏洞目录][S06]
- [S07：Fortinet：威胁行为者活动分析][S07]
- [S08：NIST SP 800-61r3][S08]
- [S09：AWS WAF：关联 Web ACL][S09]
- [S24：AWS：Gateway Load Balancer][S24]
- [S29：AWS：使用 GWLB 和 TGW 进行集中检查][S29]
- [S30：AWS：NAT Gateway 场景][S30]
- [S33：EKS：网络安全][S33]
- [S34：Kubernetes：网络策略][S34]

[S01]: https://kubernetes.io/blog/2025/03/24/ingress-nginx-cve-2025-1974/
[S02]: https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/
[S03]: https://security.paloaltonetworks.com/CVE-2026-0322
[S04]: https://security.paloaltonetworks.com/CVE-2025-0108
[S05]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-sso-abuse-on-fortios
[S06]: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json
[S07]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-threat-actor-activity
[S08]: https://csrc.nist.gov/pubs/sp/800/61/r3/final
[S09]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html
[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S34]: https://kubernetes.io/docs/concepts/services-networking/network-policies/
