# Sidecar 与 Ambient 模式选择指南（EKS 1.36 测试结果）

> **报告的测试版本**：Istio 1.30.2 / EKS 1.36.2 / Fortio 1.69.4  
> **原始报告日期**：2026 年 8 月 21 日 · **内容审阅日期**：2026 年 9 月 11 日

本文档保留了报告中的 mTLS、NetworkPolicy、延迟和发布测量数据。未附上完整原始档案和精确运行脚本，本次审阅也未重新创建 AWS 集群。配置和算术检查并非对这些结果的独立复现。

附录现已修订为一份**实验室示例**，用于修正明确的脚本/配置缺陷。不得将其描述为历史数据的确切来源。任何新的测量都应保留实际软件、镜像摘要、策略和产物；不要将这些结果重新标记为 Istio 1.31 或其他版本。

在 AWS 上进行的第一手测试：[EKS 上的 Istio sidecar 与 ambient：延迟、代理 CPU、发布失败和 L7 策略陷阱](https://blog.atomai.click/istio-on-eks/)（韩语）与本报告分开测量，使用的是 EKS 1.36 和 Istio 1.31.2。

## 决策摘要

| 要求 | Sidecar | Ambient（L4，无 waypoint） | Ambient（L7，带 waypoint） | Cilium |
|---|---|---|---|---|
| mTLS | 报告的 STRICT 检查通过 | 报告的 STRICT 检查通过 | 报告的 STRICT 检查通过 | 未测量；身份双向认证和单独启用的 WireGuard/IPsec 并不是一个等效于 STRICT 的开关 |
| NetworkPolicy | 测试的应用端口规则有效 | 测试流量还需要 TCP 15008 | 测试流量还需要 TCP 15008 | 未测量；Cilium 可实施标准 Kubernetes NetworkPolicy 以及 CiliumNetworkPolicy/集群范围扩展 |
| 报告的 P50 高于基线 |+1.29 ms|+0.04 ms|+1.86 ms|未测量|
| 未调优的发布 |324 个 HTTP 503 + 2 个非 HTTP 错误 /60,000|0 个 HTTP 503 + 195 个非 HTTP 错误 /60,000|1,528 个 HTTP 503 + 84 个非 HTTP 错误 /59,913|未测量|
| 加固后的发布 |观测到 0 个错误 /60,000|观测到 0 个错误 /60,000|648 个 HTTP 503 /60,000|未测量|

在本报告中，Ambient L4 的 P50 观测差异较小，非成功响应也少于未调优的 sidecar。加固样本中，sidecar 和 Ambient L4 均记录到零错误。HTTP 503 计数为零本身并不等于零停机；waypoint 的观测错误比例既不能确定其固有故障率，也不能证明 IP 重用是其原因。

先选择必需功能，再根据工作负载预算验证总错误数、延迟、身份和运维要求。Cilium 列描述的是文档所述的能力；本轮测试没有部署 Cilium。

## 1. mTLS：测试结果（EKS 1.36.2、Istio 1.30.2）

原始报告提到一个专用的 `mesh-isolated-test` 集群、独立 VPC、Amazon Linux 2023 arm 64 m 7g.xlarge 节点，以及三个网格命名空间中按命名空间限定的 STRICT PeerAuthentication。报告称，控制平面和工作节点的 Kubernetes 版本均为 1.36.2。

记录的明文 Pod-IP 尝试失败：

```text
plaintext-client -> sidecar echo pod:8080  => connection reset
plaintext-client -> ambient-L4 echo:8080  => EOF
plaintext-client -> ambient-L7 echo:8080  => EOF
```

记录的网格内 Service 调用在三种模式下均返回 HTTP 200。与 Envoy 相关的响应头有所不同，但响应头的有无并不能证明流量已加密，也不能证明完整的代理路径。

证书命令检查的是持有/请求证书的代理。代理不是证书签发者：

| 工作负载 | 检查的代理 | SPIFFE ID | 根 CA |
|---|---|---|---|
| ambient-L4 echo | ztunnel | `spiffe://cluster.local/ns/mesh-test-ambient-l4/sa/default` | 共享 |
| ambient-L7 echo | ztunnel | `spiffe://cluster.local/ns/mesh-test-ambient-l7/sa/default` | 共享 |
| sidecar echo | istio-proxy | `spiffe://cluster.local/ns/mesh-test-sidecar/sa/default` | 共享 |


所示 ID 是**命名空间/ServiceAccount 身份**。使用同一个默认 ServiceAccount 的 Echo 和客户端 Pod 共享该身份；这些不是每个 Pod 唯一的 SPIFFE ID。工作负载证书由 Istiod 或配置的 CA 提供。

报告的负向/正向用例与这些流量受到 STRICT 强制执行的情况相符。但这并不能证明所有集群路径、协议、来源或绕过路径都受到覆盖。Ambient 使用 Istio CNI 网络命名空间捕获路径，并通过 TCP 15008 上的 HBONE；sidecar 模式使用工作负载代理。有关强制执行边界，请参阅 [mTLS 指南](../security/01-mtls.md)。

## 2. NetworkPolicy：测试结果

报告使用了 VPC CNI 网络策略强制执行，并将代理标识为 `v1.3.5-eksbuild.3`。报告未存档完整的附加组件配置/版本、策略端点或节点状态证据。历史结果中应保留报告的版本。

**报告记录的入站端口测试（作者称已确认强制执行）：**

| 模式 | 结果 |
|---|---|
| sidecar | ✅ 200 OK（不受影响） |
| ambient-L4 | ❌ 被阻止（`i/o timeout`） |
| ambient-L7 | ❌ 被阻止（`i/o timeout`） |


**报告记录的允许 8080 和 HBONE15008 后的结果：**

| 模式 | 结果 |
|---|---|
| ambient-L4 | ✅ 200 OK（已恢复） |
| ambient-L7 | ✅ 200 OK（已恢复） |


这些结果说明了 HBONE 对所测试路径的重要性。但这并不意味着所有现有策略都能在 sidecar 下原样工作，也不意味着允许 15008 就构成完整的最小权限 ambient 策略。源选择器、waypoint 路径、DNS/控制平面出站流量以及 CNI 实现都很重要。网络策略看到的是隧道端口；对于隧道内部的流量，应使用适当的身份/端口策略。

作者报告称，启用强制执行后重新创建 Pod，使负向对照生效。这是所报告配置下的观测结果，并不能证明当前每个代理都只能在 CNI ADD 阶段附加，也不能证明策略在所有情况下都不会追溯生效。测量前应验证协调状态和实际强制执行情况。AWS 当前文档区分了标准启动模式和严格启动模式：标准启动模式会在策略配置前允许流量；严格启动模式则需要明确允许必需的依赖项。

AWS 当前文档支持由控制器管理的 Pod，包括 Deployments、StatefulSets、DaemonSets 和 Jobs；独立 Pod 则有更多限制。Cilium 单独支持标准 NetworkPolicy 及其自身的策略 CRD。不能根据一种实现的结果推断另一种实现的行为。

## 3. 延迟：测试结果（T5）

报告描述了 Fortio 稳态测试：请求速率为 200 QPS，持续 60 秒，使用 16 个连接；同一 Graviton 集群上的每种情况均有 12,000 个成功请求：

| 情况 | P50 | P75 | P90 | P99 | P99.9 |
|---|---|---|---|---|---|
| no-mesh（基线） | 0.82ms | 1.33ms | 1.73ms | 1.97ms | 2.00ms |
| sidecar | 2.11ms | 2.60ms | 2.89ms | 3.91ms | 8.00ms |
| ambient-L4（无 waypoint） | 0.86ms | 1.34ms | 1.74ms | 1.98ms | 2.93ms |
| ambient-L7（带 waypoint） | 2.68ms | 3.06ms | 3.63ms | 3.98ms | 7.67ms |


报告的 P50 差值分别为：sidecar 1.29 ms、Ambient L4 0.04 ms、Ambient L7 1.86 ms。这些减法是正确的。在将小差异称为可忽略或将其应用于交易/SLO 预算前，需要多次运行的方差、资源/放置细节以及实际结果 JSON。

附录使用基于持续时间的 Fortio 命令。请求 QPS × 持续时间表示名义上提供的工作量，并不保证精确调用次数；应使用每次运行记录的 DurationHistogram.Count/RetCodes。未经重新运行并保留实验记录，不要更新历史版本标签。


## 4. 零停机发布：503 测试结果（核心发现）

### 背景

Pod 终止、端点传播、应用/代理排空、连接池和超时都可能影响发布失败。将原因归结为目标 IP 重用竞争以及缺少 ztunnel 通知，是一个**假设**，并非由所显示的计数所证实的原因。在将结果归因于某一种机制之前，应通过代理响应标志、实际上游主机、端点/Pod UID 时间线和连接证据予以确认。

报告使用了六个 Echo 副本，并在每个网格命名空间中运行一个 Fortio 客户端；请求速率设为 100 QPS，持续 600 秒，同时反复重启目标 Deployment。应用清单原本计划保持一致，但注入/共享的代理资源以及各模式下实际发布暴露情况仍有差异。

### 结果

| 模式 | 发布周期数 | 请求数 | 503 计数 | 503 比例 | 非 HTTP 结果（-1） | 使用的 Socket 数 |
|---|---|---|---|---|---|---|
| sidecar | 42 | 60,000 | 324 | **0.5%** | 2 (0.0%) | 350 |
| ambient-L4（无 waypoint） | 64 | 60,000 | **0** | **0%** | 195 (0.3%) | 1,652 |
| ambient-L7（带 waypoint） | 65 | 59,913 | 1,528 | **2.6%** | 84 (0.1%) | 2,486 |


原始文章还提供了以下带注释的摘要，但没有提供完整的机器可读产物：

<details>
<summary>记录的计数（已更正解释性注释）</summary>

```text
[sidecar]      42 rollouts, Sockets used: 350 (client concurrency: 16)
  Code 200 : 59674 (99.5 %)
  Code 503 : 324 (0.5 %)
  Code  -1 : 2   (0.0 %)

[ambient-L4]   64 rollouts, Sockets used: 1652
  Code 200 : 59805 (99.7 %)
  Code  -1 : 195 (0.3 %)   <- no HTTP response recorded; not a 503

[ambient-L7]   65 rollouts, Sockets used: 2486
  Code 200 : 58301 (97.3 %)
  Code 503 : 1528 (2.6 %)
  Code  -1 : 84  (0.1 %)
  (59,913 counted calls; nominal offered calls: 60,000; avg latency 50.4ms vs. ~2-3ms for the other two modes)

```

</details>

解读这些数值时应注意以下限制：

1. 根据计数请求计算出的 HTTP 503 比例为 324/60,000 =0.54% 和 1,528/59,913 ≈2.55%；两者的比值约为 4.72。原文四舍五入后显示的 0.5%/2.6% 和“约 5 倍”描述的是该样本，而非产品固有的倍数关系。
2. Ambient L4 出现了 195 个非 HTTP 故障，因此 HTTP 503 为零并不等于没有故障。Fortio 的 -1 表示非 HTTP 结果；具体是连接重置、EOF 还是超时，需要查看底层错误。
3. 与名义上的 60,000 次相比少了 87 次调用，并不能证明有 87 个已启动请求从未完成。按时间模式运行时，调用次数可能较少。应保留报告的 59,913 和平均延迟 50.4 ms，不要臆造缺失请求的状态。
4. Fortio 的 SocketCount 描述的是客户端 Socket，不是 waypoint 上游连接池的直接测量值。如果持续复用连接，16 个 Socket 会与配置的客户端并发数相符，但不能证明每个上游连接都正常。
5. 已完成的基线发布周期数分别为 42/64/65；周期数最多的是 Ambient L7，而不是 L4。发布暴露情况不均，且缺少资源/时间线产物，因此限制了因果比较。

### 后续测试：优雅关闭加固后

原始报告在所有模式下设置了 10 秒的 preStop 睡眠和 40 秒的 Pod 终止宽限期。Sidecar 还设置了 EXIT_ON_ZERO_ACTIVE_CONNECTIONS=true 和 terminationDrainDuration 30s：

| 模式 | 发布周期数 | Code 200 | Code 503 | Code -1 | 使用的 Socket 数 | 平均延迟 |
|---|---|---|---|---|---|---|
| sidecar（已加固） | 42 | 60,000 (100%) | **0** | **0** | 16 | 2.630ms |
| ambient-L4（已加固） | 38 | 60,000 (100%) | **0** | **0** | 395 | 1.189ms |
| ambient-L7（已加固） | 45 | 59,352 (98.9%) | 648 (1.1%) | **0** | 678 | 3.843ms |


| 模式 | 基线错误率 | 加固后错误率 | 变化 |
|---|---|---|---|
| sidecar | 0.5% 503 + 0% TCP | 0% 503 + 0% TCP | **此样本中观测到 0 个 503** |
| ambient-L4 | 0% 503 + 0.3% TCP | 0% 503 + 0% TCP | **此样本中观测到 0 个非 HTTP 错误** |
| ambient-L7 | 2.6% 503 + 0.1% TCP | 1.1% 503 + 0% TCP | 503 比例降低了一半以上 |


这些是所述样本中的观测结果。Sidecar 改变了**两个因素**，因此不能将结果单独归因于 preStop。加固后的发布周期数 42/38/45 也有所不同。工作负载关闭调优改善了报告的结果，但不能证明 waypoint 剩余错误具有同一个原因，也不能证明其他两种模式始终会保持零错误。

宽限期包括 preStop 和容器终止时间。10 秒睡眠只能提供时间，并不能确认每次端点更新都已传播。在发布的 1.30.2 代码中，EXIT_ON_ZERO_ACTIVE_CONNECTIONS 会先等待配置的最短排空时间，然后每秒轮询一次下游监听器连接统计信息。该分支不会使用常规的 terminationDrainDuration 计时器；Kubernetes 终止时间限制和观测错误仍然会产生影响。不要将其描述为立即退出或无条件的 30 秒最长时间。

### 将重试作为缓解措施的风险：测试结果（T2）

原始报告描述了一个包含六个副本的订单服务、收集器和客户端，设置为每秒 20 个请求，运行 300 秒，并使用带有三次重试和每次尝试两秒超时的 VirtualService 策略。以下数值保留为**报告值，未经独立复现**：

| 模式 | 发布周期数 | 发送的请求数 | 报告的客户端可见失败数 | 报告的重复记录数 |
|---|---|---|---|---|
| sidecar（VirtualService 重试） | 11 | 9,135 | 15 (0.16%) | **0** |
| ambient-L7（waypoint 重试） | 12 | 7,229 | 21 (0.29%) | **0** |


原始附录无法支持以下解释：

- 其单个顺序客户端无限期运行，从不打印统计信息，且仅在成功时才增加 sent 计数。在每秒最多迭代 20 次的限制下，300 秒运行无法解释 9,135 或 7,229 次迭代；服务器额外的 0.1 秒延迟还会进一步限制实际速率。
- 三秒客户端超时可能会在名义上的原始尝试加三次两秒尝试完成之前到期。最终失败并不表明所有重试都已耗尽。
- 收集器报告错误被忽略，而订单服务器仍返回 201。计数器重置与正在运行的客户端时间重叠，复制的 ambient 清单仍指向 sidecar 命名空间中的服务。
- X-Request-Id 是代理/跟踪标识符，不一定是不可变的业务命令 ID。观测不完整时，重复记录数为零并不能证明没有重复执行业务操作。
- 最终失败率较低并不能证明重试确实发生。报告未包含有效路由、重试计数器和实际投递情况。

修订后的附录使驱动程序有界且可观测，使用独立的业务标识符，并将观测器故障视为未知/错误结果。它并未修复旧数值的来源问题。其内存中的收集器既不是持久事务账本，也不是幂等性实现。

### 将原始失败与被重试掩盖的失败分开

mTLS 数据平面选择和 HTTP 重试策略是相互独立的决策。Sidecar Envoy 和 waypoint Envoy 可以在 L7 重试 HTTP 请求；ztunnel 是一个 [L4 代理](https://istio.io/latest/docs/ambient/architecture/data-plane/)，无法解析 HTTP 503，也无法重放 HTTP 请求。

为建立公平基线，应在 POST/PUT/PATCH/DELETE 等写入路由上明确设置 attempts:0，并分别测量以下内容：

- 重试前的 HTTP 错误和非 HTTP 故障。
- 来自实际相关代理/集群的 Envoy upstream_rq_retry 和 upstream_rq_retry_success 计数器。
- 上游投递/观测器记录计数，包括原始请求。
- 最终客户端成功/失败情况以及完整的客户端记账结果。
- 重复的稳定业务命令 ID、观测器故障和观测器重启。

| 数据平面 | mTLS/加密含义 | L7 重试位置 | 建议用途 |
|---|---|---|---|
| Istio sidecar | 工作负载 SPIFFE 证书 mTLS | 每个 Pod 的 Envoy | 关键非幂等路径的保守基线 |
| Istio ambient L4 | ztunnel 之间的 HBONE 工作负载 mTLS | 无 | 仅需要 Istio mTLS 和 L4 策略时的首选候选 |
| Istio ambient L7 | HBONE 加 waypoint Envoy | 共享 waypoint | 仅用于需要 HTTP 路由或 L7 策略的服务 |
| Cilium 带外 + WireGuard/IPsec | 身份双向认证和传输加密（例如 WireGuard/IPsec）分别选择 | L3/L4 加密层中无 | 需要身份策略和网络加密的现有 Cilium 数据平面 |


Cilium 条目涉及其 L3/L4 认证/加密层；这并不意味着 Cilium 没有可选的 L7 代理功能。此处未测量 Cilium 的性能或发布行为。

Cilium 1.20.1 还提供了独立的 [ztunnel 透明加密 Beta](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/network/encryption-ztunnel.rst)，通过 `encryption.type: ztunnel` 选择。它支持带命名空间加入机制的 TCP 工作负载 mTLS；两个端点都必须加入。它不支持 ClusterMesh 和使用 hostNetwork 的 Pod，且已发布指南警告，普通 L4 策略在此路径上不起作用，除非目标为 HBONE 端口 15008。这是一个独立的部署选择，有自己的 CA/引导要求。

本章报告的测量不包括 ztunnel Beta。

> **运维规则**：如果唯一要求是 mTLS，应先验证 Ambient L4，仅为需要 L7 策略或东西向 HTTP 路由的服务添加 waypoint。当关闭写入重试后测得的 ambient 总错误数超过工作负载错误预算时，对于关键非幂等路径，应保留 sidecar 作为基线。应用重试和幂等性仍需独立管控。

### 关于测试隔离的说明

原作者报告称，在共享集群上出现了干扰/资源消失；在一次初始专用集群尝试中，独立工作站的 current-context 也发生了变化。未附取证档案，因此这些报告既无法指出删除原因，也无法证明是 Istio 缺陷。

关键要求是明确隔离：受控测试集群、专用 kubeconfig/context/server 检查、完整资源清单以及保留的产物。原附录遗漏了其叙述中提到的 context 防护。修订后的步骤明确加入了这些防护。仅使用命名空间并不能保证 CPU/网络或控制平面条件相互独立。

## 5. 建议：分层方案

工作负载分层是规划标签，不是安全保证：

| 工作负载要求 | 候选方案 | 所需验证 |
|---|---|---|
| 仅需 mTLS 和 L4 策略 | 优先考虑 Ambient L4；适当情况下保留经过验证的 sidecar 基线 | 实际身份、NetworkPolicy/内层端口强制执行、总故障数和延迟 |
| HTTP 路由或 L7 授权 | 适当的 waypoint、调用方 sidecar 或网关 | 正确的策略附加、有效配置和工作负载错误预算 |
| 关键非幂等命令 | 任何选定的数据平面，同时明确写入重试策略并采用服务端正确性控制 | 稳定业务 ID、持久幂等性/事务、响应丢失和恢复测试 |
| 读取 API、通知和批处理 | 根据实际语义和所需功能选择 | 通知/批处理可能产生副作用；即使可安全重试的读取也可能放大负载 |

报告中三个网格命名空间共存的情况很有参考价值，但并不能证明所有混合部署、工作负载或策略组合都是安全的。

### L4-only 的限制：仍然能进行 Canary 发布吗？

ztunnel 不支持按 HTTP 请求进行基于 Header/路径的路由、镜像或 HTTP 重试。**由 Istio 管理的**入口网关可以在转发到 ambient 后端之前进行 L7 路由决策。Gateway API 本身是一种 API，不一定对应 Envoy Deployment：实际行为取决于 GatewayClass/controller。

Istio VirtualService 可以选择 DestinationRule 子集；标准 HTTPRoute backendRefs 通常选择 Service。不要将它们描述为相同的子集 API。

对于东西向 HTTP 请求路由，L7 决策必须发生在实际的调用方/网关/waypoint 路径上。仅在目标 B 上添加 sidecar，并不会让 ambient-L4 调用方通过出站 HTTP 策略在 B-v 1/B-v 2 之间进行选择。应使用 B 的 waypoint、合适的调用方代理或其他明确设计的 L7 跳点。L4 连接级分发和基于副本的发布策略，与按请求进行 HTTP 流量拆分并不相同。

应审查实际功能需求、CNI/策略行为、写入重试和工作负载自身的测量结果。以下实验室示例用于收集新证据，不能追溯性地证实原始报告中缺失的事实。


## 附录：复现这些测试

这是一份用于受控后续测试的修订步骤，并非保证原始结果的复制粘贴方案。本地检查涵盖语法、配置生成以及 Python 观测器/客户端行为。集群调度、网格策略附加、CNI 强制执行和测量完整性仍需在实际实验室中验证。

### A. 集群配置（eksctl）

以下内容是原始报告所述的**存档输入**。它说明了节点/网络选择；本次审计未执行该配置：

<details>
<summary>记录的 eksctl-cluster.yaml</summary>

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: mesh-isolated-test
  region: ap-northeast-2
  version: '1.36'
  tags:
    purpose: istio-sidecar-vs-ambient-retest
    ephemeral: 'true'
availabilityZones:
- ap-northeast-2a
- ap-northeast-2c
vpc:
  nat:
    gateway: Disable
managedNodeGroups:
- name: mesh-test-ng-arm64
  instanceType: m7g.xlarge
  amiFamily: AmazonLinux2023
  desiredCapacity: 3
  minSize: 3
  maxSize: 3
  volumeSize: 40
  privateNetworking: false
  labels:
    role: istio-mesh-test
  tags:
    ephemeral: 'true'
addons:
- name: vpc-cni
- name: coredns
- name: kube-proxy
- name: eks-pod-identity-agent
```

</details>

次要 Kubernetes 版本、未固定版本的附加组件和当前 AMI 选择，都无法重现原始控制平面补丁、节点映像或代理版本。公有子网/无 NAT 的测试布局不是生产环境建议；私有端点、IPv 6 或基于 NAT 的出站流量取决于实际网络需求。

新测试应使用获准的隔离测试集群，并记录其 ARN/API 端点、节点/AMI/内核版本、CNI/代理配置和资源清单。不要在无关集群上启用此前未使用的策略，也不要替换共享 CRD。

### B. Istio 安装（Gateway API CRD + ambient 配置档）

根据目标集群记录设置这些输入。辅助函数会显式选择 kubeconfig/context 并重新检查其 API 服务器映射：

```bash
set -euo pipefail
: "${TEST_KUBECONFIG:?Set the dedicated kubeconfig file}"
: "${TEST_CONTEXT:?Set its explicit test context}"
: "${ISTIOCTL_BIN:?Set the path to the intended Istio 1.30.2 CLI}"
: "${EXPECTED_API_SERVER:?Set the approved API-server URL}"
: "${NS:?Select the test namespace}"
: "${RUN_DIR:?Set a new artifact directory for this run}"
case "$NS" in
  mesh-test-base|mesh-test-sidecar|mesh-test-ambient-l4|mesh-test-ambient-l7) ;;
  *) echo "Unexpected test namespace" >&2; exit 1 ;;
