# AI/ML 工作负载

> **评审基线**：GPU Operator 26.7.3 / NVIDIA device plugin 0.20.2 / FSx CSI 1.11.0
> **最后更新**：2026年12月19日

Kubernetes 是运行 AI/ML 工作负载的强大平台。本章将介绍如何在 EKS 上运行 AI/ML 工作负载，并探讨最佳实践。

## AI/ML 工作负载的特点

与典型的应用程序工作负载相比，AI/ML 工作负载具有不同的特点：

![AI/ML 工作负载的不同阶段对 GPU、CPU、内存和网络有不同的要求。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-0.html)

1. **资源密集型**：需要大量计算资源，包括 GPU、高性能 CPU 和大量内存。
2. **数据密集型**：需要快速访问大型数据集。
3. **分布式处理**：大规模模型训练需要跨多个节点进行分布式处理。
4. **工作负载多样化**：包括训练、推理和数据预处理等多种工作负载。

## AI/ML 设计方面的区别

请根据所选框架、镜像、设备和 Kubernetes 版本验证支持情况：

### 1. 大型语言模型（LLM）部署

近年来，大型语言模型（LLM）已成为 AI 领域最受瞩目的技术之一。在 Kubernetes 上高效部署 LLM 时，需要考虑以下关键事项：

- **模型分片**：将大型模型分布到多个 GPU 上
- **精度选择**：区分 FP16/BF16 计算与 INT8/INT4 量化，并验证准确率和设备支持情况
- **推理优化**：使用 vLLM、TensorRT、ONNX Runtime 等提升推理性能
- **扩展策略**：通过横向扩展提高吞吐量

### 2. AI 编排框架

用于在 Kubernetes 上管理 AI/ML 工作负载的专用编排框架：

- **Kubeflow**：全面的机器学习工作流平台
- **Kubernetes 上的 Ray**：分布式计算框架
- **KServe**：通过 Knative/Standard 等路径管理推理
- **Seldon Core**：模型服务和监控

### 3. GPU 共享和优化

用于高效利用 GPU 资源的技术：

- **MIG（Multi-Instance GPU）**：对 NVIDIA A100/H100 GPU 进行分区
- **共享方式**：MPS 和时间切片彼此不同，也与 MIG 在隔离性/支持方面有所区别
- **动态分配**：根据需要动态分配 GPU 资源
- **GPU Operator**：自动化管理 Kubernetes 中的 GPU

### 4. MLOps 与 GitOps 集成

将 DevOps 原则应用于 AI/ML 生命周期管理：

- **模型版本控制**：将模型版本管理与 Git 集成
- **CI/CD 流水线**：自动化模型训练和部署
- **A/B 测试和金丝雀发布**：实验性比较与渐进式发布有不同的目标和指标
- **监控和反馈循环**：监控模型性能并重新训练

### 5. 向量数据库集成

将向量数据库集成用于嵌入和语义搜索：

- **Pinecone**：托管式向量搜索
- **Milvus**：开源向量数据库
- **Faiss**：Facebook AI 的高效相似性搜索库
- **OpenSearch**：具备向量搜索功能的搜索引擎

批量推理和在线推理的延迟/吞吐量目标不同。

## 在 EKS 中配置 AI/ML 基础设施

![示意图展示 EKS 节点以及显式配置的存储、网络和 AWS 集成。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-1.html)

### 节点类型选择

以下是容量示例，并非当前实例目录的完整列表，也不是排名。请检查区域可用性、配额、CPU 架构、GPU 内存和软件兼容性：

1. **GPU 实例**：
   - p4d.24xlarge：8 个 NVIDIA A100 GPU，320GB GPU 内存
   - p3.16xlarge：8 个 NVIDIA V100 GPU，128GB GPU 内存
   - g5.xlarge~g5.48xlarge：NVIDIA A10G GPU，最多 8 个 GPU
   - g4dn.12xlarge：4 个 T4 GPU；g4dn.16xlarge：1 个 T4 GPU（实例规格和 GPU 数量并非单调递增）

