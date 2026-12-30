# EKS 工作负载身份：签发、访问控制与外部 API 身份验证

> **re:Invent 2026 系列 · 第 6 和第 7 部分**\
> **状态**：截至 2026 年 12 月，IAM 代理和工作负载身份（EKS 文档中的代理 IAM）处于**预览**阶段\
> **最后更新**：2026 年 12 月 28 日

当许多 Pod 共用一个 IAM 角色时，仅凭角色无法识别调用方。工作负载身份会向角色会话添加一个 [SPIFFE](https://spiffe.io/)-格式的名称，同一个名称也可用于向 AWS 以外的 API 进行身份验证。本页根据 AWS 的公开文档，总结身份签发、策略、日志记录、令牌验证和撤销。本文不包含预览阶段的测量数据；应用任何内容前，请先查阅链接的文档。

## 1. 角色与身份的分工

| 问题 | 由什么回答 |
|---|---|
| 工作负载在 AWS 中**能做什么** | IAM 角色（[EKS Pod Identity](../eks/05-eks-security-pod-identity.md) 或 [IRSA](../eks/05-eks-security-irsa-oidc.md)） |
| **哪个工作负载**在执行操作 | 工作负载身份（SPIFFE ID） |

启用身份后，现有的 Pod Identity 关联仍会像以前一样提供 AWS 凭证。在 AWS 内部，[会话标签](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-abac.html)（例如 `kubernetes-namespace` 和 `kubernetes-pod-name`）仍可通过 `aws:PrincipalTag/…` 正常使用。身份新增的是一个可同时用于 AWS 内部和外部的名称。

| 资源 | 作用 |
|---|---|
| provider | 签发方和信任边界；确定名称开头的信任域 |
| template | 根据已验证事实构建名称的规则 |
| attestation policy | 定义哪些 AWS 服务可以为哪些事实背书。没有它就不会签发任何内容 |

## 2. 签发顺序

```mermaid
sequenceDiagram
    participant Pod
    participant EKS
    participant STS
    participant Agent as Pod Identity Agent
    participant S as AWS service / external API
    EKS->>EKS: verify ServiceAccount token, collect Pod facts
    EKS->>STS: facts + template
    STS->>STS: evaluate attestation policy, build name
    STS-->>EKS: role session carrying the name
    EKS-->>Agent: credentials
    Agent-->>Pod: used by the SDK unchanged
    Pod->>S: call (SigV4 or JWT-SVID / X.509-SVID)
```

EKS 会验证集群名称和 ARN、命名空间、ServiceAccount、Pod 名称和 UID，以及节点名称。不包含容器镜像，因此无法只向特定镜像签发身份。

### 名称的粒度

EKS 控制台中的默认模板路径是按 ServiceAccount 区分的。

```text
{aws:RequestedRegion}/eks/{ClusterName}/ns/{Namespace}/sa/{ServiceAccount}
```

同一个 ServiceAccount 下的 Pod 会获得相同的身份，因此应为每个工作负载分配自己的 ServiceAccount。若要按 Pod 名称、UID 或节点进行区分，可通过 IAM 控制台、CLI 或 CloudFormation 创建自定义模板，并使用 `{aws:WorkloadAttestation/aws/eks/PodName}` 之类的键。Deployment 的 Pod 在替换后名称和 UID 都会变化，因此，列出特定 Pod 的策略会失效；按 Pod **名称**创建模板适用于名称保持不变的 StatefulSet（重新创建时 UID 仍会变化）。对于组织内共用的 provider，[账户会添加在路径开头](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-templates.html)。如果名称中缺少账户、Region 或集群信息，不同工作负载就会共用同一个名称及其权限。创建后无法更改模板路径。

创建 provider 时会设置信任域（使用默认值或手动输入），之后[无法更改](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-manage-providers.html#wi-mp-scheme-domain)。EKS 示例和 IAM 入门示例展示了不同的值，因此在策略中应使用 provider 的 `WorkloadIdentityDomain`。

```bash
aws iam get-workload-identity-provider \
  --workload-identity-provider-arn arn:aws:iam::111122223333:workload-identity-provider/payments-prod
```

## 3. 在资源策略中选择工作负载

| 条件键 | 值 |
|---|---|
| `aws:OriginIdentity/Subject` | 工作负载的 SPIFFE ID |
| `aws:OriginIdentity/Issuer` | 签发该身份的 provider 的 ARN |

名称只在同一个 provider 内唯一，因此[应同时检查这两个键](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html)。工作负载身份不是 IAM 主体；应将其放在 `Condition` 中，而不是 `Principal` 中。

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "AllowCheckoutWorkload",
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::amzn-s3-demo-bucket/*",
    "Condition": {
      "StringEquals": {
        "aws:PrincipalAccount": "111122223333",
        "aws:OriginIdentity/Subject": "spiffe://payments-prod.111122223333.aws.internal/us-west-2/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
        "aws:OriginIdentity/Issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
      }
    }
  }]
}
```

- 如果没有 `aws:PrincipalAccount`，S3 Block Public Access 会将 `"Principal": "*"` 策略视为公开策略并拒绝它。
- 单独使用此 `Allow` 并不会限制读取者。在同一账户内，[只要有身份策略或资源策略允许](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html)即可。要将读取权限限制为此 ServiceAccount，应移除其他授权，或添加明确的 `Deny`。
- 文档中的[基于路径的 Deny 示例](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html#wi-ca-rb-deny)使用 `Null` 条件，因此不适用于没有身份的会话；而且它的作用范围是路径，而不是 ServiceAccount。

## 4. CloudTrail 记录

该名称会[出现在](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-logging-monitoring.html) `AssumeRole` 事件的 `userIdentity.onBehalfOf` 中，也会出现在该会话对 AWS 服务发起的事件中。

以下 CloudTrail 示例使用的 provider 域名和 Region 与第 3 节中的策略不同。你的策略值必须与自己事件中的 `subject` 和 `issuer` 完全一致。

```json
"onBehalfOf": {
  "workloadIdentityTemplateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
  "subject": "spiffe://111122223333.aws.internal/us-east-1/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
  "subjectType": "workload",
  "issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
}
```

- S3 `GetObject` 等数据事件不会显示在 Event history 中；你需要创建 trail。
- Event history 没有 `onBehalfOf` 筛选条件；请将 trail 发送到 CloudWatch Logs，并使用 Logs Insights 查询。
- 多个 Pod 共用一个身份时，还应查看角色会话 ARN（在 EKS 中，它包含 Pod 名称）。
- 对于没有 `onBehalfOf` 的事件，可通过访问密钥 ID 将其与 `AssumeRole` 事件关联起来。

## 5. 向 AWS 以外的 API 进行身份验证：JWT-SVID

| | Secret 中的 API 密钥 | JWT-SVID |
|---|---|---|
| Pod 接收的内容 | 密钥本身 | 按请求签发的签名令牌 |
| 在集群中的存储方式 | Secret（任何能在[命名空间](https://kubernetes.io/docs/concepts/configuration/secret/)中创建 Pod 的人都可以读取） | 没有静态密钥 |
| 有效期 | 由签发服务设置 | 60–3,600 秒 |
| 对端检查的内容 | 密钥是否匹配 | `sub`（工作负载）和 `aud`（受众） |

JWT-SVID 是一种[持有者令牌](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/)，任何持有它的人都可以重复使用。应缩短有效期，只使用一个 `aud`，并通过 TLS 发送。

### 获取令牌的两种方式

| | AWS SDK（STS `GetWebIdentityToken`） | Pod Identity Agent（SPIFFE Workload API） |
|---|---|---|
| 重复请求 | 每次都会生成新的 `jti` | 按 `aud` 缓存令牌 |
| 有效期 | 60–3,600 秒，[默认 300 秒](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetWebIdentityToken.html) | 固定为 1 小时 |
| 签名 | RS256 或 ES384 | RS256 |
| 适用对象 | 只接受一次性令牌的服务（EKS 文档中提到了 Okta） | 支持 SPIFFE 的目标 |

无法禁用 Agent 缓存，因此要求 `iat` 较新的服务可能会拒绝缓存的令牌。

```bash
aws sts get-web-identity-token \
  --token-type JWT_SVID \
  --signing-algorithm RS256 \
  --audience https://api.example.com \
  --duration-seconds 900
```

要求：只能有一个 `aud`；Pod 角色和节点角色都必须具有 `sts:GetTrustBundles` 权限；Pod 角色必须具有 `sts:GetWebIdentityToken` 权限；使用**区域性** STS 端点；请求的有效期不得超过角色会话剩余时间。令牌示例：

```json
{
  "iss": "https://<provider-id>.workloads.tokens.sts.global.api.aws",
  "sub": "spiffe://acme.prod/111122223333/us-west-2/eks/cluster-1/ns/inference/sa/agent-worker",
  "aud": "https://api.example.com",
  "iat": 1790000000,
  "exp": 1790003600,
  "jti": "<unique id>"
}
```

集群和命名空间不是单独的声明，而是包含在 `sub` 中。

### 验证方检查清单

provider 会发布一个 [OIDC 发现文档和 JWKS](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-signing-trust-bundle.html#wi-sign-trust-bundle)；验证不需要 AWS 凭证。请检查签名（`kid`）、`iss`、`aud`、`exp` 和 `sub`。签名只能证明令牌由其所声明的签发方签发；**授权取决于对 `sub` 和 `aud` 的判断**。密钥轮换期间，JWKS 中会有两个相同算法的密钥。依赖方必须预先注册签发方 URL、允许的 `sub`/`aud`，以及要映射到的账户或角色。目前尚不支持直接联合到其他云的身份系统。

如果对端只接受 OAuth 客户端密钥或 API 密钥，可考虑同样处于预览阶段的 [IAM Credential Broker](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker.html)。在 API 密钥模式下，Pod 会接收密钥，因此并非无密钥模式。如果对端能够接受 AWS JWT，文档建议使用[出站身份联合](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_outbound_getting_started.html)，而不是 Credential Broker。这是一个独立功能，不是上述 JWT-SVID 所必需的。

X.509-SVID 需要关联 AWS Private CA，并具有 `sts:GetCertificate` 权限。[Private CA 指南](https://docs.aws.amazon.com/privateca/latest/userguide/PcaWorkloadIdentity.html)说明，应在 us-east-1 创建 IAM-for-agents CA，并将其复制到工作负载所在的 Region。如果 CSR 中有不同名称，STS 会忽略该名称，并插入会话的 SPIFFE ID。

## 6. 停止签发并拒绝访问

| 方法 | 新 Pod | 正在运行的 Pod |
|---|---|---|
| 在 attestation policy 中排除 | 无身份、AWS 凭证、JWT 或 X.509 | 凭证会保留到会话续期时；仍可继续获取 JWT |
| 在角色上对此身份的所有操作设置 `Deny` | AWS 调用失败；无 JWT 或 X.509 | 同上（不再签发新内容） |
| 仅对 `sts:GetWebIdentityToken` 设置 `Deny` | 不再有新 JWT | 仅阻止新 JWT；AWS 调用和证书签发继续 |
| 删除模板 | 停止为其所有身份签发 | 会话无法续期；不再有新 JWT 或 X.509 |
| 在关联中禁用身份 | 有 AWS 凭证，无身份 | 在重新创建前保持不变 |

- 更改 attestation 后，正在运行的 Pod 会保留身份，最长可达 6 小时（如果关联有目标角色，则为 59 分钟）。重启 Pod 会立即应用更改，但**重启后的 Pod 也不会获得 AWS 凭证**。续期时也会重新评估策略，因此不要假设未重启的 Pod 在续期后仍能访问 AWS。若要只阻止 JWT 并保留 AWS 调用权限，可对 `sts:GetWebIdentityToken` 设置 `Deny`。
- **已签发的凭证无法撤销**。JWT-SVID 的有效期最长为 1 小时，EKS X.509-SVID 的有效期为 12 小时，因此有效期就是风险暴露时间。可通过 `sts:DurationSeconds` 条件限制有效期。
- 删除 provider 不能作为紧急停止手段：公钥会保留 12 小时，provider 无法恢复，并且只要模板仍存在就无法删除。
- 文档称，前三种方法通常会在一分钟内生效（对于 attestation 更改，这仅适用于新 Pod）。
- 对共用角色设置 `Deny` 时，应通过 `aws:OriginIdentity/Subject` 和 `aws:OriginIdentity/Issuer` 添加条件。没有条件的 `Deny` 会阻止使用该角色的所有工作负载。

## 7. 启用与所需权限

前提条件（[EKS 指南](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-wi-enabling.html)）：

- Pod Identity Agent 插件版本为 `v1.5.0-eksbuild.3` 或更高版本（Auto Mode：使用 2026 年 11 月 18 日发布的 AMI）
- 基于 AL2023 的 EKS 优化 AMI 或 Bottlerocket（不支持 Amazon Linux 2）；节点角色具有 `sts:GetTrustBundles` 权限
- IMDS 跳数限制为 1；更改关联后重启 Pod
- 不支持：Istio ambient、Nitro Sandbox、通过此路径跨账户使用角色
- 支持的 Region：除巴林和阿联酋之外的商业 Region
- 预览期间不额外收费（X.509 会产生 Private CA 费用）

```bash
aws eks update-pod-identity-association \
  --cluster-name prod-cluster-1 \
  --association-id <association-id> \
  --workload-identity-config '{
    "enabled": true,
    "templateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
    "providerArn": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
  }'
```

| 时机 | 所需权限 |
|---|---|
| 创建或更新关联 | `eks:CreatePodIdentityAssociation`、`eks:UpdatePodIdentityAssociation`、`iam:PassRole`、`iam:GetRole` |
| 指定模板 | `iam:PassWorkloadIdentityTemplate`（`iam:PassedToService`=`pods.eks.amazonaws.com`），以及对模板、其 attestation policy 和 provider 的读取权限 |
| 签发 | Attestation policy 允许 `pods.eks.amazonaws.com` 执行 `sts:IssueWorkloadIdentityContext` |

关于角色信任策略，相关文档说法不一致：[IAM 指南](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html)称无需更改，而 [EKS API 参考](https://docs.aws.amazon.com/eks/latest/APIReference/API_UpdatePodIdentityAssociation.html)称必须允许 `sts:SetContext`。请先在测试集群上验证。

## 8. 边界的局限性

Attestation **只能证明签发时的来源**，不能证明没有其他人持有已签发的凭证。任何取得 Pod 的 ServiceAccount 令牌的人也能取得其身份。应同时限制 `serviceaccounts/token` 的创建、节点访问权限和 `hostNetwork` Pod。不要记录原始令牌；令牌在过期前始终有效。应使用 `jti` 进行追踪。

## 参考资料

- 源文章（韩文）：[每个 Pod 的工作负载身份](https://blog.atomai.click/eks-pod-workload-identity/)，[无需密钥调用外部 API](https://blog.atomai.click/eks-secretless-external-api/)
- [IAM：代理和工作负载身份（预览）](https://docs.aws.amazon.com/IAM/latest/UserGuide/agent-workload-identity.html) · [EKS 指南](https://docs.aws.amazon.com/eks/latest/userguide/pod-identity-workload-identity.html) · [SPIFFE JWT-SVID](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/)
- [SPIFFE/SPIRE](./12-spiffe-spire.md) · [IRSA 与 Pod Identity 迁移](./17-eks-workload-identity-migration.md) · [测验](../quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
