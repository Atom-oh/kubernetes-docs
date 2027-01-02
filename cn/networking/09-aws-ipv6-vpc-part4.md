# AWS IPv6 和 VPC 连接（第 4 部分）：EKS IPv6 集群

> **最后更新**：2026年12月30日

本页将 VPC IPv6 与 EKS Pod 和 Service 地址及出口流量联系起来。集群创建 YAML 以及 VPC CNI 的安装和升级说明，请参阅 [Amazon VPC CNI 的 IPv6 部分](01-vpc-cni.md#ipv6-cluster-configuration)。CLI 命令均为**未执行的示例**。参考文档：[EKS IPv6](https://docs.aws.amazon.com/eks/latest/userguide/cni-ipv6.html)。

## 1. 先决条件和限制

- IP 地址族**只能在创建集群时选择**，之后无法更改。不能将 IPv4 集群升级为 IPv6 集群。
- EKS 不支持双栈 Pod 或 Service。Kubernetes 只会报告 Pod 和 Service 的 IPv6 地址。
- VPC 和子网需要同时具有 IPv4 和 IPv6 CIDR，且节点子网必须自动分配 IPv6 地址。
- 节点必须是基于 Nitro 的 EC2 实例或 Fargate。不支持 Windows、自定义网络、Outposts 和 FSx for Lustre。
- 在使用 VPC CNI 1.16.0 或更高版本、且节点为 EC2 的 IPv6 集群中，Pod 的安全组可用（[Pod 的安全组](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)）。
- CNI IAM 角色（或节点角色）需要配置[IPv6 IAM 策略](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html)。`AmazonEKS_CNI_Policy` 授予的是 IPv4 权限。

## 2. 地址分配

| 对象 | 地址 |
|---|---|
| 节点 | 同时具有 IPv4 和 IPv6 地址 |
| Pod（EC2 节点） | 从 ENI 上附加的 `/80` 前缀中分配地址，该前缀取自子网 IPv6 CIDR（IPv4 前缀委派使用 `/28`） |
| Pod（Fargate） | 从子网 CIDR 中分配 IPv6 地址。如果子网没有可用的 IPv4 地址，就无法调度新的 Pod |
| Service（ClusterIP） | EKS 从 `fc00::/7`（ULA）中选择一个地址范围；无法自行指定 |

在 IPv6 集群的 EC2 节点上，VPC CNI 仅使用前缀分配。一个 `/80` 所包含的地址远多于 ENI 的需求，因此 IP 耗尽不再限制 Pod 数量。节点的 CPU、内存和最大 Pod 数仍然会限制数量。托管节点组会计算推荐值；使用自定义 AMI 或自行管理节点时，则需要自行设置该值（[IPv6 最佳实践](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)）。

## 3. Pod 出口流量

![EKS 节点上的 Pod 具有 IPv6 地址和本地主机 IPv4 地址。发往 IPv6 目的地的流量使用 Pod 地址，经仅出站互联网网关离开；发往 IPv4 目的地的流量会通过 SNAT 转换为节点主 ENI 的 IPv4 地址，并经 NAT 网关离开。](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part4-0.svg)

- **IPv6 目的地**：Pod 的 IPv6 地址会保留，不会转换为节点地址。离开 VPC 后，流量会按照子网路由前往互联网网关或仅出站互联网网关。为私有节点子网设置 `::/0` → 仅出站互联网网关。
- **IPv4 目的地**：通过链式调用的 host-local CNI 插件为 Pod 分配辅助 IPv4 地址。该地址不会报告给控制平面，而是通过 SNAT 转换为节点主 ENI 的 IPv4 地址。因此，EKS IPv6 集群**不需要 DNS64 或 NAT64** 即可访问 IPv4 目的地。访问 IPv4 互联网目的地仍需要节点子网的 IPv4 路由（NAT 网关等）。

如果节点位于启用了 DNS64 的子网中，只有 IPv4 地址的名称会解析为 `64:ff9b::/96`，流量也会改走 NAT64 路径，而不是节点 SNAT。AWS 指出，上述节点 SNAT 模式要求在运行 EKS Pod 的子网上禁用 DNS64（[最佳实践](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)）。请确定预期使用哪条路径，并通过 Flow Logs 加以确认。

### 安全注意事项

- **NetworkPolicy 不适用于**经 IPv4 辅助接口传输的流量；策略适用于 Pod 的主接口（[网络策略](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)）。不要假设 IPv6 策略会阻止外部流量。
- 如果不需要 IPv4 出口流量，可将 VPC CNI 中的 `ENABLE_V4_EGRESS`，或将 EKS Auto Mode NodeClass 中的 [`enableV4Egress`](https://docs.aws.amazon.com/eks/latest/userguide/create-node-class.html)，设置为 `false`。默认情况下允许 IPv4 出口。请先检查 IPv4 依赖项。`ENABLE_V4_EGRESS` 需要 VPC CNI v1.15.1 或更高版本，且**只影响新创建的 Pod**，因此建议重启（或替换）节点以重新创建 Pod（[VPC CNI README](https://github.com/aws/amazon-vpc-cni-k8s/blob/master/README.md)）。
- 通过 IPv4 离开节点的 Pod 流量，在 Flow Logs 和外部日志中会显示为节点地址。IPv6 流量会保留 Pod 地址，因此应记录 Pod 的生命周期，以便追踪流量。

```yaml
# Example, not run: part of an EKS Auto Mode NodeClass
apiVersion: eks.amazonaws.com/v1
kind: NodeClass
metadata:
  name: ipv6-no-v4-egress
spec:
  advancedNetworking:
    enableV4Egress: false
  # required fields such as role and subnet selectors omitted
```

## 4. 负载均衡器

使用 [AWS Load Balancer Controller](03-aws-lb-controller.md) 2.3.1 或更高版本时，IPv6 Pod 只能以 **IP 目标模式**注册，不能使用实例模式。内部 ALB 示例：

```yaml
# Example, not run
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app
  annotations:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/ip-address-type: dualstack
spec:
  ingressClassName: alb
  rules:
  - http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: app
            port:
              number: 80
```

NLB 使用 `service.beta.kubernetes.io/aws-load-balancer-ip-address-type: dualstack` 注解。若要对外公开服务，可以考虑在 CloudFront VPC 源站后使用内部负载均衡器，而不是面向互联网的负载均衡器。

## 5. 验证命令

```bash
# Example, not run
aws eks describe-cluster --name example \
  --query 'cluster.kubernetesNetworkConfig'        # ipFamily, serviceIpv6Cidr
kubectl get pods -o wide                             # Pod IPv6 addresses
kubectl get svc -o custom-columns=NAME:.metadata.name,IP:.spec.clusterIP
kubectl exec deploy/app -- ip address show           # eth0 IPv6 and the IPv4 secondary interface
```

如果应用只绑定到 `0.0.0.0`，在 IPv6 集群中就无法通过就绪探测，也无法连接到 Service。请确认应用绑定到 `::`。

## 尚未验证

- Pod 的安全组如何应用于 Pod 的 IPv4 辅助接口。
- 每个 EKS 插件和集成服务是否都支持 IPv6。请检查所用的每个组件。

## 复习问题

[第 4 部分测验](../quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)

上一部分：[第 3 部分](09-aws-ipv6-vpc-part3.md)