2. **CPU 优化型实例**：
   - c6i.32xlarge：128 个 vCPU，256GB 内存
   - c7g.16xlarge：64 个 vCPU（AWS Graviton3），128GB 内存

3. **内存优化型实例**：
   - r6i.32xlarge：128 个 vCPU，1024GB 内存
   - x2gd.16xlarge：64 个 vCPU，1024GB 内存

4. **Inferentia 实例**：
   - inf1.24xlarge：16 个 AWS Inferentia 芯片，96 个 vCPU，192GB 内存

5. **Trainium 实例**：
   - trn1.32xlarge：16 个 AWS Trainium 芯片，128 个 vCPU，512GB 内存

### 存储配置

AI/ML 工作负载需要高性能存储：

1. **Amazon EBS**：
   - gp3：默认通用型 SSD 存储
   - io2：高性能 SSD 存储
   - st1：吞吐量优化型 HDD 存储

2. **Amazon EFS**：
   - 适用于多个节点需要访问共享数据的情况
   - 性能模式：建议使用 General Purpose；上一代 Max I/O 与 Elastic 吞吐量不兼容
   - 吞吐量模式：Elastic、Provisioned 和 Bursting；请根据工作负载需求、定价和限制进行比较

3. **Amazon FSx for Lustre**：
   - 高性能并行文件系统
   - 可快速访问大型数据集
   - 通过与 S3 集成简化数据导入和导出

4. **Amazon S3**：
   - 存储大型数据集
   - 存储训练数据和模型工件

### 网络配置

分布式训练的网络配置：

1. **集群置放群组**：
   - 尽可能降低节点间的延迟
   - 将节点放置在同一可用区内

2. **增强联网**：
   - Elastic Network Adapter（ENA）
   - ENA Express
   - Elastic Fabric Adapter（EFA）

3. **VPC CNI 配置**：
   - 管理大规模 Pod 部署的 IP 地址
   - 配置辅助 IP 地址范围

## 部署 AI/ML 工作负载

![AMI 提供的 GPU 层、由 Operator 管理的功能，以及训练/服务组件。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-2.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-2.html)

### NVIDIA GPU Operator 和设备分配

EKS AL2023 NVIDIA AMI 已包含驱动程序和 Container Toolkit，因此应在 GPU Operator 中禁用这些组件的安装。AMI 不包含 device plugin/DRA 驱动程序，这些组件需要配置。Bottlerocket NVIDIA AMI 包含 device plugin。避免重复安装同一组件的管理方。

此命令会在**本地渲染**经过评审的 Operator Chart。部署前请检查 ClusterPolicy/RBAC 和实际安装要求。

```bash
# AL2023 NVIDIA AMI profile: host driver/toolkit are already installed.
helm repo add nvidia https://helm.ngc.nvidia.com/nvidia
helm repo update nvidia
helm template gpu-operator nvidia/gpu-operator \
  --version v26.7.3 --namespace gpu-operator \
  --set driver.enabled=false --set toolkit.enabled=false \
  > gpu-operator.rendered.yaml
```

NVIDIA 扩展资源为 `nvidia.com/gpu`。整数形式的限制值意味着请求值相同；如果两者都指定，则必须一致。`0.5` 不是有效的 GPU 分配值。此处的 CUDA 12.8 镜像仅作示例；部署前请验证主机驱动程序/架构兼容性，并固定镜像摘要。本次评审未执行 GPU 运算。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-allocation-check
spec:
  restartPolicy: Never
  containers:
    - name: check
      image: nvidia/cuda:12.8.1-base-ubuntu22.04
      command: ["nvidia-smi", "-L"]
      resources:
        requests:
          cpu: "100m"
          memory: 128Mi
        limits:
          memory: 256Mi
          nvidia.com/gpu: 1
