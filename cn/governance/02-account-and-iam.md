# 账户结构与 IAM 边界

> **最后更新**：2026年12月19日

## 1. 账户划分：应以什么为依据？

划分账户时，最常见的依据包括团队、品牌、域名和环境（生产/非生产）。但**应根据相关工作负载共同具有的安全要求、服务配额、成本/所有权和生命周期来判断是否划分账户，而不是依据团队名称**。团队经常因重组而变化，而业务域（业务能力）则是相对稳定的账户划分候选对象。

| 选项 | 配置 | 优点 | 缺点 |
|---|---|---|---|
| 业务域 × 环境 | 每个业务域分别设立生产/非生产账户 | 易于将成本、配额、权限和所有权对应到业务域 | 即使是小型业务域也要承担固定成本，而且业务域重组会直接导致迁移 |
| 品牌 × 环境 | 每个品牌和环境设立账户，每个账户中包含多个业务域 | 可通过账户边界管理品牌级成本、配额、权限、隔离和转移 | 跨品牌使用的共享功能归属不明。品牌生命周期变化会直接触发账户重组 |
| 少量中央工作负载账户 | 将多个业务域/团队的工作负载放在少数几个共享账户中 | 初期运维简单，小型工作负载易于接入 | 配额、权限和影响范围会扩大，之后也很难拆分 |
| **混合组合** | 小型工作负载放入共享账户；具有明确业务域/法规/配额边界的工作负载使用专用账户 | 可根据需求组合使用共享账户、业务域账户和专用账户 | 判断标准不明确会导致例外情况迅速增加 |

在实际操作中，常见做法是先采用混合组合，并且每次都用可复现的决策矩阵来判断采用共享账户还是专用账户（有关如何设计该矩阵，请参阅[决策框架](./06-decision-framework-and-poc.md)）。

如果品牌只用于成本隔离，就将其作为元数据；只有在存在强边界时，才将其提升为账户划分维度，例如法规要求、独立配额、权限或剥离潜力。如果某个工作负载跨业务域汇总数据并通过 API 提供服务，而且具有独立的 SLO、配额、数据访问权限和生命周期，那么它可以考虑使用自己的工作负载账户。**账户独立并不一定意味着 EKS 集群也要独立。**

> **剥离规划**：在同一个 Organization 内支持子网共享。离开之前，应准备好独立的网络迁移方案。取消共享后，现有资源可能继续运行，但新建资源以及托管服务的替换/扩缩可能会受到影响。取消共享不会立即删除或停止所有资源。

## 2. 账户与 EKS 运行时的关系

确定账户划分后，还需要决定由哪个账户的 EKS 集群运行 Kubernetes 工作负载。

| 选项 | 配置 | 优点 | 缺点 |
|---|---|---|---|
| 每个工作负载账户使用专用 EKS | 每个工作负载账户拥有自己的 EKS 集群 | 账户与运行时的所有权/影响范围保持一致 | 即使是小型工作负载也需要集群，增加待管理的集群数量和闲置容量 |
| **工作负载账户 + 共享集群账户** | Lambda/SQS/数据库等资源位于各自的工作负载账户中，而 Kubernetes 工作负载则运行在单独集群账户中的共享 EKS 上 | 可分别决定账户边界和需要管理的 EKS 集群数量 | 跨账户身份、网络和集群所有权会变得更加复杂 |

采用第二种模式时，应区分集群账户的 IAM 角色与对其他账户数据的访问。使用共享 VPC 时，创建 EKS 的参与账户是**集群账户**，它可能与仅拥有数据库或队列的工作负载账户不同。应根据情况选择 Pod Identity 目标角色链式调用、服务资源策略或 IRSA。

### EKS 相关配额：哪些方面有余量，哪些方面会真正触及上限

| 配额 | 默认值 | 可调整 |
|---|---|---|
| 集群数 / Region | 100 | 是 |
| 托管节点组数 / 集群 | 30 | 是 |
| 节点数 / 节点组 | 450 | 是 |
| 控制平面安全组数 / 集群 | 4 | 否 |
| 允许访问公共端点的 CIDR 数 / 集群 | 40 | 否 |
| **Access Entries 数 / 集群** | **3,000** | **否** |

