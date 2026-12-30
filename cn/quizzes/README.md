# 云原生运维测验

阅读指南后，请使用这些测验检查对概念和执行要求的掌握情况。不同主题采用的形式各异，包括选择题、书面作答、练习和进阶问题。展开每个问题即可查看答案。

对于练习，请先检查指南中的版本、前提条件和验证范围，再运行命令。

## 完整测验索引

### 简介

- [使用 LLM 阅读：llms.txt 测验](./llm-guide-quiz.md)
- [指南路线图测验](./roadmap-quiz.md)

### AI/ML

- [AI/ML 工作负载测验](./ai-ml/03-ai-ml-workloads-quiz.md)
- [推理框架测验](./ai-ml/04-inference-frameworks-quiz.md)
- [vLLM 部署测验](./ai-ml/04-vllm-deployment-quiz.md)
- [在 EKS 上训练模型测验](./ai-ml/05-model-training-quiz.md)
- [EKS 上的 AI 基础设施测验](./ai-ml/06-ai-infrastructure-quiz.md)
- [AI/ML 最佳实践测验](./ai-ml/07-ai-ml-best-practices-quiz.md)
- [EKS 上的智能体式 AI 平台测验](./ai-ml/08-agentic-ai-platform-quiz.md)
- [LLM 网关测验](./ai-ml/08-llm-gateway-quiz.md)
- [提示注入检查 API 的集成点和限制测验](./ai-ml/10-prompt-injection-detection-quiz.md)
- [在模型外部授权 AI 智能体工具调用测验](./ai-ml/11-agent-tool-call-authorization-quiz.md)
- [根据错误成本选择欺诈检测阈值测验](./ai-ml/12-fraud-threshold-selection-quiz.md)
- [验证 AI 迁移的遗留代码输出等价性测验](./ai-ml/13-legacy-code-migration-verification-quiz.md)
- [评估并验证 AI 智能体 API 调用就绪情况测验](./ai-ml/14-agent-readiness-assessment-quiz.md)
- [智能体技能目录规模与选择准确率测验](./ai-ml/15-agent-skill-catalog-selection-quiz.md)
- [AI 客户回复的句子级依据检查测验](./ai-ml/16-reply-grounding-check-quiz.md)
- [EKS 上的 Kubeflow 架构与安装测验](./ai-ml/kubeflow/01-architecture-installation-quiz.md)
- [Kubeflow Pipelines 测验](./ai-ml/kubeflow/02-pipelines-quiz.md)
- [Kubeflow Notebooks 测验](./ai-ml/kubeflow/03-notebooks-quiz.md)
- [第 4 部分：Katib（超参数调优与 AutoML）测验](./ai-ml/kubeflow/04-katib-quiz.md)
- [Kubeflow Trainer 与分布式训练测验](./ai-ml/kubeflow/05-training-operator-quiz.md)
- [KServe 测验](./ai-ml/kubeflow/06-kserve-quiz.md)
- [MLflow 跟踪测验](./ai-ml/mlflow/01-tracking-quiz.md)
- [MLflow 模型注册表测验](./ai-ml/mlflow/02-model-registry-quiz.md)
- [MLflow 在 EKS 上的部署测验](./ai-ml/mlflow/03-eks-deployment-quiz.md)
- [Ray 架构测验](./ai-ml/ray/01-architecture-quiz.md)
- [KubeRay Operator 测验](./ai-ml/ray/02-kuberay-operator-quiz.md)
- [Ray Train / Tune 测验](./ai-ml/ray/03-ray-train-tune-quiz.md)
- [Ray Serve 测验](./ai-ml/ray/04-ray-serve-quiz.md)
- [SageMaker Qwen 平台架构测验](./ai-ml/sagemaker-ai/01-platform-architecture-quiz.md)
- [合成 PII 数据与令牌化测验](./ai-ml/sagemaker-ai/02-pii-data-tokenization-quiz.md)
- [SageMaker AI 与 MLflow 执行测验](./ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution-quiz.md)
- [SageMaker Qwen 事实验证结果测验](./ai-ml/sagemaker-ai/04-validation-results-quiz.md)