esac
check_mesh_context() {
  local actual
  actual=$(kubectl --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" \
    config view --minify -o jsonpath='{.clusters[0].cluster.server}') || return 1
  if [ "$actual" != "$EXPECTED_API_SERVER" ]; then
    echo "API-server mismatch; stopping" >&2
    return 1
  fi
}
kmesh() {
  check_mesh_context &&
    kubectl --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" "$@"
}
imesh() {
  check_mesh_context &&
    "$ISTIOCTL_BIN" --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" "$@"
}
check_mesh_context
mkdir -p "$RUN_DIR"
```

这可以避免依赖共享的 current-context 值，但无法防护所有并发集群或凭据变更。应妥善控制专用文件，并保留已验证的集群身份信息。

报告所述版本为 Istio 1.30.2。原始附录中关于 Gateway API1.1.0 兼容性的说法没有已安装包档案作为依据。已发布的 1.30.2 依赖项/一致性测试使用 1.5.1。对于修订后的 Gateway/HTTPRoute 用例，在检查其他已安装控制器后，应使用匹配的标准包；不要将目录中的最新条目视为兼容性证据。

```bash
# Only for a new dedicated lab needing this compatible bundle.
kmesh apply --server-side -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.1/standard-install.yaml
imesh manifest generate -f ambient-overlay.yaml > "$RUN_DIR/istio-rendered.yaml"
# Review the render, existing ownership and installed version before installation.
imesh install -f ambient-overlay.yaml
```

单独使用 L4 ambient 不需要 waypoint 资源。本实验包含一个 L7 用例，因此创建 waypoint 前需要兼容的 Gateway API 资源。应使用目标 Istio CLI/版本和受支持的升级路径；不要默默将历史测试升级到新版本。

```yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
spec:
  profile: ambient
  values:
    cni:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                - arm64
    ztunnel:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                - arm64
  components:
    pilot:
      k8s:
        affinity:
          nodeAffinity:
            requiredDuringSchedulingIgnoredDuringExecution:
              nodeSelectorTerms:
              - matchExpressions:
                - key: kubernetes.io/arch
                  operator: In
                  values:
                  - arm64
```

此 overlay 中 CNI、ztunnel 和 Istiod 的 arm 64 亲和性已通过原生 1.30.2 离线渲染检查。渲染并不等于部署测试。

### C. 命名空间和工作负载清单

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-base
---
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-sidecar
  labels:
    istio-injection: enabled
---
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-ambient-l4
  labels:
    istio.io/dataplane-mode: ambient
---
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-test-ambient-l7
  labels:
    istio.io/dataplane-mode: ambient
```

以下应用模板适用于一种测试情况。将每个 metadata.namespace 改为所选测试情况，并使用显式的 `-n "$NS"` 应用，以便在不匹配时失败。保持应用设置等效，同时记录不同的注入/共享代理配置。

<details>
<summary>修订后的 echo 和 Fortio 工作负载模板</summary>

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: mesh-test-sidecar
  labels:
    app: echo
spec:
  replicas: 6
  selector:
    matchLabels:
      app: echo
  template:
    metadata:
      labels:
        app: echo
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: echo
        image: fortio/fortio:1.69.4@sha256:65633fc5e70f9745be8c311637fb8e484da31a366463028a11083ac0a098e3d3
        args:
        - server
        - -http-port
        - '8080'
        ports:
        - containerPort: 8080
        readinessProbe:
          httpGet:
            path: /fortio/
            port: 8080
          initialDelaySeconds: 2
          periodSeconds: 3
        resources:
          requests:
            cpu: 50m
            memory: 32Mi
          limits:
            cpu: 300m
            memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: echo
  namespace: mesh-test-sidecar
spec:
  selector:
    app: echo
  ports:
  - port: 8080
    targetPort: 8080
    name: http
    appProtocol: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fortio-client
  namespace: mesh-test-sidecar
  labels:
    app: fortio-client
spec:
  replicas: 1
  selector:
    matchLabels:
      app: fortio-client
  template:
    metadata:
      labels:
        app: fortio-client
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: fortio-client
        image: fortio/fortio:1.69.4@sha256:65633fc5e70f9745be8c311637fb8e484da31a366463028a11083ac0a098e3d3
        command:
        - /usr/bin/fortio
        args:
        - server
        - -http-port
        - '8081'
        - -redirect-port
        - disabled
        resources:
          requests:
            cpu: 50m
            memory: 32Mi
          limits:
            cpu: 300m
            memory: 128Mi
```

</details>

这个新示例将报告中的 Fortio 版本固定到本次审阅时检查过的仓库摘要，并显式命名 HTTP 端口。原始报告没有存档镜像摘要或所有协议设置；这些修订不能证明旧运行使用了相同的镜像字节。Fortio 镜像基于 scratch：应使用其中的二进制文件，不要假定镜像内含 sh/curl/cat 等工具。

### D. mTLS：PeerAuthentication（§1）

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: strict
  namespace: mesh-test-sidecar
spec:
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: strict
  namespace: mesh-test-ambient-l4
spec:
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: strict
  namespace: mesh-test-ambient-l7
spec:
  mtls:
    mode: STRICT
```

对于 L7 命名空间：

```bash
imesh waypoint apply -n mesh-test-ambient-l7 --enroll-namespace --wait
kmesh -n mesh-test-ambient-l7 get gateways.gateway.networking.k8s.io -o yaml
```

负载测试前应验证实际 Pod 注入/加入情况、证书和 Service 流量路径。直接针对 Pod-IP 的明文拒绝测试的是 L4 强制执行；它不能证明每种可能的调用都会经过 waypoint 或 L7 策略。

### E. NetworkPolicy（§2）

应通过其所属管理方，将网络策略启用选项合并到**已审查的现有**附加组件配置中：

```json
{"enableNetworkPolicy":"true"}
```

记录实际的 CNI/代理版本以及标准/严格启动模式。不要使用单字段更新和 OVERWRITE 盲目替换其他附加组件设置。协调后应检查生成的策略端点和负向对照流量。如果已安装的配置需要，应重新创建预期测试 Pod；历史观测并不是普遍适用的非追溯生效规则。

```bash
kmesh -n "$NS" get policyendpoints.networking.k8s.aws
```

测试 1 和测试 2 是对同一个所选工作负载/策略名称依次应用的两种备选方案：

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-8080-only
  namespace: mesh-test-ambient-l4
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
  - Ingress
  ingress:
  - ports:
    - protocol: TCP
      port: 8080
```

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-8080-only
  namespace: mesh-test-ambient-l4
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
  - Ingress
  ingress:
  - ports:
    - protocol: TCP
      port: 8080
    - protocol: TCP
      port: 15008
```

应在所选测试命名空间中分别应用每个策略。这些未限制来源的端口规则用于连通性实验，并非完整的租户隔离方案。其他选定策略会与它们组合生效。应测试实际的 DNS、控制平面、来源和内层端口/身份要求，不要假定允许一个隧道端口就能保留所有原有策略边界。


### F. 发布 + 503 测试（T1，§4）

对于每种测试情况，都应从已就绪的工作负载和新的产物目录开始。以下有界循环会将发布时间段与 Fortio 实际结果一起记录。循环开始并不是与负载生成器的原子屏障：应使用时间戳识别重叠暴露，包括在负载停止后才结束的发布。

```bash
# Run after loading the context helpers above. Requires GNU timeout.
DUR=600
kmesh -n "$NS" rollout status deployment/echo --timeout=120s
kmesh -n "$NS" rollout status deployment/fortio-client --timeout=120s
CLIENT=$(kmesh -n "$NS" get pods -l app=fortio-client \
  -o jsonpath='{.items[0].metadata.name}')
test -n "$CLIENT"
STOP_FILE="$RUN_DIR/stop-rollouts"
test ! -e "$STOP_FILE"
trap 'touch "$STOP_FILE"' EXIT INT TERM
(
  begin=$(date +%s)
  while [ $(( $(date +%s) - begin )) -lt "$DUR" ] && [ ! -e "$STOP_FILE" ]; do
    cycle_start=$(date +%s)
    kmesh --request-timeout=15s -n "$NS" rollout restart deployment/echo || exit 1
    kmesh --request-timeout=75s -n "$NS" rollout status deployment/echo \
      --timeout=60s || exit 1
    printf '%s,%s\n' "$cycle_start" "$(date +%s)" >> "$RUN_DIR/rollout-times.csv"
  done
) >"$RUN_DIR/rollouts.log" 2>&1 &
ROLLOUT_PID=$!

check_mesh_context
load_status=0
timeout --signal=TERM --kill-after=5s "$((DUR+30))s" \
  kubectl --kubeconfig "$TEST_KUBECONFIG" --context "$TEST_CONTEXT" \
  -n "$NS" exec "$CLIENT" -c fortio-client -- \
  fortio load -qps 100 -t "${DUR}s" -c 16 -allow-initial-errors \
  -json - -quiet -loglevel Error http://echo:8080/ \
  >"$RUN_DIR/fortio.json" 2>"$RUN_DIR/load.log" || load_status=$?
touch "$STOP_FILE"
rollout_status=0
wait "$ROLLOUT_PID" || rollout_status=$?
trap - EXIT INT TERM
if [ "$load_status" -ne 0 ] || [ "$rollout_status" -ne 0 ]; then
  echo "Invalid run: inspect load/rollout logs" >&2
  exit 1
fi
jq -e '.DurationHistogram.Count > 0 and (.RetCodes | type == "object")' \
  "$RUN_DIR/fortio.json" >/dev/null
```

保留结果 JSON、两个标准错误日志、发布时间段、Pod/端点时间线和代理配置。超时或发布失败意味着运行不完整；不要将部分输出默默视为干净样本。`SocketCount` 测量的是 Fortio 客户端侧 Socket。

后续测试时，应将以下相应片段合并到现有 echo Deployment 中。这些是**战略合并片段**，不是独立的 Deployment 清单：第一个是通用应用变更；第二个还会改变 sidecar 代理关闭设置。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 40
      containers:
      - name: echo
        lifecycle:
          preStop:
            sleep:
              seconds: 10
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: mesh-test-sidecar
spec:
  template:
    metadata:
      annotations:
        proxy.istio.io/config: |
          terminationDrainDuration: 30s
          proxyMetadata:
            EXIT_ON_ZERO_ACTIVE_CONNECTIONS: "true"
    spec:
      terminationGracePeriodSeconds: 40
      containers:
      - name: echo
        lifecycle:
          preStop:
            sleep:
              seconds: 10
```

使用新的运行目录重复实验，并标明已更改的因素。所报告 Kubernetes 版本支持 kubelet sleep 生命周期钩子；较旧集群的功能支持情况应另行检查。Pod 宽限期包括 preStop。睡眠不会确认端点已收敛，代理的零连接退出路径也不保证固定的 30 秒排空上限。

### G. 延迟测试（T5，§3）

使用没有发布循环的稳定工作负载：

```bash
# No rollout loop for this steady-state case.
kmesh -n "$NS" rollout status deployment/echo --timeout=120s
CLIENT=$(kmesh -n "$NS" get pods -l app=fortio-client \
  -o jsonpath='{.items[0].metadata.name}')
test -n "$CLIENT"
kmesh -n "$NS" exec "$CLIENT" -c fortio-client -- \
  fortio load -qps 200 -t 60s -c 16 -allow-initial-errors \
  -json - -quiet -loglevel Error http://echo:8080/ \
  >"$RUN_DIR/fortio-latency.json" 2>"$RUN_DIR/latency.log"
jq '{Version, RequestedQPS, ActualQPS, ActualDuration,
     count: .DurationHistogram.Count, RetCodes, SocketCount}' \
  "$RUN_DIR/fortio-latency.json"
