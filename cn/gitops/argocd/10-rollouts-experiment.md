# Argo Rollouts Experiment 深入解析

> **支持的版本**：Argo Rollouts 1.10.2（另行标注历史版本 1.8.3/Kubernetes 1.33 报告）
> **最后更新**：2026年12月19日

## 目录

- [什么是 Experiment？](#what-is-an-experiment)
- [资源层级与创建链](#resource-hierarchy-and-creation-chain)
- [名称生成规则](#name-generation-rules)
- [流量路由行为](#traffic-routing-behavior)
- [测量与判定：AnalysisRun](#measurement-and-verdict-analysisrun)
- [结果传播与 Rollout 状态转换](#result-propagation-and-rollout-state-transitions)
- [操作示例](#working-example)
- [使用 kubectl 插件进行观察](#observing-with-the-kubectl-plugin)
- [验证结果](#verification-results)
- [后续步骤](#next-steps)
- [参考资料](#references)
- [测验](#quiz)

## 什么是 Experiment？

Experiment 是 Argo Rollouts 的一个 CRD，用于创建临时 ReplicaSet 并运行分析。它支持基线与金丝雀版本比较、部署前检查，以及使用真实流量进行实验。**创建独立的 ReplicaSet 本身并不能隔离生产流量**。请明确设计 Service 选择器、路由器和测试流量。

| 方面 | 金丝雀步骤 | Experiment 步骤 |
|---|---|---|
| Pod | Rollout 金丝雀 ReplicaSet | 临时 Experiment ReplicaSet |
| 流量 | 基本金丝雀使用 Pod 比例近似；配置后可进行加权路由 | 根据 Service/路由器配置，使用隔离流量或真实流量 |
| 完成方式 | 可以成为新的稳定版本 | 根据清理延迟策略将副本缩减为零 |
| 分析 | 特定版本的质量指标 | 独立的基线/金丝雀指标和测试流量 |

支持独立的 Experiment 和 Rollout 中的 Experiment 步骤。`specRef` 和 `weight` 属于 **Rollout 步骤模板**。独立的 Experiment 直接定义选择器和 Pod 模板。

## 资源层级与创建链

Rollout 到达 Experiment 步骤时，会沿着以下链条创建资源：

![Rollout 会创建一个 Experiment，该 Experiment 根据 spec.templates 创建基线和金丝雀 ReplicaSet，并根据 spec.analyses 创建 AnalysisRun；通过 templateName 引用的 AnalysisTemplate 则为 AnalysisRun 提供指标定义。](../../.gitbook/assets/en-gitops-argocd-10-rollouts-experiment-0.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-10-rollouts-experiment-0.html)

1. 更新到达 Experiment 步骤时会创建一个 Experiment。首次创建时会建立稳定版本，并跳过常规金丝雀步骤；请在**后续 Pod 模板发生更改时**观察 Experiment。
2. 控制器会为每个模板创建一个 ReplicaSet，并等待其请求的副本变为可用。就绪状态和 minReadySeconds 都很重要；超出进度截止时间会导致 Experiment 失败。
3. 所有副本都变为可用后，控制器会记录 `status.availableAt` 并启动分析。若配置了 `duration`，则从此时开始计时。
4. 完成结果会向上传播：Successful 会继续推进，Failed/Error 会中止，而 **Inconclusive 会暂停**。ReplicaSet/Service 的清理是单独的协调过程。

## 名称生成规则

Experiment 系列资源采用系统化的命名方式，仅凭名称就可以追溯所属 Rollout、修订版本和步骤。

| 资源 | 规则 | 测量示例 |
|----------|------|------------------|
| Experiment | `<rollout-name>-<new-version PodTemplateHash>-<revision>-<step-index>` | `demo-app-74d8d8b4fb-2-0` |
| ReplicaSet | `<experiment-name>-<template-name>` | `demo-app-74d8d8b4fb-2-0-baseline`、`demo-app-74d8d8b4fb-2-0-canary` |
| AnalysisRun | `<experiment-name>-<analysis-name>` | `demo-app-74d8d8b4fb-2-0-success-rate` |

上述示例来自 `demo-app` Rollout 的第 2 次修订更新中索引为 0 的步骤里的 Experiment。[验证结果](#verification-results)中的树状输出展示了实际层级。

这些是基础名称。Experiment/AnalysisRun 名称冲突时，名称后面可能会添加数字后缀；请通过 ownerReferences 和状态查找实际资源。

## 流量路由行为

只选择 `app: demo-app` 的生产 Service 也可能会选中 Experiment Pod。还要检查实际使用的哈希专属选择器；不要假定不同的哈希总能保证充分隔离。示例要求生产 Service 设置 `traffic-class: production`，并在 Experiment 模板中将其覆盖为 `experiment`。也要检查其他 Service 和网格路由。

以下是 Rollout `spec.strategy.canary.steps` 中某个条目的**两种替代写法**。创建 Service 并不会自动将外部流量接入该 Service。

```yaml
- experiment:
    duration: 1m
    templates:
    - name: baseline
      specRef: stable
      service: {}
    - name: canary
      specRef: canary
      service: {}
```

```yaml
- experiment:
    duration: 1m
    templates:
    - name: baseline
      specRef: stable
      weight: 5
    - name: canary
      specRef: canary
      weight: 5
```

- `service: {}` 会为该模板创建一个 Service。默认名称与 ReplicaSet 相同；可以使用 `service.name` 覆盖名称。声明的容器端口必须与应用实际监听的端口一致。
- `weight` 按模板设置。默认总权重为 100，因此 5 表示 5%；使用自定义 `maxTrafficWeight` 时请确认单位。设置权重也会创建 Service。
- 加权 Experiment 需要受支持的路由器。1.10 版文档列出了 ALB/Istio/SMI。常规金丝雀加权并不意味着 NGINX 或所有插件都支持 Experiment 流量拆分。

## 测量与判定：AnalysisRun

AnalysisRun 使用条件评估 provider 的结果。以下是 **AnalysisTemplate 的 spec 片段**；完整的 provider 配置见下方示例。缺少成功率或成功率超出范围时，两个条件都会为 false，结果为 Inconclusive。类型无效、HTTP/数据收集失败以及表达式错误会走 Error 路径。

```yaml
metrics:
- name: success-rate
  interval: 15s
  count: 3
  successCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil &&
    asFloat(payload.success_rate) >= 0.95 && asFloat(payload.success_rate) <= 1
  failureCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil &&
    asFloat(payload.success_rate) >= 0 && asFloat(payload.success_rate) < 0.95
  failureLimit: 1
  inconclusiveLimit: 1
  consecutiveErrorLimit: 2
```

| 条件 | 测量结果 |
|---|---|
| failureCondition=true | Failed，优先级高于 success |
| successCondition=true，failureCondition=false | Successful |
| 两者都为 false | Inconclusive |
| Provider 或表达式错误 | Error |

如果只配置成功条件，结果为 false 表示 Failed。如果只配置失败条件，结果为 false 表示 Successful。如果两个条件都未配置，则未发生数据收集错误的测量结果为 Successful。

| 字段 | 含义 | 超出限制时的结果 |
|---|---|---|
| failureLimit | 允许 Failed 的测量次数 | Failed |
| inconclusiveLimit | 允许 Inconclusive 的测量次数 | Inconclusive |
| consecutiveErrorLimit | 允许连续出现 Error 的次数，默认值为 4 | Error |

第二次失败测量会使 `failureLimit: 1` 超出限制。`count` 统计测量次数，而不是 HTTP 请求数。未设置 count 时，interval 会使测量无限重复；两者都省略时，只进行一次测量。三个时间窗口重叠的指标不等于三个独立样本。

## 结果传播与 Rollout 状态转换

![Experiment 的结果为 Successful 时会继续推进，Failed/Error 时会中止，Inconclusive 时会暂停；清理操作会在延迟策略规定的时间后进行。](../../.gitbook/assets/en-gitops-argocd-10-rollouts-experiment-1.png)

[🔍 查看交互式图表](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-10-rollouts-experiment-1.html)

| Experiment 结果 | Rollout 行为 |
|---|---|
| Successful | 继续执行下一步 |
| Failed / Error | 中止/降级；根据配置的路由/副本策略恢复稳定版本 |
| Inconclusive | 以 `InconclusiveExperiment` 状态暂停；进行调查并由操作人员作出决定 |

1.10 版不会无条件等待 duration **和** analysis 都完成。所有必需的分析都成功后，Experiment 可以在 duration 结束前完成。剩余的必需分析可能会使 Experiment 在 duration 结束后继续运行；duration 结束时，非必需分析可能会被终止。如果既未设置 duration，也没有必需分析，则 Experiment 会一直运行，直到被明确终止。示例省略了 duration，并通过有限次数的必需分析来完成流程。

`scaleDownDelaySeconds` 默认为 30 秒。终止状态、Pod 数量为零以及删除 Service 并不能保证同时发生。延迟结束后，控制器会缩减副本；可用副本达到零后，会移除生成的 Service。ReplicaSet/AnalysisRun 对象可能会根据历史记录/GC 策略保留。中止操作不会撤销数据库更改或外部副作用。

## 操作示例

这是一个**用于教学的控制流示例**。请安装 Rollouts 1.10.2/CRD 和插件，并另行在 `demo` 命名空间中提供一个名为 `metrics-mock` 的 HTTP Service，使其返回下方 JSON。示例不包含服务器实现，因此仅应用这些清单并不能保证成功。固定的模拟值无法衡量基线/金丝雀质量或真实流量比例。

```json
{"status":"ok","success_rate":0.99}
```

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo
---
apiVersion: v1
kind: Service
metadata:
  name: demo-production
  namespace: demo
spec:
  selector:
    app: demo-app
    traffic-class: production
  ports:
  - name: http
    port: 9898
    targetPort: http
---
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: success-rate-check
  namespace: demo
spec:
  metrics:
  - name: success-rate
    interval: 15s
    count: 3
    successCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil
      && asFloat(payload.success_rate) >= 0.95 && asFloat(payload.success_rate) <= 1
    failureCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil
      && asFloat(payload.success_rate) >= 0 && asFloat(payload.success_rate) < 0.95
    failureLimit: 1
    inconclusiveLimit: 1
    consecutiveErrorLimit: 2
    provider:
      web:
        url: http://metrics-mock.demo.svc.cluster.local/metrics.json
        jsonPath: '{$}'
---
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: demo-app
  namespace: demo
spec:
  replicas: 3
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: demo-app
  strategy:
    canary:
      steps:
      - experiment:
          scaleDownDelaySeconds: 30
          templates:
          - name: baseline
            specRef: stable
            replicas: 1
            metadata:
              labels:
                traffic-class: experiment
                experiment-role: baseline
            service: {}
          - name: canary
            specRef: canary
            replicas: 1
            metadata:
              labels:
                traffic-class: experiment
                experiment-role: canary
            service: {}
          analyses:
          - name: success-rate
            templateName: success-rate-check
            requiredForCompletion: true
      - setWeight: 20
      - pause:
          duration: 10s
  template:
    metadata:
      labels:
        app: demo-app
        traffic-class: production
      annotations:
        demo-revision: v1
    spec:
      containers:
      - name: app
        image: ghcr.io/stefanprodan/podinfo:6.15.0
        ports:
        - name: http
          containerPort: 9898
        readinessProbe:
          httpGet:
            path: /readyz
            port: http
        resources:
          requests:
            cpu: 50m
            memory: 64Mi
          limits:
            cpu: 500m
            memory: 128Mi
```

在专用实验集群中应用文件并建立第一个稳定修订版本后，更改 Pod 模板注解，以执行 Experiment 步骤。这展示的是控制器流程，而不是新镜像的质量。对于由 Argo CD 管理的资源，请在 Git 中进行更改，而不是修补实时状态。模拟成功率为 0.99 时会执行成功路径；为 0.50 时会超出 failureLimit 并中止；缺少成功率时会触发 Inconclusive 暂停。之后请检查实验资源的清理范围。

```bash
kubectl argo rollouts status demo-app -n demo --timeout=180s
# A second Pod-template revision exercises the steps; the image stays unchanged in this demo.
kubectl patch rollout demo-app -n demo --type merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"demo-revision":"v2"}}}}}'
kubectl argo rollouts get rollout demo-app -n demo --watch
```

没有 trafficRouting 时，`setWeight: 20` 是 Pod 比例的近似值。三个副本无法保证用户请求中恰好有 20% 被路由到目标版本。真实比较需要测试流量、检测/抓取机制、足够的样本，以及以下 **Experiment ReplicaSet** 哈希参数。这些不是 `podTemplateHashValue: Baseline/Canary` 字段。

```yaml
args:
- name: baseline-hash
  value: '{{templates.baseline.podTemplateHash}}'
- name: canary-hash
  value: '{{templates.canary.podTemplateHash}}'
```

另请参阅[指标比较示例](05-traffic-management.md#experiments)。

## 使用 kubectl 插件进行观察

`kubectl argo rollouts get rollout <name> --watch` 会实时显示完整的 Experiment 层级（Experiment → ReplicaSet → Pod，以及 AnalysisRun）。下方输出是原文档中历史版本 1.8.3 的记录，并非使用当前示例重新运行所得。不要将其中的名称、时间或清理时机视为 1.10.2 的新结果。

```
$ kubectl argo rollouts get rollout demo-app -n demo
Name:            demo-app
Namespace:       demo
Status:          ◌ Progressing
Strategy:        Canary
  Step:          0/3
  SetWeight:     0
  ActualWeight:  0

NAME                                                  KIND         STATUS         AGE  INFO
⟳ demo-app                                            Rollout      ◌ Progressing  51s
├──# revision:2
│  ├──⧉ demo-app-74d8d8b4fb                           ReplicaSet   • ScaledDown   29s  canary
│  └──Σ demo-app-74d8d8b4fb-2-0                       Experiment   ◌ Running      29s
│     ├──⧉ demo-app-74d8d8b4fb-2-0-baseline           ReplicaSet   ✔ Healthy      29s
│     │  └──□ demo-app-74d8d8b4fb-2-0-baseline-gvgnq  Pod          ✔ Running      29s  ready:1/1
│     ├──⧉ demo-app-74d8d8b4fb-2-0-canary             ReplicaSet   ✔ Healthy      29s
│     │  └──□ demo-app-74d8d8b4fb-2-0-canary-jq6lb    Pod          ✔ Running      29s  ready:1/1
│     └──α demo-app-74d8d8b4fb-2-0-success-rate       AnalysisRun  ◌ Running      29s  ✔ 2
└──# revision:1
   └──⧉ demo-app-779c8779bf                           ReplicaSet   ✔ Healthy      51s  stable
```

这段历史记录显示，修订版本 2 的主 ReplicaSet 已缩减。对于其他步骤顺序或 Service/路由器配置，这并不能证明生产环境不会受到流量影响。AnalysisRun 会在其状态中保留测量历史，以便事后分析：

```
$ kubectl get analysisrun demo-app-74d8d8b4fb-2-0-success-rate -n demo \
    -o jsonpath='{.status.metricResults[0]}' | python3 -m json.tool
{
    "consecutiveSuccess": 2,
    "count": 2,
    "measurements": [
        {
            "finishedAt": "2026-07-17T01:24:09Z",
            "phase": "Successful",
            "value": "{\"error_rate\":0.004,\"status\":\"ok\",\"success_rate\":0.99}"
        },
        ...
    ],
    "name": "success-rate",
    "phase": "Running",
    "successful": 2
}
```

## 验证结果

原文档报告了以下结果，测试环境为 1.8.3 源码构建版本和 Kubernetes 1.33/kwok（使用真实控制平面二进制程序，模拟节点/Pod 生命周期）。由于未附上完整的已执行清单、原始 API 转储和日志，本次审阅无法复现该报告。这些是历史观察结果，并非 1.10.2 的最新结果，也不能作为真实流量、Pod 就绪状态或应用质量的证据。

| 历史项目 | 原报告 |
|---------------|--------|
| 到达 Experiment 步骤时自动创建 Experiment，名称为 `<rollout>-<PodHash>-<revision>-<step>` | 报告名称为：`demo-app-74d8d8b4fb-2-0`（修订版本 2，步骤 0） |
| 根据模板创建 ReplicaSet，名称为 `<experiment>-<template>` | 报告名称为：`...-2-0-baseline`、`...-2-0-canary`，各有 1 个副本 |
| 为设置了 `service: {}` 的模板创建并清理 Experiment 范围内的 Service | 报告称已创建 `...-2-0-canary` Service，并确认其在 Experiment 结束后被删除 |
| 所有模板都健康后创建 AnalysisRun；以 `interval: 15s`/`count: 3` 重复测量 | 报告记录了 3 次测量，间隔为 15 秒，`successCondition` 的评估结果为 Successful |
| 成功路径：60 秒 duration 结束 → Experiment Successful → Experiment RS 缩减为 0 → 执行下一步（setWeight 20）→ Rollout Healthy | 报告称：正常工作 |
| 失败路径：指标恶化 → AnalysisRun 因 `failed (2) > failureLimit (1)` 而 Failed → Experiment Failed → Rollout 中止（Degraded），稳定版本保留 | 报告称：正常工作（中止消息会原样显示导致问题的指标名称） |

## 后续步骤

1. **[流量管理](05-traffic-management.md)**：将 Experiment 步骤与金丝雀/蓝绿策略及 Ingress 集成结合使用。

2. **[最佳实践](09-best-practices.md)**：了解渐进式交付的运维最佳实践。

## 参考资料

- [Experiment 官方文档](https://argoproj.github.io/argo-rollouts/features/experiment/)
- [Analysis 官方文档](https://argoproj.github.io/argo-rollouts/features/analysis/)
- [Experiment CRD 规范](https://argoproj.github.io/argo-rollouts/features/specification/)


- [1.10.2 Experiment 状态机](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/experiments/experiment.go)
- [1.10.2 Rollout 暂停/中止处理](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/rollout/experiment.go)
- [1.10.2 ReplicaSet 清理](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/experiments/replicaset.go)

## 测验

通过[Rollouts Experiment 测验](../../quizzes/gitops/argocd/10-rollouts-experiment-quiz.md)检验你对本章内容的掌握情况。
