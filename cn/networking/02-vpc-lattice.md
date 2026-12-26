# VPC Lattice

Amazon VPC Lattice 可连接跨 VPC 和 AWS 账户的应用程序。本章介绍资源模型、EKS 集成、路由、IAM 授权、监控和故障排除。

> **最后更新**：2026 年 12 月 19 日，依据 AWS Gateway API Controller **v2.4.0** 和 Gateway API **v1.5.0**。示例介绍配置和验证步骤；本次审核并未在 AWS 账户中部署这些示例。

## 目录

- [概述](#overview)
- [架构](#architecture)
- [EKS 与 VPC Lattice 集成](#eks-and-vpc-lattice-integration)
- [安装和配置](#installation-and-configuration)
- [服务管理](#service-management)
- [路由和流量管理](#routing-and-traffic-management)
- [安全和身份验证](#security-and-authentication)
- [监控和日志记录](#monitoring-and-logging)
- [最佳实践](#best-practices)
- [故障排除](#troubleshooting)
- [参考资料](#references)

## 概述

### 什么是 VPC Lattice？

VPC Lattice 提供应用网络功能，无需在每个应用程序旁边运行代理。**服务网络**将服务和资源配置归为一组，并将其连接到已获授权的使用方。服务提供侦听器、路由规则、目标组和服务 DNS 名称。

当前产品还可通过资源网关连接**资源配置**，包括使用 TCP 的 RDS 数据库等资源。这种资源访问模型不同于由目标组支持的 HTTP 服务；服务网络/服务 IAM 身份验证策略不会授权资源配置流量。由 PrivateLink 提供支持的**服务网络 VPC 端点**可让通过对等连接、Transit Gateway、Direct Connect 或 VPN 接入的客户端访问服务。仅建立 VPC 直接关联并不能将访问范围扩展到位于 Transit Gateway 或对等连接之后的客户端。

典型用途包括跨账户应用程序 API、EKS 与其他计算服务之间的通信，以及共享数据资源访问。关联、路由、安全组、身份验证和应用程序授权仍需配置。

### 与其他服务的比较

| 服务 | 主要职责 | 重要区别 |
|---|---|---|
| VPC Lattice | 私有应用程序和资源连接 | HTTP/HTTPS/gRPC 服务路由，以及独立的 TLS/TCP 资源功能；不是面向互联网的 API 入口 |
| API Gateway | 托管 API 端点和 API 管理 | REST、HTTP 或 WebSocket API 的功能各不相同；GraphQL 不是独立的 API Gateway API 类型 |
| AWS App Mesh | 基于 Envoy 的服务网格 | AWS 支持已于 **2026-09-30** 结束；控制台和资源已无法访问。请迁移现有部署；不适用于新安装 |
| Transit Gateway | 使用 IP 路由实现网络连接 | 用于连接网络；不能取代按服务进行的 HTTP 路由和授权 |
| Istio / Linkerd / Cilium | 由各自的数据平面实现的网格功能 | 功能和运营成本各不相同。并非每种网格架构都必须使用 Sidecar |

VPC Lattice 无需用户运营其托管数据平面，但不保证总成本更低，也不保证具备相同的网格功能。请针对实际工作负载比较请求/数据/资源费用、控制器运维、身份要求、重试、路由功能和可观测性。请参阅 [Istio 与 Lattice 的比较](../service-mesh/istio/comparison/02-istio-vs-lattice.md)。

## 架构

### 组件和流量路径

| 组件 | 职责 |
|---|---|
| 服务网络 | 逻辑分组和关联；可选的 IAM 授权边界 |
| 服务 | 具有自身 DNS 名称的应用程序端点 |
| 侦听器和规则 | 属于某个**服务**；用于选择操作和目标组 |
| 目标组 | 已注册的实例、IP、Lambda 或 ALB 目标，并具有特定于目标类型的行为 |
| VPC 关联 | 允许关联 VPC 中的客户端访问网络，但仍受安全控制约束 |
| 服务网络 VPC 端点 | 基于 PrivateLink 的访问，包括受支持的中转/本地路径 |
| 资源配置 / 资源网关 | 独立的资源访问模型，包括 TCP/数据库资源 |

![两个 AWS 账户中的三个 VPC 与一个服务网络关联，其服务使用目标组连接 EC2、EKS 和 Lambda 工作负载。](../.gitbook/assets/en-networking-02-vpc-lattice-1.png)

[查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-02-vpc-lattice-1.html)

此图展示的是逻辑关联，并非单一的路由器进程。访问还取决于网络可达性和适用的策略。请求会解析**服务**的 DNS 名称，抵达其侦听器，通过适用的授权检查，然后根据侦听器规则路由到某个目标。目标组描述的是目的地；它不是另一个应用程序跳点。

使用 `get-service --query dnsEntry` 或控制器的路由注释来查找真实域名。不要根据服务名称和服务网络 ID 拼接域名。分配的名称包含特定于服务的标识符；重新创建服务可能会导致名称发生变化。

### 安全模型

网络访问、IAM 授权和加密是彼此独立的控制措施。`AWS_IAM` 要求请求使用受支持的签名，并且策略配置正确。`NONE` 只会在特定层禁用 IAM 身份验证；它不会绕过其他层的 IAM 策略、安全组或应用程序授权。HTTPS 可保护客户端到 Lattice 的流量。除非明确配置后端 TLS，否则后端 HTTP 仍为明文。

## EKS 与 VPC Lattice 集成

AWS Gateway API Controller 会将 Kubernetes 资源协调为 VPC Lattice 资源：

| Kubernetes 资源 | Lattice 中的含义 |
|---|---|
| GatewayClass | 选择 `application-networking.k8s.aws/gateway-api-controller` |
| Gateway | 通过 **Gateway 名称**引用服务网络，不包含其命名空间 |
| HTTPRoute / GRPCRoute | 创建具有自身域名以及侦听器/路由配置的服务 |
| 后端 Service 及其端点 | 定义目标组和已注册的 Pod 端点 |
| TargetGroupPolicy | 配置目标组的协议和运行状况检查 |
| IAMAuthPolicy | 将身份验证策略附加到 Gateway 的网络或 Route 的服务 |
| AccessLogPolicy | 配置目标资源的访问日志目标位置 |

即使 Kubernetes 命名空间不同，两个同名 Gateway 也可能引用同一个服务网络。仅有 Gateway **不会**创建网络或单个共享入口 IP。网络可以由外部管理，可在简单场景中使用控制器的 `defaultServiceNetwork` 选项，也可以使用控制器的 ServiceNetwork CRD。每个云资源应指定唯一的管理方。

以下示例使用外部管理的网络和 VPC 关联。示例未设置 `defaultServiceNetwork`，也未将 VpcAssociationPolicy 附加到该关联。如果采用基于 CRD 的模型，请将网络、VPC 关联和授权作为独立资源进行管理；不要再使用 CloudFormation 管理相同资源。

## 安装和配置

### 先决条件

控制器的 v2.1 升级指南要求使用 **Kubernetes 1.31 或更高版本**和 Gateway API **1.5 或更高版本**。Controller v2.4.0 仍基于 Gateway API **1.5.0** 构建（其 `go.mod` 固定使用 `sigs.k8s.io/gateway-api v1.5.0`），因此本示例固定使用该版本。上游此后已发布 Gateway API 1.6 和 1.7（v1.7.1 于 2026 年 12 月 18 日发布）；截至 v2.4.0 的控制器发行说明并未声称支持这些版本。此最低版本要求不等同于 EKS 支持矩阵，也不能证明与所有更新的 Gateway API 发行版兼容。更改版本前，请检查 EKS 版本生命周期，以及共享 Gateway API CRD 的所有控制器。特别是，Gateway API 1.5 引入 TLSRoute 存储/API 转换后，v2.0 控制器可能会失效。

请使用受支持的 EKS 集群、匹配的 `kubectl`、Helm、AWS CLI v2，以及有权配置目标资源的运维角色。示例后端假设使用 IP 可被 VPC Lattice 访问的 Linux Pod。请确认集群的 CNI、子网容量、端点就绪状态、DNS 和网络策略配置。

```bash
export AWS_REGION=us-west-2
export CLUSTER_NAME=my-cluster
export AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export VPC_ID="$(aws eks describe-cluster --name "$CLUSTER_NAME" \
  --query 'cluster.resourcesVpcConfig.vpcId' --output text)"
export NETWORK_NAME=my-network
export ASSOCIATION_SG_ID=sg-0123456789abcdef0
kubectl config current-context
kubectl version
```

请替换示例安全组 ID。VPC 关联安全组必须允许**已获批准的客户端**通过 TCP 443 访问。后端 Pod/节点安全组必须允许对应的 Lattice 托管前缀列表通过实际的后端/运行状况检查端口访问（此处为 TCP 8080）。请检查实际 Pod ENI 或节点 ENI 附加的安全组，不要假设每个节点都使用 EKS 集群安全组。还要允许 EKS 控制平面通过所需端口访问控制器 Webhook。不要对整个互联网开放所有端口。

### IAM 角色设置

**控制器角色**用于管理云资源。**调用方角色**用于对应用程序请求进行签名，并需要 `vpc-lattice-svcs:Invoke` 权限；这两个角色并不相同。

在受支持的节点上使用 EKS Pod Identity，或使用 IRSA。以下 IRSA 示例假设集群的 IAM OIDC 提供商已经存在，并创建专用服务账户。若使用 Pod Identity，请使用当前的 EKS 插件，并为同一命名空间/服务账户创建关联，同时配置适当的信任策略；同一示例中不要同时依赖 IRSA 注解。

此发行版建议的控制器策略包含范围广泛的 `vpc-lattice:*` 以及日志记录/标签权限。请将其视为上游起点，**而非最小权限策略**。请检查资源范围和已启用的功能，保留受限的服务关联角色条件，并在创建前保存审核通过的策略。后续运行时，请重用现有且已审核的策略 ARN，而不是创建重复策略。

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

若服务账户已存在，则需要有计划地迁移所有权/角色；此示例不会自动覆盖现有服务账户。

### 安装已发布的控制器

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

对于现有的 Helm release，请使用经过审核且包含已保存 values 的 `helm upgrade` 计划。Helm 不会自动升级 `crds/` 中的 CRD；请单独审核其更改。不要为了让升级通过而删除共享 Gateway API CRD 或准入策略。

若使用基于清单的交付方式，请使用相同的 values 和服务账户选择，通过 `helm template --include-crds` 渲染**同一个 Chart**，然后审核并应用生成的清单。这样可以保留该发行版提供的 RBAC、EndpointSlice 监视、leader-election 权限和 Webhook 配置。不要使用已过时的手写 v1.0 部署。此 Chart 会生成 Webhook 证书，除非显式提供证书，或通过其 cert-manager 选项进行管理；升级期间请保持 Webhook Secret 与 CA bundle 一致，不要各自独立重新生成其中一项。

### 2026 年 12 月更新：控制器从 v2.1.4 到 v2.4.0 的变更

[v2.4.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.4.0)（2026 年 12 月 16 日）是最新的控制器发行版。从 v2.1.3 升级会跨越包含升级操作要求的发行版；根据发行说明和 v2.4.0 API 参考：

- **从 v2.3.0 开始强制执行 ReferenceGrant。** HTTPRoute、GRPCRoute 和 TLSRoute 中跨命名空间的 `backendRefs` 需要在后端的命名空间中配置 `ReferenceGrant`。若没有该授权，路由会显示 `ResolvedRefs=False`，原因是 `RefNotPermitted`，且该后端不会收到流量。如果某条规则的所有后端都被阻止，则返回 HTTP 500；如果 TLSRoute 的所有后端都被阻止，则不会创建侦听器。v2.2.0 只会发出 `CrossNamespaceRefNotPermitted` Warning Event。升级前，请使用控制器 ReferenceGrant 升级指南中的脚本列出跨命名空间引用，然后添加授权或重新指定 `backendRef`。强制执行需要 Gateway API 1.5 或更高版本中的 `ReferenceGrant` CRD；如果控制器启动时缺少该 CRD，所有跨命名空间引用都会被阻止。本章将每个 Route 及其 Services 都放在 `lattice-demo` 中，因此无需配置授权。
- **RBAC（v2.2.0）。** 控制器 `ClusterRole` 增加了对 `referencegrants` 的 `get`/`list`/`watch` 权限。请将 Chart 或发行版清单中的 RBAC 与新镜像一同应用。
- **`target-group-arn` 限制（v2.3.0）。** 使用此注解的 ServiceImport 不能再指定带有 `application-networking.k8s.aws/ManagedBy` 标签的目标组。请改用带有 ReferenceGrant 的 `backendRef`，或使用 ServiceExport 和 ServiceImport。外部目标组不受影响。
- **VpcAssociationPolicy 私有 DNS（v2.3.0）。** 新增的 `privateDnsEnabled` 和 `dnsOptions` 字段用于控制 VPC Lattice 是否在集群 VPC 中为资源配置的自定义域名预置私有托管区。Helm 不会升级 CRD，因此请按照上文中的 `helm show crds` 步骤应用更新后的 CRD。根据控制器的 VpcAssociationPolicy 参考，只有在关联服务网络之后的资源，私有 DNS 设置才会生效；对于现有资源关联，请[重新创建 VPC 关联](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/vpc-association-policy.md#recreating-the-vpc-association)或资源关联。对于通过 RAM 共享的服务网络，控制器只会更新由其创建的关联；对于其他关联，它会保留原设置，并将状态设为 `Programmed=False`，原因是 `PrivateDnsMismatch`。本章示例未附加任何 VpcAssociationPolicy。
- **IAMAuthPolicy 状态。** 从 v2.1.4 开始，针对 Route 的策略只会写入此控制器管理的 VPC Lattice 服务；对于其他服务，状态会显示 `Accepted=False`，原因是 `Conflicted`。现在，若策略的目标资源已删除，状态会报告 `Accepted=False`。从 v2.4.0 开始，如果 VPC Lattice 拒绝策略文档（例如，主体不存在），则会显示 `Accepted=False`，原因是 `Invalid`，且先前已接受的策略仍然生效。每次编辑策略后都要检查状态。
- **Route 注解。** `application-networking.k8s.aws/idle-timeout-seconds`（v2.1.4，适用于 HTTPRoute、GRPCRoute 和 TLSRoute）用于设置 Route 服务的空闲连接超时；控制器文档规定的范围是 60 到 600 秒，VPC Lattice 默认值为 60。删除注解会保留最后一次应用的值。`application-networking.k8s.aws/dns-endpoint: disabled`（v2.2.0）会停止控制器对 Route 的 `DNSEndpoint` 进行管理，并删除现有的、由控制器拥有的 DNSEndpoint；只有在 ExternalDNS 使用 `--policy=sync` 时，才会删除 DNS 记录。

v2.1.3 和 v2.4.0 的建议 IAM 策略文件完全相同，且这两个版本之间只有 VpcAssociationPolicy 这一 CRD 发生了变化。

### 创建服务网络

请在 **CLI 或 CloudFormation** 中择一使用，不要同时使用两者管理同一网络。CLI 示例会创建一个 `AWS_IAM` 网络。在适用的 Allow 策略安装并传播之前，请求会被拒绝。

将以下内容保存为 `api-auth-policy.json`，并替换账户和调用方角色。该网络策略有意仅允许访问此演示的 `/api` 端点及其子路径。生产网络需要经过审核的策略，以涵盖其预期服务和调用方。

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

```bash
aws vpc-lattice create-service-network --name "$NETWORK_NAME" \
  --auth-type AWS_IAM > service-network.json
export SERVICE_NETWORK_ID="$(python3 -c \
  'import json; print(json.load(open("service-network.json"))["id"])')"
export SERVICE_NETWORK_ARN="$(python3 -c \
  'import json; print(json.load(open("service-network.json"))["arn"])')"

aws vpc-lattice create-service-network-vpc-association \
  --service-network-identifier "$SERVICE_NETWORK_ID" \
  --vpc-identifier "$VPC_ID" --security-group-ids "$ASSOCIATION_SG_ID"

# Save the reviewed policy below as api-auth-policy.json, then compact it.
python3 -c 'import json; print(json.dumps(json.load(open("api-auth-policy.json")),separators=(",",":")))' \
  > api-auth-policy.compact.json
aws vpc-lattice put-auth-policy --resource-identifier "$SERVICE_NETWORK_ID" \
  --policy file://api-auth-policy.compact.json
aws vpc-lattice get-service-network --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice get-auth-policy --resource-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice list-service-network-vpc-associations \
  --service-network-identifier "$SERVICE_NETWORK_ID"
```

在公开某条路由之前，请确认关联状态为 `ACTIVE`、网络仍使用 `authType: AWS_IAM`，并且 `get-auth-policy` 返回预期策略。策略传播可能需要几分钟。

等效的**网络和关联** CloudFormation 模板如下：

```yaml
AWSTemplateFormatVersion: '2010-09-09'
Description: VPC Lattice service network and client VPC association
Parameters:
  NetworkName:
    Type: String
    Default: my-network
    MinLength: 3
    MaxLength: 63
    AllowedPattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
    Description: Must match the Kubernetes Gateway name
  VpcId:
    Type: AWS::EC2::VPC::Id
    Description: VPC containing the intended clients
  AssociationSecurityGroupIds:
    Type: List<AWS::EC2::SecurityGroup::Id>
    Description: Existing security groups allowing approved clients on listener ports
Resources:
  ServiceNetwork:
    Type: AWS::VpcLattice::ServiceNetwork
    Properties:
      Name: {Ref: NetworkName}
      AuthType: AWS_IAM
  ClientAssociation:
    Type: AWS::VpcLattice::ServiceNetworkVpcAssociation
    Properties:
      ServiceNetworkIdentifier: {Ref: ServiceNetwork}
      VpcIdentifier: {Ref: VpcId}
      SecurityGroupIds: {Ref: AssociationSecurityGroupIds}
Outputs:
  ServiceNetworkArn:
    Description: ARN used for authorization and sharing
    Value: {Fn::GetAtt: [ServiceNetwork, Arn]}
  ServiceNetworkId:
    Description: ID used with VPC Lattice API operations
    Value: {Fn::GetAtt: [ServiceNetwork, Id]}
```

此模板不会附加身份验证策略。请在相同的资源管理模式中添加身份验证策略资源，或在测试请求之前显式应用经过审核的网络策略。从堆栈输出中获取网络 ID/ARN。请先验证模板并检查变更集再进行部署；此示例不会创建 VPC 或其安全组。

### Gateway 和应用程序

将以下内容保存并应用为 `gateway.yaml`。Gateway 名称必须与上文创建的 `my-network` 一致。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lattice-demo
---
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: amazon-vpc-lattice
spec:
  controllerName: application-networking.k8s.aws/gateway-api-controller
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: my-network
  namespace: lattice-demo
spec:
  gatewayClassName: amazon-vpc-lattice
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - name: unused
```

`certificateRefs: [{name: unused}]` 遵循此控制器所记录的配置方式：它满足 Gateway API 的 TLS 配置要求，但此控制器不会读取其中的 Kubernetes TLS Secret。若未指定自定义主机名，Lattice 会为其生成的域名提供证书。这是**特定于控制器**的做法，不是可移植的证书管理方案。

将以下内容保存为 `stable.yaml`。它会配置 NGINX 实际侦听 8080 并提供 `/health`；仅声明 `containerPort` 并不会实现这两项功能。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: service-stable
  namespace: lattice-demo
data:
  nginx.conf: |
    worker_processes 1;
    pid /tmp/nginx.pid;
    error_log stderr notice;
    events { worker_connections 1024; }
    http {
        access_log /dev/stdout;
        default_type application/json;
        client_body_temp_path /tmp/client_temp;
        proxy_temp_path /tmp/proxy_temp;
        fastcgi_temp_path /tmp/fastcgi_temp;
        uwsgi_temp_path /tmp/uwsgi_temp;
        scgi_temp_path /tmp/scgi_temp;
        server {
            listen 8080;
            location = /health { return 200 '{"status":"ok"}\n'; }
            location = /api { return 200 '{"version":"stable"}\n'; }
            location /api/ { return 200 '{"version":"stable"}\n'; }
            location / { return 404 '{"error":"not found"}\n'; }
        }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-stable
  namespace: lattice-demo
spec:
  replicas: 2
  selector:
    matchLabels: &id001
      app: lattice-demo
      version: stable
  template:
    metadata:
      labels: *id001
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 101
        runAsGroup: 101
        fsGroup: 101
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: app
        image: nginx:1.30.6-alpine@sha256:970364228b1e4f932abc22d321932816782cca8a20b85a77552a7cfe9acfb3b5
        command:
        - nginx
        args:
        - -c
        - /etc/lattice/nginx.conf
        - -g
        - daemon off;
        ports:
        - name: http
          containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: http
          periodSeconds: 5
        resources:
          requests:
            cpu: 50m
            memory: 32Mi
          limits:
            cpu: 250m
            memory: 64Mi
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        volumeMounts:
        - name: config
          mountPath: /etc/lattice
          readOnly: true
        - name: tmp
          mountPath: /tmp
      volumes:
      - name: config
        configMap:
          name: service-stable
      - name: tmp
        emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: service-stable
  namespace: lattice-demo
spec:
  selector:
    app: lattice-demo
    version: stable
  ports:
  - name: http
    port: 8080
    targetPort: http
```

使用相同的三个对象创建 `canary.yaml`，将所有 `service-stable` 名称改为 `service-canary`，将 selector/template 中的两个 `version: stable` 标签都改为 `version: canary`，并将 JSON 响应值 `"stable"` 改为 `"canary"`。`app: lattice-demo`、端口和健康检查端点保持不变。在 `lattice-demo` 中应用这两个文件。固定的镜像包含 Linux AMD64 和 ARM64 变体。资源请求和副本数是演示设置，并非经过测量的生产环境容量配置。

保存并应用以下 `TargetGroupPolicy`；另外创建等效的 `canary-health` 策略，并将目标设为 `service-canary`。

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

此 CRD 使用 `intervalSeconds`、`timeoutSeconds` 和 `statusMatch`。AWS CLI 使用不同的字段名称，稍后会展示。更改协议/版本可能会替换目标组；删除策略会还原其设置，包括默认的 HTTP/HTTP1 行为。

## 服务管理

### 通过 HTTPRoute 创建服务

将以下内容保存为 `api-route.yaml`。同时将下方的 IAMAuthPolicy 保存为 `api-iam.yaml`。先应用应用程序和健康检查策略，然后应用路由和身份验证策略。在协调过程创建并保护路由的服务期间，请保持网络层的 `AWS_IAM` 策略有效。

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

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: IAMAuthPolicy
metadata:
  name: api-caller
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: api
  policy: '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":"arn:aws:iam::123456789012:role/MyAppRole"},"Action":"vpc-lattice-svcs:Invoke","Resource":"*","Condition":{"StringLike":{"vpc-lattice-svcs:RequestPath":["/api","/api/*"]}}}]}'
```

`spec.policy` 是 JSON **字符串**。此 CRD 会在目标服务上启用 `AWS_IAM`；身份验证类型注解或包含策略的 ConfigMap 都不能替代它。若策略的目标是 `Gateway`，则会管理网络策略，因此在本示例中不能让它与外部管理的网络策略相冲突。

请检查 `Accepted` / `ResolvedRefs` 和策略状态、相关 AWS 资源状态以及后端就绪情况。`kubectl apply` 成功并不能证明云端协调或日志交付已成功。

```bash
kubectl -n lattice-demo get gateway my-network -o yaml
kubectl -n lattice-demo get httproute api -o yaml
kubectl -n lattice-demo get iamauthpolicy api-caller -o yaml
kubectl -n lattice-demo get endpointslices \
  -l kubernetes.io/service-name=service-stable
kubectl -n lattice-demo rollout status deployment/service-stable --timeout=120s
kubectl -n lattice-demo rollout status deployment/service-canary --timeout=120s

export SERVICE_DNS="$(kubectl -n lattice-demo get httproute api \
  -o jsonpath='{.metadata.annotations.application-networking\.k8s\.aws/lattice-assigned-domain-name}')"
test -n "$SERVICE_DNS"
# A caller inside the associated VPC, with MyAppRole credentials, runs:
lattice-client/bin/python lattice_get.py --region "$AWS_REGION" "https://${SERVICE_DNS}/api"
```

运行最后一条命令前，请先按照下一节设置签名客户端。请在获授权的网络位置使用**调用方角色**凭证运行。除了 AWS 凭证外，工作站还需要适当的网络路径。

### 签名 HTTPS 客户端

将以下内容保存为 `lattice_get.py`。它使用默认 AWS 凭证提供链，为每个请求冻结凭证，针对 **`vpc-lattice-svcs`** 进行签名，并按 VPC Lattice 要求设置 **`UNSIGNED-PAYLOAD`**。它会验证 TLS，不会携带过期签名跟随重定向，也不会自动重试请求。

```python
import argparse
import ssl
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.exceptions import BotoCoreError
from botocore.session import Session


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def signed_request(url: str, region: str, credentials) -> Request:
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username
            or parts.password or parts.fragment):
        raise ValueError("Use an HTTPS URL without user info or a fragment")
    request = AWSRequest(method="GET", url=url, headers={
        "x-amz-content-sha256": "UNSIGNED-PAYLOAD",
    })
    request.context["payload_signing_enabled"] = False
    SigV4Auth(credentials, "vpc-lattice-svcs", region).add_auth(request)
    return Request(url, method="GET", headers=dict(request.headers.items()))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", required=True)
    parser.add_argument("url")
    args = parser.parse_args()
    try:
        provider = Session().get_credentials()
        if provider is None:
            raise ValueError("No AWS credentials available")
        request = signed_request(args.url, args.region, provider.get_frozen_credentials())
        opener = build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(request, timeout=10) as response:
            print(response.status)
            print(response.read(1048576).decode("utf-8", errors="replace"))
        return 0
    except HTTPError as exc:
        print(f"HTTP {exc.code}; check the policy and access logs", file=sys.stderr)
    except (URLError, BotoCoreError, ValueError) as exc:
        print(f"Request failed: {type(exc).__name__}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
```

```bash
python3.12 -m venv lattice-client
lattice-client/bin/python -m pip install 'botocore==1.43.93'
lattice-client/bin/python lattice_get.py --region "$AWS_REGION" "https://${SERVICE_DNS}/api"
```

此仅支持 GET 的示例已使用 Python 3.12 和 botocore 1.43.93 检查。工作负载应使用已配置的 Pod Identity 或 IRSA 凭证。不要将静态凭证或签名标头复制到清单、日志或支持工单中。VPC Lattice 也支持 SigV4A；此示例使用区域性 SigV4。

### 直接使用 AWS API 管理

以下是独立管理资源的**替代方案**。请使用可达且稳定的后端 IP，并确保其在 8080 端口提供 HTTP 服务和 `/health`；若使用临时 Pod IP，则需要控制器跟踪 IP 的更换。不要手动更改由 HTTPRoute 所有的服务，并指望控制器保留更改。

```bash
# Separate API-managed example; do not use for controller-managed resources.
export TARGET_IP=10.0.1.25
export TARGET_GROUP_ID="$(aws vpc-lattice create-target-group \
  --name api-manual --type IP \
  --config "{\"port\":8080,\"protocol\":\"HTTP\",\"protocolVersion\":\"HTTP1\",\"vpcIdentifier\":\"${VPC_ID}\"}" \
  --query id --output text)"
aws vpc-lattice register-targets --target-group-identifier "$TARGET_GROUP_ID" \
  --targets "id=$TARGET_IP,port=8080"
export SERVICE_ID="$(aws vpc-lattice create-service \
  --name api-manual --auth-type AWS_IAM --query id --output text)"
aws vpc-lattice put-auth-policy --resource-identifier "$SERVICE_ID" \
  --policy file://api-auth-policy.compact.json
export LISTENER_ID="$(aws vpc-lattice create-listener \
  --service-identifier "$SERVICE_ID" --name https --protocol HTTPS --port 443 \
  --default-action "{\"forward\":{\"targetGroups\":[{\"targetGroupIdentifier\":\"${TARGET_GROUP_ID}\",\"weight\":1}]}}" \
  --query id --output text)"
aws vpc-lattice create-service-network-service-association \
  --service-identifier "$SERVICE_ID" --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice list-targets --target-group-identifier "$TARGET_GROUP_ID"
aws vpc-lattice get-service --service-identifier "$SERVICE_ID" --query dnsEntry
```

调用所发现的 HTTPS 域名前，请等待目标变为健康状态且关联变为活动状态。此示例对生成的域名使用 AWS 托管证书，而非自定义域名。

### 更新和删除服务

对于由 Kubernetes 管理的资源，请更改 Route、后端工作负载或策略清单，并验证协调结果。对于由 API 管理的资源，请使用相应的更新 API 并检查更新后的状态。请从响应中获取资源 ID，不要选择账户中的第一个服务。

删除之前，请找出所有使用方、网络关联、侦听器/规则、目标组引用和资源所有权。按依赖关系顺序移除指定的路由/服务关联和服务资源，然后移除不再使用的目标组。共享的 Gateway/网络可能会影响其他命名空间或账户。请保留控制器，直到 Finalizer 和云端清理工作完成；不要执行范围过大的删除操作。

**删除 IAMAuthPolicy 会先在其目标上禁用 IAM 身份验证（设为 `NONE`），然后才解除策略关联。** 这不是拒绝访问或安全回滚授权的方式。移除服务时应保留限制严格的策略，并验证仍然有效的网络/服务控制措施。

## 路由和流量管理

### 路径和标头匹配

上述路由会匹配 `/api` 及其路径子树。若要添加显式的基于标头的金丝雀规则，请将**同一个** HTTPRoute 替换为以下内容：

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
      headers:
      - name: x-version
        value: canary
    backendRefs:
    - name: service-canary
      port: 8080
      weight: 1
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

控制器文档说明，路径匹配不区分大小写；每条规则最多可配置一个方法匹配和五个标头匹配，且不支持查询参数匹配。不要假设所有 Gateway API 过滤器或匹配项都已实现。单独的 HTTPRoute 会创建另一个 Lattice 服务/域名，而不会自动向第一个服务添加规则。

### 加权路由

`backendRefs.weight: 90` 和 `10` 是原生 Gateway API 配置，无需加权路由注解。它们表示相对流量分配比例，而不是十个请求中的精确分配结果。在增加金丝雀权重之前，请针对适当的样本量验证两个版本的端点、运行状况、错误和延迟。

对于独立管理的 AWS 资源：

```bash
# TG_STABLE and TG_CANARY are existing target groups managed by this API workflow.
aws vpc-lattice create-rule --service-identifier "$SERVICE_ID" \
  --listener-identifier "$LISTENER_ID" --name api-canary --priority 10 \
  --match '{"httpMatch":{"pathMatch":{"match":{"prefix":"/api"},"caseSensitive":false}}}' \
  --action "{\"forward\":{\"targetGroups\":[{\"targetGroupIdentifier\":\"${TG_STABLE}\",\"weight\":90},{\"targetGroupIdentifier\":\"${TG_CANARY}\",\"weight\":10}]}}"
```

CLI 的前缀匹配采用词法前缀；请将其边界行为与 Kubernetes `PathPrefix` 语义分别审核。路由匹配不是授权边界。不要通过路径路由测试来证明 IAM 策略覆盖了所有规范化或编码后的路径变体。

### 运行状况检查

Kubernetes 示例使用 `TargetGroupPolicy`。等效的 API 更新如下：

```bash
aws vpc-lattice update-target-group --target-group-identifier "$TARGET_GROUP_ID" \
  --health-check '{"enabled":true,"protocol":"HTTP","protocolVersion":"HTTP1","port":8080,"path":"/health","healthCheckIntervalSeconds":30,"healthCheckTimeoutSeconds":5,"healthyThresholdCount":2,"unhealthyThresholdCount":2,"matcher":{"httpCode":"200"}}'
```

运行状况检查根据阈值评估就绪状态；它不能保证可用性或零停机时间。HTTP1 目标组默认启用运行状况检查，而 HTTP2 需要明确考虑此配置。gRPC 目标使用 HTTP1/HTTP2 运行状况检查；Lambda/ALB 目标类型的运行状况检查行为不同。请检查当前的目标类型文档，不要将 Pod 示例用于所有目标。

## 安全和身份验证

### 身份验证策略和调用方权限

`put-auth-policy` / `get-auth-policy` 用于管理调用授权。`put-resource-policy` 是不同的管理/共享 API。调用方应使用 **`vpc-lattice-svcs:Invoke`** 操作。

当网络和服务都使用 `AWS_IAM` 时，调用方的身份策略以及**两项**适用的身份验证策略都必须允许访问。显式 Deny 优先级最高。某个资源上的 `NONE` 不会取消另一个资源的 IAM 要求。直接访问 Kubernetes ClusterIP/Pod IP 会绕过 Lattice 身份验证；请使用适当的网络和应用程序控制措施来保护这些路径。

`StringEquals` 不会将 `/api/*` 解释为通配符。此示例使用 `StringLike`，并同时包含 `/api` 和 `/api/*`。IAM 条件匹配与应用程序路径规范化可能不同于控制器的路由行为。对于管理功能，最好使用仅限管理角色访问的专用服务并保留应用程序授权；不要添加宽泛的通用 Allow，然后假设路径通配符可以保护所有路径别名。

### 跨账户访问

RAM 共享允许与共享实体建立关联；本身并不会授予应用程序调用权限。网络/服务身份验证策略、调用方权限、关联安全组和网络路径仍必须允许请求通过。

```bash
# Owner account: choose a verified account ID or the actual Organizations ARN.
export CONSUMER_ACCOUNT_ID=111122223333
aws ram create-resource-share --name lattice-network-share \
  --resource-arns "$SERVICE_NETWORK_ARN" --principals "$CONSUMER_ACCOUNT_ID"

# Consumer account: inspect invitations only when the sharing mode requires one.
aws ram get-resource-share-invitations
# After verifying the owner, resources, and intended permissions:
aws ram accept-resource-share-invitation \
  --resource-share-invitation-arn "$VERIFIED_INVITATION_ARN"

# Run with consumer credentials and that account's VPC/security group values.
aws vpc-lattice create-service-network-vpc-association \
  --service-network-identifier "$SERVICE_NETWORK_ARN" \
  --vpc-identifier "$CONSUMER_VPC_ID" \
  --security-group-ids "$CONSUMER_ASSOCIATION_SG_ID"
```

启用 Organizations 共享后，组织内的使用方无需邀请即可获得访问权限。其他受支持的共享方式则需要接受邀请。若要与组织或 OU 共享，请使用 Organizations 提供的**实际 ARN**，其中应包含管理账户标识符，不要根据成员账户 ID 自行拼接。

所有者可以共享服务、网络和资源配置，但不能将单个 IAM 角色作为 RAM 使用方进行共享。停止共享会阻止新建关联，但**不会删除现有关联**。撤销访问权限时，请明确检查并处理这些关联。

### 2026 年 11 月更新：共享子网中的资源网关和可编辑的私有 DNS

VPC Lattice 用户指南的[文档历史记录](https://docs.aws.amazon.com/vpc-lattice/latest/ug/doc-history.html)记录了资源访问模型的以下变更：

- **共享 VPC 子网中的资源网关（2026 年 11 月 10 日）。** 子网共享给参与账户后，该参与账户可以在其中创建资源网关，且只有网关所有者可以为该网关创建资源配置。参与账户必须指定至少一个由其拥有的安全组；VPC 的默认安全组和共享安全组都会被拒绝。IP 和 CIDR 目标必须位于共享给该参与账户的子网中（每个 CIDR 必须位于单个子网内）；通过 ARN 指定的 RDS 目标必须位于网关所有者的账户中；共享子网之外的资源则需通过域名目标访问。VPC 所有者无法查看或修改这些网关；每个 VPC 的资源网关配额由 VPC 所有者账户统计，且只能由该账户申请提高。
- **创建后修改私有 DNS 设置（2026 年 11 月 17 日）。** 创建资源 VPC 端点、服务网络 VPC 端点和服务网络 VPC 关联后，现在可以启用或禁用私有 DNS，并更改私有 DNS 首选项和指定的域名。对于关联，请使用 `aws vpc-lattice update-service-network-vpc-association`，并指定 `--private-dns-enabled` 或 `--no-private-dns-enabled` 以及 `--dns-options`。传入 `--dns-options` 时，请包含所有要保留的选项，因为省略的选项会重置为默认值。禁用私有 DNS 会影响此后连接的资源配置；现有记录会一直保留，直到资源配置断开连接或关联被删除。创建后也可以更改资源网关的 Resource Config DNS Resolution 设置。
- **网络所有者的设置优先。** 服务网络资源关联的私有 DNS 设置会覆盖服务网络端点或 VPC 关联的设置。如果所有者将其设为禁用，则 VPC Lattice 不会在任何已连接 VPC 中为该资源配置预置私有托管区（该指南于 2026 年 11 月 26 日进一步明确了这一点）。

### TLS 和自定义域名

示例 Gateway 只公开 HTTPS。若要使用自定义主机名，请使用该主机名创建服务、获取匹配的 ACM 证书，并将 DNS 配置为指向实际分配的域名。每个服务只支持一个自定义域名，且服务创建后无法更改。

对于控制器，请设置 HTTPRoute 的 `spec.hostnames` 和 Gateway 侦听器的 `tls.options["application-networking.k8s.aws/certificate-arn"]`，或使用文档说明的 ACM 发现功能。不要将私钥放入注解中。ExternalDNS 自动化还需要其控制器、权限和 DNSEndpoint CRD；仅设置主机名并不能证明 DNS 记录已存在。

```bash
# For an API-managed service created with the required custom domain name:
aws vpc-lattice update-service --service-identifier "$SERVICE_ID" \
  --certificate-arn "$ACM_CERTIFICATE_ARN"
# Create an HTTPS listener separately if the service does not already have one.
# create-listener uses --protocol HTTPS; there is no --tls mode=STRICT option.
```

面向客户端的 HTTPS 和后端 TLS 是彼此独立的。使用 `protocol: HTTPS` 的后端 `TargetGroupPolicy` 还要求后端实际支持 TLS，并且 HTTPS 运行状况检查与之兼容。VPC Lattice **不会验证后端证书**；这只能加密连接，不能验证后端证书的身份。如果预期采用的是 TLSRoute/TLS 透传模型，请使用该独立模型并审核其功能限制。

## 监控和日志记录

### CloudWatch 指标、控制面板和告警

服务指标使用 **`AWS/VpcLattice`** 命名空间：

| 指标 | 含义 / 统计方式 |
|---|---|
| `TotalRequestCount` | 请求数；`Sum` |
| `HTTPCode_4XX_Count` | 4xx 响应数；`Sum` |
| `HTTPCode_5XX_Count` | 5xx 响应数；`Sum` |
| `RequestTime` | 请求耗时，单位为**毫秒**；平均值或适当的百分位数 |

服务指标使用 `Service` 维度，可选 `AvailabilityZone`；目标组指标使用 `TargetGroup`。`ServiceName=my-service` 这样的名称无法标识这些指标。请查找实际维度值/集合：

```bash
aws cloudwatch list-metrics --namespace AWS/VpcLattice \
  --metric-name HTTPCode_5XX_Count --dimensions Name=Service > metrics.json
python3 - <<'PY'
import json
for metric in json.load(open("metrics.json"))["Metrics"]:
    print(json.dumps(metric["Dimensions"]))
PY
```

流量产生指标后，请选择目标服务的**服务级**维度数组，并将其保存为 `service-dimensions.json`。不要随意选择第一个结果，也不要混用可用区指标和聚合指标。请确认标识符与正在监控的服务一致。使用以下内容创建 `dashboard.json`：

```python
import json
import os

dimensions = json.load(open("service-dimensions.json"))
if {d["Name"] for d in dimensions} != {"Service"}:
    raise ValueError("Select the service-wide metric, without AvailabilityZone")
pairs = [item for d in dimensions for item in (d["Name"], d["Value"])]
dashboard = {"widgets": [{
    "type": "metric", "width": 12, "height": 6,
    "properties": {
        "title": "VPC Lattice requests and errors",
        "region": os.environ["AWS_REGION"], "period": 60, "stat": "Sum",
        "metrics": [["AWS/VpcLattice", name, *pairs] for name in
                    ("TotalRequestCount", "HTTPCode_4XX_Count", "HTTPCode_5XX_Count")],
    },
}]}
with open("dashboard.json", "w") as output:
    json.dump(dashboard, output)
```

```bash
aws cloudwatch put-dashboard --dashboard-name VPCLattice \
  --dashboard-body file://dashboard.json
aws cloudwatch put-metric-alarm --alarm-name LatticeApi5xx \
  --namespace AWS/VpcLattice --metric-name HTTPCode_5XX_Count \
  --dimensions file://service-dimensions.json \
  --statistic Sum --period 60 --evaluation-periods 3 --datapoints-to-alarm 2 \
  --threshold 5 --comparison-operator GreaterThanThreshold \
  --treat-missing-data missing
```

该告警表示**三个周期中有两个周期每分钟 5xx 响应数超过五个**，而不是 5% 的错误率。如需通知，请另行配置经过审核的告警操作。此处显式指定了缺失数据的处理方式：流量开始后才会发布指标，不能默默将 NoData 当作健康证明。控制面板和告警设置仅为示例，并非针对特定工作负载的 SLO。

### 2026 年 11 月更新：VPC 资源的 CloudWatch 指标

根据 [2026 年 11 月 20 日的公告](https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-lattice-cloudwatch-metrics/)，VPC Lattice 现在会发布资源访问模型中 TCP 流量的 CloudWatch 指标；此前这类流量主要只能通过资源访问日志查看。这些指标与上述服务指标使用相同的 `AWS/VpcLattice` 命名空间，但维度不同：

- **资源所有者。** 拥有资源网关的账户会收到 `BytesProcessed`、`NewFlows`、`ActiveFlows`、`PacketsDropped` 和 `PortAllocationErrors` 指标。如果网关位于共享子网中，则所有者是参与账户，而不是 VPC 所有者。维度集合为 `Resource Gateway Id`、`Resource Configuration Id`、`Service Network Resource Association Id` 或 `VPC Endpoint Association Id`，每项均可选 `AvailabilityZone`；不同集合中的维度不能组合。
- **使用方。** 拥有资源 VPC 端点、服务网络 VPC 端点或服务网络 VPC 关联的账户，会按 `VPC Endpoint Id` 或 `Service Network VPC Association Id` 收到 `BytesProcessed`、`NewFlows`、`ActiveFlows` 和 `PacketsDropped` 指标；每项均可选 `AvailabilityZone`。公告建议在新流量降至零或丢包增加时设置告警。服务网络所有者不会收到上述任一组指标。
- **解读。** 只有在有流量的一分钟周期内，才会报告这些资源指标，因此应像上文的告警一样，谨慎选择缺失数据的处理方式。公告指出，`PortAllocationErrors` 表明每个 ENI 需要更多 IPv4 地址；用户指南的指标参考则称，数值上升通常意味着资源网关需要增加每个 ENI 的 IPv4 地址或增加可用区，而这两项都无法在现有网关上更改。请使用所需设置创建新网关，并在其上重新创建资源配置。

所有提供 VPC Lattice 的区域均可使用这些指标。

### 访问日志

对于 CloudWatch Logs，请使用现有目标位置，或创建具有保留策略的专用日志组：

```bash
export LOG_GROUP=/aws/vendedlogs/vpc-lattice/api
aws logs create-log-group --log-group-name "$LOG_GROUP"
aws logs put-retention-policy --log-group-name "$LOG_GROUP" --retention-in-days 30
export LOG_DESTINATION_ARN="arn:aws:logs:${AWS_REGION}:${AWS_ACCOUNT_ID}:log-group:${LOG_GROUP}:*"

# API-managed service only; for an HTTPRoute use AccessLogPolicy below instead.
aws vpc-lattice create-access-log-subscription \
  --resource-identifier "$SERVICE_ID" --destination-arn "$LOG_DESTINATION_ARN"
```

执行设置的主体还需要文档规定的日志交付权限。如果设置主体具有必要权限，AWS 可以创建/更新日志资源策略；否则请预先配置该策略。请验证 `delivery.logs.amazonaws.com` 权限以及源账户/源 ARN 条件。

对于由 Kubernetes 管理的路由，请使用以下配置，**不要**再创建相互冲突的 CLI 订阅：

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: AccessLogPolicy
metadata:
  name: api-logs
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: api
  destinationArn: arn:aws:logs:us-west-2:123456789012:log-group:/aws/vendedlogs/vpc-lattice/api:*
```

请替换 ARN，并确认策略状态以及实际交付的事件。策略可以将 Gateway 作为网络日志的目标，或将 Route 作为服务日志的目标。对于每种受支持的目标类型，每个目标只能配置一个目的地。

对于 S3，请使用经过审核的目标存储桶，并启用 Block Public Access，配置加密、保留/生命周期规则和适当的交付权限：

```bash
# Existing reviewed destination bucket; no policy is overwritten by this snippet.
aws vpc-lattice create-access-log-subscription \
  --resource-identifier "$SERVICE_ID" --destination-arn "$LOG_BUCKET_ARN"
```

S3 交付需要为 `delivery.logs.amazonaws.com` 配置文档规定的 `s3:GetBucketAcl` 和 `s3:PutObject` 权限、交付前缀、`aws:SourceAccount` 和 `aws:SourceArn` 条件。现有策略必须合并，不能覆盖。SSE-KMS 需要受支持的客户托管密钥及其交付密钥策略。`--destination-name` 不是访问日志订阅的参数。

### 日志分析和跟踪

HTTP 服务访问日志包含 `sourceIpPort`、`requestMethod`、`requestPath`、`responseCode`、`durationMS`、`callerPrincipal` 和 `authDeniedReason` 等字段。资源/TCP 日志使用不同的数据模式。

```bash
END_TIME="$(python3 -c 'import time; print(int(time.time()))')"
START_TIME="$((END_TIME - 3600))"
QUERY_ID="$(aws logs start-query --log-group-name "$LOG_GROUP" \
  --start-time "$START_TIME" --end-time "$END_TIME" \
  --query-string 'fields @timestamp, sourceIpPort, requestMethod, requestPath, responseCode, durationMS, callerPrincipal, authDeniedReason | filter responseCode >= 400 | sort @timestamp desc | limit 100' \
  --query queryId --output text)"
aws logs get-query-results --query-id "$QUERY_ID"
# Repeat get-query-results until Complete; Failed/Cancelled/Timeout are errors.
```

VPC Lattice 没有 `update-service --tracing-config` 选项，也没有可自动为应用程序添加 X-Ray 插桩的控制器注解。请使用 OpenTelemetry/ADOT 或相应的跟踪 SDK 为应用程序添加插桩，传播跟踪上下文，并配置导出/采样。将应用程序跟踪与访问日志和请求 ID 关联起来；客户端提供的请求 ID 不是经过身份验证的身份。

## 最佳实践

- **设计和所有权：** 使用清晰的网络/服务命名和环境边界。考虑跨命名空间的同名 Gateway、共享网络的使用方、配额，以及每项策略和关联的所有权。
- **部署：** 保持稳定版和金丝雀后端可以独立选择。在调整权重前检查端点、目标运行状况和授权。记录回滚条件并保留最近一次已知配置。
- **性能：** 使用有界超时和适当的连接复用。确保健康检查端点轻量且有意义。只有在应用程序语义允许时才进行缓存或批处理。仅启用缓存不会使私有 Lattice 服务变成 CDN 源站。
- **安全：** 分离管理角色和调用方角色；不要将凭证放入清单。测试允许和拒绝的角色、根路径和子路径、直接后端访问以及 TLS 行为。不要删除 IAM 策略 CRD 来拒绝流量。
- **可观测性：** 分别监控请求数、错误数/错误率、延迟、目标运行状况和遥测缺失情况。按要求的周期保留访问日志，并明确为应用程序添加跟踪插桩。
- **成本：** 根据所选模型检查当前区域内的服务/资源、请求、数据处理、端点和日志费用。使用标签，仅删除已确认未使用的资源，并将后端自动扩缩与托管 Lattice 数据平面分别进行容量配置。

## 故障排除

请使用控制器注解/状态和 AWS 资源清单中的标识符。不要假设直接调用 API 的示例中的 `$SERVICE_ID` 就是 Kubernetes 路由的服务。

```bash
aws vpc-lattice list-service-network-vpc-associations \
  --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice list-service-network-service-associations \
  --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice get-service --service-identifier "$SERVICE_ID"
aws vpc-lattice get-auth-policy --resource-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice get-auth-policy --resource-identifier "$SERVICE_ID"
aws vpc-lattice list-listeners --service-identifier "$SERVICE_ID"
aws vpc-lattice list-rules --service-identifier "$SERVICE_ID" \
  --listener-identifier "$LISTENER_ID"
aws vpc-lattice get-target-group --target-group-identifier "$TARGET_GROUP_ID"
aws vpc-lattice list-targets --target-group-identifier "$TARGET_GROUP_ID"
```

| 症状 | 检查项 |
|---|---|
| DNS/连接故障 | 实际分配的 DNS、客户端 VPC 关联或端点路径、关联状态、安全组、NACL、Pod 可达性 |
| 403/身份验证失败 | 调用方角色、凭证过期情况和签名区域/服务、`UNSIGNED-PAYLOAD`、两个身份验证层、策略传播情况、拒绝原因日志字段 |
| 路由或版本错误 | 路由条件、侦听器/规则优先级和匹配项、目标组成员、权重、不同 Route 的域名 |
| 目标不健康 | 实际侦听端口、`/health`、HTTP 与 HTTPS、就绪状态、安全组、目标类型和运行状况检查阈值 |
| 没有日志/指标 | 目标权限和交付状态、指标维度是否正确、是否产生初始流量、保留期、查询状态 |
| 控制器协调失败 | `manager` 日志、IAM 角色、EndpointSlices、CRD 版本兼容性、Webhook 和 leader-election 状态 |

使用有界指标时间间隔，不依赖仅适用于 GNU 的 `date -d`：

```bash
export METRIC_END="$(python3 -c 'from datetime import datetime,timezone; print(datetime.now(timezone.utc).isoformat())')"
export METRIC_START="$(python3 -c 'from datetime import datetime,timedelta,timezone; print((datetime.now(timezone.utc)-timedelta(hours=1)).isoformat())')"
aws cloudwatch get-metric-statistics --namespace AWS/VpcLattice \
  --metric-name HTTPCode_5XX_Count --dimensions file://service-dimensions.json \
  --start-time "$METRIC_START" --end-time "$METRIC_END" \
  --period 60 --statistics Sum
```

若 AWS 服务发生故障，请查看 AWS Health 和相关账户事件。账户特定的 API 访问和支持操作取决于适用的支持计划和端点。支持工单应包含经过审核的资源 ID、时间范围、故障症状和已遮蔽敏感信息的日志。请为该账户选择当前可用的服务/类别/严重性选项；不要粘贴硬编码了 `urgent` 的工单创建命令。

## 参考资料

- [VPC Lattice 概述](https://docs.aws.amazon.com/vpc-lattice/latest/ug/what-is-vpc-lattice.html)
- [服务网络关联](https://docs.aws.amazon.com/vpc-lattice/latest/ug/service-network-associations.html)
- [控制器 v2.4.0 安装](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/guides/deploy.md)
- [控制器 v2.1 升级要求](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/guides/upgrading-v2-0-x-to-v2-1-y.md)
- [控制器 API 参考](https://github.com/aws/aws-application-networking-k8s/tree/v2.4.0/docs/api-types)
- [控制器 HTTPS 和后端 TLS](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/guides/https.md)
- [VPC Lattice 身份验证策略](https://docs.aws.amazon.com/vpc-lattice/latest/ug/auth-policies.html)
- [签署请求](https://docs.aws.amazon.com/vpc-lattice/latest/ug/sigv4-authenticated-requests.html)
- [共享实体](https://docs.aws.amazon.com/vpc-lattice/latest/ug/sharing.html)
- [CloudWatch 指标](https://docs.aws.amazon.com/vpc-lattice/latest/ug/monitoring-cloudwatch.html)
- [访问日志](https://docs.aws.amazon.com/vpc-lattice/latest/ug/monitoring-access-logs.html)
- [CloudWatch Logs 交付权限](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/AWS-logs-infrastructure-CWL.html)
- [S3 交付权限](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/AWS-logs-infrastructure-S3.html)
- 控制器发行说明：[v2.1.4](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.1.4)、[v2.2.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.2.0)、[v2.3.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.3.0)、[v2.4.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.4.0)（访问日期：2026 年 12 月 19 日）
- [控制器 v2.4.0 `go.mod`（Gateway API 依赖项）](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/go.mod)（访问日期：2026 年 12 月 19 日）
- [控制器 ReferenceGrant 和升级指南](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/reference-grant.md)（访问日期：2026 年 12 月 19 日）
- [控制器 IAMAuthPolicy 状态](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/iam-auth-policy.md)（访问日期：2026 年 12 月 19 日）
- [控制器 HTTPRoute 注解](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/http-route.md)（访问日期：2026 年 12 月 19 日）
- [控制器 VpcAssociationPolicy](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/vpc-association-policy.md)（访问日期：2026 年 12 月 19 日）
- [Gateway API 发行版](https://github.com/kubernetes-sigs/gateway-api/releases)（访问日期：2026 年 12 月 19 日）
- [VPC Lattice 面向 VPC 资源的 CloudWatch 指标公告](https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-lattice-cloudwatch-metrics/)（访问日期：2026 年 12 月 19 日）
- [VPC Lattice 用户指南文档历史记录](https://docs.aws.amazon.com/vpc-lattice/latest/ug/doc-history.html)（访问日期：2026 年 12 月 19 日）
- [资源网关：共享子网注意事项](https://docs.aws.amazon.com/vpc-lattice/latest/ug/resource-gateway.html)及 [PrivateLink 指南版本](https://docs.aws.amazon.com/vpc/latest/privatelink/resource-gateway.html)（访问日期：2026 年 12 月 19 日）

## 测验

通过 [VPC Lattice 测验](../quizzes/networking/02-vpc-lattice-quiz.md)检验你的理解。
