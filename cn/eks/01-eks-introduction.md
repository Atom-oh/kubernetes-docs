# EKS 简介

> **支持的版本**：Amazon EKS 标准支持版本 1.35–1.37；扩展支持版本 1.32–1.34（截至 2026 年 12 月 19 日核查）
> **最后更新**：2026 年 12 月 19 日

Amazon Elastic Kubernetes Service (EKS) 是一项用于在 AWS 上运行 Kubernetes 的托管服务。本章将介绍 EKS 的基本概念、架构，以及它与标准 Kubernetes 的区别。

## EKS 与 Kubernetes

EKS 是一项提供标准 Kubernetes API 的托管服务。有关 Kubernetes 基本概念和运行方式的详细信息，请参阅[《Kubernetes 简介》](../basics/04-kubernetes-introduction.md)文档。

### EKS 的主要优势

1. **托管控制平面**：AWS 负责管理 Kubernetes 控制平面的可用性和可扩展性
2. **增强的安全性**：通过与 AWS IAM 集成来实现身份验证和授权
3. **AWS 服务集成**：与其他 AWS 服务（ELB、ECR、IAM 等）无缝集成
4. **多种计算选项**：基于 EC2 的节点、EKS Auto Mode、Fargate 和 Hybrid Nodes。Bottlerocket 是一种节点操作系统，并非独立的计算服务
5. **自动扩缩**：支持通过 Cluster Autoscaler、Karpenter 等进行自动扩缩
6. **托管节点组**：自动管理节点生命周期

## EKS 架构和组件

Amazon EKS 的整体架构如下：

### 控制平面

EKS 提供高可用的控制平面。控制平面横跨多个可用区运行，由以下组件组成：

* **API Server**：公开 Kubernetes API 并处理与集群的交互。
* **etcd**：用于存储集群状态的分布式键值存储。
* **Controller Manager**：运行用于管理集群状态的控制器。
* **Scheduler**：将 Pod 分配到节点。

在 EKS 中，这些控制平面组件由 AWS 管理，因此用户无需直接管理它们。

### 数据平面

EKS 数据平面可通过以下选项进行配置：

1. **托管节点组**：EC2 节点组，其置备和替换流程由 AWS 管理。运维人员选择并启动节点版本/AMI 更新；升级控制平面不会自动更新这些节点。
2. **自管理节点**：由用户直接管理的 EC2 实例。
3. **AWS Fargate**：通过 Fargate 配置文件选择的按 Pod 分配的计算资源。运维人员仍需管理工作负载配置和资源请求。
4. **EKS Auto Mode**：AWS 管理 EC2 节点的置备、扩缩和更新，以及受支持的网络、负载均衡和块存储功能。
5. **Hybrid Nodes**：由客户管理的本地/边缘机器连接到托管在 AWS 上的 EKS 控制平面；这需要可靠的连接。

### 网络

在传统的基于 EC2 的 EKS 节点上，Amazon VPC CNI 是默认网络插件，并为普通 Pod 分配 VPC 地址。`hostNetwork` Pod 共享节点网络。Auto Mode 管理自身的网络功能，而 Hybrid Nodes 使用兼容的本地 CNI，而非 Amazon VPC CNI。

## 标准 Kubernetes 与 EKS 的区别

### 管理职责

* **自管理 Kubernetes**：运维人员管理控制平面和数据平面；其他托管发行版可能采用不同的职责划分方式。
* **EKS**：AWS 管理控制平面。数据平面的管理职责取决于所选的计算选项。工作负载安全、身份、配置、可用性和数据保护仍由客户负责。

### 网络

* **标准 Kubernetes**：可以从各种 CNI 插件中进行选择。
* **EKS**：传统的基于 EC2 的集群默认使用 Amazon VPC CNI。替代 CNI 以及 Auto Mode/Hybrid Nodes 有不同的功能和支持限制。

### 负载均衡

* **标准 Kubernetes**：要使用 `LoadBalancer` 类型的 Service，必须单独安装控制器。
* **EKS**：在传统集群上，安装并授权 AWS Load Balancer Controller，以用于 NLB Service 和 ALB Ingress；旧版控制器可以创建 Classic Load Balancer。Auto Mode 通过自身的类和受支持的配置提供托管 NLB/ALB 集成。仅凭 Service 类型无法确定使用的是哪个控制器。Fargate 支持 ALB/NLB IP 目标。

### 存储

* **标准 Kubernetes**：必须手动安装和配置各种存储驱动程序。
* **EKS**：在传统集群上，安装 EBS CSI 驱动程序/附加组件并授予其 IAM 权限。Auto Mode 提供托管 EBS 支持，其置备程序为 `ebs.csi.eks.amazonaws.com`，与 `ebs.csi.aws.com` 不同。EFS 和 FSx 集成有各自独立的前置条件；Fargate 或 Hybrid Nodes 无法挂载 EBS 卷。

