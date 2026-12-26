# 第 2 部分：KubeRay Operator

> **审查基线**：KubeRay 1.8.0 · Ray 2.58.0 · 2026-12-19（从 1.7.1 更新：已对照 v1.8.0 检查 Chart 值和源码链接，未重新运行示例）

## 实验环境设置

准备受支持的 Kubernetes 版本、兼容的 kubectl 版本和 Helm 3。审查 CPU 配置不需要 GPU 硬件或 Karpenter。实际 EKS 容量可以来自现有的托管节点组、Karpenter、Cluster Autoscaler，或集群选用的配置方式。

此处的验证涵盖官方 Chart 下载和原生 Helm 渲染、CRD Schema 检查，以及 Ray 2.58.0 的 autoscaler 配置生成器。**这些验证不能证明 API Server 准入/CEL、控制器协调、实时自动扩缩或 GPU 执行正常。**

## KubeRay 的作用

KubeRay 会将 Ray CR 协调为 Pod、Service 和相关资源。不要假设普通 RayCluster 工作组必然是 Deployment 或 StatefulSet。一个 Ray 节点通常对应一个 Ray Pod，它与承载该 Pod 的 Kubernetes/EC2 节点是不同的。

安装 Operator 不会启动 Ray 工作负载。需要另外创建 RayCluster、RayJob 或 RayService 等资源。并非每次 spec 变更都会自动就地应用到现有 Pod；请检查更新路径。

## CRD 和功能门控

1.8.0 Chart 包含 **RayCluster、RayJob、RayService 和 RayCronJob** CRD。它们均提供 `ray.io/v1`。前三种还保留已弃用的 `v1alpha1`；新示例使用 `v1`。

| 资源 | 作用和边界 |
|---|---|
| RayCluster | 管理一个 head Pod 和多个工作组；也可以仅配置 head |
| RayJob | 批处理任务提交，以及可选的 RayCluster 生命周期管理；请区分使用现有集群的情况和清理策略 |
| RayService | 管理 RayCluster 和 Serve 应用；请检查升级和流量切换条件 |
| RayCronJob | 按计划创建 RayJob；尽管已安装其 CRD，控制器功能门控默认仍为禁用 |

Chart 默认启用 beta 功能门控 `RayServiceIncrementalUpgrade`。mTLS、RayCluster NetworkPolicy 和自动注入 History 收集器的 alpha 功能门控均处于禁用状态。History Server 的 beta 状态与自动注入 alpha 收集器的状态不同。功能门控可用，并不意味着资源已配置该功能。

### RayJob 清理

`shutdownAfterJobFinishes` 默认为 false。默认值 `ttlSecondsAfterFinished: 0` 不会启用该选项。请明确配置清理、重试以及运行前/执行期限。1.7 版还提供 `deletionStrategy`，但有一些限制，例如不能混用旧版 onSuccess/onFailure 策略与 deletionRules。

请区分共享集群的选择与清理由控制器创建的集群，并在此之前保留结果、检查点和日志。删除 RayCluster 不会自动清理外部制品/PVC，也不会自动消除所有 EC2 费用。

### RayService 升级

`NewCluster` 和 `NewClusterWithIncrementalUpgrade` 都会创建新集群。后者使用 Kubernetes Gateway API 和合适的 GatewayClass 实现，逐步切换流量。这不同于仅在现有集群中滚动更新少量 Pod。

尽管自 1.7 版起默认启用增量升级功能门控，升级策略、Gateway 配置、备用容量、就绪状态和排空要求仍然很重要。零停机是目标，不是对所有应用的保证。[第 4 部分](04-ray-serve.md) 将更详细地介绍 Serve 的行为。

## 自动扩缩层级

通过 `enableInTreeAutoscaling: true` 启用 Ray 自动扩缩。KubeRay 会配置 head Pod 中的 autoscaler sidecar 和所需权限。示例明确设置 `autoscalerOptions.version: v2`，而不是依赖对版本敏感的默认值。

Ray autoscaler 会检查任务、actor、放置/资源请求以及期望的工作组大小；KubeRay 会调整 Pod 数量。使用 `numOfHosts` 时，一个工作组副本可能对应多个 Ray Pod，因此 `replicas == Pod count` 并非总是成立。

Kubernetes 负责放置 Pod，而 Karpenter 等配置器会为无法调度的需求提供 EC2 容量。若 Pod 处于 Pending 状态是由镜像拉取、PVC、权限或配额导致，增加节点不一定能解决问题。Karpenter 的整合和漂移处理也是不同的控制行为。

Ray 2.58.0 的配置生成器将全局空闲超时默认设为 60 秒；工作组级别的空闲超时可以覆盖此行为。最小/最大副本数、活动状态、轮询和排空条件意味着它并不保证恰好在 60 秒后删除 Pod。

![KubeRay 将 RayCluster 的期望状态协调为 Pod；Ray autoscaler 根据工作负载需求请求工作节点容量；Kubernetes 放置和 EC2 配置则作为不同层级运行。](../../.gitbook/assets/en-ai-ml-ray-02-kuberay-operator-0.png)

[交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-ray-02-kuberay-operator-0.html)