### 自动扩缩容

- [Knative 测验](./autoscaling/03-knative-quiz.md)
- [通过测量设置 CPU 目标跟踪阈值测验](./autoscaling/04-cpu-target-tracking-threshold-quiz.md)
- [KEDA 测验](./autoscaling/05-keda-quiz.md)
- [Karpenter 测验](./autoscaling/06-karpenter-quiz.md)

### 基础知识

- [Linux 基础测验](./basics/01-linux-basics-quiz.md)
- [Linux 运维技能测验](./basics/02-linux-advanced-quiz.md)
- [容器技术测验](./basics/03-container-technology-quiz.md)
- [Kubernetes 简介测验](./basics/04-kubernetes-introduction-quiz.md)
- [eBPF 基础知识测验](./basics/05-ebpf-fundamentals-quiz.md)
- [网络基础知识第 1 部分测验：分层模型、链路与路由](./basics/06-network-fundamentals-part1-quiz.md)
- [网络基础知识第 2 部分测验：传输与 TLS](./basics/06-network-fundamentals-part2-quiz.md)
- [网络基础知识第 3 部分测验：应用协议](./basics/06-network-fundamentals-part3-quiz.md)
- [网络基础知识第 4 部分测验：数据传输过程与云](./basics/06-network-fundamentals-part4-quiz.md)
- [systemd 自动启动与文件来源原理测验](./basics/07-systemd-autostart-file-origin-quiz.md)

### 容器镜像仓库

- [Docker Hub 测验](./container-registry/01-docker-hub-quiz.md)
- [Amazon ECR 测验](./container-registry/02-amazon-ecr-quiz.md)
- [Harbor 测验](./container-registry/03-harbor-quiz.md)
- [容器镜像仓库最佳实践测验](./container-registry/04-best-practices-quiz.md)

### Kubernetes 核心

- [集群架构测验](./core/01-cluster-architecture-quiz.md)
- [Pod 与工作负载测验](./core/02-pods-and-workloads-quiz.md)
- [Service 与网络测验](./core/03-services-networking-quiz.md)
- [存储测验](./core/04-storage-quiz.md)
- [配置测验](./core/05-configuration-secrets-quiz.md)
- [安全测验](./core/06-security-quiz.md)
- [策略测验](./core/07-policies-quiz.md)
- [调度、抢占与驱逐测验](./core/08-scheduling-preemption-eviction-quiz.md)
- [集群管理测验](./core/09-cluster-administration-quiz.md)
- [Kubernetes 中的 Windows 测验](./core/10-windows-in-kubernetes-quiz.md)
- [扩展 Kubernetes 测验](./core/11-extending-kubernetes-quiz.md)

### EKS 上的数据

