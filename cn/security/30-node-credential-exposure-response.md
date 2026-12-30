# 阻止 Pod 访问节点凭证并撤销会话

> **re:Invent 2026 系列 · 第 28 篇**\
> **测试环境**：首尔区域，EKS 1.37，AMI `1.37.4-20261220`（arm64），VPC CNI 1.23.3，EKS Pod Identity Agent 附加组件 1.4.1\
> **测量日期**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

能够访问 IMDS（`169.254.169.254`）的 Pod 会获得节点 IAM 角色的临时凭证。通过 Pod Identity 或 IRSA 为应用分配自己的角色，只意味着 SDK 会优先使用该角色；还需要单独关闭这条访问路径。本文介绍如何在自己的集群中检查、阻止、撤销和恢复。

```mermaid
flowchart LR
  P[Regular Pod] -->|2 hops| N[Node network]
  H[hostNetwork Pod] -->|1 hop| N
  N --> I[IMDS 169.254.169.254]
  I --> R[Node role temporary credentials]
```

## 1. 检查

下面的命令会创建一个临时 Pod 来执行检查，不会更改任何设置。若返回节点角色 ARN，说明访问路径是开放的；若返回 `Unable to locate credentials`，说明该节点上的访问路径已被阻止。结果可能因 Pod 被调度到不同节点而异。

```bash
kubectl run imds-check --rm -i --restart=Never --image=public.ecr.aws/aws-cli/aws-cli:2.35.11 \
  -- sts get-caller-identity --query Arn --output text
```

检查正在运行的节点**以及未来节点**的 `MetadataOptions`：包括启动模板和 Karpenter `EC2NodeClass.spec.metadataOptions`。本文的[检查脚本](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials)只有在 `HttpTokens=required` 且 `HttpPutResponseHopLimit=1`（或元数据端点已禁用）时，才会将节点计为已阻止。缺失的值会被视为“未知”；但通过 EKS API 创建且未使用启动模板的 AL2023 托管节点组，因其文档所述的默认值，会被计为已阻止。

| 节点创建方式（AL2023） | 默认跳数限制 | 依据 |
|---|---|---|
| EKS API 托管节点组（未使用启动模板，或未设置相关值） | 1 | 实测（每种方式各一个节点） |
| eksctl 托管节点组 | 2 | 实测，eksctl 源码 |
| 使用自定义 AMI 的启动模板 | 2 | AWS 文档 |
| Karpenter | 1 | Karpenter 文档 |
| EKS Auto Mode | 1（无法更改） | AWS 文档 |

不同的创建方式和 AMI 的默认值各不相同，因此不要依赖默认值：请在启动模板中明确设置这两个值。

## 2. 阻止

### 跳数限制为 1

```bash
aws ec2 modify-instance-metadata-options --instance-id <instance-id> \
  --http-tokens required --http-put-response-hop-limit 1
```

对于未来的节点，请在新的启动模板版本中设置相同的值，并使用 `aws eks update-nodegroup-version` 替换节点。未使用启动模板创建的节点组必须迁移到新节点组。创建新的 eksctl 节点组时，请设置 `disablePodIMDS: true`。请**同时**设置这两个值。跳数限制约束的是 IMDSv2 token 响应；在测试中，即使跳数限制为 1，Pod 仍能收到不带 token 的 GET 请求响应（401）。尚未测量允许 IMDSv1 的节点上的行为。跳数限制无法阻止 `hostNetwork` Pod。

| 设置（要求使用 IMDSv2） | 普通 Pod | hostNetwork Pod |
|---|---|---|
| 跳数限制为 2 | 30 次中 30 次获取到凭证 | 30 次中 30 次获取到凭证 |
| 跳数限制为 1 | 15 次中 15 次未能获取凭证 | **15 次中 15 次获取到凭证（未被阻止）** |

更改设置前，请找出会从元数据读取区域或 VPC ID 的工作负载。例如，AWS Load Balancer Controller 要求跳数限制至少为 2，或者需要显式设置 `--aws-region` 和 `--aws-vpc-id`。

### NetworkPolicy 是辅助控制措施

```yaml
apiVersion: networking.k8s.aws/v1alpha1
kind: ClusterNetworkPolicy
metadata: {name: block-imds}
spec:
  tier: Admin
  priority: 10
  subject: {namespaces: {}}
  egress:
    - name: deny-imds
      action: Deny
      to:
        - networks: [169.254.169.254/32]
```

必须启用 VPC CNI 网络策略功能，且 `ClusterNetworkPolicy` 需要 VPC CNI 1.21.1 或更高版本。限制如下：

- 在默认的 `standard` 模式下，新建的 Pod 中有 20 个里的 17 个（使用 `ClusterNetworkPolicy` 时为 18 个）在启动后约 0.9 秒内仍能访问 IMDS。尚未测量 `strict` 模式。
- 策略生效后，已获取的凭证仍可继续使用（135 次 S3 读取全部成功）。
- 阻止整个 `169.254.0.0/16` 网段会破坏 Pod Identity，因为它使用 `169.254.170.23`（9 次全部失败）。
- 标准 `NetworkPolicy` 的作用范围是命名空间，且允许规则会累加。