大多数 EKS 配额都有余量，但**每个集群 3,000 个 Access Entries 的限制**（不可调整）是一个实际的上限。如果几十个团队分别为每个工作负载 × 环境创建独立的 CI/CD 角色，就很容易逼近这一上限。我们建议将访问路径整合到 Permission Sets 或团队级角色中，并按主体类型对 Access Entries 分组。

30 个托管节点组是一个可调整的默认值，而不是固定的 30 个租户上限。Karpenter NodePools 和污点/容忍度可控制放置位置，但其本身并不是强安全边界。应综合评估所应用的配额、权限、共享内核和节点代理权限。

## 3. 人员访问 AWS（Workforce IAM）

| 选项 | 配置 | 优点 | 缺点 |
|---|---|---|---|
| **Identity Center + RBAC** | 用户通过 Identity Center 登录，并通过基于角色的 Permission Sets 访问账户 | 临时凭证，集中撤销/审计 | Permission Sets 可能会随团队 × 业务域 × 环境的组合而大量增加 |
| RBAC + 有限 ABAC | 在 RBAC 对每个角色设置的权限上限内，进一步通过标签限制资源范围 | 结合权限上限与可扩展性 | 需要同时测试 RBAC 和 ABAC，并控制谁可以设置标签 |
| 以 ABAC 为主 | 主要在用户标签与资源标签匹配时授予权限 | 随着账户/工作负载增加，可减少策略重复 | 如果标签管理权薄弱，权限蔓延和调试难度都会增加 |

我们建议完全不将每账户 IAM 用户列为常规选项。只有在 Identity Center 不可用时，才将其作为紧急访问的例外方案，并记录明确的用途、所有者、使用条件、凭证存储方式、定期审查和终止条件。

### IAM Identity Center 的实际限制

| 配额 | 默认值 | 可调整 |
|---|---|---|
| Permission Sets 总数 | 3,500 | 是 |
| 每个账户已预置的 Permission Sets 数 | 500 | 是 |
| 每个 Permission Set 的托管策略数 | 25；必要时必须提高单独的 IAM 角色默认值 10 | Permission Set 限制：否 |
| 每个 Permission Set 的内联策略 | 32,768 字节；非空白字符 10,240 字节 | 否 |
| **一个账户中分配给一个 Permission Set 的组数** | **100** | **否** |
| 可配置账户数 | 7,000 | 是 |
| Identity Center API 限流 | 总计 20 TPS；读取限额可通过支持渠道申请提高 | 查看其他特定 API 的限制 |

100 个组的限制适用于**特定的 Permission Set/账户组合**，而不是账户中的所有组。不要将不同 Permission Sets 中的组数相加，并把 100 当作账户级 RBAC 上限。

> **设计建议**：在比较 RBAC 简化、ABAC 和账户隔离之前，先衡量每个 Permission Set 的分配数量和策略重复情况。将 50 设为警告值是一种可选的本地阈值，并非 AWS 要求或必须采用 ABAC 的触发条件。

## 4. 工作负载（应用程序/自动化）访问 AWS

以下选项并非互斥；应根据执行环境以及是否需要跨账户访问来组合使用这些模式。

| 方法 | 配置 | 适用场景 |
|---|---|---|
| 运行时角色 | 将 IAM 角色附加到执行环境（EC2/Lambda/ECS 等） | 非 EKS 工作负载 |
| **EKS Pod Identity** | 通过 Pod Identity 关联将 Pod 关联到 IAM 角色 | 支持该功能的 EKS 工作负载（推荐方向） |
| IRSA | Kubernetes 服务账户令牌 + IAM OIDC 提供商 | 需要兼容性的现有集群/工具链 |
| **跨账户目标角色** | 源角色使用目标账户角色 | 需要以目标角色权限执行操作的访问路径 |

仅在不支持角色或联合身份验证的旧版集成中，才将静态访问密钥作为例外使用，并记录明确的用途、所有者、有效期和轮换安排。

主要的 Pod Identity 关联角色位于集群账户中。设置 targetRoleArn 会串联两个角色；而受支持的资源策略也可以直接授权该源角色。IRSA 也可以直接联合到目标账户的 OIDC 提供商/角色。角色复用以及会话标签/策略设计会影响角色数量；“每个工作负载恰好两个”并非普遍适用。用于访问 AWS API 的工作负载角色，与用于访问 Kubernetes API 的 Access Entries 分开计数。