```

### Kubeflow 和分布式训练

请使用固定版本的 [26.03.1 安装指南](kubeflow/01-architecture-installation.md)了解依赖、身份和存储，而不要使用 master 分支上的单行安装命令。服务项目现名为 KServe；KFServing 是其历史名称。

分布式执行可以使用 [Trainer](kubeflow/05-training-operator.md)、旧版 TFJob/PyTorchJob，或单独的 MPI Operator。请根据已安装的 CRD/版本区分 MPI Operator API 与旧版 Training Operator。Job 控制器会创建 Pod；MPI launcher 或 torchrun 会启动进程。

单个 Pod 无法满足 torchrun --nnodes=2 的要求，而臆造的 Pod DNS 名称也不能提供 rendezvous。请提供实际的训练代码/镜像、worker 数量、Service/DNS、rank/后端、数据分片，以及检查点/超时/重试行为。Gang 调度需要单独的策略/调度器支持。

![Pod 创建和进程启动与 NCCL、AWS OFI NCCL、libfabric 和 EFA 通信及已配置的检查点导出彼此独立。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-3.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-3.html)

使用 EFA 运行 NCCL 时，通信路径为 AWS OFI NCCL 插件 → libfabric → EFA。MPI 可以启动进程，但不是 NCCL 必需的传输层。请分别验证 ENA/EFA、GPUDirect、安全组、AMI 和库。在 EKS 上，仅配置 Multus/SR-IOV 或挂载设备 hostPath 并不能配置 EFA/GPUDirect。

### 模型服务

请检查 [KServe](kubeflow/06-kserve.md) 的 Knative/Standard 模式、运行时/模型格式、URI 访问、协议和 GPU 设备配置。仅请求 GPU 并不能启用 GPU 推理。Triton 还需要模型仓库、后端配置和就绪状态验证。

TorchServe 声明不再进行主动维护，也没有计划提供安全修复，因此不适合作为新部署的维护型默认方案。不要通过未经身份验证的 LoadBalancer 同时公开推理、管理和指标端口。请配置经过身份验证的入口和适当的内部管理访问。

![经过身份验证的请求路径、模型/镜像访问，以及单独的副本/资源调整。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-4.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-4.html)

## AI/ML 工作负载优化

![GPU、训练、存储和成本优化需要在实际工作负载上进行测量。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-5.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-5.html)

### GPU 共享和内存

时间切片会提供共享 GPU 访问，但不提供内存/故障隔离，也不保证按比例分配性能。MPS 使用单独的控制守护进程；经评审的插件文档将其支持标为实验性，并且不支持启用了 MIG 的设备。仅设置 RuntimeClass 并运行一个特权 MPS Pod，并不能配置节点级共享。

以下是独立 device-plugin 配置。如果 GPU Operator 管理该插件，请改用其管理方提供的配置路径。

```yaml
# device-plugin-sharing.yaml: NVIDIA device plugin configuration, not a Pod.
version: v1
sharing:
  timeSlicing:
    renameByDefault: true
    failRequestsGreaterThanOne: true
    resources:
      - name: nvidia.com/gpu
        replicas: 2
```

```bash
# Alternative to an operator-owned plugin; do not install a second owner.
helm repo add nvdp https://nvidia.github.io/k8s-device-plugin
helm repo update nvdp
helm template nvdp nvdp/nvidia-device-plugin \
  --version 0.20.2 --namespace nvidia-device-plugin \
  --set config.default=shared \
  --set-file config.map.shared=device-plugin-sharing.yaml \
  > device-plugin.rendered.yaml