## EKS 成本结构

运行 EKS 集群所产生的成本如下：

1. **EKS 控制平面费用**：按集群收取小时费用；标准支持和扩展支持的定价不同，此外，选择可选的预置控制平面层级还会产生额外费用。
2. **计算费用**：
   * EC2 实例（托管或自管理节点）
   * Fargate（根据 Pod 运行时间和资源使用量收费）
3. **存储费用**：EBS、EFS、FSx 等存储服务的费用
4. **网络费用**：数据传输、NAT 网关、公有 IPv4 地址和负载均衡器使用费用
5. **托管功能费用**：Auto Mode、EKS Capabilities 和 Hybrid Nodes 均有各自的费用，此外还需支付相关的集群/基础设施费用。

### 成本优化策略

1. **使用 Spot 实例**：比较当前 Spot 价格和对中断的容忍度；宣传的节省幅度并不构成工作负载层面的保证。
2. **评估 Fargate**：将预置的 Pod 规格、运行时间、功能限制和运维工作量与 EC2 进行比较。仅凭应用利用率较低，并不能保证节省成本。
3. **配置自动扩缩**：根据需要自动扩容和缩容节点。
4. **本地性路由**：在支持的情况下，优先采用同一可用区内的流量，同时确保容量充足并具备故障转移能力。具体能节省多少传输费用取决于路由和负载均衡器设置。
5. **EKS Auto Mode**：评估自动扩缩和整合带来的节省，同时考虑 Auto Mode 的管理费用。
6. **Hybrid Nodes**：评估现有本地容量，同时考虑按 vCPU 收取的 Hybrid Nodes 费用以及连接/运维成本。此功能并不等同于混用 EC2 实例类型。

## 与 AWS 服务集成

EKS 与以下 AWS 服务集成：

![Amazon EKS 周边 AWS 服务集成示意图：IAM、VPC、存储、CloudWatch、ECR 和 SageMaker/Bedrock。](../.gitbook/assets/en-eks-01-eks-introduction-0.png)

[🔍 查看交互式示意图](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-01-eks-introduction-0.html)

1. **IAM**：IAM 身份通过身份验证访问集群；EKS 访问条目通过访问策略和/或 Kubernetes RBAC 组进行授权。Pod Identity 和 IRSA 则分别为工作负载授予 AWS 权限。
2. **VPC**：提供网络基础设施。
3. **CloudWatch**：提供监控和日志记录。
4. **ALB/NLB**：提供负载均衡。
5. **ECR**：提供容器镜像仓库。
6. **EBS/EFS/FSx**：提供持久化存储。
7. **AWS App Mesh**：AWS 已于 2026 年 9 月 30 日结束支持，App Mesh 控制台和资源现已无法访问。现有集成必须迁移；请勿在新部署中选择它。
8. **AWS Certificate Manager**：管理 SSL/TLS 证书。
9. **AWS Secrets Manager**：安全地存储和管理敏感信息。
10. **AWS SageMaker**：运行机器学习工作负载。
11. **AWS Bedrock**：使用生成式 AI 模型。

## EKS 最佳实践

1. **集群设计**：
   * 将节点部署到多个可用区
   * 选择合适的实例类型
   * 制定节点组策略
2. **安全性**：
   * 遵循最小权限原则
   * 实施网络策略
   * 使用 Pod Security Admission 和/或准入策略实施 Pod Security Standards；PodSecurityPolicy API 已在 Kubernetes 1.25 中移除
   * 扫描镜像并管理漏洞
3. **网络**：
   * 合理设计子网
   * 配置安全组
   * 利用本地性路由
4. **监控和日志记录**：
   * 启用 CloudWatch Container Insights
   * 配置控制平面日志记录
   * 利用 Prometheus 和 Grafana
5. **升级策略**：
   * 规划定期升级
   * 考虑蓝绿部署策略
   * 在升级前进行测试

## 官方参考资料

- [EKS 版本生命周期](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [计算和共同责任](https://docs.aws.amazon.com/eks/latest/userguide/what-is-eks.html)
- [AWS Load Balancer Controller](https://docs.aws.amazon.com/eks/latest/userguide/aws-load-balancer-controller.html)
- [EBS CSI 和 Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/ebs-csi.html)
- [Hybrid Nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-overview.html)
- [Fargate 注意事项](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html)
- [App Mesh 支持通知](https://docs.aws.amazon.com/app-mesh/latest/userguide/what-is-app-mesh.html)
- [EKS 定价](https://aws.amazon.com/eks/pricing/)
- [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)

## 测验

要检验你在本章学到的内容，请尝试 [Amazon EKS 简介测验](../quizzes/eks/01-eks-introduction-quiz.md)。