- [现代数据管道剖析测验](./data-on-eks/01-data-pipeline-anatomy-quiz.md)
- [Airflow 架构测验](./data-on-eks/airflow/01-architecture-quiz.md)
- [Helm 部署与执行器选择测验](./data-on-eks/airflow/02-helm-deployment-quiz.md)
- [DAG 模式与 KubernetesPodOperator 测验](./data-on-eks/airflow/03-dag-patterns-quiz.md)
- [MWAA 集成测验](./data-on-eks/airflow/04-mwaa-integration-quiz.md)
- [第 5 部分：运维与安全测验](./data-on-eks/airflow/05-operations-quiz.md)
- [Kubernetes 上的 Flink 架构测验](./data-on-eks/flink/01-architecture-quiz.md)
- [Flink Kubernetes Operator 测验](./data-on-eks/flink/02-flink-kubernetes-operator-quiz.md)
- [状态、检查点与流处理模式测验](./data-on-eks/flink/03-state-checkpointing-streaming-quiz.md)
- [运维、高可用性与托管 Flink 测验](./data-on-eks/flink/04-operations-ha-quiz.md)
- [Kafka 基础知识测验](./data-on-eks/kafka/01-kafka-fundamentals-quiz.md)
- [Strimzi Operator 测验](./data-on-eks/kafka/02-strimzi-operator-quiz.md)
- [Kafka 运维测验](./data-on-eks/kafka/03-kafka-operations-quiz.md)
- [Schema Registry 测验](./data-on-eks/kafka/04-schema-registry-quiz.md)
- [Kafka Connect 与 MirrorMaker 测验](./data-on-eks/kafka/05-kafka-connect-mirrormaker-quiz.md)
- [MSK 集成测验](./data-on-eks/kafka/06-msk-integration-quiz.md)
- [第 7 部分：监控测验](./data-on-eks/kafka/07-monitoring-quiz.md)
- [第 8 部分：最佳实践测验](./data-on-eks/kafka/08-best-practices-quiz.md)
- [第 9 部分：Kafka 基准测试评审测验](./data-on-eks/kafka/09-kafka-benchmark-quiz.md)
- [Unified Studio 域与项目治理测验](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
- [Kubernetes 上的 Spark 基础知识测验](./data-on-eks/spark/01-spark-fundamentals-quiz.md)
- [Spark Operator 测验](./data-on-eks/spark/02-spark-operator-quiz.md)
- [Amazon EMR on EKS 测验](./data-on-eks/spark/03-emr-on-eks-quiz.md)
- [第 4 部分：性能与成本调优测验](./data-on-eks/spark/04-performance-tuning-quiz.md)
- [第 5 部分：最佳实践与安全测验](./data-on-eks/spark/05-best-practices-quiz.md)

### 数据库

- [EKS 上 ClickHouse 的实测基准测试测验](./database/01-clickhouse-on-eks-quiz.md)
- [DynamoDB 向量搜索与 S3 Vectors 的召回率、延迟和成本测验](./database/02-vector-search-recall-quiz.md)
- [Aurora PostgreSQL 故障转移后的缓冲区缓存与集群缓存管理测验](./database/03-aurora-failover-cold-cache-quiz.md)

### 无服务器

- [Lambda Web 函数中的并发、全局状态与成本测验](./serverless/01-lambda-web-functions-concurrency-quiz.md)
- [Lambda 托管实例的盈亏平衡测验](./serverless/02-lambda-managed-instances-break-even-quiz.md)

### Amazon EKS

- [EKS 简介测验](./eks/01-eks-introduction-quiz.md)
- [EKS 集群创建测验 - 第 1 部分](./eks/02-eks-cluster-creation-part1-quiz.md)
- [EKS 集群创建测验 - 第 2 部分](./eks/02-eks-cluster-creation-part2-quiz.md)
- [EKS 集群创建测验 - 第 3 部分](./eks/02-eks-cluster-creation-part3-quiz.md)
- [EKS 集群创建测验 - 第 4 部分](./eks/02-eks-cluster-creation-part4-quiz.md)
- [EKS 集群创建测验 - 第 5 部分](./eks/02-eks-cluster-creation-part5-quiz.md)
- [EKS 网络测验 - 第 1 部分](./eks/03-eks-networking-part1-quiz.md)
- [EKS 网络测验 - 第 2 部分](./eks/03-eks-networking-part2-quiz.md)
- [EKS 网络测验 - 第 3 部分](./eks/03-eks-networking-part3-quiz.md)
- [EKS 存储测验 - 第 1 部分](./eks/04-eks-storage-part1-quiz.md)
- [EKS 存储测验 - 第 2 部分](./eks/04-eks-storage-part2-quiz.md)
- [EKS 存储第 3 部分测验](./eks/04-eks-storage-part3-quiz.md)
- [Amazon EKS 安全测验](./eks/05-eks-security-quiz.md)
- [EKS 集群访问身份验证测验](./eks/05-eks-security-cluster-access-quiz.md)
- [IRSA 与 OIDC Provider 测验](./eks/05-eks-security-irsa-oidc-quiz.md)
- [EKS Pod Identity 测验](./eks/05-eks-security-pod-identity-quiz.md)
- [Amazon EKS 监控与日志记录测验](./eks/06-eks-monitoring-logging-quiz.md)
- [Amazon EKS 成本优化测验](./eks/07-eks-cost-optimization-quiz.md)
- [Amazon EKS 升级测验](./eks/08-eks-upgrades-quiz.md)
- [Amazon EKS 故障排除测验](./eks/09-eks-troubleshooting-quiz.md)
- [Amazon EKS 高可用性与弹性测验](./eks/10-eks-resiliency-quiz.md)
- [Amazon EKS 高级调试测验](./eks/11-eks-advanced-debugging-quiz.md)
- [Kubernetes 版本功能与路线图测验](./eks/12-kubernetes-version-roadmap-quiz.md)
- [EKS 功能测验](./eks/13-eks-capabilities-quiz.md)

### EKS Auto Mode

- [EKS Auto Mode 入门测验](./eks-auto-mode/01-getting-started-quiz.md)
- [EKS Auto Mode NodePool 配置测验](./eks-auto-mode/02-nodepool-configuration-quiz.md)
- [EKS Auto Mode 扩缩容行为测验](./eks-auto-mode/03-scaling-behavior-quiz.md)
- [EKS Auto Mode Spot 策略测验](./eks-auto-mode/04-spot-strategies-quiz.md)
- [EKS Auto Mode 运维测验](./eks-auto-mode/05-operations-quiz.md)
- [EKS Auto Mode 成本管理测验](./eks-auto-mode/06-cost-management-quiz.md)
- [EKS Auto Mode 节点生命周期测验](./eks-auto-mode/07-node-lifecycle-quiz.md)
- [EKS Auto Mode 工作负载优化测验](./eks-auto-mode/08-workload-optimization-quiz.md)
- [EKS Auto Mode 迁移指南测验](./eks-auto-mode/09-migration-guide-quiz.md)

### EKS 混合节点

- [EKS 混合节点前提条件测验](./eks-hybrid-nodes/01-prerequisites-quiz.md)
- [EKS 混合节点网络配置测验](./eks-hybrid-nodes/02-network-configuration-quiz.md)
- [EKS 混合节点气隙环境设置测验](./eks-hybrid-nodes/03-airgap-setup-quiz.md)
- [EKS 混合节点引导测验](./eks-hybrid-nodes/04-node-bootstrap-quiz.md)
- [EKS 混合节点 GPU 集成测验](./eks-hybrid-nodes/05-gpu-integration-quiz.md)
- [EKS 混合节点工作负载放置测验](./eks-hybrid-nodes/06-workload-placement-quiz.md)
- [节点生命周期管理测验](./eks-hybrid-nodes/07-node-lifecycle-quiz.md)
- [EKS 混合节点运维测验](./eks-hybrid-nodes/08-operations-quiz.md)
- [裸金属服务器 OS 安装与迁移测验](./eks-hybrid-nodes/09-bare-metal-os-setup-quiz.md)
- [EKS 混合节点网关测验](./eks-hybrid-nodes/10-hybrid-nodes-gateway-quiz.md)

### GitOps

- [ArgoCD 测验](./gitops/01-argocd-quiz.md)
- [FluxCD 测验](./gitops/02-fluxcd-quiz.md)
- [GitOps 工具比较测验](./gitops/03-gitops-comparison-quiz.md)
- [Flagger 渐进式交付测验](./gitops/04-flagger-quiz.md)
- [功能标志与 OpenFeature 测验](./gitops/05-feature-flags-quiz.md)
- [ArgoCD 安装测验](./gitops/argocd/01-installation-quiz.md)
- [ArgoCD Applications 测验](./gitops/argocd/02-applications-quiz.md)
- [ArgoCD 同步策略测验](./gitops/argocd/03-sync-strategies-quiz.md)
- [ArgoCD ApplicationSets 测验](./gitops/argocd/04-applicationsets-quiz.md)
- [ArgoCD 流量管理测验](./gitops/argocd/05-traffic-management-quiz.md)
- [ArgoCD 项目与 RBAC 测验](./gitops/argocd/06-projects-rbac-quiz.md)
- [ArgoCD 安全测验](./gitops/argocd/07-security-quiz.md)
- [ArgoCD 通知测验](./gitops/argocd/08-notifications-quiz.md)
- [ArgoCD 最佳实践测验](./gitops/argocd/09-best-practices-quiz.md)
- [Argo Rollouts 实验测验](./gitops/argocd/10-rollouts-experiment-quiz.md)

### 云治理

- [企业云治理概览测验](./governance/00-governance-overview-quiz.md)
- [Landing Zone、OU 与组织控制测验](./governance/01-landing-zone-and-ou-quiz.md)
- [账户结构与 IAM 边界测验](./governance/02-account-and-iam-quiz.md)
- [多账户、多集群 EKS 架构测验](./governance/03-eks-multi-account-multi-cluster-quiz.md)
- [共享 VPC 与连接测验](./governance/04-shared-vpc-and-connectivity-quiz.md)
- [数据与安全边界测验](./governance/05-data-security-boundaries-quiz.md)
- [决策框架与 PoC 设计测验](./governance/06-decision-framework-and-poc-quiz.md)

### 网络

- [Kubernetes 网络概览测验](./networking/00-networking-overview-quiz.md)
- [Amazon VPC CNI 测验](./networking/01-vpc-cni-quiz.md)
- [VPC Lattice 测验](./networking/02-vpc-lattice-quiz.md)
- [AWS Load Balancer Controller 测验](./networking/03-aws-lb-controller-quiz.md)
- [Gateway API 测验](./networking/04-gateway-api-quiz.md)
- [跨组织 VPC 连接测验](./networking/05-cross-org-vpc-connectivity-quiz.md)
- [AWS IPv6 与 VPC 连接第 1 部分测验](./networking/09-aws-ipv6-vpc-part1-quiz.md)
- [AWS IPv6 与 VPC 连接第 2 部分测验](./networking/09-aws-ipv6-vpc-part2-quiz.md)
- [AWS IPv6 与 VPC 连接第 3 部分测验](./networking/09-aws-ipv6-vpc-part3-quiz.md)
- [AWS IPv6 与 VPC 连接第 4 部分测验](./networking/09-aws-ipv6-vpc-part4-quiz.md)
- [Pod 网络基准测试测验](./networking/06-pod-network-benchmark-quiz.md)
- [SSH 密钥交换、主机密钥与用户密钥原理测验](./networking/beginner/05-ssh-access-key-principles-quiz.md)
- [Calico 简介测验](./networking/calico/01-introduction-quiz.md)
- [Calico 架构测验](./networking/calico/02-architecture-quiz.md)
- [Calico 网络模式测验](./networking/calico/03-networking-modes-quiz.md)
- [深入了解 BGP 测验](./networking/calico/04-bgp-deep-dive-quiz.md)
- [网络策略测验](./networking/calico/05-network-policy-quiz.md)
- [eBPF 数据平面测验](./networking/calico/06-ebpf-dataplane-quiz.md)
- [高级主题测验](./networking/calico/07-advanced-topics-quiz.md)
- [EKS 集成测验](./networking/calico/08-eks-integration-quiz.md)
- [运维测验](./networking/calico/09-operations-quiz.md)
- [Calico 术语表测验](./networking/calico/glossary-quiz.md)

#### Cilium

- [Cilium 简介与基本概念测验](./networking/cilium/01-introduction-quiz.md)
- [Cilium eBPF 测验](./networking/cilium/02-ebpf-quiz.md)
- [Cilium 网络验证练习](./networking/cilium/03-networking-quiz.md)
- [Cilium IPAM 与网络策略测验](./networking/cilium/04-ipam-policy-quiz.md)
- [Cilium L2–L7 网络与负载均衡测验](./networking/cilium/05-l2-l7-networking-quiz.md)
- [Cilium 安全与可见性测验](./networking/cilium/06-security-visibility-quiz.md)
- [Cilium 高级测验](./networking/cilium/07-advanced-topics-quiz.md)
- [术语表测验](./networking/cilium/glossary-quiz.md)
- [Cilium 网络概念测验](./networking/cilium/networking-concepts-quiz.md)

### 可观测性

- [可观测性优化测验](./observability/09-observability-optimization-quiz.md)
- [Prometheus Alertmanager 测验](./observability/alerting/01-alertmanager-quiz.md)
- [CloudWatch Alarms 测验](./observability/alerting/02-cloudwatch-alarms-quiz.md)
- [Grafana OnCall 测验](./observability/alerting/03-grafana-oncall-quiz.md)
- [Grafana 仪表板测验](./observability/grafana/grafana-quiz.md)
- [可观测性实验第 1 部分：基础设施设置测验](./observability/labs/01-infrastructure-setup-quiz.md)
- [可观测性实验第 2 部分：可观测性技术栈测验](./observability/labs/02-observability-stack-quiz.md)
- [可观测性实验第 3 部分：MSA 部署与金丝雀发布测验](./observability/labs/03-msa-deployment-quiz.md)
- [可观测性实验第 4 部分：负载测试与自动扩缩容测验](./observability/labs/04-load-testing-scaling-quiz.md)
- [可观测性实验第 5 部分：告警与 AIOps 测验](./observability/labs/05-alerting-aiops-quiz.md)
- [可观测性实验第 6 部分：分布式跟踪分析测验](./observability/labs/06-distributed-tracing-quiz.md)
- [Grafana Loki 测验](./observability/logging/01-loki-quiz.md)
- [Amazon OpenSearch Service 测验](./observability/logging/02-opensearch-quiz.md)
- [CloudWatch Logs 测验](./observability/logging/03-cloudwatch-logs-quiz.md)
- [用于日志分析的 ClickHouse 测验](./observability/logging/04-clickhouse-quiz.md)
- [日志收集器比较测验](./observability/logging/05-collectors-quiz.md)
- [日志记录概览测验](./observability/logging/README-quiz.md)
- [指标概览测验](./observability/metrics/00-metrics-overview-quiz.md)
- [Prometheus 测验](./observability/metrics/01-prometheus-quiz.md)
- [VictoriaMetrics 测验](./observability/metrics/02-victoriametrics-quiz.md)
- [Grafana Mimir 测验](./observability/metrics/03-mimir-quiz.md)
- [CloudWatch Metrics 测验](./observability/metrics/04-cloudwatch-metrics-quiz.md)
- [Datadog 测验](./observability/metrics/05-datadog-quiz.md)
- [Grafana Tempo 测验](./observability/tracing/01-tempo-quiz.md)
- [AWS X-Ray 测验](./observability/tracing/02-xray-quiz.md)
- [OpenTelemetry 测验](./observability/tracing/03-opentelemetry-quiz.md)
- [Dynatrace 测验](./observability/tracing/04-dynatrace-quiz.md)

### 运维

- [基础设施设置测验](./ops/01-infrastructure-setup-quiz.md)
- [基础设施进阶测验](./ops/02-infrastructure-advanced-quiz.md)
- [CI 流水线测验](./ops/03-ci-pipelines-quiz.md)
- [GitOps 多集群测验](./ops/04-gitops-multi-cluster-quiz.md)
- [GitOps 自动化测验](./ops/05-gitops-automation-quiz.md)
- [扩缩容策略测验](./ops/06-scaling-strategies-quiz.md)
- [可观测性告警测验](./ops/07-observability-alerts-quiz.md)
- [可观测性分析测验](./ops/08-observability-analysis-quiz.md)
- [可观测性技术栈测验](./ops/09-observability-stack-quiz.md)
- [资源优化测验](./ops/10-resource-optimization-quiz.md)
- [EKS 升级运维测验](./ops/11-upgrade-operations-quiz.md)
- [活动容量规划测验](./ops/12-event-capacity-planning-quiz.md)
- [FinOps 成本可见性平台测验](./ops/13-finops-cost-platform-quiz.md)
- [Tekton Pipelines 测验](./ops/14-tekton-pipelines-quiz.md)
- [可用区集群运维测验](./ops/15-zonal-operations-guide-quiz.md)
- [故障排除手册测验](./ops/16-troubleshooting-playbook-quiz.md)
- [EKS Spot 生产环境实验测验](./ops/17-spot-production-experiments-quiz.md)

### 平台工程

- [平台工程概览测验](./platform-engineering/00-platform-engineering-overview-quiz.md)
- [Helm 包管理器测验](./platform-engineering/01-helm-quiz.md)
- [Kubernetes 的 AWS 控制器（ACK）测验](./platform-engineering/02-ack-quiz.md)
- [KRO Helm 迁移测验](./platform-engineering/03-kro-quiz.md)
- [Kubernetes 扩展机制测验](./platform-engineering/04-kubernetes-extensions-quiz.md)
- [Backstage IDP 测验](./platform-engineering/06-backstage-idp-quiz.md)
- [Crossplane 测验](./platform-engineering/07-crossplane-quiz.md)
- [vCluster 测验](./platform-engineering/08-vcluster-quiz.md)

### 调度

- [自定义调度器测验（第 1 部分）](./scheduling/02-custom-scheduler-part1-quiz.md)
- [自定义调度器测验（第 2 部分）](./scheduling/02-custom-scheduler-part2-quiz.md)
- [自定义调度器测验（第 3 部分）](./scheduling/02-custom-scheduler-part3-quiz.md)

### 安全与策略

- [Kyverno 策略管理测验](./security/01-kyverno-policy-management-quiz.md)
- [Kubernetes 身份验证与授权测验](./security/02-kubernetes-auth-authz-quiz.md)
- [Pod 安全标准测验](./security/03-pod-security-standards-quiz.md)
- [网络策略测验](./security/04-network-policies-quiz.md)
- [机密管理测验](./security/05-secrets-management-quiz.md)
- [EKS 安全最佳实践测验](./security/06-eks-security-best-practices-quiz.md)
- [容器镜像安全测验](./security/07-image-security-quiz.md)
- [运行时安全测验](./security/08-runtime-security-quiz.md)
- [OPA Gatekeeper 测验](./security/09-opa-gatekeeper-quiz.md)
- [cert-manager 测验](./security/10-cert-manager-quiz.md)
- [Kubescape 测验](./security/11-kubescape-quiz.md)
- [SPIFFE/SPIRE 测验](./security/12-spiffe-spire-quiz.md)
- [容器镜像中软件包清单原理测验](./security/19-image-package-records-quiz.md)
- [不可信代码执行的隔离边界选择测验](./security/20-code-execution-isolation-quiz.md)
- [形式化验证的 VM 隔离保障范围测验](./security/21-verified-vm-isolation-quiz.md)
- [EKS 工作负载身份：签发、访问控制与外部 API 身份验证测验](./security/22-eks-workload-identity-for-agents-quiz.md)
- [IAM 策略变更自动批准标准测验](./security/23-iam-policy-auto-approval-quiz.md)
- [AI 智能体清单与所有权管理测验](./security/24-ai-agent-inventory-quiz.md)
- [使用 CVSS、EPSS 和 KEV 确定漏洞补丁优先级测验](./security/25-patch-prioritization-quiz.md)
- [阻止并检测通过 DNS 查询进行的数据外泄测验](./security/26-dns-exfiltration-firewall-quiz.md)
- [通过 Route 53 解析 IP 验证阻止 SNI 欺骗测验](./security/27-sni-egress-control-quiz.md)
- [GuardDuty 从检测到告警：延迟、聚合与缺口检查测验](./security/28-guardduty-detection-alerting-quiz.md)
- [在 ALB 和 AWS API 上验证后量子 TLS 测验](./security/29-post-quantum-tls-alb-quiz.md)
- [阻止 Pod 访问节点凭证并撤销会话测验](./security/30-node-credential-exposure-response-quiz.md)

### 服务网格

- [Istio 测验](./service-mesh/02-istio-quiz.md)
- [Cilium 服务网格架构测验](./service-mesh/cilium-service-mesh/architecture.md)
- [Cilium 服务网格入口与网关测验](./service-mesh/cilium-service-mesh/ingress-gateway.md)
- [Cilium 服务网格可观测性测验](./service-mesh/cilium-service-mesh/observability.md)
- [Cilium 服务网格安全测验](./service-mesh/cilium-service-mesh/security.md)
- [Cilium 服务网格流量管理测验](./service-mesh/cilium-service-mesh/traffic-management.md)
- [Istio 高级主题测验](./service-mesh/istio/advanced.md)
- [基础测验](./service-mesh/istio/basic.md)
- [Istio 比较测验](./service-mesh/istio/comparison.md)
- [可观测性测验](./service-mesh/istio/observability.md)
- [弹性测验](./service-mesh/istio/resilience.md)
- [安全测验](./service-mesh/istio/security.md)
- [流量管理测验](./service-mesh/istio/traffic-management.md)
- [Linkerd 架构测验](./service-mesh/linkerd/architecture.md)
- [Linkerd 安装测验](./service-mesh/linkerd/installation.md)
- [Linkerd 多集群测验](./service-mesh/linkerd/multi-cluster.md)
- [Linkerd 可观测性测验](./service-mesh/linkerd/observability.md)
- [Linkerd 安全测验](./service-mesh/linkerd/security.md)
- [Linkerd 流量管理测验](./service-mesh/linkerd/traffic-management.md)

- [App Mesh 与 VPC Lattice 架构测验](./service-mesh/vpc-lattice/01-appmesh-vs-lattice-quiz.md)
- [延迟影响分析测验](./service-mesh/vpc-lattice/02-latency-quiz.md)
- [IAM 身份验证流程测验](./service-mesh/vpc-lattice/03-auth-flow-quiz.md)
- [基础：链路本地与 SNI 测验](./service-mesh/vpc-lattice/04-networking-basics-quiz.md)
- [工作负载身份迁移测验](./service-mesh/vpc-lattice/05-spiffe-to-iam-quiz.md)
- [约束与决策要点测验](./service-mesh/vpc-lattice/06-constraints-quiz.md)
- [内核数据通路测验](./service-mesh/vpc-lattice/07-kernel-datapath-quiz.md)

### 存储

- [EBS gp2 与 gp3 实测基准测试测验](./storage/01-ebs-gp2-gp3-benchmark-quiz.md)
- [Amazon S3 文件挂载：同步、读取路径、并发与成本测验](./storage/02-s3-files-mount-quiz.md)
- [使用 EBS 多可用区卷的 EC2 自管理数据库故障转移测验](./storage/03-ebs-multi-az-db-failover-quiz.md)
- [S3 与 DynamoDB 上的分块文件存储测验](./storage/04-chunked-file-storage-quiz.md)

### 区块链

- [区块链基础知识测验](./blockchain/01-fundamentals-quiz.md)
- [在 EKS 上运行区块链节点测验](./blockchain/02-nodes-on-eks-quiz.md)
- [Amazon Managed Blockchain 测验](./blockchain/03-managed-blockchain-quiz.md)
- [金融服务视角测验](./blockchain/04-financial-services-quiz.md)

### Linux 内核

- [cat 读取文件时内核会做什么测验](./kernel/00-cat-system-calls-quiz.md)
- [容器背后的内核功能测验](./kernel/01-container-primitives-quiz.md)
- [内核网络协议栈测验](./kernel/02-network-stack-quiz.md)
- [EKS 节点内核调优测验](./kernel/03-eks-node-tuning-quiz.md)
- [共享内核的容器测验](./kernel/04-containers-share-kernel-quiz.md)
- [ConfigMap 卷更新与文件引用原理测验](./kernel/05-configmap-volume-file-reference-quiz.md)
- [已安装内核与正在运行的内核原理测验](./kernel/06-installed-vs-running-kernel-quiz.md)