```

此配置会公开 nvidia.com/gpu.shared；Pod 对该资源请求的值应为整数 1。replicas=2 并不保证获得一半 GPU 内存。请在实际 GPU 硬件上验证所选节点、资源分配和争用情况。

### 放置和拓扑

区域/地域注解不会控制 Pod 放置。请根据实际节点标签使用 nodeSelector/affinity；反亲和性/分布选择器也必须匹配 Pod 标签。请将下方示例中的 AZ 替换为实际值。同一 AZ 放置、跨节点分布和 gang 准入是不同的约束。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: placement-check
  labels:
    app: placement-check
spec:
  restartPolicy: Never
  nodeSelector:
    topology.kubernetes.io/zone: us-west-2a
  affinity:
    podAntiAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          podAffinityTerm:
            labelSelector:
              matchLabels:
                app: placement-check
            topologyKey: kubernetes.io/hostname
  containers:
    - name: check
      image: python:3.12-slim
      command: ["python", "-c", "print('placement check')"]
      resources:
        requests:
          cpu: "100m"
          memory: 64Mi
        limits:
          cpu: "1"
          memory: 128Mi
```

### 存储和缓存

静态 FSx CSI 预配通过 PV/PVC 连接**现有文件系统**。请将文件系统 ID、DNS、挂载名称、容量和命名空间替换为实际值。Retain 可避免自动删除文件系统；在单独清理之前，相关费用仍会产生。

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: ml-fsx-existing
spec:
  capacity:
    storage: 1200Gi
  volumeMode: Filesystem
  accessModes: [ReadWriteMany]
  storageClassName: ""
  persistentVolumeReclaimPolicy: Retain
  mountOptions: [flock]
  csi:
    driver: fsx.csi.aws.com
    volumeHandle: fs-0123456789abcdef0
    volumeAttributes:
      dnsname: fs-0123456789abcdef0.fsx.us-west-2.amazonaws.com
      mountname: replace-with-actual-mount-name
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: ml-dataset
  namespace: ml-workloads
spec:
  accessModes: [ReadWriteMany]
  storageClassName: ""
  volumeName: ml-fsx-existing
  resources:
    requests:
      storage: 1200Gi
```

动态预配会根据 StorageClass/PVC 创建文件系统。不要在 StorageClass 中放置静态 volumeHandle/DNS 设置，也不要混用未定义的 fsx.aws.k8s.io/Lustre 资源。请使用[驱动程序的动态预配示例](https://github.com/kubernetes-sigs/aws-fsx-csi-driver/tree/v1.11.0/examples/kubernetes/dynamic_provisioning)，并检查特定部署类型的吞吐量/备份规则；SCRATCH_2 不能使用仅适用于持久存储的选项。

单独的 Alluxio worker DaemonSet 并不是完整的缓存部署。请设计 master/worker 角色、路径、内存、网络、一致性和保留策略。在实际挂载的 PVC 上使用单独的测试路径进行基准测试；对未挂载的 /data 运行 FIO 并不能测量 FSx 性能。

## 监控和日志记录

![Prometheus 指标、Alertmanager 通知、Grafana 查询和已配置的 Fluent Bit 日志输出。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-6.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-6.html)

### Prometheus 和 Grafana

DCGM Exporter 提供 GPU 指标，这些指标不同于 device-plugin 的可分配容量。避免使用另一个 DaemonSet 重复部署由 Operator 管理的 exporter。containerd 环境不需要挂载 Docker socket。

ServiceMonitor 选择的是 **Service 标签和命名端口**，而不是直接选择 Pod 标签。请将这些值与已安装的 exporter Service 匹配，并确保 Prometheus 也会选择相应的 ServiceMonitor 命名空间/标签。

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: gpu-metrics
  namespace: monitoring
spec:
  namespaceSelector:
    matchNames: [gpu-operator]
  selector:
    matchLabels:
      app: nvidia-dcgm-exporter
  endpoints:
    - port: gpu-metrics
      interval: 15s
```

除了应用请求、错误和延迟直方图，还应观察 GPU 利用率/内存/错误。准确率评估需要一条使用真实值的评估路径；增加副本并不会提升模型质量。请将旧版 Grafana graph/flot JSON 替换为当前的时序/仪表格式，并填写实际数据源 UID，然后验证导入。