```

报告实际计数、实际达到的 QPS、错误代码、所有要求的百分位数以及多次运行的方差。60 秒内请求速率为 200 QPS 是负载设置，并不能证明恰好有 12,000 个成功调用。

### H. 重复执行观测（T2，§4）

以下修订版示例工具取代了原先无界的客户端和会静默忽略故障的观测器。它会为每个逻辑客户端命令记录稳定的 `Idempotency-Key`；不会将 Envoy 跟踪 Header 用作业务标识符。它**不会**对命令去重，也不会实现持久业务事务。

将 ConfigMap 保存为 t 2-configmap.yaml：

<details>
<summary>有界客户端、订单服务器和内存观测器</summary>

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: t2-scripts
  namespace: mesh-test-sidecar
data:
  order_server.py: |
    import http.server
    import os
    import time
    import urllib.error
    import urllib.request

    COLLECTOR_URL = os.environ.get("COLLECTOR_URL", "http://collector:9090/record")


    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/order":
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            command_id = self.headers.get("Idempotency-Key", "").strip()
            if not command_id:
                self.send_response(400)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            time.sleep(0.1)  # Processing delay before the observer record, not a post-commit delay.
            try:
                request = urllib.request.Request(
                    COLLECTOR_URL, data=command_id.encode(), method="POST"
                )
                with urllib.request.urlopen(request, timeout=2) as response:
                    response.read()
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                if isinstance(error, urllib.error.HTTPError):
                    error.close()
                # The record may have committed before an ambiguous transport failure.
                print(f"observer outcome unknown for {command_id}: {error}", flush=True)
                self.send_response(503)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(201)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, fmt, *args):
            pass


    if __name__ == "__main__":
        http.server.ThreadingHTTPServer(("", 8080), Handler).serve_forever()
  collector.py: |
    import http.server, json, threading

    lock = threading.Lock()
    counts = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/record":
                self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
            length = int(self.headers.get("Content-Length", 0))
            rid = self.rfile.read(length).decode().strip()
            with lock:
                counts[rid] = counts.get(rid, 0) + 1
            self.send_response(200); self.send_header("Content-Length","0"); self.end_headers()

        def do_GET(self):
            with lock:
                total = len(counts)
                deliveries = sum(counts.values())
                dupes = {k: v for k, v in counts.items() if v > 1}
            if self.path == "/dupes":
                body = json.dumps({"total_ids": total, "delivery_count": deliveries, "dupe_count": len(dupes), "dupes": dupes}).encode()
            elif self.path == "/stats":
                body = json.dumps({"total_ids": total, "delivery_count": deliveries, "dupe_count": len(dupes)}).encode()
            else:
                self.send_response(404); self.end_headers(); return
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            pass

    if __name__ == "__main__":
        http.server.ThreadingHTTPServer(("", 9090), Handler).serve_forever()
  client.py: |
    import json
    import math
    import os
    import time
    import urllib.error
    import urllib.request
    import uuid


    def run():
        target = os.environ.get("TARGET_URL", "http://order:8080/order")
        rps = float(os.environ.get("RPS", "20"))
        duration = float(os.environ.get("DURATION_SECONDS", "300"))
        timeout = float(os.environ.get("TIMEOUT_SECONDS", "12"))
        if not all(math.isfinite(value) and value > 0 for value in (rps, duration, timeout)):
            raise ValueError("RPS, DURATION_SECONDS and TIMEOUT_SECONDS must be finite and positive")
        interval = 1.0 / rps
        attempted = succeeded = failed = 0
        start = time.monotonic()
        deadline = start + duration
        while time.monotonic() < deadline:
            tick = time.monotonic()
            command_id = str(uuid.uuid4())
            attempted += 1
            request = urllib.request.Request(
                target, data=b"{}", method="POST", headers={"Idempotency-Key": command_id}
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    response.read()
                    if 200 <= response.status < 300:
                        succeeded += 1
                    else:
                        failed += 1
            except urllib.error.HTTPError as error:
                error.close()
                failed += 1
            except (urllib.error.URLError, TimeoutError, OSError):
                failed += 1
            pause = min(interval - (time.monotonic() - tick), deadline - time.monotonic())
            if pause > 0:
                time.sleep(pause)
        elapsed = time.monotonic() - start
        return {
            "attempted": attempted,
            "succeeded": succeeded,
            "failed": failed,
            "requested_rps_cap": rps,
            "elapsed_seconds": elapsed,
            "achieved_rps": attempted / elapsed if elapsed else 0,
        }


    if __name__ == "__main__":
        print(json.dumps(run()), flush=True)
```