## CPU/GPU 资源声明

**Pod 的 GPU limit 并非总是配置的唯一来源**。审查过的代码会按优先级处理结构化工作组 `resources`、`rayStartParams` 以及第一个 Ray 容器的 limits/requests。显式设置的 `num-gpus` 不会无条件地被容器 GPU limit 覆盖。

原生 Ray 2.58.0 配置检查结果显示：limit 为 1 时生成 GPU 1；`rayStartParams.num-gpus=2` 时生成 GPU 2；结构化工作组 `resources.GPU=3` 时生成 GPU 3。这**不会增加物理 GPU 的数量**。请确保 Kubernetes limits、设备插件、驱动程序、Ray 逻辑资源和可见硬件相互匹配。

最小副本数和 CPU/放置要求也会影响 GPU 工作组大小；GPU Pod 不一定只会在 GPU 任务处于 Pending 状态时才出现。还要区分 Ray 的逻辑 CPU 设置与容器的资源限制。

## 安装和升级 Operator

```bash
helm repo add kuberay https://ray-project.github.io/kuberay-helm/
helm repo update kuberay
helm pull kuberay/kuberay-operator --version 1.8.0 --untar --untardir ./vendor
helm template kuberay-operator ./vendor/kuberay-operator \
  --namespace kuberay-system --include-crds > operator.rendered.yaml
```

检查 CRD、RBAC、命名空间监听范围和功能门控。Chart 默认启用 leader election，并在整个集群范围内监听。若要缩小范围，请一并检查 `singleNamespaceInstall`、`watchNamespace` 及相关 RBAC 设置。

确认上下文和管理员权限后，再执行实际安装：

```bash
helm upgrade --install kuberay-operator kuberay/kuberay-operator \
  --version 1.8.0 --namespace kuberay-system --create-namespace
kubectl rollout status deployment/kuberay-operator -n kuberay-system
```

Helm 的 `crds/` 机制**不会自动升级或删除现有 CRD**。不要假设升级 Chart 后 Schema 已更新。请检查已存储的 CR 和 API 版本兼容性，然后根据相应版本的要求另行更新 CRD。删除 CRD 可能会删除其自定义资源。

## 最小 CPU 配置

此示例假设 `ray-demo` 命名空间已存在。已验证 CRD Schema；未测试控制器执行、镜像启动或自动扩缩。

```yaml
apiVersion: ray.io/v1
kind: RayCluster
metadata:
  name: ray-cpu-demo
  namespace: ray-demo
spec:
  rayVersion: '2.58.0'
  enableInTreeAutoscaling: true
  autoscalerOptions:
    version: v2
    idleTimeoutSeconds: 60
  headGroupSpec:
    serviceType: ClusterIP
    rayStartParams:
      num-cpus: '0'
    template:
      spec:
        containers:
          - name: ray-head
            image: rayproject/ray:2.58.0-py312
            resources:
              requests:
                cpu: '1'
                memory: 2Gi
              limits:
                cpu: '1'
                memory: 2Gi
  workerGroupSpecs:
    - groupName: cpu
      replicas: 0
      minReplicas: 0
      maxReplicas: 2
      rayStartParams: {}
      template:
        spec:
          containers:
            - name: ray-worker
              image: rayproject/ray:2.58.0-py312
              resources:
                requests:
                  cpu: '1'
                  memory: 2Gi
                limits:
                  cpu: '1'
                  memory: 2Gi
```

完整的 Schema 测试样例为 head 和 worker 使用 `rayproject/ray:2.58.0-py312`，并将 CPU 1/内存 2 GiB 设为 requests 和 limits。设置 `rayVersion` 本身并不会升级容器镜像。还要验证运行时、Python 和镜像之间的兼容性。

仅允许可信主体访问 dashboard、Ray Client 和任务提交入口。令牌身份验证需要单独配置；它不等同于 TLS，也不代表每个应用端点都受到访问控制。请依照组织策略检查 Secret 的交付方式，并避免在公开的清单和日志中暴露敏感令牌。

## 主要来源

- [KubeRay 1.8.0 发布版本](https://github.com/ray-project/kuberay/releases/tag/v1.8.0)
- [1.8.0 Chart 值](https://github.com/ray-project/kuberay/blob/v1.8.0/helm-chart/kuberay-operator/values.yaml)
- [Pod/资源构造](https://github.com/ray-project/kuberay/blob/v1.8.0/ray-operator/controllers/ray/common/pod.go)
- [Ray 2.58.0 autoscaler 配置](https://github.com/ray-project/ray/blob/ray-2.58.0/python/ray/autoscaler/_private/kuberay/autoscaling_config.py)
- [RayJob API](https://github.com/ray-project/kuberay/blob/v1.8.0/ray-operator/apis/ray/v1/rayjob_types.go)
- [RayService API](https://github.com/ray-project/kuberay/blob/v1.8.0/ray-operator/apis/ray/v1/rayservice_types.go)
- [Helm CRD 生命周期](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/)

[下一篇：Train/Tune](03-ray-train-tune.md) · [主页](README.md) · [测验](../../quizzes/ai-ml/ray/02-kuberay-operator-quiz.md)