### 日志收集

containerd CRI 日志封装与应用程序 JSON 属于不同层。请配置 Fluent Bit 的 CRI/多行解析、路径、位置数据库/轮转以及 Kubernetes 元数据 RBAC。不要复制已移除的 Elasticsearch/OpenSearch 文档类型或未定义的解析器名称。CloudWatch/输出集成需要镜像插件、工作负载 IAM 和网络访问。请妥善管理敏感模型有效载荷和重试缓冲区的增长情况。请参阅[可观测性指南](../observability/README.md)中选定的收集路径。

## 成本优化

### Spot 和节点预配

Spot 中断/容量不足需要外部检查点、重试/幂等机制和恢复时间验证。请使用 [Karpenter 指南](../autoscaling/02-karpenter.md)中当前的 NodePool/EC2NodeClass 配置，包括镜像/AMI 修订版本、taint/toleration、限制和中断处理。混合 CPU/GPU 节点组与 EKS Hybrid Nodes 产品不是一回事。

### HPA 和指标

请将 HPA Resource 指标用于 metrics-server 提供的 CPU/内存指标。nvidia.com/gpu 分配量不是 GPU 利用率 Resource 指标。GPU/请求信号需要 exporter 和自定义/外部指标适配器。

此示例使用适配器按**命名空间/Pod**公开的 RPS。目标 Deployment 和适配器需要单独安装；100 RPS 是示例目标，需要通过测量进行校准。请指定一个扩缩容管理方，不要让多个 HPA/KEDA 控制器同时管理同一副本数。

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: inference-hpa
  namespace: ml-workloads
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: inference-service
  minReplicas: 1
  maxReplicas: 10
  metrics:
    - type: Pods
      pods:
        metric:
          name: inference_requests_per_second
        target:
          type: AverageValue
          averageValue: "100"
```

聚合/标签分组错误可能导致适配器无法返回每个 Pod 的值。直方图百分位数或模型准确率并不自动适合作为按比例扩缩容的 HPA 信号。请同时测量负载/队列/延迟/利用率和实际吞吐量。Pod 数量减少后，EC2 费用可能会一直产生到节点终止；仅根据一天中的时间扩缩容并不会降低按需实例费率。

### 数据和模型访问

Kubernetes RBAC 管理 API 访问；S3/KMS 权限则使用工作负载 IAM。请使用对象存储、加密和基于文件的凭证，不要将大型模型或解密密钥放入 Secrets 或环境变量中。Secret 的 base64 编码不等于加密。同一 peer 中的 NetworkPolicy namespaceSelector 和 podSelector 是 AND 关系；分开的条目则是 OR 关系。还应允许实际需要的 DNS/存储/指标通信方向。

## 验证和参考资料

本章根据官方 GPU Operator/device-plugin Helm 渲染结果及清单/配置审查进行了修订。未实际执行 GPU、FSx 创建/挂载、分布式训练、服务或自动扩缩容操作。请在目标环境中验证组件版本和节点要求。

- [EKS 加速型 AMI](https://docs.aws.amazon.com/eks/latest/userguide/ml-eks-optimized-ami.html)
- [Kubernetes GPU 调度](https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/)
- [NVIDIA device plugin 0.20.2](https://github.com/NVIDIA/k8s-device-plugin/tree/v0.20.2)
- [FSx CSI 1.11.0](https://github.com/kubernetes-sigs/aws-fsx-csi-driver/tree/v1.11.0)
- [EFS 性能模式](https://docs.aws.amazon.com/efs/latest/ug/performance.html)
- [Kubernetes HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)

## 测验

要检验你对本章内容的掌握情况，请尝试[主题测验](../quizzes/ai-ml/03-ai-ml-workloads-quiz.md)。