</details>

订单服务器的 0.1 秒延迟发生在记录之前，**并非**测试事务提交后响应丢失。收集器超时/错误会返回 503，并留下未知结果：观测器可能已完成记录，只是其响应丢失了。在这个示例模型中，客户端成功表示收到了观测器确认，并不能证明真实业务实现了恰好一次执行。

将前四个资源保存为 t 2-servers.yaml，将最后一个 Job 保存为 order-client-job.yaml。每种情况都使用一个没有早先客户端运行记录的全新收集器，并一致地更改每处 metadata.namespace。短 Service 名称会使调用限定在所选命名空间内。

<details>
<summary>收集器/订单 Deployment、Service 和有界客户端 Job</summary>

```yaml
apiVersion: v1
kind: Service
metadata:
  name: collector
  namespace: mesh-test-sidecar
spec:
  selector:
    app: collector
  ports:
  - port: 9090
    targetPort: 9090
    name: http
    appProtocol: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: collector
  namespace: mesh-test-sidecar
spec:
  replicas: 1
  selector:
    matchLabels:
      app: collector
  template:
    metadata:
      labels:
        app: collector
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: collector
        image: python:3.12-alpine@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a
        command:
        - python3
        - /scripts/collector.py
        ports:
        - containerPort: 9090
        volumeMounts:
        - name: scripts
          mountPath: /scripts
        readinessProbe:
          tcpSocket:
            port: 9090
          periodSeconds: 1
          timeoutSeconds: 1
          failureThreshold: 3
      volumes:
      - name: scripts
        configMap:
          name: t2-scripts
---
apiVersion: v1
kind: Service
metadata:
  name: order
  namespace: mesh-test-sidecar
spec:
  selector:
    app: order
  ports:
  - port: 8080
    targetPort: 8080
    name: http
    appProtocol: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order
  namespace: mesh-test-sidecar
spec:
  replicas: 6
  selector:
    matchLabels:
      app: order
  template:
    metadata:
      labels:
        app: order
    spec:
      nodeSelector:
        kubernetes.io/arch: arm64
        kubernetes.io/os: linux
      containers:
      - name: order
        image: python:3.12-alpine@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a
        command:
        - python3
        - /scripts/order_server.py
        env:
        - name: COLLECTOR_URL
          value: http://collector:9090/record
        ports:
        - containerPort: 8080
        volumeMounts:
        - name: scripts
          mountPath: /scripts
        readinessProbe:
          tcpSocket:
            port: 8080
          periodSeconds: 1
          timeoutSeconds: 1
          failureThreshold: 3
      volumes:
      - name: scripts
        configMap:
          name: t2-scripts
---
apiVersion: batch/v1
kind: Job
metadata:
  generateName: order-client-
  namespace: mesh-test-sidecar
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 360
  template:
    metadata:
      labels:
        app: order-client
      annotations:
        sidecar.istio.io/nativeSidecar: 'true'
    spec:
      restartPolicy: Never
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: arm64
      containers:
      - name: order-client
        image: python:3.12-alpine@sha256:b64631e04e4920160c50fbe8d8df828f7f35f06f425cb44aa09bca53e708a35a
        command:
        - python3
        - /scripts/client.py
        env:
        - name: TARGET_URL
          value: http://order:8080/order
        - name: RPS
          value: '20'
        - name: DURATION_SECONDS
          value: '300'
        - name: TIMEOUT_SECONDS
          value: '12'
        volumeMounts:
        - name: scripts
          mountPath: /scripts
          readOnly: true
      volumes:
      - name: scripts
        configMap:
          name: t2-scripts
```

