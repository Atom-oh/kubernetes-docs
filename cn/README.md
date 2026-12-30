> [韩语版](https://www.atomai.click/kubernetes-docs/ko/)

# Kubernetes 和 Amazon EKS 培训内容
[![GitBook](https://img.shields.io/static/v1?message=Documented%20on%20GitBook&logo=gitbook&logoColor=ffffff&label=%20&labelColor=5c5c5c&color=3F89A1)](https://www.gitbook.com/preview?utm_source=gitbook_readme_badge&utm_medium=organic&utm_campaign=preview_documentation&utm_content=link)

本仓库是一份全面的云计算指南，涵盖 Linux 和容器基础知识、Kubernetes 和 Amazon EKS、网络、服务网格、存储、数据库、数据管道、AI/ML、安全与运维。除了学习资料外，还提供在真实 AWS 环境中测量的基准数据、主题测验以及精选的动手实验。

## 学习资料与测验

本培训内容为每个主题提供了相应的学习资料和测验。你可以通过测验检验并巩固所学内容。每份测验都采用可展开的答案形式，答案默认隐藏，让你先尝试回答问题，再显示答案。

- [学习资料目录](#table-of-contents) - 按主题分类的学习资料
- [测验集](./quizzes/README.md) - 按主题分类的测验
- [指南路线图](./roadmap.md) - 完整的学习地图和推荐学习路径 | [测验](./quizzes/roadmap-quiz.md)
- [使用 LLM 阅读](./llm-guide.md) - 通过 llms.txt、清单和 MCP 查找并阅读源资料 | [测验](./quizzes/llm-guide-quiz.md)

## 目录

### 新闻
- [每周新闻](./news/README.md) - Kubernetes/EKS 生态系统最新新闻摘要

### Linux 与容器
1. [Linux 基础知识](./basics/01-linux-basics.md) | [测验](./quizzes/basics/01-linux-basics-quiz.md) | [实验](./labs/basics/01-linux-basics-lab.md)
2. [Linux 运维技能](./basics/02-linux-advanced.md) | [测验](./quizzes/basics/02-linux-advanced-quiz.md) | [实验](./labs/basics/02-linux-advanced-lab.md)
3. [容器技术](./basics/03-container-technology.md) | [测验](./quizzes/basics/03-container-technology-quiz.md) | [实验](./labs/basics/03-container-technology-lab.md)
4. [eBPF 基础与实际应用](./basics/05-ebpf-fundamentals.md) | [测验](./quizzes/basics/05-ebpf-fundamentals-quiz.md)
5. [systemd 自动启动与文件来源原理](./basics/07-systemd-autostart-file-origin.md) | [测验](./quizzes/basics/07-systemd-autostart-file-origin-quiz.md) | [实验](./labs/basics/07-systemd-autostart-file-origin-lab.md)

### Linux 内核
1. [Linux 内核概览](./kernel/README.md)
2. [cat 读取文件时内核的工作方式](./kernel/00-cat-system-calls.md) | [测验](./quizzes/kernel/00-cat-system-calls-quiz.md)
3. [容器背后的内核功能](./kernel/01-container-primitives.md) | [测验](./quizzes/kernel/01-container-primitives-quiz.md)
4. [内核网络协议栈](./kernel/02-network-stack.md) | [测验](./quizzes/kernel/02-network-stack-quiz.md)
5. [EKS 节点内核调优](./kernel/03-eks-node-tuning.md) | [测验](./quizzes/kernel/03-eks-node-tuning-quiz.md)
6. [共享内核的容器](./kernel/04-containers-share-kernel.md) | [测验](./quizzes/kernel/04-containers-share-kernel-quiz.md)
7. [ConfigMap 卷更新与文件引用原理](./kernel/05-configmap-volume-file-reference.md) | [测验](./quizzes/kernel/05-configmap-volume-file-reference-quiz.md) | [实验](./labs/kernel/05-configmap-volume-file-reference-lab.md)
8. [已安装内核与正在运行的内核原理](./kernel/06-installed-vs-running-kernel.md) | [测验](./quizzes/kernel/06-installed-vs-running-kernel-quiz.md) | [实验](./labs/kernel/06-installed-vs-running-kernel-lab.md)

### Kubernetes 核心概念
1. [Kubernetes 简介](./basics/04-kubernetes-introduction.md) | [测验](./quizzes/basics/04-kubernetes-introduction-quiz.md)
2. [集群架构](./core/01-cluster-architecture.md) | [测验](./quizzes/core/01-cluster-architecture-quiz.md)
3. [Pod 与工作负载](./core/02-pods-and-workloads.md) | [测验](./quizzes/core/02-pods-and-workloads-quiz.md)
4. [Service 与网络](./core/03-services-networking.md) | [测验](./quizzes/core/03-services-networking-quiz.md)
5. [存储](./core/04-storage.md) | [测验](./quizzes/core/04-storage-quiz.md)
6. [配置](./core/05-configuration-secrets.md) | [测验](./quizzes/core/05-configuration-secrets-quiz.md)
7. [安全](./core/06-security.md) | [测验](./quizzes/core/06-security-quiz.md)
8. [策略](./core/07-policies.md) | [测验](./quizzes/core/07-policies-quiz.md)
9. [调度、抢占与驱逐](./core/08-scheduling-preemption-eviction.md) | [测验](./quizzes/core/08-scheduling-preemption-eviction-quiz.md) | [实验](./labs/core/08-scheduling-preemption-eviction-lab.md)
10. [集群管理](./core/09-cluster-administration.md) | [测验](./quizzes/core/09-cluster-administration-quiz.md)
11. [Kubernetes 中的 Windows](./core/10-windows-in-kubernetes.md) | [测验](./quizzes/core/10-windows-in-kubernetes-quiz.md)
12. [扩展 Kubernetes](./core/11-extending-kubernetes.md) | [测验](./quizzes/core/11-extending-kubernetes-quiz.md)
13. 自定义调度器
   - [第 1 部分：自定义调度器基础](./scheduling/01-custom-scheduler-part1.md) | [测验](./quizzes/scheduling/02-custom-scheduler-part1-quiz.md)
   - [第 2 部分：调度器扩展与框架](./scheduling/02-custom-scheduler-part2.md) | [测验](./quizzes/scheduling/02-custom-scheduler-part2-quiz.md)
   - [第 3 部分：自定义调度器实现示例与监控](./scheduling/03-custom-scheduler-part3.md) | [测验](./quizzes/scheduling/02-custom-scheduler-part3-quiz.md)
14. 自动扩缩容
   - [KEDA](./autoscaling/01-keda.md) | [测验](./quizzes/autoscaling/05-keda-quiz.md)
   - [Karpenter](./autoscaling/02-karpenter.md) | [测验](./quizzes/autoscaling/06-karpenter-quiz.md)
   - [Knative](./autoscaling/03-knative.md) | [测验](./quizzes/autoscaling/03-knative-quiz.md)
1. [通过测量设置 CPU 目标跟踪阈值](./autoscaling/04-cpu-target-tracking-threshold.md) | [测验](./quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)

### Amazon EKS
1. [EKS 简介](./eks/01-eks-introduction.md) | [测验](./quizzes/eks/01-eks-introduction-quiz.md)
2. EKS 集群创建
   - [第 1 部分：前提条件](./eks/02-eks-cluster-creation-part1.md) | [测验](./quizzes/eks/02-eks-cluster-creation-part1-quiz.md)
   - [第 2 部分：使用 eksctl 创建集群](./eks/02-eks-cluster-creation-part2.md) | [测验](./quizzes/eks/02-eks-cluster-creation-part2-quiz.md)
   - [第 3 部分：使用 AWS 管理控制台和 CLI 创建集群](./eks/02-eks-cluster-creation-part3.md) | [测验](./quizzes/eks/02-eks-cluster-creation-part3-quiz.md)
   - [第 4 部分：使用 Terraform 和 CDK 创建集群](./eks/02-eks-cluster-creation-part4.md) | [测验](./quizzes/eks/02-eks-cluster-creation-part4-quiz.md)
   - [第 5 部分：集群访问、验证、升级与删除](./eks/02-eks-cluster-creation-part5.md) | [测验](./quizzes/eks/02-eks-cluster-creation-part5-quiz.md)
3. EKS 网络
   - [第 1 部分：基本概念与 VPC 配置](./eks/03-eks-networking-part1.md) | [测验](./quizzes/eks/03-eks-networking-part1-quiz.md)
   - [第 2 部分：Service 与负载均衡、网络策略](./eks/03-eks-networking-part2.md) | [测验](./quizzes/eks/03-eks-networking-part2-quiz.md)
   - [第 3 部分：性能优化、故障排除、高级用例](./eks/03-eks-networking-part3.md) | [测验](./quizzes/eks/03-eks-networking-part3-quiz.md)
4. EKS 存储
   - [第 1 部分：基本概念、EBS、EFS](./eks/04-eks-storage-part1.md) | [测验](./quizzes/eks/04-eks-storage-part1-quiz.md)
   - [第 2 部分：FSx for Lustre、S3、快照、卷扩展、性能优化](./eks/04-eks-storage-part2.md) | [测验](./quizzes/eks/04-eks-storage-part2-quiz.md)
   - [第 3 部分：监控、故障排除、成本优化、安全](./eks/04-eks-storage-part3.md) | [测验](./quizzes/eks/04-eks-storage-part3-quiz.md)
5. [EKS 安全](./eks/05-eks-security.md) | [测验](./quizzes/eks/05-eks-security-quiz.md)
   - [集群访问身份验证：IAM 与访问条目](./eks/05-eks-security-cluster-access.md) | [测验](./quizzes/eks/05-eks-security-cluster-access-quiz.md)
   - [IRSA 与 OIDC 提供商](./eks/05-eks-security-irsa-oidc.md) | [测验](./quizzes/eks/05-eks-security-irsa-oidc-quiz.md)
   - [EKS Pod Identity](./eks/05-eks-security-pod-identity.md) | [测验](./quizzes/eks/05-eks-security-pod-identity-quiz.md)
6. [EKS 监控与日志记录](./eks/06-eks-monitoring-logging.md) | [测验](./quizzes/eks/06-eks-monitoring-logging-quiz.md)
7. [EKS 成本优化](./eks/07-eks-cost-optimization.md) | [测验](./quizzes/eks/07-eks-cost-optimization-quiz.md)
8. [EKS 升级](./eks/08-eks-upgrades.md) | [测验](./quizzes/eks/08-eks-upgrades-quiz.md)
9. [EKS 故障排除](./eks/09-eks-troubleshooting.md) | [测验](./quizzes/eks/09-eks-troubleshooting-quiz.md)
10. [EKS 韧性与高可用性](./eks/10-eks-resiliency.md) | [测验](./quizzes/eks/10-eks-resiliency-quiz.md)
11. [EKS 高级调试](./eks/11-eks-advanced-debugging.md) | [测验](./quizzes/eks/11-eks-advanced-debugging-quiz.md)
12. [Kubernetes 版本功能与路线图](./eks/12-kubernetes-version-roadmap.md) | [测验](./quizzes/eks/12-kubernetes-version-roadmap-quiz.md)
13. [EKS 功能：托管 Argo CD、kro 和 ACK](./eks/13-eks-capabilities.md) | [测验](./quizzes/eks/13-eks-capabilities-quiz.md)

### EKS 混合节点
1. [EKS 混合节点简介](./eks-hybrid-nodes/README.md)
2. [前提条件](./eks-hybrid-nodes/01-prerequisites.md) | [测验](./quizzes/eks-hybrid-nodes/01-prerequisites-quiz.md)
3. [网络配置](./eks-hybrid-nodes/02-network-configuration.md) | [测验](./quizzes/eks-hybrid-nodes/02-network-configuration-quiz.md)
4. [受限互联网环境设置](./eks-hybrid-nodes/03-airgap-setup.md) | [测验](./quizzes/eks-hybrid-nodes/03-airgap-setup-quiz.md)
5. [节点引导](./eks-hybrid-nodes/04-node-bootstrap.md) | [测验](./quizzes/eks-hybrid-nodes/04-node-bootstrap-quiz.md)
6. [GPU 服务器集成](./eks-hybrid-nodes/05-gpu-integration.md) | [测验](./quizzes/eks-hybrid-nodes/05-gpu-integration-quiz.md)
7. [工作负载放置策略](./eks-hybrid-nodes/06-workload-placement.md) | [测验](./quizzes/eks-hybrid-nodes/06-workload-placement-quiz.md)
8. [节点生命周期管理](./eks-hybrid-nodes/07-node-lifecycle.md) | [测验](./quizzes/eks-hybrid-nodes/07-node-lifecycle-quiz.md)
9. [运维与维护](./eks-hybrid-nodes/08-operations.md) | [测验](./quizzes/eks-hybrid-nodes/08-operations-quiz.md)
10. [裸金属操作系统设置](./eks-hybrid-nodes/09-bare-metal-os-setup.md) | [测验](./quizzes/eks-hybrid-nodes/09-bare-metal-os-setup-quiz.md)
11. [混合节点网关](./eks-hybrid-nodes/10-hybrid-nodes-gateway.md) | [测验](./quizzes/eks-hybrid-nodes/10-hybrid-nodes-gateway-quiz.md)
12. [网络隔离安全审查](./eks-hybrid-nodes/11-network-separation-security.md) | [测验](./quizzes/eks-hybrid-nodes/11-network-separation-security-quiz.md)
13. [无需 SNAT 和 PrivateLink 的 Pod 连通性](./eks-hybrid-nodes/12-connectivity-validation.md) | [测验](./quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

### EKS Auto Mode
1. [EKS Auto Mode 简介](./eks-auto-mode/README.md)
2. [入门](./eks-auto-mode/01-getting-started.md) | [测验](./quizzes/eks-auto-mode/01-getting-started-quiz.md)
3. [NodePool 配置](./eks-auto-mode/02-nodepool-configuration.md) | [测验](./quizzes/eks-auto-mode/02-nodepool-configuration-quiz.md)
4. [扩缩容行为](./eks-auto-mode/03-scaling-behavior.md) | [测验](./quizzes/eks-auto-mode/03-scaling-behavior-quiz.md)
5. [Spot 实例策略](./eks-auto-mode/04-spot-strategies.md) | [测验](./quizzes/eks-auto-mode/04-spot-strategies-quiz.md)
6. [运维与管理](./eks-auto-mode/05-operations.md) | [测验](./quizzes/eks-auto-mode/05-operations-quiz.md)
7. [成本管理](./eks-auto-mode/06-cost-management.md) | [测验](./quizzes/eks-auto-mode/06-cost-management-quiz.md)
8. [节点生命周期](./eks-auto-mode/07-node-lifecycle.md) | [测验](./quizzes/eks-auto-mode/07-node-lifecycle-quiz.md)
9. [工作负载优化](./eks-auto-mode/08-workload-optimization.md) | [测验](./quizzes/eks-auto-mode/08-workload-optimization-quiz.md)
10. [迁移指南](./eks-auto-mode/09-migration-guide.md) | [测验](./quizzes/eks-auto-mode/09-migration-guide-quiz.md)

### 网络

1. [从零开始学习 Linux 网络](./networking/beginner/README.md)
   - [1. Linux 与 CLI](./networking/beginner/01-linux-cli.md) | [测验](./quizzes/networking/beginner/01-linux-cli-quiz.md)
   - [2. 地址与接口](./networking/beginner/02-addressing-interfaces.md) | [测验](./quizzes/networking/beginner/02-addressing-interfaces-quiz.md)
   - [3. 持久化网络配置](./networking/beginner/03-persistent-configuration.md) | [测验](./quizzes/networking/beginner/03-persistent-configuration-quiz.md)
   - [4. DNS 与连通性](./networking/beginner/04-dns-connectivity.md) | [测验](./quizzes/networking/beginner/04-dns-connectivity-quiz.md)
   - [5. 使用 SSH 远程访问](./networking/beginner/05-ssh-access.md) | [测验](./quizzes/networking/beginner/05-ssh-access-quiz.md)
     - [SSH 密钥交换、主机密钥与用户密钥原理](./networking/beginner/05-ssh-access-key-principles.md) | [测验](./quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md) | [实验](./labs/networking/beginner/05-ssh-access-key-principles-lab.md)
   - [6. 防火墙与主机安全](./networking/beginner/06-firewalls-host-security.md) | [测验](./quizzes/networking/beginner/06-firewalls-host-security-quiz.md)
   - [7. 监控与性能](./networking/beginner/07-monitoring-performance.md) | [测验](./quizzes/networking/beginner/07-monitoring-performance-quiz.md)
   - [8. 综合项目与云连接](./networking/beginner/08-container-cloud-capstone.md) | [测验](./quizzes/networking/beginner/08-container-cloud-capstone-quiz.md)
2. [网络专家学习路径](./networking/expert/README.md)
   - [1. 协议项目](./networking/expert/01-protocol-projects.md) | [测验](./quizzes/networking/expert/01-protocol-projects-quiz.md)
   - [2. 路由策略与收敛](./networking/expert/02-routing-policy-convergence.md) | [测验](./quizzes/networking/expert/02-routing-policy-convergence-quiz.md)
   - [3. 数据中心 EVPN/VXLAN](./networking/expert/03-datacenter-evpn.md) | [测验](./quizzes/networking/expert/03-datacenter-evpn-quiz.md)
   - [4. Linux 数据包路径与性能](./networking/expert/04-linux-performance.md) | [测验](./quizzes/networking/expert/04-linux-performance-quiz.md)
   - [5. 云与 CNI 设计](./networking/expert/05-cloud-cni-design.md) | [测验](./quizzes/networking/expert/05-cloud-cni-design-quiz.md)
   - [6. 自动化与最终评估](./networking/expert/06-automation-capstone.md) | [测验](./quizzes/networking/expert/06-automation-capstone-quiz.md)
   - [7. WAN 与混合连接设计](./networking/expert/07-wan-hybrid-connectivity.md) | [测验](./quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md)
   - [8. CDN 与边缘交付设计](./networking/expert/08-cdn-edge-delivery.md) | [测验](./quizzes/networking/expert/08-cdn-edge-delivery-quiz.md)
   - [9. 边缘安全：WAF 与 DDoS 防御](./networking/expert/09-edge-security-waf-ddos.md) | [测验](./quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md)
   - [10. L3 交换机与 L4 交换机：转发硬件与负载均衡](./networking/expert/10-l3-l4-switching-load-balancing.md) | [测验](./quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md)
   - [11. WAF 规则设计：规则结构、OWASP CRS 与 AWS WAF 调优](./networking/expert/11-waf-rule-engineering.md) | [测验](./quizzes/networking/expert/11-waf-rule-engineering-quiz.md)
3. [Kubernetes 网络概览](./networking/README.md) | [测验](./quizzes/networking/00-networking-overview-quiz.md)
4. [网络基础：25 种协议](./basics/06-network-fundamentals-part1.md)
   - [第 1 部分：分层模型、链路层与路由层](./basics/06-network-fundamentals-part1.md) | [测验](./quizzes/basics/06-network-fundamentals-part1-quiz.md)
   - [第 2 部分：传输层与 TLS](./basics/06-network-fundamentals-part2.md) | [测验](./quizzes/basics/06-network-fundamentals-part2-quiz.md)
   - [第 3 部分：应用层协议](./basics/06-network-fundamentals-part3.md) | [测验](./quizzes/basics/06-network-fundamentals-part3-quiz.md)
   - [第 4 部分：请求的旅程与云](./basics/06-network-fundamentals-part4.md) | [测验](./quizzes/basics/06-network-fundamentals-part4-quiz.md)
   - [第 5 部分：网络设备、LAN 与 WAN 基础](./basics/06-network-fundamentals-part5.md) | [测验](./quizzes/basics/06-network-fundamentals-part5-quiz.md)
5. [Linux 网络诊断实践](./networking/07-linux-network-diagnostics.md) | [测验](./quizzes/networking/07-linux-network-diagnostics-quiz.md)
6. [VPC CNI](./networking/01-vpc-cni.md) | [测验](./quizzes/networking/01-vpc-cni-quiz.md)
7. **深入了解 Cilium**
   - [Cilium 简介](./networking/cilium/README.md)
   - [第 1 部分：简介](./networking/cilium/01-introduction.md) | [测验](./quizzes/networking/cilium/01-introduction-quiz.md)
   - [第 2 部分：eBPF](./networking/cilium/02-ebpf.md) | [测验](./quizzes/networking/cilium/02-ebpf-quiz.md)
   - [第 3 部分：网络](./networking/cilium/03-networking.md) | [测验](./quizzes/networking/cilium/03-networking-quiz.md)
   - [第 4 部分：IPAM 与策略](./networking/cilium/04-ipam-policy.md) | [测验](./quizzes/networking/cilium/04-ipam-policy-quiz.md)
   - [第 5 部分：L2-L7 网络](./networking/cilium/05-l2-l7-networking.md) | [测验](./quizzes/networking/cilium/05-l2-l7-networking-quiz.md)
   - [第 6 部分：安全与可见性](./networking/cilium/06-security-visibility.md) | [测验](./quizzes/networking/cilium/06-security-visibility-quiz.md)
   - [第 7 部分：高级主题](./networking/cilium/07-advanced-topics.md) | [测验](./quizzes/networking/cilium/07-advanced-topics-quiz.md)
   - [第 8 部分：eBPF 数据路径内部机制](./networking/cilium/08-ebpf-datapath-internals.md) | [测验](./quizzes/networking/cilium/08-ebpf-datapath-internals-quiz.md)
   - [第 9 部分：Overlay 与原生路由](./networking/cilium/09-overlay-native-routing.md) | [测验](./quizzes/networking/cilium/09-overlay-native-routing-quiz.md)
   - [第 10 部分：深入了解 IPAM](./networking/cilium/10-ipam-deep-dive.md) | [测验](./quizzes/networking/cilium/10-ipam-deep-dive-quiz.md)
   - [第 11 部分：BGP、负载均衡器 IP 与出口流量](./networking/cilium/11-bgp-lb-egress-edge.md) | [测验](./quizzes/networking/cilium/11-bgp-lb-egress-edge-quiz.md)
   - [第 12 部分：mTLS、加密与身份](./networking/cilium/12-mtls-encryption-identity.md) | [测验](./quizzes/networking/cilium/12-mtls-encryption-identity-quiz.md)
   - [第 13 部分：版本、安装/升级与 Cluster Mesh](./networking/cilium/13-clustermesh-install-upgrade.md) | [测验](./quizzes/networking/cilium/13-clustermesh-install-upgrade-quiz.md)
   - [网络概念](./networking/cilium/networking-concepts.md) | [测验](./quizzes/networking/cilium/networking-concepts-quiz.md)
   - [术语表](./networking/cilium/glossary.md) | [测验](./quizzes/networking/cilium/glossary-quiz.md)
8. **深入了解 Calico**
   - [Calico 简介](./networking/calico/README.md)
   - [第 1 部分：简介](./networking/calico/01-introduction.md) | [测验](./quizzes/networking/calico/01-introduction-quiz.md)
   - [第 2 部分：架构](./networking/calico/02-architecture.md) | [测验](./quizzes/networking/calico/02-architecture-quiz.md)
   - [第 3 部分：网络模式](./networking/calico/03-networking-modes.md) | [测验](./quizzes/networking/calico/03-networking-modes-quiz.md)
   - [第 4 部分：深入了解 BGP](./networking/calico/04-bgp-deep-dive.md) | [测验](./quizzes/networking/calico/04-bgp-deep-dive-quiz.md)
   - [第 5 部分：网络策略](./networking/calico/05-network-policy.md) | [测验](./quizzes/networking/calico/05-network-policy-quiz.md)
   - [第 6 部分：eBPF 数据平面](./networking/calico/06-ebpf-dataplane.md) | [测验](./quizzes/networking/calico/06-ebpf-dataplane-quiz.md)
   - [第 7 部分：高级主题](./networking/calico/07-advanced-topics.md) | [测验](./quizzes/networking/calico/07-advanced-topics-quiz.md)
   - [第 8 部分：EKS 集成](./networking/calico/08-eks-integration.md) | [测验](./quizzes/networking/calico/08-eks-integration-quiz.md)
   - [第 9 部分：运维](./networking/calico/09-operations.md) | [测验](./quizzes/networking/calico/09-operations-quiz.md)
   - [术语表](./networking/calico/glossary.md) | [测验](./quizzes/networking/calico/glossary-quiz.md)
9. [VPC Lattice](./networking/02-vpc-lattice.md) | [测验](./quizzes/networking/02-vpc-lattice-quiz.md)
10. [AWS Load Balancer Controller](./networking/03-aws-lb-controller.md) | [测验](./quizzes/networking/03-aws-lb-controller-quiz.md)
11. [Gateway API](./networking/04-gateway-api.md) | [测验](./quizzes/networking/04-gateway-api-quiz.md)
12. [Envoy 的 ELB](./networking/08-elb-for-envoy.md) | [测验](./quizzes/networking/08-elb-for-envoy-quiz.md)
13. [跨组织 VPC 连接](./networking/05-cross-org-vpc-connectivity.md) | [测验](./quizzes/networking/05-cross-org-vpc-connectivity-quiz.md)
14. AWS IPv6 与 VPC 连接
    - [第 1 部分：IPv6 编址与协议](./networking/09-aws-ipv6-vpc-part1.md) | [测验](./quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)
    - [第 2 部分：VPC 中的 IPv6](./networking/09-aws-ipv6-vpc-part2.md) | [测验](./quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)
    - [第 3 部分：VPC、混合连接与服务连接](./networking/09-aws-ipv6-vpc-part3.md) | [测验](./quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)
    - [第 4 部分：EKS IPv6 集群](./networking/09-aws-ipv6-vpc-part4.md) | [测验](./quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)
15. [Pod 网络基准测试](./networking/06-pod-network-benchmark.md) | [测验](./quizzes/networking/06-pod-network-benchmark-quiz.md)

### 服务网格
1. [Istio](./service-mesh/istio/README.md) | [测验](./quizzes/service-mesh/02-istio-quiz.md)
2. **Linkerd**
   - [Linkerd 简介](./service-mesh/linkerd/README.md)
   - [安装](./service-mesh/linkerd/01-installation.md) | [测验](./quizzes/service-mesh/linkerd/installation.md)
   - [架构](./service-mesh/linkerd/02-architecture.md) | [测验](./quizzes/service-mesh/linkerd/architecture.md)
   - [流量管理](./service-mesh/linkerd/03-traffic-management.md) | [测验](./quizzes/service-mesh/linkerd/traffic-management.md)
   - [安全](./service-mesh/linkerd/04-security.md) | [测验](./quizzes/service-mesh/linkerd/security.md)
   - [可观测性](./service-mesh/linkerd/05-observability.md) | [测验](./quizzes/service-mesh/linkerd/observability.md)
   - [多集群](./service-mesh/linkerd/06-multi-cluster.md) | [测验](./quizzes/service-mesh/linkerd/multi-cluster.md)
   - [最佳实践](./service-mesh/linkerd/07-best-practices.md)
3. **Cilium 服务网格**
   - [Cilium 服务网格简介](./service-mesh/cilium-service-mesh/README.md)
   - [架构](./service-mesh/cilium-service-mesh/01-architecture.md) | [测验](./quizzes/service-mesh/cilium-service-mesh/architecture.md)
   - [流量管理](./service-mesh/cilium-service-mesh/02-traffic-management.md) | [测验](./quizzes/service-mesh/cilium-service-mesh/traffic-management.md)
   - [安全](./service-mesh/cilium-service-mesh/03-security.md) | [测验](./quizzes/service-mesh/cilium-service-mesh/security.md)
   - [可观测性](./service-mesh/cilium-service-mesh/04-observability.md) | [测验](./quizzes/service-mesh/cilium-service-mesh/observability.md)
   - [Ingress Gateway](./service-mesh/cilium-service-mesh/05-ingress-gateway.md) | [测验](./quizzes/service-mesh/cilium-service-mesh/ingress-gateway.md)
   - [最佳实践](./service-mesh/cilium-service-mesh/06-best-practices.md)

4. **深入了解 VPC Lattice**
   - [VPC Lattice 深入解析概览](./service-mesh/vpc-lattice/README.md)
   - [App Mesh 与 VPC Lattice 架构对比](./service-mesh/vpc-lattice/01-appmesh-vs-lattice.md) | [测验](./quizzes/service-mesh/vpc-lattice/01-appmesh-vs-lattice-quiz.md)
   - [延迟影响分析](./service-mesh/vpc-lattice/02-latency.md) | [测验](./quizzes/service-mesh/vpc-lattice/02-latency-quiz.md)
   - [IAM 身份验证流程](./service-mesh/vpc-lattice/03-auth-flow.md) | [测验](./quizzes/service-mesh/vpc-lattice/03-auth-flow-quiz.md)
   - [基础知识：链路本地与 SNI](./service-mesh/vpc-lattice/04-networking-basics.md) | [测验](./quizzes/service-mesh/vpc-lattice/04-networking-basics-quiz.md)
   - [工作负载身份迁移](./service-mesh/vpc-lattice/05-spiffe-to-iam.md) | [测验](./quizzes/service-mesh/vpc-lattice/05-spiffe-to-iam-quiz.md)
   - [约束与决策点](./service-mesh/vpc-lattice/06-constraints.md) | [测验](./quizzes/service-mesh/vpc-lattice/06-constraints-quiz.md)
   - [内核数据路径](./service-mesh/vpc-lattice/07-kernel-datapath.md) | [测验](./quizzes/service-mesh/vpc-lattice/07-kernel-datapath-quiz.md)

### 存储
1. [存储概览](./storage/README.md)
2. [EBS gp2 与 gp3 的实测基准](./storage/01-ebs-gp2-gp3-benchmark.md) | [测验](./quizzes/storage/01-ebs-gp2-gp3-benchmark-quiz.md)
3. [Amazon S3 文件挂载：同步、读取路径、并发与成本](./storage/02-s3-files-mount.md) | [测验](./quizzes/storage/02-s3-files-mount-quiz.md)
4. [使用 EBS Multi-AZ 卷实现 EC2 上自管理数据库的故障转移](./storage/03-ebs-multi-az-db-failover.md) | [测验](./quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
5. [S3 与 DynamoDB 上的分块文件存储](./storage/04-chunked-file-storage.md) | [测验](./quizzes/storage/04-chunked-file-storage-quiz.md)

### 数据库
1. [Kubernetes 上的数据库概览](./database/README.md)
2. [EKS 上 ClickHouse 的实测基准](./database/01-clickhouse-on-eks.md) | [测验](./quizzes/database/01-clickhouse-on-eks-quiz.md)
3. [DynamoDB 向量搜索与 S3 Vectors 的召回率、延迟和成本](./database/02-vector-search-recall.md) | [测验](./quizzes/database/02-vector-search-recall-quiz.md)
4. [Aurora PostgreSQL 故障转移后的缓冲区缓存与集群缓存管理](./database/03-aurora-failover-cold-cache.md) | [测验](./quizzes/database/03-aurora-failover-cold-cache-quiz.md)

### 无服务器
1. [AWS Lambda 概览](./serverless/README.md)
2. [Lambda Web 函数中的并发、全局状态与成本](./serverless/01-lambda-web-functions-concurrency.md) | [测验](./quizzes/serverless/01-lambda-web-functions-concurrency-quiz.md)
3. [Lambda 托管实例的盈亏平衡分析](./serverless/02-lambda-managed-instances-break-even.md) | [测验](./quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)

### 区块链
1. [区块链概览](./blockchain/README.md)
2. [区块链基础知识](./blockchain/01-fundamentals.md) | [测验](./quizzes/blockchain/01-fundamentals-quiz.md)
3. [在 EKS 上运行区块链节点](./blockchain/02-nodes-on-eks.md) | [测验](./quizzes/blockchain/02-nodes-on-eks-quiz.md)
4. [Amazon Managed Blockchain](./blockchain/03-managed-blockchain.md) | [测验](./quizzes/blockchain/03-managed-blockchain-quiz.md)
5. [金融服务视角](./blockchain/04-financial-services.md) | [测验](./quizzes/blockchain/04-financial-services-quiz.md)

### 数据管道
1. [EKS 上的数据概览](./data-on-eks/README.md)
   - [现代数据管道剖析](./data-on-eks/01-data-pipeline-anatomy.md) | [测验](./quizzes/data-on-eks/01-data-pipeline-anatomy-quiz.md)
   - [SageMaker Unified Studio 治理](./data-on-eks/sagemaker-unified-studio/README.md)
   - [第 4 部分：域、项目与成员资格治理](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [测验](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
2. **深入了解 EKS 上的 Kafka**
   - [EKS 上的 Kafka 简介](./data-on-eks/kafka/README.md)
   - [第 1 部分：Kafka 基础知识](./data-on-eks/kafka/01-kafka-fundamentals.md) | [测验](./quizzes/data-on-eks/kafka/01-kafka-fundamentals-quiz.md)
   - [第 2 部分：Strimzi Operator](./data-on-eks/kafka/02-strimzi-operator.md) | [测验](./quizzes/data-on-eks/kafka/02-strimzi-operator-quiz.md)
   - [第 3 部分：Kafka 运维](./data-on-eks/kafka/03-kafka-operations.md) | [测验](./quizzes/data-on-eks/kafka/03-kafka-operations-quiz.md)
   - [第 4 部分：Schema Registry](./data-on-eks/kafka/04-schema-registry.md) | [测验](./quizzes/data-on-eks/kafka/04-schema-registry-quiz.md)
   - [第 5 部分：Kafka Connect 与 MirrorMaker](./data-on-eks/kafka/05-kafka-connect-mirrormaker.md) | [测验](./quizzes/data-on-eks/kafka/05-kafka-connect-mirrormaker-quiz.md)
   - [第 6 部分：MSK 集成](./data-on-eks/kafka/06-msk-integration.md) | [测验](./quizzes/data-on-eks/kafka/06-msk-integration-quiz.md)
   - [第 7 部分：监控](./data-on-eks/kafka/07-monitoring.md) | [测验](./quizzes/data-on-eks/kafka/07-monitoring-quiz.md)
   - [第 8 部分：最佳实践](./data-on-eks/kafka/08-best-practices.md) | [测验](./quizzes/data-on-eks/kafka/08-best-practices-quiz.md)
   - [第 9 部分：Kafka 实测基准](./data-on-eks/kafka/09-kafka-benchmark.md) | [测验](./quizzes/data-on-eks/kafka/09-kafka-benchmark-quiz.md)
3. **深入了解 EKS 上的 Spark**
   - [EKS 上的 Spark 简介](./data-on-eks/spark/README.md)
   - [第 1 部分：Kubernetes 上的 Spark 基础知识](./data-on-eks/spark/01-spark-fundamentals.md) | [测验](./quizzes/data-on-eks/spark/01-spark-fundamentals-quiz.md)
   - [第 2 部分：Spark Operator](./data-on-eks/spark/02-spark-operator.md) | [测验](./quizzes/data-on-eks/spark/02-spark-operator-quiz.md)
   - [第 3 部分：EKS 上的 Amazon EMR](./data-on-eks/spark/03-emr-on-eks.md) | [测验](./quizzes/data-on-eks/spark/03-emr-on-eks-quiz.md)
   - [第 4 部分：性能与成本调优](./data-on-eks/spark/04-performance-tuning.md) | [测验](./quizzes/data-on-eks/spark/04-performance-tuning-quiz.md)
   - [第 5 部分：最佳实践与安全](./data-on-eks/spark/05-best-practices.md) | [测验](./quizzes/data-on-eks/spark/05-best-practices-quiz.md)
4. **深入了解 EKS 上的 Airflow**
   - [EKS 上的 Airflow 简介](./data-on-eks/airflow/README.md)
   - [第 1 部分：Kubernetes 上的 Airflow 架构](./data-on-eks/airflow/01-architecture.md) | [测验](./quizzes/data-on-eks/airflow/01-architecture-quiz.md)
   - [第 2 部分：Helm 部署与执行器选择](./data-on-eks/airflow/02-helm-deployment.md) | [测验](./quizzes/data-on-eks/airflow/02-helm-deployment-quiz.md)
   - [第 3 部分：DAG 模式与 KubernetesPodOperator](./data-on-eks/airflow/03-dag-patterns.md) | [测验](./quizzes/data-on-eks/airflow/03-dag-patterns-quiz.md)
   - [第 4 部分：Amazon MWAA 集成](./data-on-eks/airflow/04-mwaa-integration.md) | [测验](./quizzes/data-on-eks/airflow/04-mwaa-integration-quiz.md)
   - [第 5 部分：运维与安全](./data-on-eks/airflow/05-operations.md) | [测验](./quizzes/data-on-eks/airflow/05-operations-quiz.md)
5. **深入了解 EKS 上的 Flink**
   - [EKS 上的 Flink 简介](./data-on-eks/flink/README.md)
   - [第 1 部分：Kubernetes 上的 Flink 架构](./data-on-eks/flink/01-architecture.md) | [测验](./quizzes/data-on-eks/flink/01-architecture-quiz.md)
   - [第 2 部分：Flink Kubernetes Operator](./data-on-eks/flink/02-flink-kubernetes-operator.md) | [测验](./quizzes/data-on-eks/flink/02-flink-kubernetes-operator-quiz.md)
   - [第 3 部分：状态、检查点与流处理模式](./data-on-eks/flink/03-state-checkpointing-streaming.md) | [测验](./quizzes/data-on-eks/flink/03-state-checkpointing-streaming-quiz.md)
   - [第 4 部分：运维、高可用性与托管 Flink](./data-on-eks/flink/04-operations-ha.md) | [测验](./quizzes/data-on-eks/flink/04-operations-ha-quiz.md)

### AI/ML
1. [AI/ML 工作负载](./ai-ml/01-ai-ml-workloads.md) | [测验](./quizzes/ai-ml/03-ai-ml-workloads-quiz.md)
2. [AI 基础设施](./ai-ml/06-ai-infrastructure.md) | [测验](./quizzes/ai-ml/06-ai-infrastructure-quiz.md)
3. [在 EKS 上训练模型](./ai-ml/05-model-training.md) | [测验](./quizzes/ai-ml/05-model-training-quiz.md)
4. [推理框架](./ai-ml/04-inference-frameworks.md) | [测验](./quizzes/ai-ml/04-inference-frameworks-quiz.md)
5. [vLLM 部署与优化](./ai-ml/02-vllm-deployment.md) | [测验](./quizzes/ai-ml/04-vllm-deployment-quiz.md)
6. [EKS 上的 Agentic AI 平台](./ai-ml/03-agentic-ai-platform.md) | [测验](./quizzes/ai-ml/08-agentic-ai-platform-quiz.md)
7. [AI/ML 最佳实践](./ai-ml/07-ai-ml-best-practices.md) | [测验](./quizzes/ai-ml/07-ai-ml-best-practices-quiz.md)
8. **深入了解 EKS 上的 Ray**
   - [EKS 上的 Ray 简介](./ai-ml/ray/README.md)
   - [第 1 部分：Ray 架构](./ai-ml/ray/01-architecture.md) | [测验](./quizzes/ai-ml/ray/01-architecture-quiz.md)
   - [第 2 部分：KubeRay Operator](./ai-ml/ray/02-kuberay-operator.md) | [测验](./quizzes/ai-ml/ray/02-kuberay-operator-quiz.md)
   - [第 3 部分：Ray Train 与 Ray Tune](./ai-ml/ray/03-ray-train-tune.md) | [测验](./quizzes/ai-ml/ray/03-ray-train-tune-quiz.md)
   - [第 4 部分：Ray Serve](./ai-ml/ray/04-ray-serve.md) | [测验](./quizzes/ai-ml/ray/04-ray-serve-quiz.md)
9. **深入了解 EKS 上的 Kubeflow**
   - [EKS 上的 Kubeflow 简介](./ai-ml/kubeflow/README.md)
   - [第 1 部分：EKS 上 Kubeflow 的架构与安装](./ai-ml/kubeflow/01-architecture-installation.md) | [测验](./quizzes/ai-ml/kubeflow/01-architecture-installation-quiz.md)
   - [第 2 部分：Kubeflow Pipelines](./ai-ml/kubeflow/02-pipelines.md) | [测验](./quizzes/ai-ml/kubeflow/02-pipelines-quiz.md)
   - [第 3 部分：Kubeflow Notebooks](./ai-ml/kubeflow/03-notebooks.md) | [测验](./quizzes/ai-ml/kubeflow/03-notebooks-quiz.md)
   - [第 4 部分：Katib（超参数调优与 AutoML）](./ai-ml/kubeflow/04-katib.md) | [测验](./quizzes/ai-ml/kubeflow/04-katib-quiz.md)
   - [第 5 部分：Kubeflow Trainer 与分布式训练](./ai-ml/kubeflow/05-training-operator.md) | [测验](./quizzes/ai-ml/kubeflow/05-training-operator-quiz.md)
   - [第 6 部分：KServe（Kubernetes 上的模型服务）](./ai-ml/kubeflow/06-kserve.md) | [测验](./quizzes/ai-ml/kubeflow/06-kserve-quiz.md)
10. **深入了解 EKS 上的 MLflow**
   - [EKS 上的 MLflow 简介](./ai-ml/mlflow/README.md)
   - [第 1 部分：MLflow 跟踪](./ai-ml/mlflow/01-tracking.md) | [测验](./quizzes/ai-ml/mlflow/01-tracking-quiz.md)
   - [第 2 部分：MLflow 模型注册表](./ai-ml/mlflow/02-model-registry.md) | [测验](./quizzes/ai-ml/mlflow/02-model-registry-quiz.md)
   - [第 3 部分：在 EKS 上部署 MLflow](./ai-ml/mlflow/03-eks-deployment.md) | [测验](./quizzes/ai-ml/mlflow/03-eks-deployment-quiz.md)
11. **SageMaker AI Qwen PII 指南**
   - [指南简介](./ai-ml/sagemaker-ai/README.md)
   - [第 1 部分：平台架构](./ai-ml/sagemaker-ai/01-platform-architecture.md) | [测验](./quizzes/ai-ml/sagemaker-ai/01-platform-architecture-quiz.md)
   - [第 2 部分：合成 PII 数据与令牌化](./ai-ml/sagemaker-ai/02-pii-data-tokenization.md) | [测验](./quizzes/ai-ml/sagemaker-ai/02-pii-data-tokenization-quiz.md)
   - [第 3 部分：SageMaker AI 与 MLflow 执行](./ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution.md) | [测验](./quizzes/ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution-quiz.md)
   - [第 4 部分：Unified Studio 治理](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [测验](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
   - [第 5 部分：事实验证结果](./ai-ml/sagemaker-ai/04-validation-results.md) | [测验](./quizzes/ai-ml/sagemaker-ai/04-validation-results-quiz.md)
12. [深入了解 LLM Gateway（推理网关）](./ai-ml/08-llm-gateway.md) | [测验](./quizzes/ai-ml/08-llm-gateway-quiz.md)
13. [EKS 上的 Agent Sandbox](./ai-ml/09-agent-sandbox.md) | [测验](./quizzes/ai-ml/09-agent-sandbox-quiz.md)
14. [提示注入检测 API 的集成点与局限](./ai-ml/10-prompt-injection-detection.md) | [测验](./quizzes/ai-ml/10-prompt-injection-detection-quiz.md)
15. [在模型之外授权 AI Agent 工具调用](./ai-ml/11-agent-tool-call-authorization.md) | [测验](./quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
16. [根据错误成本选择欺诈检测阈值](./ai-ml/12-fraud-threshold-selection.md) | [测验](./quizzes/ai-ml/12-fraud-threshold-selection-quiz.md)
17. [验证 AI 迁移的旧代码输出等价性](./ai-ml/13-legacy-code-migration-verification.md) | [测验](./quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
18. [评估并验证 AI Agent API 调用的就绪情况](./ai-ml/14-agent-readiness-assessment.md) | [测验](./quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
19. [Agent 技能目录规模与选择准确率](./ai-ml/15-agent-skill-catalog-selection.md) | [测验](./quizzes/ai-ml/15-agent-skill-catalog-selection-quiz.md)
20. [AI 客户回复的句子级依据核查](./ai-ml/16-reply-grounding-check.md) | [测验](./quizzes/ai-ml/16-reply-grounding-check-quiz.md)

### 安全与策略
1. [使用 Kyverno 管理策略](./security/01-kyverno-policy-management.md) | [测验](./quizzes/security/01-kyverno-policy-management-quiz.md)
2. [Kubernetes 身份验证与授权](./security/02-kubernetes-auth-authz.md) | [测验](./quizzes/security/02-kubernetes-auth-authz-quiz.md)
3. [Pod 安全标准](./security/03-pod-security-standards.md) | [测验](./quizzes/security/03-pod-security-standards-quiz.md)
4. [网络策略](./security/04-network-policies.md) | [测验](./quizzes/security/04-network-policies-quiz.md)
5. [密钥管理](./security/05-secrets-management.md) | [测验](./quizzes/security/05-secrets-management-quiz.md)
6. [EKS 安全最佳实践](./security/06-eks-security-best-practices.md) | [测验](./quizzes/security/06-eks-security-best-practices-quiz.md)
7. [镜像安全](./security/07-image-security.md) | [测验](./quizzes/security/07-image-security-quiz.md)
8. [运行时安全](./security/08-runtime-security.md) | [测验](./quizzes/security/08-runtime-security-quiz.md)
9. [OPA Gatekeeper](./security/09-opa-gatekeeper.md) | [测验](./quizzes/security/09-opa-gatekeeper-quiz.md)
10. [cert-manager](./security/10-cert-manager.md) | [测验](./quizzes/security/10-cert-manager-quiz.md)
11. [Kubescape](./security/11-kubescape.md) | [测验](./quizzes/security/11-kubescape-quiz.md)
12. [SPIFFE/SPIRE](./security/12-spiffe-spire.md) | [测验](./quizzes/security/12-spiffe-spire-quiz.md)
13. [基于事件的纵深防御与响应](./security/13-defense-in-depth-incident-response.md) | [测验](./quizzes/security/13-defense-in-depth-incident-response-quiz.md)
14. [WAF、边缘、API 与源站防护](./security/14-waf-edge-api-security.md) | [测验](./quizzes/security/14-waf-edge-api-security-quiz.md)
15. [Palo Alto 与 Fortinet NGFW](./security/15-ngfw-paloalto-fortinet.md) | [测验](./quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)
16. [GWLB 与 GENEVE 路径及故障验证](./security/16-gwlb-geneve-inspection.md) | [测验](./quizzes/security/16-gwlb-geneve-inspection-quiz.md)
17. [将 EKS 节点 IAM 权限迁移到 IRSA 和 Pod Identity](./security/17-eks-workload-identity-migration.md) | [测验](./quizzes/security/17-eks-workload-identity-migration-quiz.md) | [实验](./labs/security/17-eks-workload-identity-migration-lab.md)
18. [AWS Continuum：面向 EKS 团队的经验证暴露面管理](./security/18-aws-continuum.md) | [测验](./quizzes/security/18-aws-continuum-quiz.md)
19. [容器镜像中软件包清单的原理](./security/19-image-package-records.md) | [测验](./quizzes/security/19-image-package-records-quiz.md) | [实验](./labs/security/19-image-package-records-lab.md)
20. [不可信代码执行的隔离边界选择](./security/20-code-execution-isolation.md) | [测验](./quizzes/security/20-code-execution-isolation-quiz.md)
21. [形式化验证的 VM 隔离保证范围](./security/21-verified-vm-isolation.md) | [测验](./quizzes/security/21-verified-vm-isolation-quiz.md)
22. [EKS 工作负载身份：凭证颁发、访问控制与外部 API 身份验证](./security/22-eks-workload-identity-for-agents.md) | [测验](./quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
23. [IAM 策略变更自动批准的标准](./security/23-iam-policy-auto-approval.md) | [测验](./quizzes/security/23-iam-policy-auto-approval-quiz.md)
24. [AI Agent 清单与所有权管理](./security/24-ai-agent-inventory.md) | [测验](./quizzes/security/24-ai-agent-inventory-quiz.md)
25. [使用 CVSS、EPSS 和 KEV 确定漏洞修补优先级](./security/25-patch-prioritization.md) | [测验](./quizzes/security/25-patch-prioritization-quiz.md)
26. [阻止并检测通过 DNS 查询进行的数据外泄](./security/26-dns-exfiltration-firewall.md) | [测验](./quizzes/security/26-dns-exfiltration-firewall-quiz.md)
27. [通过 Route 53 解析 IP 验证阻止 SNI 欺骗](./security/27-sni-egress-control.md) | [测验](./quizzes/security/27-sni-egress-control-quiz.md)
28. [GuardDuty 从检测到告警：延迟、聚合与缺口检查](./security/28-guardduty-detection-alerting.md) | [测验](./quizzes/security/28-guardduty-detection-alerting-quiz.md)
29. [验证 ALB 和 AWS API 上的后量子 TLS](./security/29-post-quantum-tls-alb.md) | [测验](./quizzes/security/29-post-quantum-tls-alb-quiz.md)
30. [阻止 Pod 访问节点凭证并撤销会话](./security/30-node-credential-exposure-response.md) | [测验](./quizzes/security/30-node-credential-exposure-response-quiz.md)

### GitOps
1. [GitOps 概览](./gitops/README.md)
2. **ArgoCD**
   - [ArgoCD 简介](./gitops/argocd/README.md) | [测验](./quizzes/gitops/01-argocd-quiz.md)
   - [安装](./gitops/argocd/01-installation.md) | [测验](./quizzes/gitops/argocd/01-installation-quiz.md)
   - [应用](./gitops/argocd/02-applications.md) | [测验](./quizzes/gitops/argocd/02-applications-quiz.md)
   - [同步策略](./gitops/argocd/03-sync-strategies.md) | [测验](./quizzes/gitops/argocd/03-sync-strategies-quiz.md)
   - [ApplicationSets](./gitops/argocd/04-applicationsets.md) | [测验](./quizzes/gitops/argocd/04-applicationsets-quiz.md)
   - [流量管理](./gitops/argocd/05-traffic-management.md) | [测验](./quizzes/gitops/argocd/05-traffic-management-quiz.md)
   - [项目与 RBAC](./gitops/argocd/06-projects-rbac.md) | [测验](./quizzes/gitops/argocd/06-projects-rbac-quiz.md)
   - [安全](./gitops/argocd/07-security.md) | [测验](./quizzes/gitops/argocd/07-security-quiz.md)
   - [通知](./gitops/argocd/08-notifications.md) | [测验](./quizzes/gitops/argocd/08-notifications-quiz.md)
   - [最佳实践](./gitops/argocd/09-best-practices.md) | [测验](./quizzes/gitops/argocd/09-best-practices-quiz.md)
   - [深入了解 Rollouts 实验](./gitops/argocd/10-rollouts-experiment.md) | [测验](./quizzes/gitops/argocd/10-rollouts-experiment-quiz.md)
3. [FluxCD](./gitops/02-fluxcd.md) | [测验](./quizzes/gitops/02-fluxcd-quiz.md)
4. [GitOps 工具比较](./gitops/03-gitops-comparison.md) | [测验](./quizzes/gitops/03-gitops-comparison-quiz.md)
5. [Flagger 渐进式交付](./gitops/04-flagger.md) | [测验](./quizzes/gitops/04-flagger-quiz.md)
6. [功能标志与 OpenFeature](./gitops/05-feature-flags.md) | [测验](./quizzes/gitops/05-feature-flags-quiz.md)

### 企业云治理
1. [治理概览](./governance/00-governance-overview.md) | [测验](./quizzes/governance/00-governance-overview-quiz.md)
2. [Landing Zone、OU 与组织控制](./governance/01-landing-zone-and-ou.md) | [测验](./quizzes/governance/01-landing-zone-and-ou-quiz.md)
3. [账户结构与 IAM 边界](./governance/02-account-and-iam.md) | [测验](./quizzes/governance/02-account-and-iam-quiz.md)
4. [多账户、多集群 EKS 架构](./governance/03-eks-multi-account-multi-cluster.md) | [测验](./quizzes/governance/03-eks-multi-account-multi-cluster-quiz.md)
5. [共享 VPC 与连接](./governance/04-shared-vpc-and-connectivity.md) | [测验](./quizzes/governance/04-shared-vpc-and-connectivity-quiz.md)
6. [数据与安全边界](./governance/05-data-security-boundaries.md) | [测验](./quizzes/governance/05-data-security-boundaries-quiz.md)
7. [决策框架与 PoC 设计](./governance/06-decision-framework-and-poc.md) | [测验](./quizzes/governance/06-decision-framework-and-poc-quiz.md)

### 平台工程
0. [平台工程概览](./platform-engineering/00-platform-engineering-overview.md) | [测验](./quizzes/platform-engineering/00-platform-engineering-overview-quiz.md)
1. [Helm](./platform-engineering/01-helm.md) | [测验](./quizzes/platform-engineering/01-helm-quiz.md)
2. [Kubernetes 的 AWS Controllers（ACK）](./platform-engineering/02-ack.md) | [测验](./quizzes/platform-engineering/02-ack-quiz.md)
3. [Kubernetes Resource Operator（KRO）](./platform-engineering/03-kro.md) | [测验](./quizzes/platform-engineering/03-kro-quiz.md)
4. [Kubernetes 扩展机制](./platform-engineering/04-kubernetes-extensions.md) | [测验](./quizzes/platform-engineering/04-kubernetes-extensions-quiz.md)
5. [ExampleCorp：ACK + KRO 集成示例](./platform-engineering/05-example-corp-app.md)
6. [Backstage IDP](./platform-engineering/06-backstage-idp.md) | [测验](./quizzes/platform-engineering/06-backstage-idp-quiz.md)
7. [Crossplane](./platform-engineering/07-crossplane.md) | [测验](./quizzes/platform-engineering/07-crossplane-quiz.md)
8. [vCluster](./platform-engineering/08-vcluster.md) | [测验](./quizzes/platform-engineering/08-vcluster-quiz.md)

### 容器镜像仓库
1. [容器镜像仓库概览](./container-registry/README.md)
2. [Docker Hub](./container-registry/01-docker-hub.md) | [测验](./quizzes/container-registry/01-docker-hub-quiz.md)
3. [Amazon ECR](./container-registry/02-amazon-ecr.md) | [测验](./quizzes/container-registry/02-amazon-ecr-quiz.md)
4. [Harbor](./container-registry/03-harbor.md) | [测验](./quizzes/container-registry/03-harbor-quiz.md)
5. [容器镜像仓库最佳实践](./container-registry/04-best-practices.md) | [测验](./quizzes/container-registry/04-best-practices-quiz.md)

### 可观测性
1. [可观测性概览](./observability/README.md)
2. **指标**
   - [指标概览](./observability/metrics/README.md) | [测验](./quizzes/observability/metrics/00-metrics-overview-quiz.md)
   - [Prometheus](./observability/metrics/01-prometheus.md) | [测验](./quizzes/observability/metrics/01-prometheus-quiz.md)
   - [VictoriaMetrics](./observability/metrics/02-victoriametrics.md) | [测验](./quizzes/observability/metrics/02-victoriametrics-quiz.md)
   - [Grafana Mimir](./observability/metrics/03-mimir.md) | [测验](./quizzes/observability/metrics/03-mimir-quiz.md)
   - [CloudWatch 指标](./observability/metrics/04-cloudwatch-metrics.md) | [测验](./quizzes/observability/metrics/04-cloudwatch-metrics-quiz.md)
   - [Datadog](./observability/metrics/05-datadog.md) | [测验](./quizzes/observability/metrics/05-datadog-quiz.md)
3. **日志记录**
   - [日志概览](./observability/logging/README.md) | [测验](./quizzes/observability/logging/README-quiz.md)
   - [Grafana Loki](./observability/logging/01-loki.md) | [测验](./quizzes/observability/logging/01-loki-quiz.md)
   - [OpenSearch](./observability/logging/02-opensearch.md) | [测验](./quizzes/observability/logging/02-opensearch-quiz.md)
   - [CloudWatch Logs](./observability/logging/03-cloudwatch-logs.md) | [测验](./quizzes/observability/logging/03-cloudwatch-logs-quiz.md)
   - [ClickHouse](./observability/logging/04-clickhouse.md) | [测验](./quizzes/observability/logging/04-clickhouse-quiz.md)
   - [日志收集器](./observability/logging/05-collectors.md) | [测验](./quizzes/observability/logging/05-collectors-quiz.md)
4. **跟踪**
   - [跟踪概览](./observability/tracing/README.md)
   - [Grafana Tempo](./observability/tracing/01-tempo.md) | [测验](./quizzes/observability/tracing/01-tempo-quiz.md)
   - [AWS X-Ray](./observability/tracing/02-xray.md) | [测验](./quizzes/observability/tracing/02-xray-quiz.md)
   - [OpenTelemetry](./observability/tracing/03-opentelemetry.md) | [测验](./quizzes/observability/tracing/03-opentelemetry-quiz.md)
   - [Dynatrace](./observability/tracing/04-dynatrace.md) | [测验](./quizzes/observability/tracing/04-dynatrace-quiz.md)
5. **告警**
   - [告警概览](./observability/alerting/README.md)
   - [Alertmanager](./observability/alerting/01-alertmanager.md) | [测验](./quizzes/observability/alerting/01-alertmanager-quiz.md)
   - [CloudWatch Alarms](./observability/alerting/02-cloudwatch-alarms.md) | [测验](./quizzes/observability/alerting/02-cloudwatch-alarms-quiz.md)
   - [Grafana OnCall](./observability/alerting/03-grafana-oncall.md) | [测验](./quizzes/observability/alerting/03-grafana-oncall-quiz.md)
6. [Grafana](./observability/grafana/README.md) | [测验](./quizzes/observability/grafana/grafana-quiz.md)
7. [可观测性优化指南](./observability/09-observability-optimization.md) | [测验](./quizzes/observability/09-observability-optimization-quiz.md)

### 运维指南
1. [基础设施设置](./ops/01-infrastructure-setup.md) | [测验](./quizzes/ops/01-infrastructure-setup-quiz.md)
2. [基础设施进阶](./ops/02-infrastructure-advanced.md) | [测验](./quizzes/ops/02-infrastructure-advanced-quiz.md)
3. [CI 管道](./ops/03-ci-pipelines.md) | [测验](./quizzes/ops/03-ci-pipelines-quiz.md)
4. [GitOps 多集群](./ops/04-gitops-multi-cluster.md) | [测验](./quizzes/ops/04-gitops-multi-cluster-quiz.md)
5. [GitOps 自动化](./ops/05-gitops-automation.md) | [测验](./quizzes/ops/05-gitops-automation-quiz.md)
6. [扩缩容策略](./ops/06-scaling-strategies.md) | [测验](./quizzes/ops/06-scaling-strategies-quiz.md)
7. [可观测性告警](./ops/07-observability-alerts.md) | [测验](./quizzes/ops/07-observability-alerts-quiz.md)
8. [可观测性分析](./ops/08-observability-analysis.md) | [测验](./quizzes/ops/08-observability-analysis-quiz.md)
9. [可观测性技术栈](./ops/09-observability-stack.md) | [测验](./quizzes/ops/09-observability-stack-quiz.md)
10. [资源优化](./ops/10-resource-optimization.md) | [测验](./quizzes/ops/10-resource-optimization-quiz.md)
11. [升级运维](./ops/11-upgrade-operations.md) | [测验](./quizzes/ops/11-upgrade-operations-quiz.md)
12. [活动容量规划操作手册](./ops/12-event-capacity-planning.md) | [测验](./quizzes/ops/12-event-capacity-planning-quiz.md)
13. [FinOps 成本可视化平台](./ops/13-finops-cost-platform.md) | [测验](./quizzes/ops/13-finops-cost-platform-quiz.md)
14. [Tekton Pipelines](./ops/14-tekton-pipelines.md) | [测验](./quizzes/ops/14-tekton-pipelines-quiz.md)
15. [可用区集群运维](./ops/15-zonal-operations-guide.md) | [测验](./quizzes/ops/15-zonal-operations-guide-quiz.md)
16. [故障排除操作手册](./ops/16-troubleshooting-playbook.md) | [测验](./quizzes/ops/16-troubleshooting-playbook-quiz.md)
17. [EKS Spot 生产实验与结果评估](./ops/17-spot-production-experiments.md) | [测验](./quizzes/ops/17-spot-production-experiments-quiz.md)

## 实验指南

我们提供动手实验指南，帮助你在学习理论后于真实环境中进行实践。

- [实验指南列表](./labs/README.md)
- 基础：Linux 基础知识、Linux 运维、容器实验
- 核心：Pod、Service、存储、ConfigMap 实验
- EKS：集群创建实验

### 可观测性端到端实验
1. [实验系列简介](./labs/observability/README.md)
2. [第 1 部分：基础设施设置](./labs/observability/01-infrastructure-setup-lab.md) | [测验](./quizzes/observability/labs/01-infrastructure-setup-quiz.md)
3. [第 2 部分：可观测性技术栈](./labs/observability/02-observability-stack-lab.md) | [测验](./quizzes/observability/labs/02-observability-stack-quiz.md)
4. [第 3 部分：MSA 部署与金丝雀发布](./labs/observability/03-msa-deployment-lab.md) | [测验](./quizzes/observability/labs/03-msa-deployment-quiz.md)
5. [第 4 部分：负载测试与自动扩缩容](./labs/observability/04-load-testing-scaling-lab.md) | [测验](./quizzes/observability/labs/04-load-testing-scaling-quiz.md)
6. [第 5 部分：告警与 AIOps](./labs/observability/05-alerting-aiops-lab.md) | [测验](./quizzes/observability/labs/05-alerting-aiops-quiz.md)
7. [第 6 部分：分布式跟踪分析](./labs/observability/06-distributed-tracing-lab.md) | [测验](./quizzes/observability/labs/06-distributed-tracing-quiz.md)

## 学习指南

### 初学者学习路径
1. 按以下顺序学习：**Linux 与容器** -> **Kubernetes 核心概念** -> **Amazon EKS**
2. 阅读每章后，完成相应测验以检查理解情况
3. 在练习环境中亲自动手执行命令和示例代码

### 高级用户学习路径
1. 按以下顺序学习：**Amazon EKS** -> **AI/ML** -> **服务网格** -> **安全与策略**
2. 通过 **Cilium** 部分深入学习网络
3. 聚焦特定工具或技术进行深入学习

### 如何使用测验
- 点击每份文档末尾的测验链接来检验学习成果
- 先思考答案，再展开查看
- 对于答错的问题，请复习相应文档

## 贡献

如果你想为本项目做出贡献：
1. 发现拼写错误或内容错误时，请提交 issue
2. 提出新主题或改进建议
3. 提出测验题目的新增或改进建议

## 许可证

本培训材料可免费用于学习。
