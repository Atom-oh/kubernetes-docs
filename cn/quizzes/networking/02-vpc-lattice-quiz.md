# VPC Lattice 测验

复习指南并说明前提条件，而不只是 YAML。

## 1. Amazon VPC Lattice 的主要用途是什么？

- A) 基于互联网 DNS 的全球负载均衡
- B) 跨 VPC 和账户的私有应用程序与资源连接
- C) 跨区域数据库复制
- D) 替代所有 IP 路由

<details>
<summary>显示答案</summary>

B. Lattice 连接服务和资源配置。HTTP 服务路由与资源访问模型彼此独立；仍需满足关联、网络控制和授权要求。

</details>

## 2. 服务网络代表什么？

- A) 物理网络设备
- B) 将服务/资源与客户端网络关联起来的逻辑分组
- C) 子网路由表
- D) 所有服务共享的单个 HTTP 侦听器

<details>
<summary>显示答案</summary>

B. 侦听器和规则属于各个服务。关联会建立一条路径，但仍受安全组和适用策略约束；它不会无条件授权每个请求。

</details>

## 3. 关于 App Mesh 和 Lattice，哪项说法正确？

- A) Lattice 要求每个 Pod 都运行 Envoy sidecar
- B) App Mesh 使用 Envoy 代理，而 Lattice 提供托管数据平面，无需应用程序 sidecar
- C) 所有其他网格都要求使用 sidecar
- D) App Mesh 仍可用于新部署

<details>
<summary>显示答案</summary>

B. App Mesh 使用 Envoy sidecar 代理，而 Lattice 提供托管数据平面，无需应用程序 sidecar。D 错误：AWS App Mesh 支持已于 2026-09-30 结束，其控制台和资源也已无法访问，因此应迁移现有部署，而不是创建新部署。其他网格模式对 sidecar 的要求各不相同。

</details>

## 4. AWS Gateway API Controller 如何映射资源？

- A) 每个 Kubernetes Service 都会创建一个服务网络
- B) Gateway 按名称选择网络；每个 HTTPRoute 都会创建自己的 Lattice 服务/域名
- C) Gateway 始终创建一个由所有 Route 共享的入口 IP
- D) Controller 只使用 Ingress API

<details>
<summary>显示答案</summary>

B. GatewayClass 选择 Controller。Gateway 通过名称（不包含命名空间）引用现有服务网络；后端 Service/端点提供目标组。仅创建 Gateway 并不会创建服务网络。

</details>

## 5. 客户端应如何获取分配的 Lattice 服务 DNS 名称？

- A) 将区域追加到 Kubernetes Service 名称后
- B) 将服务网络 ID 填入猜测出来的主机名
- C) 读取 get-service 的 dnsEntry，或 Route 的 lattice-assigned-domain-name 注解
- D) 将 Gateway.status.addresses 用作每个 Route 的地址

<details>
<summary>显示答案</summary>

C. 每个 Route 都有自己的服务/域名。应使用实际返回的值；重新创建服务可能会改变分配给它的名称。自定义域名需要单独配置 DNS 和证书。

</details>

## 6. 关于身份验证，哪项说法正确？

- A) 在服务上设置 NONE 会禁用所有网络策略
- B) 如果客户端拥有 IAM 角色，AWS_IAM 就会接受未经签名的 curl 请求
- C) AWS_IAM 使用受支持的签名请求；所有适用的 IAM 授权层都必须允许访问
- D) RAM 共享会自动授予 Invoke 权限

<details>
<summary>显示答案</summary>

C. VPC Lattice 支持 SigV4 和 SigV4A。签名时使用 vpc-lattice-svcs 和 UNSIGNED-PAYLOAD。调用方身份权限以及适用的网络/服务身份验证策略都必须允许访问；显式 Deny 优先。NONE 只影响其所在的身份验证层。

</details>

## 7. 哪一项不是 Lattice 服务目标组的命名类型？

- A) INSTANCE
- B) IP
- C) LAMBDA
- D) RDS

<details>
<summary>显示答案</summary>

D. 服务目标组类型包括 INSTANCE、IP、LAMBDA 和 ALB。这并不意味着 Lattice 无法连接 RDS 数据库：资源配置和资源网关提供了独立的 TCP 资源访问模型。服务身份验证策略不管控这类资源流量。

</details>

## 8. backendRefs 的权重比例为 90:10，意味着什么？

- A) 每连续十个请求中，恰好有一个会到达 canary
- B) 两个后端之间的相对流量分配
- C) Pod 副本数要求
- D) Gateway API 不支持的注解

<details>
<summary>显示答案</summary>

B. 原生的 backendRefs.weight 用于配置相对流量分配；少量请求的样本不一定与此比例完全一致。两个后端都必须存在且健康。在增加 canary 流量占比之前，应先观察错误和延迟。

</details>

## 9. 说明如何跨账户共享服务网络。

<details>
<summary>显示答案</summary>