</details>

Job 不会自动重试，并使用 native-sidecar 注解，以免所选的 sidecar 注入阻止 Job 完成。该注解不会使 ambient Pod 加入网格，也不会自行启用 sidecar 注入。应验证实际的 Job Pod 和命名空间加入情况。修订后的模板新增了 TCP 就绪性检查，并将 Python 镜像固定为本次审阅时验证过的仓库摘要；旧报告未存档该摘要。本地 Python 行为使用主机上的 Python 3.9 标准库进行了测试；本次审阅未运行 Python 3.12 容器，也未部署这些资源。

客户端是**顺序执行**的：RPS20 限制的是新尝试的上限，并不保证恒定的开放环路 20 QPS。0.1 秒服务延迟和失败会降低实际吞吐量。DURATION_SECONDS 限制新请求的发起时间；最后一个请求可能会因其超时而延长总耗时。最终 JSON 包含 attempted/succeeded/failed 和 achieved_rps，其中 attempted = succeeded + failed。

先为订单命令**和观测器写入**配置明确的不重试路由，并将它们一起保存为 order-no-retry.yaml：

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: order-retry
  namespace: mesh-test-sidecar
spec:
  hosts:
  - order
  http:
  - name: order-lab
    match:
    - method:
        exact: POST
      uri:
        exact: /order
    route:
    - destination:
        host: order
        port:
          number: 8080
    timeout: 10s
    retries:
      attempts: 0
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: collector-observer-no-retry
  namespace: mesh-test-sidecar