## 3. 撤销：按 token 签发时间拒绝

阻止访问路径不会使已签发的凭证失效。**先阻止，再撤销**。如果不先阻止，IMDS 仍会发放新凭证（跳数限制为 2 时，六个节点中有五个在五分钟内再次获取到凭证）。

> **影响**：此策略会中断**所有**共享该角色的节点当前的会话。请先查看第 4 节，并按照获批的事件响应流程执行。

```bash
cutoff=$(date -u +%Y-%m-%dT%H:%M:%SZ)
aws iam put-role-policy --role-name <node-role> --policy-name RevokeOlderSessions \
  --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Deny","Action":"*","Resource":"*",
    "Condition":{"DateLessThan":{"aws:TokenIssueTime":"'$cutoff'"}}}]}'
```

IAM 的更改最终才会一致，因此中断不会立即生效。在两台节点上进行了四次、每次 12 分钟的观察，最后一次成功调用的时间如下：

| 调用 | 中位数 | 最大值 |
|---|---:|---:|
| EC2 describe | 34 秒 | 1 分 27 秒 |
| ECR 登录 | 35 秒 | 4 分 37 秒 |
| S3 读取 | 9 分 41 秒 | 9 分 46 秒 |

S3 操作中既有拒绝也有成功，10 分钟后不再出现成功。不要把一次 `AccessDenied` 当作处理完成；继续观察 CloudTrail 约 20 分钟。只有启用了数据事件时，才会显示 S3 对象读取记录。以下情况需分别处理：

- 拒绝策略无法阻止 `sts:GetCallerIdentity`，而 EKS 使用该调用对节点进行身份验证。集群 API 访问可能会持续到凭证过期（根据文档推断，未实测），因此请检查控制平面审计日志。审计日志默认关闭，只有事先启用才会存在。
- 撤销受影响 Pod 使用的 IRSA 或 Pod Identity 角色的会话。使用被盗节点凭证或这些 Pod 角色假设的其他角色，其会话必须分别在每个角色上单独撤销。
- 只有在旧凭证以及使用这些凭证获得的 ECR 登录凭证（有效期 12 小时）均已过期后，才能移除该策略。

## 4. 撤销后健康节点上的故障及恢复

节点仍保持 `Ready`；新 Pod 启动时会出现故障（每种情况只在一至两台节点上观察了一次）。

| 功能 | 症状 | 未受影响节点上的恢复时间 |
|---|---|---|
| 新 Pod IP | `failed to assign an IP address to container` | 约 22 分钟 |
| Pod Identity | 凭证错误 | 约 60 分钟 |
| 镜像拉取 | `403` | 4 小时 18 分钟（同一镜像；此前未拉取过的另一个仓库中的镜像，在观察结束时，即 4 小时 22 分钟，仍返回 `403`） |
| 使用节点角色的应用 | 被拒绝 | 观察结束时（4 小时 22 分钟）仍未恢复 |

kubelet 和各 Agent 会继续使用缓存的凭证。**重启节点（两台节点，耗时 1–3 分钟）或添加新节点后，故障立即恢复**。重新附加相同的实例配置文件没有效果；重启系统 Pod 反而使情况恶化：设置了 `imagePullPolicy: Always` 的 Agent 进入了 `ImagePullBackOff` 状态。

## 5. 响应顺序

```mermaid
flowchart TD
  A[1. Hop limit 1 on all nodes + isolate the Pod] --> B[2. Deny by issue time, watch CloudTrail and audit logs]
  B --> C[3. Preserve nodes under investigation, replace with the new template]
  C --> D[4. Move app permissions from the node role to IRSA or Pod Identity]
```

为每个节点组分配独立角色可以缩小撤销的影响范围。有关迁移权限的信息，请参阅 [EKS 工作负载身份迁移](./17-eks-workload-identity-migration.md)。GuardDuty 的实例凭证外泄调查结果针对的是来自 AWS 外部或其他账户的使用，而不是同一节点上的 Pod 使用凭证。

## 6. 限制

尚未验证：允许 IMDSv1 的节点、撤销后对集群 API 的登录、修改现有 eksctl 节点组、其他区域和版本，以及大型集群。GuardDuty 检测、`strict` 模式，以及自定义 AMI、Karpenter 和 Auto Mode 的默认值均依据文档。测试使用的是自有集群和虚假数据，凭证从未移出节点。

## 参考资料

- [阻止并撤销 Pod 获取的节点权限（韩文）](https://blog.atomai.click/pod-node-credentials/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials)
- [EC2 实例元数据选项](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [EKS 身份与访问最佳实践](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)
- [VPC CNI 网络策略](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [撤销 IAM 角色临时凭证](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)

[测验](../quizzes/security/30-node-credential-exposure-response-quiz.md)