所有者为该网络 ARN 和指定的账户、组织或 OU 创建 RAM 共享。在已启用共享的组织中，使用者无需接受邀请；其他适用情形则需要接受邀请。使用者会关联自己的 VPC，或创建适当的服务网络端点。共享不会授予 Invoke 权限：调用方策略、身份验证策略、网络路径和安全组也必须允许访问。停止共享后，现有的关联仍会保留。

</details>

## 10. 为演示后端编写 Kubernetes 健康检查策略。

<details>
<summary>显示答案</summary>

使用与目标 Service 位于同一命名空间中的 TargetGroupPolicy。Controller CRD 使用 intervalSeconds/timeoutSeconds/statusMatch，而 AWS API 使用 healthCheckIntervalSeconds/healthCheckTimeoutSeconds/matcher。

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: TargetGroupPolicy
metadata:
  name: stable-health
  namespace: lattice-demo
spec:
  targetRef:
    group: ''
    kind: Service
    name: service-stable
  protocol: HTTP
  protocolVersion: HTTP1
  healthCheck:
    enabled: true
    protocol: HTTP
    protocolVersion: HTTP1
    port: 8080
    path: /health
    intervalSeconds: 30
    timeoutSeconds: 5
    healthyThresholdCount: 2
    unhealthyThresholdCount: 2
    statusMatch: '200'
```

后端必须确实在 8080 端口上侦听，并在 /health 返回 200。阈值有助于判断就绪状态，但不能保证可用性或零停机。请查看与目标类型和协议相关的行为。

</details>

## 11. Transit Gateway 和 VPC Lattice 有何不同？

<details>
<summary>显示答案</summary>

Transit Gateway 在网络之间路由 IP 流量。Lattice 提供服务和资源配置：HTTP 服务路径可以使用 L7 路由，而 TLS/TCP/资源功能则具有不同特性。二者可以配合使用。服务网络 VPC 端点支持适用的、经由中转/对等连接到达的客户端；仅直接关联 VPC 并不会授予此类中转访问权限。

</details>

## 12. 身份验证策略可以应用于哪些层级？如何限制对演示 API 路径的访问？

<details>
<summary>显示答案</summary>

身份验证策略可应用于服务网络，以及配置为 AWS_IAM 的单个服务。所有适用层级和调用方的身份策略都必须允许请求。使用 StringLike 进行通配符匹配，并显式包含根路径：

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::123456789012:role/MyAppRole"
      },
      "Action": "vpc-lattice-svcs:Invoke",
      "Resource": "*",
      "Condition": {
        "StringLike": {
          "vpc-lattice-svcs:RequestPath": [
            "/api",
            "/api/*"
          ]
        }
      }
    }
  ]
}
```