spec:
  hosts:
  - collector
  http:
  - name: observer-record
    match:
    - method:
        exact: POST
      uri:
        exact: /record
    route:
    - destination:
        host: collector
        port:
          number: 9090
    timeout: 10s
    retries:
      attempts: 0
```

仅在刻意进行的**隔离重试实验**中，才用下方的 order-retry-experiment.yaml 替换订单策略。保留收集器不重试策略。该实验用于揭示可能的重复投递；不建议在生产环境中重试写入。

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: order-retry
  namespace: mesh-test-sidecar
spec:
  hosts:
  - order
  http:
  - name: order-lab
    match:
    - method:
        exact: POST
      uri:
        exact: /order
    route:
    - destination:
        host: order
        port:
          number: 8080
    timeout: 10s
    retries:
      attempts: 3
      perTryTimeout: 2s
      retryOn: 503,reset,connect-failure
```

三次重试最多允许四次尝试。每次尝试的两秒设置和路由的十秒超时会与连接/建立连接时间交互；十二秒客户端超时提供了更大的观测窗口，但不能证明所有尝试都已发生。应捕获实际代理配置和重试计数器。

在所报告的 Istio 1.30 系列中，VirtualService 与 ambient 配合使用属于 Alpha，且不支持与 Gateway API 流量配置混用。本实验中不要安装相互竞争的 HTTPRoute。应检查实际客户端 sidecar 或目标 waypoint 上的有效路由；单独的 ambient L4 无法实施此 HTTP 重试策略。

