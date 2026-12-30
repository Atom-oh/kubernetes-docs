# EKS Pod Identity

> **最后更新**：2026年12月7日

本页详细拆分了 [Amazon EKS 安全](./05-eks-security.md)中的“EKS Pod Identity”部分，作为 Pod Identity Agent、凭证流程、角色信任与关联准备，以及跨账户和缓存注意事项的设置参考。工作手册 [将 EKS 节点 IAM 权限迁移到 IRSA 和 Pod Identity](../security/17-eks-workload-identity-migration.md)是 IRSA 对比、生产环境迁移顺序和现场演示的参考资料，因此本页仅作摘要并提供链接。

## 目录

1. [Pod Identity 提供的功能](#what-pod-identity-provides)
2. [与 IRSA 的比较](#comparison-with-irsa)
3. [Agent 和凭证流程](#agent-and-credential-flow)
4. [预备角色和关联](#prepared-role-and-association)
5. [跨账户和缓存注意事项](#cross-account-and-cache-considerations)
6. [从 IRSA 迁移到 Pod Identity 的流程](#irsa-to-pod-identity-migration-procedure)

## Pod Identity 提供的功能

EKS Pod Identity 通过 SDK 的容器凭证提供程序和 EKS Auth 提供临时 AWS 凭证。Pod Identity 关联是集群/命名空间/ServiceAccount 到 IAM 角色的映射；它既不会创建 ServiceAccount，也不会授予 Kubernetes RBAC 权限。

### 2026年12月更新：Agent 和工作负载身份（预览版）

2026年12月1日，[Amazon EKS 宣布预览支持来自 AWS IAM 的 Agent 和工作负载身份](https://aws.amazon.com/about-aws/whats-new/2026/12/eks-supports-iam-for-agents-preview/)：该功能基于 EKS Pod Identity，让每个 Agent 或工作负载都拥有自己的可验证身份，无论使用哪个 IAM 角色，该身份都会随工作负载而存在，从而支持针对工作负载授予权限，并在 AWS 内外通过单一身份进行审计。本页的基于角色的模型保持不变；预览版是在此基础上增加一层身份。请参阅[工作手册中的2026年12月更新](../security/17-eks-workload-identity-migration.md)，并在采用预览功能前，核实 EKS 文档中所述的支持范围和 Region 支持情况。有关签发、策略和撤销的内容，请参阅 [EKS 工作负载身份](../security/22-eks-workload-identity-for-agents.md)。

## 与 IRSA 的比较

工作手册中的 [IRSA 与 Pod Identity 对比](../security/17-eks-workload-identity-migration.md#irsa-and-pod-identity-compared)表格是了解这两种机制差异的参考资料，包括每个集群的设置、信任策略、规模限制、跨账户支持和职责分离。阅读本页的设置示例时，请牢记以下差异：

- **信任与绑定**：IRSA 使用带有签发者/主题/受众信任条件的 IAM OIDC 提供程序；Pod Identity 使用 `pods.eks.amazonaws.com` 角色信任和 EKS API 关联。
- **凭证路径**：使用 IRSA 时，SDK 会将 Web 身份令牌交换为 STS 凭证（[IRSA 的工作方式](../security/17-eks-workload-identity-migration.md#irsa-flow)）；使用 Pod Identity 时，SDK 会调用节点 Agent 的容器凭证端点，由该端点从 EKS Auth 获取凭证（[EKS Pod Identity 的工作方式](../security/17-eks-workload-identity-migration.md#pod-identity-flow)）。
- **会话标签**：Pod Identity 的 Kubernetes 会话标签默认启用，也可以有意禁用。会话标签用于标记被代入角色的会话；它们不会自动标记应用程序创建的每个 AWS 资源。

设置更简单，并不意味着可以免除 IAM、网络、SDK 或应用程序验证要求。

## Agent 和凭证流程

<!-- 图表待修复：SDK 调用容器凭证端点；Agent 调用 EKS Auth AssumeRoleForPodIdentity，而不是直接调用 STS，也不是拦截任意请求。
![EKS Pod Identity 六步流程架构图：Pod 的凭证请求由节点上的 Pod Identity Agent DaemonSet 拦截，Agent 检查将 ServiceAccount 映射到 IAM 角色的 Pod Identity 关联，调用 AssumeRoleForPodIdentity 从 AWS STS 获取临时凭证，然后将凭证返回给 Pod。](../.gitbook/assets/en-eks-05-eks-security-4.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-4.html)
-->

对于新创建且已关联的 Pod，EKS 会注入受众为 pods.eks.amazonaws.com 的令牌、令牌文件环境变量以及容器凭证 URI。SDK 会调用 Agent 的端点，通常为 169.254.170.23/v1/credentials。Agent 会调用 **EKS Auth 上的 AssumeRoleForPodIdentity**，并将返回的凭证提供给 SDK。它并不是拦截所有应用程序请求的透明拦截器；应用程序仍会使用自己的凭证直接调用 AWS 服务。分步流程图请参阅[ EKS Pod Identity 的工作方式](../security/17-eks-workload-identity-migration.md#pod-identity-flow)。

标准支持的 EC2 节点使用 Pod Identity Agent 插件/DaemonSet。Auto Mode 将此功能作为其托管节点的一部分提供。Hybrid Nodes 在符合文档说明的操作系统、Agent 和节点凭证配置下支持此功能（在节点的 `nodeadm` 配置中设置 `spec.hybrid.enableCredentialsFile: true`，并在 Agent 插件中设置 `daemonsets.hybrid.create`；Bottlerocket 需要单独设置；请参阅 [Hybrid Nodes 插件放置和 Pod Identity](../eks-hybrid-nodes/04-node-bootstrap.md#add-on-placement-and-pod-identity)）；不要不加区分地复用标准 EC2 Agent 配置。EKS Fargate 不支持这条 Pod Identity Agent 路径，Windows 节点、Outposts 和 EKS Anywhere 也不支持。请核实实际计算环境的支持情况，以及节点对 EKS Auth 的权限和网络访问。

## 预备角色和关联

对于标准的托管 Agent 安装，请通过负责人检查实际集群版本和兼容的插件目录。不要将旧版 v1.0.0 构建版本硬编码，也不要在 Auto Mode 或其他负责人管理的环境上重复安装 Agent：

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the existing cluster}"
: "${AWS_REGION:?Set its Region}"
EKS_VERSION=$(aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster.version --output text)
aws eks describe-addon-versions --addon-name eks-pod-identity-agent \
  --kubernetes-version "$EKS_VERSION" --region "$AWS_REGION" --output json
```

准备一个与集群位于同一账户的 IAM 角色，并附上 [IRSA 示例中的 S3 范围受限读取策略](./05-eks-security-irsa-oidc.md#a-scoped-irsa-example)以及以下信任关系。请一并替换账户和集群值。此示例依赖默认会话标签；如果禁用标签，则必须重新检查这些条件。调用方需要具备相应的关联权限，以及针对目标角色的 iam:PassRole 权限：

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "pods.eks.amazonaws.com"
      },
      "Action": [
        "sts:AssumeRole",
        "sts:TagSession"
      ],
      "Condition": {
        "StringEquals": {
          "aws:RequestTag/eks-cluster-arn": "arn:aws:eks:us-west-2:111122223333:cluster/my-cluster",
          "aws:RequestTag/kubernetes-namespace": "security-demo",
          "aws:RequestTag/kubernetes-service-account": "podid-reader"
        }
      }
    }
  ]
}
```

以下新建关联示例会拒绝覆盖现有关联。它不会创建 IAM 角色、安装 Agent 或创建 Kubernetes 账户：

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the verified cluster}"
: "${AWS_REGION:?Set its Region}"
: "${POD_ID_ROLE_ARN:?Set the prepared same-account role matching the trust example}"
aws eks list-pod-identity-associations --cluster-name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace security-demo --service-account podid-reader --output json > podid-associations-before.json
python3 - <<'PY'
import json
with open("podid-associations-before.json") as stream:
    existing = json.load(stream)["associations"]
if existing:
    raise SystemExit("Association exists; review its owner/configuration before changing it")
PY
aws eks create-pod-identity-association --cluster-name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace security-demo --service-account podid-reader --role-arn "$POD_ID_ROLE_ARN"
```

关联传播完成后，创建 ServiceAccount 和一个全新的、有时限的测试 Job。IAM 角色信任、命名空间、账户名称和存储桶前缀必须相互匹配。在关联创建之前已创建的 Pod 可能需要重新创建，才能获得注入的配置。检查实际选用的凭证提供程序和有代表性的权限；不要打印凭证或令牌文件。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: podid-reader
  namespace: security-demo
---
apiVersion: batch/v1
kind: Job
metadata:
  name: podid-read-check
  namespace: security-demo
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      serviceAccountName: podid-reader
      restartPolicy: Never
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        runAsGroup: 1000
        fsGroup: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: reader
        image: public.ecr.aws/aws-cli/aws-cli:2.36.43
        command:
        - aws
        args:
        - s3api
        - list-objects-v2
        - --bucket
        - replace-with-owned-security-bucket
        - --prefix
        - security-demo/
        - --max-items
        - '5'
        env:
        - name: AWS_REGION
          value: us-west-2
        - name: AWS_EC2_METADATA_DISABLED
          value: 'true'
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 256Mi
        volumeMounts:
        - name: private-home
          mountPath: /root
        - name: tmp
          mountPath: /tmp
      volumes:
      - name: private-home
        emptyDir: {}
      - name: tmp
        emptyDir: {}
      nodeSelector:
        kubernetes.io/os: linux
```

![架构图显示两个命名空间各自将一个 ServiceAccount 关联到自己的 IAM 角色；两个命名空间中的 Pod 都向共享的 Pod Identity Agent 和 Pod Identity Service 请求凭证，然后访问 AWS 服务。](../.gitbook/assets/en-eks-05-eks-security-5.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-5.html)

## 跨账户和缓存注意事项

关联角色必须位于 EKS 集群所在的账户。可选的目标 IAM 角色可以位于另一个账户；Pod Identity 会从同账户角色链式代入该目标角色，并且必须同时配置两端的信任关系和代入角色权限。这并不意味着可以将任意外部角色直接指定为关联角色。

当前目标角色指南说明，未配置目标角色时缓存凭证的有效期为 6 小时，配置目标角色时为 59 分钟。关联变更不会重置该缓存；重新创建 Pod 可以更快地获取新配置。请在应用程序中检查实际的刷新和撤销行为。较新的关联会话策略选项要求禁用会话标签，并会在配置目标角色时限制该目标角色；不要未经审查就将此选项与要求这些标签的信任条件组合使用。

## 从 IRSA 迁移到 Pod Identity 的流程

请按照工作手册中的[生产集群迁移顺序](../security/17-eks-workload-identity-migration.md#migration-order-for-production-clusters)执行分步迁移和金丝雀命令；若要查看对同一应用的三个副本进行测量迁移的过程，请参阅其中的[现场演示](../security/17-eks-workload-identity-migration.md#live-demo)。本页仅保留迁移前需要注意的要点。

在准备迁移前，保留现有的 IRSA 信任配置和 ServiceAccount 配置。如果将角色信任替换为仅包含 Pod Identity 服务主体的配置，凭证刷新时可能会导致现有使用方中断。以下命令仅记录配置：

```bash
set -euo pipefail
: "${IRSA_ROLE_NAME:?Set the existing role whose trust must be preserved}"
: "${WORKLOAD_NAMESPACE:?Set the workload namespace}"
: "${SERVICE_ACCOUNT:?Set the existing application ServiceAccount}"
aws iam get-role --role-name "$IRSA_ROLE_NAME" \
  --query Role.AssumeRolePolicyDocument --output json > irsa-trust-before.json
kubectl -n "$WORKLOAD_NAMESPACE" get serviceaccount "$SERVICE_ACCOUNT" \
  -o yaml > irsa-serviceaccount-before.yaml
```

- 首先核实实际计算环境的支持情况、兼容的 SDK/容器凭证提供程序、Pod Identity Agent 或内置功能，以及已准备好的 IAM 角色权限。
- 由负责人将经过审核的 Pod Identity 信任语句合并到现有信任策略中；在所有使用方完成迁移之前，保留 IRSA 签发者、主题和受众条件，以及其他有效且无关的语句。
- 当一个 ServiceAccount 同时带有 IRSA 注解和关联时，EKS 只会向**新建的 Pod**注入 Pod Identity 变量，而不会注入 IRSA 变量。正在运行的 Pod 会保留其 IRSA 变量，直到重新创建，因此应通过受控的滚动更新进行切换，之后再删除不再使用的注解。由于生产 ServiceAccount 上的关联会切换所有使用该 ServiceAccount 的新 Pod，必须先使用单独的 ServiceAccount 进行金丝雀验证；在此之前，不要删除生产环境中的 IRSA 注解，也不要重启生产 Deployment。
- 仅凭成功执行 get-caller-identity 并显示相同的 IAM 角色，无法区分使用的是 IRSA 还是 Pod Identity。不要打印令牌或机密值；应检查新 Pod 中注入的环境变量名称以及预期的 AWS 访问情况，并确保 SDK 链中没有更早优先级的凭证提供程序（例如显式凭证）仍在使用。
- 为工作负载配置保留经过测试的回退路径。只有在清点所有剩余使用方并确认迁移已完成后，才移除旧的 IRSA 信任。

## 参考资料

- [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- [Pod Identity 的工作方式](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-how-it-works.html)
- [Hybrid 插件和 Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)
- [将 EKS 节点 IAM 权限迁移到 IRSA 和 Pod Identity](../security/17-eks-workload-identity-migration.md)

## 后续步骤

- 上一页：[IRSA 和 OIDC 提供程序](./05-eks-security-irsa-oidc.md)
- 下一页：[Amazon EKS 安全 - 集群端点访问控制](./05-eks-security.md#cluster-endpoint-access-control)
- 相关内容：[EKS 集群访问身份验证：IAM 和访问条目](./05-eks-security-cluster-access.md)
- 返回概览：[Amazon EKS 安全](./05-eks-security.md)

## 测验

若要测试你在本章中学到的内容，请尝试[主题测验](../quizzes/eks/05-eks-security-pod-identity-quiz.md)。