StringEquals 会将 /api/* 作为字面值匹配。此策略针对规范化路径；应用程序规范化和 Controller 路径路由属于不同的行为。使用 PutAuthPolicy（而不是 PutResourcePolicy）来管理调用授权。

</details>

## 13. 描述 AWS Gateway API Controller v2.4.0 的 IRSA 安装。

<details>
<summary>显示答案</summary>

确认集群的 Kubernetes 版本受支持、Gateway API 兼容性符合要求、IAM OIDC 提供商已配置，并且网络/Webhook 可访问。针对预期账户和功能，检查此版本建议的策略；其上游广泛权限并不代表已满足最小权限要求。使用专用的 Controller 服务账户和已发布的 OCI Chart：

```bash
curl --fail --location --output controller-policy-upstream.json \
  https://raw.githubusercontent.com/aws/aws-application-networking-k8s/v2.4.0/files/controller-installation/recommended-inline-policy.json

# Use the policy reviewed for this account and the enabled controller features.
export REVIEWED_POLICY_FILE=controller-policy-reviewed.json
test -s "$REVIEWED_POLICY_FILE"
export CONTROLLER_POLICY_ARN="$(aws iam create-policy \
  --policy-name VPCLatticeControllerPolicy \
  --policy-document "file://$REVIEWED_POLICY_FILE" \
  --query Policy.Arn --output text)"

# Prerequisite: this cluster's IAM OIDC provider already exists.
eksctl create iamserviceaccount \
  --cluster "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace aws-application-networking-system \
  --name gateway-api-controller \
  --attach-policy-arn "$CONTROLLER_POLICY_ARN" \
  --approve
```

```bash
curl --fail --location --output gateway-api-v1.5.0.yaml \
  https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.0/standard-install.yaml
# Inspect changes first if any Gateway API controller is already installed.
kubectl apply --server-side -f gateway-api-v1.5.0.yaml

helm pull oci://public.ecr.aws/aws-application-networking-k8s/aws-gateway-controller-chart \
  --version v2.4.0
helm show crds ./aws-gateway-controller-chart-v2.4.0.tgz > lattice-crds.yaml
kubectl apply --server-side -f lattice-crds.yaml

helm install gateway-api-controller ./aws-gateway-controller-chart-v2.4.0.tgz \
  --namespace aws-application-networking-system --create-namespace \
  --set serviceAccount.create=false \
  --set serviceAccount.name=gateway-api-controller \
  --set-string awsRegion="$AWS_REGION" \
  --set-string awsAccountId="$AWS_ACCOUNT_ID" \
  --set-string clusterVpcId="$VPC_ID" \
  --set-string clusterName="$CLUSTER_NAME" \
  --wait --timeout 5m

kubectl -n aws-application-networking-system get pods
kubectl -n aws-application-networking-system logs \
  -l control-plane=gateway-api-controller -c manager --tail=100
```

Controller 角色用于管理资源，不是应用程序调用方角色。对于现有服务账户/版本，应执行考虑资源所有权的升级。Helm 不会自动升级其 CRD。服务网络/身份验证策略的单独设置方式请参阅指南。

</details>

## 14. 编写一个按 90:10 分配 stable/canary 流量的 HTTPRoute。

<details>
<summary>显示答案</summary>

前提条件：指南中位于 lattice-demo 命名空间的 my-network HTTPS Gateway、其现有服务网络和有效身份验证策略、两个监听 8080 端口的后端 Deployment/Service，以及目标组健康策略。然后应用：

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api
  namespace: lattice-demo
spec:
  parentRefs:
  - name: my-network
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
    backendRefs:
    - name: service-stable
      port: 8080
      weight: 90
    - name: service-canary
      port: 8080
      weight: 10
```

还要将指南中的 IAMAuthPolicy 应用到此 Route，并检查协调状态。无需权重注解。使用 Route 分配的域名和签名 HTTPS 请求；成功应用并不能证明后端健康。

</details>

## 15. 仅允许 AdminRole 和 DevOpsRole 调用专用管理服务的 /admin 及其子路径。

<details>
<summary>显示答案</summary>

将以下内容用作完整的服务身份验证策略，并填入真实的账户/角色 ARN。将此专用服务设置为 AWS_IAM，并确保调用方身份策略和网络身份验证策略也允许这些角色访问这些路径。指南中的仅适用于 API 的网络策略需要经过审查和修改，才能适用于这个单独的管理服务。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": [
          "arn:aws:iam::123456789012:role/AdminRole",
          "arn:aws:iam::123456789012:role/DevOpsRole"
        ]
      },
      "Action": "vpc-lattice-svcs:Invoke",
      "Resource": "*",
      "Condition": {
        "StringLike": {
          "vpc-lattice-svcs:RequestPath": [
            "/admin",
            "/admin/*"
          ]
        }
      }
    }
  ]
}
```

对于名为 admin、由 Controller 管理且位于 lattice-demo 命名空间中的 HTTPRoute，使用真实的 CRD 将其关联：

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: IAMAuthPolicy
metadata:
  name: admin-caller
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: admin
  policy: '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":["arn:aws:iam::123456789012:role/AdminRole","arn:aws:iam::123456789012:role/DevOpsRole"]},"Action":"vpc-lattice-svcs:Invoke","Resource":"*","Condition":{"StringLike":{"vpc-lattice-svcs:RequestPath":["/admin","/admin/*"]}}}]}'
```

这里没有宽泛的 AllowGeneralAccess 语句。在此策略中，其他角色和路径都没有 Allow；并且明确包含了 /admin，而不只是 /admin/*。应将路径规范化/编码视为应用程序安全要求；限制角色的专用服务和应用程序授权可以减少对路径别名防护的依赖。直接访问后端也必须受到保护。删除 IAMAuthPolicy 会将目标身份验证类型更改为 NONE，这既不是拒绝访问的机制，也不是安全的回滚方式。

</details>

## 16. 使用 Controller v2.4.0 时，`frontend` 命名空间中的 HTTPRoute 通过 `backendRef` 引用了 `backend` 命名空间中的 Service，但不存在 ReferenceGrant。会发生什么？

- A) 引用有效，Controller 只会记录警告，所有 v2 版本都是如此
- B) Route 的状态变为 `ResolvedRefs=False`（`RefNotPermitted`）；该后端不会收到流量
- C) Route 会被拒绝，状态为 `Accepted=False`，并删除其 Lattice 服务
- D) 流量正常通过，因为 ReferenceGrant 只适用于引用其他命名空间中 TLS Secret 的 Gateway 侦听器

<details>
<summary>显示答案</summary>

B. 从 v2.3.0 开始，Controller 会对 HTTPRoute、GRPCRoute 和 TLSRoute 的跨命名空间 `backendRefs` 强制实施 ReferenceGrant。Route 仍保持 `Accepted`，但 `ResolvedRefs` 会变为 `False`，原因是 `RefNotPermitted`；如果规则中的所有后端都被阻止，则会返回 HTTP 500。A 描述的是 v2.2.0；该版本只会发出 `CrossNamespaceRefNotPermitted` Warning Event。要允许此引用，应在**目标**命名空间（`backend`）中创建 ReferenceGrant，并将 `from` 设置为 `frontend` 中的 HTTPRoute；或者修改 `backendRef` 指向其他位置。同一命名空间中的引用始终不需要授权。

</details>

得分：14–16 分表示对本章掌握得很好，11–13 分建议复习答错的主题，0–10 分则建议重新阅读指南。测验得分并不能证明具备生产环境运维经验。

[返回指南](../../networking/02-vpc-lattice.md)