```bash
# A fresh collector and no earlier client must be running for this case.
# Replace metadata.namespace in every input with NS; explicit -n catches mismatches.
kmesh -n "$NS" apply -f t2-configmap.yaml -f t2-servers.yaml -f order-no-retry.yaml
kmesh -n "$NS" rollout status deployment/collector --timeout=120s
kmesh -n "$NS" rollout status deployment/order --timeout=120s
kmesh -n "$NS" get pods -l app=collector -o json >"$RUN_DIR/collector-before.json"

# For the deliberate retry experiment only, replace the no-retry policy with
# order-retry-experiment.yaml and verify the effective proxy configuration first.
JOB_RESOURCE=$(kmesh -n "$NS" create -f order-client-job.yaml -o name)
JOB_NAME=${JOB_RESOURCE#*/}
if ! kmesh -n "$NS" wait --for=condition=complete "$JOB_RESOURCE" --timeout=370s; then
  kmesh -n "$NS" logs "$JOB_RESOURCE" -c order-client >"$RUN_DIR/client-failed.log" || true
  echo "Invalid/incomplete client run" >&2
  exit 1
fi
kmesh -n "$NS" logs "$JOB_RESOURCE" -c order-client >"$RUN_DIR/client.json"
jq -e '.attempted > 0 and .attempted == (.succeeded + .failed)' \
  "$RUN_DIR/client.json" >/dev/null
kmesh -n "$NS" get pods -l "batch.kubernetes.io/job-name=$JOB_NAME" \
  -o json >"$RUN_DIR/client-pods.json"
kmesh -n "$NS" get pods -l app=collector -o json >"$RUN_DIR/collector-after.json"
kmesh -n "$NS" logs -l app=order -c order --prefix --tail=-1 \
  --max-log-requests=10 >"$RUN_DIR/available-order.log"
kmesh -n "$NS" exec deployment/collector -c collector -- python3 -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:9090/dupes', timeout=5).read().decode())" \
  >"$RUN_DIR/observer.json"
```