### 账户安全基线：联系人、IMDS 和访问密钥

常见的基线缺口有四类；应逐一检查每个账户（对于 IMDS，还要检查每个正在使用的 Region），而不仅仅是在创建账户时检查。

| 缺口 | 如何查找 | 修复和防护措施 |
|---|---|---|
| 未设置安全备用联系人 | Security Hub CSPM 控件 `Account.1`（AWS Config 规则 `security-account-information-provided`），或 `aws account get-alternate-contact --account-id <member> --alternate-contact-type SECURITY` | 启用所有功能以及 AWS Account Management 的可信访问后，由管理账户或委派管理员账户设置成员账户联系人：`aws account put-alternate-contact --account-id <member> --alternate-contact-type SECURITY ...`。管理账户不能传入自己的 ID；应在该账户中不带 `--account-id` 进行设置。使用有人监控的分发列表 |
| 安全事件无人负责 | 列出谁在查看根用户邮箱、安全联系人、AWS Health 滥用事件和 Security Incident Response 案例 | 通过 EventBridge 将 `aws.health` 事件（detail-type 为 `AWS Health Abuse Event`）路由到有负责人的队列或频道；Health 组织视图可为管理账户或委派管理员账户提供涵盖所有账户的统一事件源。Security Incident Response 会向其事件响应团队成员发送案例通知邮件，并发出 `aws.security-ir` 事件 |
| 实例仍允许使用 IMDSv1 | `ImdsV1Enabled` 指标或 `describe-instances --filters Name=metadata-options.http-tokens,Values=optional`；`MetadataNoToken` 统计实际的 IMDSv1 调用次数 | 更新软件，直到 `MetadataNoToken` 持续为零，然后执行 `modify-instance-metadata-options --http-tokens required`。对于新启动的实例，按 Region 设置 `aws ec2 modify-instance-metadata-defaults --http-tokens required`，添加 `--http-tokens-enforced enabled`，使用 `--imds-support v2.0` 注册 AMI，并通过 EC2 声明式策略 (`instance_metadata_defaults`) 或针对 `ec2:MetadataHttpTokens` 的 SCP 在组织范围内应用 |
| 未使用或未轮换的 IAM 用户访问密钥 | IAM 凭证报告、`aws iam get-access-key-last-used`、IAM Access Analyzer 未使用访问权限发现项 | 停用并删除未使用的密钥。将人员迁移到 Identity Center（第 3 节），将工作负载迁移到角色（见上表）；只保留有记录的例外并对其进行轮换 |

- **联系人**：备用联系人是根用户邮箱之外的附加联系人，根用户邮箱仍会继续接收所有通信。安全联系人会收到来自 AWS Support 和其他服务团队的安全相关通知。
- **IMDS 默认值**：账户默认值仅适用于新实例，且可在启动时覆盖；`--http-tokens-enforced enabled` 会使不合规的实例启动失败。这两项设置都不会更改现有实例。AMI 上的 `imds-support v2.0` 设置无法撤销。声明式策略会锁定该设置，使账户管理员无法更改；而带有 `"Effect": "Deny"` 和 `"NumericLessThan": {"ec2:RoleDelivery": "2.0"}` 的 SCP 或 IAM 策略语句会拒绝使用通过 IMDSv1 获取的 EC2 角色凭证签名的 API 调用。AWS 示例对容器主机使用跳数限制 2；普通 Pod 是否应能访问节点凭证，是一项 EKS 决策，相关内容见[工作负载身份实验第 6 步](../labs/security/17-eks-workload-identity-migration-lab.md)和 [Auto Mode NodeClass](../eks-auto-mode/02-nodepool-configuration.md)。
- **访问密钥**：凭证报告按账户生成，最多每四小时重新生成一次，涵盖每位用户的前两个访问密钥，不包括服务专用凭证。可从委派管理员账户在整个组织范围内运行未使用访问权限发现。Well-Architected SEC02-BP05 建议定期轮换无法避免的长期密钥，最长不超过 90 天。
- **响应**：在将事件路由给相关人员之前，先分配[纵深防御与事件响应](../security/13-defense-in-depth-incident-response.md)中所述的事件角色并准备好运行手册。

## 5. Kubernetes API 访问