此驱动程序负责设置和记账；它**不会**启动订单发布循环。要进行高变动测试，应协调 §F 中独立且有界的版本，在 300 秒客户端运行窗口内针对 deployment/order 执行，并保留两套时间线。若不进行此项协调，输出就只是稳态观测器测试。

客户端运行期间不要重置观测器。比较前后收集器 Pod UID 和重启计数，保留所有订单/观测器错误，并使用在 Pod 删除后仍可保留日志的日志保留方式。上述命令只会获取仍能从当前 Pod 取得的日志。观测器重启、日志缺失或观测器错误都会使“重复检测完整”的说法无效。调查真实事务安全性需要持久的逐命令账本和受控的提交后响应丢失测试。

## 参考资料与验证边界

- [Istio 1.30.2 发布版本](https://github.com/istio/istio/releases/tag/1.30.2)、[已发布依赖项](https://github.com/istio/istio/blob/1.30.2/go.mod)和[代理关闭实现](https://github.com/istio/istio/blob/1.30.2/pkg/envoy/agent.go)
- [Istio 1.30 ambient L7 功能状态](https://github.com/istio/istio.io/blob/release-1.30/content/en/docs/ambient/usage/l7-features/index.md)和[流量管理](https://github.com/istio/istio.io/blob/release-1.30/content/en/docs/ambient/usage/traffic-distribution/index.md)
- [Kubernetes 容器生命周期钩子](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)和[native sidecar 容器](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)
- [Amazon EKS NetworkPolicy](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)和[配置/启动模式](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [Cilium 策略支持](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/policy/index.rst)
- [Fortio 1.69.4 源代码和用法](https://github.com/fortio/fortio/tree/v1.69.4)和[容器构建](https://github.com/fortio/fortio/blob/v1.69.4/Dockerfile)

配置生成、Schema 检查、算术和本地 HTTP 测试支持上述具体修正。但它们不能重现历史 EKS 测量，也不能确定生产性能、未经测试的附加组件组合是否兼容，或业务执行是否恰好一次。