| 方法 | 配置 | 状态 |
|---|---|---|
| **EKS Access Entries** | 使用 Access Entries 按 IAM 主体管理集群访问，并使用 Access Policy 或 Kubernetes 组映射进行 RBAC 授权 | 推荐方向 |
| aws-auth ConfigMap | 通过集群的 `aws-auth` ConfigMap 管理 IAM 主体到 Kubernetes 身份的映射 | 仅在旧集群迁移期间作为例外保留 |

**权限并集**：Access Policies 和 Kubernetes RBAC 授予的权限会合并；任何一方都不会限制另一方。应记录每个主体的主要访问路径和有意授予的额外权限，并检查重叠部分。自动化检查是有用的实现方式，但并非使用该 API 的前提条件。

## 接下来

确定账户和 IAM 边界后，下一步要决定运行多少个 EKS 集群，以及如何实现高可用性 → [多账户、多集群 EKS 架构](./03-eks-multi-account-multi-cluster.md)

## 参考资料

- [IAM Identity Center 配额](https://docs.aws.amazon.com/singlesignon/latest/userguide/limits.html)
- [IAM Identity Center ABAC](https://docs.aws.amazon.com/singlesignon/latest/userguide/abac.html)
- [EKS Access Entries](https://docs.aws.amazon.com/eks/latest/userguide/access-entries.html)
- [EKS IAM 最佳实践](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)
- [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [EKS Pod Identity 目标角色](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-assign-target-role.html)
- [服务账户的 IAM 角色（IRSA）](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html)
- [EKS 多账户策略](https://docs.aws.amazon.com/eks/latest/best-practices/multi-account-strategy.html)
- [EKS 配额](https://docs.aws.amazon.com/general/latest/gr/eks.html#limits_eks)
- [EKS 共享子网要求](https://docs.aws.amazon.com/eks/latest/userguide/network-reqs.html)
- [取消子网共享](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-sharing-share-subnet-working-with.html)
- [EKS 资源策略模式](https://docs.aws.amazon.com/eks/latest/best-practices/subnets.html)
- [更新 AWS 账户的备用联系人](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-update-contact-alternate.html)（访问日期：2026年12月19日）
- [PutAlternateContact API：管理账户的 `AccountId` 规则](https://docs.aws.amazon.com/accounts/latest/APIReference/API_PutAlternateContact.html)（访问日期：2026年12月19日）
- [AWS 账户的 Security Hub CSPM 控件（Account.1）](https://docs.aws.amazon.com/securityhub/latest/userguide/account-controls.html)（访问日期：2026年12月19日）
- [EventBridge 中的 AWS Health 事件](https://docs.aws.amazon.com/eventbridge/latest/ref/events-ref-health.html)（访问日期：2026年12月19日）
- [跨账户汇总 AWS Health 事件](https://docs.aws.amazon.com/health/latest/ug/aggregate-events.html)（访问日期：2026年12月19日）
- [验证 AWS Security Incident Response 配置](https://docs.aws.amazon.com/security-ir/latest/userguide/config-validation.html)（访问日期：2026年12月19日）
- [使用 AWS Security Incident Response 事件](https://docs.aws.amazon.com/security-ir/latest/userguide/using-events.html)（访问日期：2026年12月19日）
- [过渡到 IMDSv2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-metadata-transition-to-version-2.html)（访问日期：2026年12月19日）
- [EC2 示例策略：要求使用来自 IMDSv2 的角色凭证](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ExamplePolicies_EC2.html)（访问日期：2026年12月19日）
- [为新实例配置实例元数据选项](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-IMDS-new-instances.html)（访问日期：2026年12月19日）
- [AWS Organizations EC2 策略：实例元数据](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_ec2_syntax.html)（访问日期：2026年12月19日）
- [IAM 凭证报告](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_getting-report.html)（访问日期：2026年12月19日）
- [get-access-key-last-used](https://docs.aws.amazon.com/cli/latest/reference/iam/get-access-key-last-used.html)（访问日期：2026年12月19日）
- [IAM Access Analyzer 未使用访问权限发现项](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-concepts.html)（访问日期：2026年12月19日）
- [IAM 安全最佳实践](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)（访问日期：2026年12月19日）
- [Well-Architected SEC02-BP05：定期审计和轮换凭证](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/sec_identities_audit.html)（访问日期：2026年12月19日）
