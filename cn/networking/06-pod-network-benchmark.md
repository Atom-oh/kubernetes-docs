# Pod 网络基准测试：同节点、同 AZ、跨 AZ 和 DNS ndots

> **记录的测试环境**：Kubernetes 1.36（Amazon EKS）、Amazon VPC CNI v1.21.1、kube-proxy iptables 模式  
> **测量日期**：2026 年 9 月 2 日 · **内容审核日期**：2026 年 9 月 12 日

本页保留了 `fsi-demo-cluster`（首尔）在 2026 年 9 月 2 日的基准测试报告：Pod 到 Pod 的 RTT、HTTP/gRPC 延迟、iperf3 吞吐量和 DNS 查询数。在这些测试中，跨 AZ 会增加延迟，而两条节点间路径的吞吐量相近。这并不能证明存在与 AZ 无关的带宽保证。测量 1–2 中的应用流量直接使用 Pod IP；测量 3 对其成本进行了建模，而测量 4 使用了现有的 `kube-dns` ClusterIP。报告中的 10 次查询 DNS 遍历依赖于此解析器、搜索列表和响应顺序，并不适用于每个 EKS Pod。历史版本和测量结果均予以保留；本次审核没有重新运行 EKS 基准测试，也没有核实账单。

![客户端 Pod 位于节点 A（ap-northeast-2a），访问同一节点上的服务器 Pod、同一 AZ 中节点 B 上的服务器 Pod，以及 ap-northeast-2b 中节点 C 上的服务器 Pod（RTT 0.040 / 0.339 / 0.544 ms，单流 29.97 / 4.96 / 4.96 Gbps）。](../.gitbook/assets/en-networking-06-pod-network-benchmark-0.png)

[🔍 查看交互式示意图](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-06-pod-network-benchmark-0.html)

该示意图记录了这次测试的拓扑。图中的 +0.21 ms 是这些测试结果之间的差值；$4.47 是下文解释的历史十进制 GB 成本模型，并非经核实的收费金额，也不是适用于所有 AZ 的通用成本。

## TL;DR：测量结果

1. **报告的 RTT**：同节点 **0.040 ms** → 同 AZ **0.339 ms** → 跨 AZ **0.544 ms**（ping，200 次探测的平均值）。观测到的差值为：两条节点间路径相差 +0.21 ms，相对于同节点则相差 +0.50 ms。
2. **HTTP p50 / p99**（fortio，100 qps、4 个连接、keepalive、60 s）：0.259 / 0.350 ms → 0.461 / 0.667 ms → 0.704 / 0.812 ms，从应用层也观察到了相同的递增趋势。
3. **报告的带宽**：两条节点间路径的单个 TCP 流均达到 **4.96 Gbps**；8 个流达到 **9.94 Gbps**，接近 m5.xlarge 的 10 Gbps 突发峰值。这与集群置放群组之外常见的 5 Gbps 单流上限相符；其他实例特性和路径可能有不同的上限。
4. **同节点 Pod 到 Pod**：单流达到 **29.97 Gbps**（客户端进程 CPU 为 99.8 %，与 CPU 压力相符），8 个流达到 **48.15 Gbps**。在此 VPC CNI 配置中，流量经由 Pod 的 veth 对和主机网络栈传输，不使用物理 NIC。
5. **成本模型**：180 s 的跨 AZ 测试传输了 **223.4 十进制 GB**。原先基于有效载荷的模型按每一端 $0.01/GB 估算为 **$4.47**；这不是账单。在 180 s 内没有观察到速率逐步降至 1.25 Gbps 基准值的情况。
6. **报告的 DNS 结果**：此 glibc Pod 在 `ndots:5` 下解析 `sts.ap-northeast-2.amazonaws.com` 时发送了 **10 次查询**（8 次 NXDOMAIN），预热后的中位数为 **3.78 ms**。末尾加句点时为 **2 次查询** / 0.80 ms；`ndots:1` 时为 2 次 / 0.54 ms。这些时间是样本结果，不是保证值。
7. **新建连接**：禁用 keepalive 后，p50 从 0.259 → 0.664、0.461 → 1.079、0.704 → **1.517 ms**。TCP 建连过程会导致延迟增加，但测试没有单独测量握手、套接字和应用程序各自的成本。

## 测试环境

| 项目 | 值 |
|---|---|
| 集群 | Amazon EKS `fsi-demo-cluster`，ap-northeast-2（首尔），控制平面 `v1.36.2-eks-bca9cf6`，使用两个 AZ（2a、2b） |
| 节点 | 本次测试由 Karpenter `system` NodePool 全新启动的 **3 × m5.xlarge**：2a 中一个客户端节点、2a 中一个服务器节点、2b 中一个服务器节点。4 vCPU，Intel Xeon Platinum 8175M @ 2.50GHz |
| 节点操作系统 | Amazon Linux 2023.12.20260817，内核 `6.18.41-94.142.amzn2023.x86_64`，containerd 2.2.5，kubelet v1.36.3-eks-cb19647 |
| CNI | Amazon VPC CNI `v1.21.1-eksbuild.8`（+ network-policy-agent v1.3.4）；`ENABLE_PREFIX_DELEGATION=false`、`ENABLE_POD_ENI=false`、`AWS_VPC_K8S_CNI_EXTERNALSNAT=false`、`NETWORK_POLICY_ENFORCING_MODE=standard`、`WARM_ENI_TARGET=1`、`WARM_IP_TARGET=3` |
| kube-proxy | `v1.35.3-eksbuild.5`，`mode: "iptables"` |
| CoreDNS | `v1.14.2-eksbuild.4`，2 个副本，每个 AZ 一个（`10.0.x.x` / 2a、`10.0.x.x` / 2b）；Service `kube-dns` ClusterIP `172.20.0.10`；Corefile `kubernetes cluster.local … { pods insecure }`、`forward . /etc/resolv.conf`、`cache 30`、`loadbalance`；**未使用 NodeLocal DNSCache**，未使用 `autopath` 插件 |
| Pod 的 resolv.conf（默认值） | `search bench-net.svc.cluster.local svc.cluster.local cluster.local ap-northeast-2.compute.internal` / `nameserver 172.20.0.10` / `options ndots:5` |
| Pod NIC | eth0 MTU **9001**（巨型帧），TCP 拥塞控制 `cubic`，iperf3 `tcp_mss_default: 8949` |
| EC2 网络规格 | m5.xlarge“最高可达 10 Gigabit”：基准值 **1.25 Gbps**，峰值 **10 Gbps**，4 vCPU（对比：m5.large 基准值 0.75 Gbps、峰值 10 Gbps、2 vCPU）。已通过 `aws ec2 describe-instance-types` 验证；需要 ENA |
| 定价 | usagetype `APN2-DataTransfer-Regional-Bytes`，“Regional Data Transfer - in/out/between AZs or when using public IP or Elastic IP addresses”，**$0.01/GB**（`aws pricing get-products --region us-east-1`，于 2026-09 查询） |
| 工具 | `nicolaka/netshoot:v0.14`（iperf **3.19**、fortio **1.69.5**、iputils ping 20250605、tcpdump 4.99.5）；DNS 客户端 `python:3.12-slim`（Debian 13、**glibc 2.41**、Python 3.12.14） |
| 测试时段 | 2026-09-02 07:58–08:40 UTC（第一个 Pod 于 07:58:22Z 启动，DNS Pod 于 08:16:24Z 启动） |

AWS 将突发带宽描述为尽力而为，即使网络 I/O 积分仍有余额也是如此；入站和出站流量使用不同的积分池。新实例从最高积分开始，但峰值可用性和突发持续时间会有差异。这次 180 s 测试只能说明在测试时段内没有观察到速率降至基准值的情况。记录中的 m5.xlarge 1.25 Gbps 基准值 / 10 Gbps 峰值也见于官方 [M5 网络规格](https://docs.aws.amazon.com/ec2/latest/instancetypes/gp.html)；当前积分行为见 [EC2 带宽指南](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-network-bandwidth.html)。

测试期间的测试 Pod 放置情况：

| Pod | IP | 节点 | 区域 | 角色 / 请求 |
|---|---|---|---|---|
| `cli` | 10.0.2.109 | ip-10-0-2-128（nodeclaim `system-76r87`） | ap-northeast-2a | 客户端；2500m / 1Gi |
| `srv-same` | 10.0.2.72 | ip-10-0-2-128，与 `cli` 同节点（通过必需的 podAffinity 实现） | ap-northeast-2a | 服务器；200m / 256Mi |
| `srv-a` | 10.0.2.37 | ip-10-0-2-20（nodeclaim `system-ksrbg`，与 `cli` 配置 podAntiAffinity） | ap-northeast-2a | 服务器；2800m / 1Gi |
| `srv-b` | 10.0.3.65 | ip-10-0-3-32（nodeclaim `system-svdvk`） | ap-northeast-2b | 服务器；2500m / 1Gi |
| `dns-default` | 10.0.2.5 | ip-10-0-2-20（与 `srv-a` 配置 podAffinity） | ap-northeast-2a | glibc 解析器，默认 `ndots:5` |
| `dns-ndots1` | 10.0.2.143 | ip-10-0-2-20 | ap-northeast-2a | glibc 解析器，`dnsConfig.options ndots=1` |

服务器 Pod 运行 `sh -c "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"`，每个基准测试 Pod 都带有 `karpenter.sh/do-not-disrupt: "true"`。最初为 `srv-a` 请求的是 m5.large / 1500m，但 Karpenter 报告 `no instance type has enough resources`（DaemonSet 开销占用了 m5.large 可分配资源 1930m 中的 821m），因此将其改为 m5.xlarge / 2800m。

### 测试装置清单

以下是记录的测试装置清单，保留其历史选择器、资源请求、镜像、命令和注释。清单不包含应用 Service 对象。其选择器本身并不能保证使用新节点或隔离节点。开始新一轮测试前，应根据获批的测试 NodePool、可用 AZ 和资源预算调整清单副本；不要不加判断地将其部署到共享的 `system` 池。记录镜像摘要和工具版本：可变镜像标签以及 netshoot 在构建时下载的工具并不能保证所用二进制文件与原始版本一致。下文修订后的流程与这一历史文件相互独立。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: bench-net
  labels:
    bench: net
---
# client: fresh m5.xlarge in ap-northeast-2a
apiVersion: v1
kind: Pod
metadata:
  name: cli
  namespace: bench-net
  labels: { app: cli, role: client }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  nodeSelector:
    topology.kubernetes.io/zone: ap-northeast-2a
    node.kubernetes.io/instance-type: m5.xlarge
    karpenter.sh/nodepool: system
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sleep", "infinity"]
      resources:
        requests: { cpu: "2500m", memory: "1Gi" }
---
# same-node: co-located with cli through required podAffinity
apiVersion: v1
kind: Pod
metadata:
  name: srv-same
  namespace: bench-net
  labels: { app: srv-same, role: server, zone: a }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector: { matchLabels: { app: cli } }
          topologyKey: kubernetes.io/hostname
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sh", "-c", "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"]
      ports: [{ containerPort: 8080 }, { containerPort: 5201 }]
      resources:
        requests: { cpu: "200m", memory: "256Mi" }
---
# same-AZ: same AZ as cli, different node (podAntiAffinity). m5.large did not fit because of DaemonSet overhead, hence m5.xlarge
apiVersion: v1
kind: Pod
metadata:
  name: srv-a
  namespace: bench-net
  labels: { app: srv-a, role: server, zone: a }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  nodeSelector:
    topology.kubernetes.io/zone: ap-northeast-2a
    node.kubernetes.io/instance-type: m5.xlarge
    karpenter.sh/nodepool: system
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector: { matchLabels: { app: cli } }
          topologyKey: kubernetes.io/hostname
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sh", "-c", "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"]
      ports: [{ containerPort: 8080 }, { containerPort: 5201 }]
      resources:
        requests: { cpu: "2800m", memory: "1Gi" }
---
# cross-AZ: fresh m5.xlarge in ap-northeast-2b
apiVersion: v1
kind: Pod
metadata:
  name: srv-b
  namespace: bench-net
  labels: { app: srv-b, role: server, zone: b }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  nodeSelector:
    topology.kubernetes.io/zone: ap-northeast-2b
    node.kubernetes.io/instance-type: m5.xlarge
    karpenter.sh/nodepool: system
  terminationGracePeriodSeconds: 5
  containers:
    - name: netshoot
      image: nicolaka/netshoot:v0.14
      command: ["sh", "-c", "iperf3 -s -p 5201 & exec fortio server -http-port 8080 -grpc-port 8079 -tcp-port 8078"]
      ports: [{ containerPort: 8080 }, { containerPort: 5201 }]
      resources:
        requests: { cpu: "2500m", memory: "1Gi" }
```

报告称两个 DNS Pod 与 `srv-a` 位于同一节点。`app` 镜像报告为 Debian 13 / glibc 2.41；未测量 musl 和其他解析器。`sniffer` 与应用容器共享 Pod 网络命名空间，因此只要集群允许抓包，它就能捕获匹配的应用 DNS 数据包。要用下面的示例创建两个 DNS 对象，请复制该对象：将第二个对象的名称和 `app` 标签改为 `dns-ndots1`，并且只在第二个对象中取消 `dnsConfig` 的注释。两个对象应使用完全相同的镜像；新一轮测试时固定并记录其摘要。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-default          # the second Pod is name: dns-ndots1 plus the dnsConfig block below
  namespace: bench-net
  labels: { app: dns-default, role: dns }
  annotations: { karpenter.sh/do-not-disrupt: "true" }
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector: { matchLabels: { app: srv-a } }
          topologyKey: kubernetes.io/hostname
  # present only in dns-ndots1:
  # dnsConfig:
  #   options:
  #     - name: ndots
  #       value: "1"
  terminationGracePeriodSeconds: 5
  containers:
    - name: app
      image: python:3.12-slim
      command: ["sleep", "infinity"]
      resources: { requests: { cpu: "50m", memory: "64Mi" } }
    - name: sniffer
      image: nicolaka/netshoot:v0.14
      command: ["sleep", "infinity"]
      resources: { requests: { cpu: "50m", memory: "64Mi" } }
```

## 测量 1. RTT 和 HTTP 延迟：同节点 → 同 AZ → 跨 AZ

ICMP 探测（`ping -c 200 -i 0.05 -q`）用于描述空闲路径，包括端点内核处理和调度。随后使用 HTTP/1.1 和 gRPC 测试了相同路径。表中还列出了单次新建连接的 `curl` 连接时间 / 总耗时，供参考。

| 路径 | RTT 最小值 / **平均值** / 最大值 / mdev（ms） | 丢包 | curl，单次冷请求：连接 / 总耗时 |
|---|---|---|---|
| 同节点 → 10.0.2.72 | 0.021 / **0.040** / 0.089 / 0.007 | 0/200 | 0.194 ms / 0.497 ms |
| 同 AZ → 10.0.2.37 | 0.300 / **0.339** / 0.450 / 0.017 | 0/200 | 0.497 ms / 2.333 ms |
| 跨 AZ → 10.0.3.65 | 0.504 / **0.544** / 0.625 / 0.015 | 0/200 | 0.694 ms / 4.038 ms |

观测到的差值：同 AZ − 同节点 = +0.30 ms，跨 AZ − 同 AZ = **+0.21 ms**，跨 AZ − 同节点 = +0.50 ms。本样本中报告的 mdev 值最高为 0.017 ms。curl 的 `time_total` 测量的是传输操作，而非进程启动；单次观测不足以描述其分布。请参阅 [curl 计时定义](https://curl.se/docs/manpage.html)。

### HTTP/1.1：100 qps、4 个连接、keepalive、60 s（6,000 个请求），单位：ms

| 路径 | 平均值 | **p50** | p90 | p99 | p99.9 | 最大值 | 最小值 |
|---|---|---|---|---|---|---|---|
| 同节点 | 0.260 | **0.259** | 0.299 | 0.350 | 1.267 | 2.080 | 0.111 |
| 同 AZ | 0.468 | **0.461** | 0.560 | 0.667 | 0.783 | 2.823 | 0.336 |
| 跨 AZ | 0.706 | **0.704** | 0.782 | 0.812 | 1.150 | 4.581 | 0.551 |

### gRPC ping：100 qps、4 个连接、30 s（3,000 个请求），单位：ms

| 路径 | 平均值 | **p50** | p90 | p99 | p99.9 | 最大值 | 最小值 |
|---|---|---|---|---|---|---|---|
| 同节点 | 0.410 | **0.397** | 0.449 | 0.869 | 1.187 | 1.314 | 0.241 |
| 同 AZ | 0.601 | **0.592** | 0.687 | 0.889 | 1.052 | 1.105 | 0.448 |
| 跨 AZ | 0.878 | **0.865** | 0.967 | 1.209 | 2.582 | 2.826 | 0.692 |

报告描述了约 75 字节的 HTTP 回显正文，请求有效载荷为空，并且所有测试均未出错。应分别检查每种协议的结果计数器：HTTP 状态码 200、gRPC Ping 结果和 gRPC 健康检查 `SERVING` 是不同的响应；`-grpc -ping` 选择的是 Ping，而不是默认的健康检查负载。

**如何解读。** HTTP p50 比 ping 平均值高约 0.22 / 0.12 / 0.16 ms，但从不同协议的不同统计值中相减，并不能单独测出用户态开销。观测到的 HTTP p50 差值分别为 +0.202 ms 和 +0.243 ms；它们不是固定的每节点或每 AZ 成本。在这些实现中，gRPC p50 比 HTTP p50 高 0.138 / 0.131 / 0.161 ms，但这并不能证明其中有多少来自 HTTP/2、序列化、调度或客户端/服务器代码。HTTP p99 为 0.350 → 0.667 → 0.812 ms；gRPC p99.9 为 1.187 → 1.052 → **2.582 ms**。这些是每个单元格各运行一次所得的分布。

> **与服务网格基准测试比较。** [Istio sidecar 与 ambient 报告](../service-mesh/istio/comparison/03-sidecar-vs-ambient.md)记录了其整个 sidecar 场景的 **+1.29 ms** p50 差值（2.11 − 0.82 ms），而不是单个代理的独立开销。该测试使用 Graviton 硬件、200 qps、16 个连接和 Fortio 1.69.4，与本次 M5 / 100 qps / 4 个连接的测试不同。不能将这些数字相加，也不能将它们作为通用的“服务网格跳数”成本与“AZ 跳数”成本进行排名。

### 新建连接的成本：keepalive=false、100 qps、4 个连接、30 s（3,000 个请求），单位：ms

每个请求都新建一个 TCP 连接时（fortio `-keepalive=false`），延迟会怎样变化？

| 路径 | 平均值 | **p50** | p90 | p99 | p99.9 | 最大值 | 最小值 | 相较 keepalive p50 |
|---|---|---|---|---|---|---|---|---|
| 同节点 | 0.672 | **0.664** | 0.782 | 0.957 | 1.253 | 1.306 | 0.364 | **+0.405 ms** |
| 同 AZ | 1.066 | **1.079** | 1.185 | 1.369 | 1.582 | 1.795 | 0.769 | **+0.618 ms** |
| 跨 AZ | 1.530 | **1.517** | 1.678 | 1.796 | 1.981 | 2.009 | 1.300 | **+0.813 ms** |

观测到的增幅为 **+0.405 / +0.618 / +0.813 ms**。新建 TCP 连接会增加建连工作，但这些测量并不能证明其固定分解为“一个 RTT + 0.3 ms”。使用真实负载测量连接复用是有用的优化手段，但它不是跨 AZ 正确运行的先决条件。根据连接关闭方式，频繁创建和关闭连接还可能增加主动关闭端的 TIME_WAIT 状态；此处未测量套接字数量或 TIME_WAIT。

### 固定连接池的最大 qps：延迟就是吞吐量（闭环、16 个连接、20 s）

使用 `-qps 0`（不限速，闭环）时，16 个连接可维持的最大请求速率体现了延迟差异带来的吞吐量差异。

| 路径 | 请求数 | **实际 qps** | 平均值（ms） | p50 | p90 | p99 | p99.9 | 最大值 |
|---|---|---|---|---|---|---|---|---|
| 同节点 | 899,827 | **44,991** | 0.355 | 0.249 | 0.733 | 1.695 | 3.389 | 13.593 |
| 同 AZ | 770,156 | **38,507** | 0.415 | 0.396 | 0.537 | 0.728 | 1.147 | 4.502 |
| 跨 AZ | 512,060 | **25,602** | 0.624 | 0.597 | 0.770 | 0.949 | 1.293 | 4.725 |

对于有约 16 个请求在途且客户端几乎没有思考时间的稳定闭环，Little 定律给出的吞吐量约为并发数 / 平均延迟：16 / 0.000355 = 45,070（报告值为 44,991）、16 / 0.000415 = 38,554（38,507）、16 / 0.000624 = 25,641（25,602）。本次测试中，报告的跨 AZ 速率比同 AZ **低 33.5 %**。这种关系无法确定延迟的唯一原因，也不能预测通用的 AZ 性能损耗。共享 CPU 争用是同节点尾延迟更差的一种合理解释，但此处没有任何性能分析能证实这一原因。

## 测量 2. 吞吐量：5 Gbps 单流上限和 10 Gbps 实例上限

iperf3 3.19、TCP，每次运行 20 s，使用 `-J`，客户端为 `cli`。CPU 列为 iperf3 自身的进程数据，其中 100 % = 一个 vCPU。

| 路径 | 流数（-P） | 发送 Gbps | 接收 Gbps | 重传数 | 发送字节数 | 客户端 CPU | 服务器 CPU | 发送端 TCP 平均 RTT（流 1） | 最大 snd_cwnd |
|---|---|---|---|---|---|---|---|---|---|
| 同节点（cli→srv-same） | 1 | **29.97** | 29.97 | 13 | 74,921,541,632 | **99.8 %** | 80.9 % | 34 µs | 1,861,392 B |
| 同节点 | 8 | **48.15** | 48.08 | 14,567 | 120,375,083,008 | 179.0 % | 186.9 % | 201 µs / 767 µs（流 1、2） | 5,888,442 B |
| 同 AZ（cli→srv-a，2a→2a） | 1 | **4.96** | 4.96 | 4 | 12,411,731,968 | 19.5 % | 15.4 % | **5,641 µs** | 4,349,214 B |
| 同 AZ | 8 | **9.94** | 9.93 | 5,874 | 24,846,139,392 | 36.3 % | 159.3 % | 2,720 µs / 1,626 µs | 1,163,370 B |
| 跨 AZ（cli→srv-b，2a→2b） | 1 | **4.96** | 4.96 | 2 | 12,411,994,112 | 20.0 % | 22.5 % | **5,420 µs** | 4,304,469 B |
| 跨 AZ | 8 | **9.94** | 9.93 | 5,979 | 24,845,090,816 | 36.7 % | 138.2 % | 3,671 µs / 3,237 µs | 1,226,013 B |

解读这些数据时需注意四点。

1. **同节点流量绕过了物理 NIC。** 单流结果为 29.97 Gbps，客户端进程 CPU 为 99.8 %；8 个流达到 48.15 Gbps。主机路由、两个 Pod 的 veth 路径、内核处理和 CPU 调度仍然会产生影响。这是一次有 CPU 压力迹象的网络基准测试，不是纯内存复制速度的测量。
2. **两次节点间单流测试均达到 4.96 Gbps。** 这与集群置放群组之外常见的 5 Gbps 上限相符。AWS 还记录了集群置放群组内的流最高可达 10 Gbps，以及同一 AZ 中符合条件的 ENA Express 路径最高可达 25 Gbps。iperf3 进程 CPU 较低，并不能单独排除所有主机/网络处理限制。
3. **两次 8 流测试均达到 9.94 Gbps。** 这支持了在本次测试时段内，这两条路径观测到的吞吐量相近这一结论。即使是单流也发生了重传（节点间路径分别为 4 / 2 次），8 流时重传次数增至 5,874 / 5,979；仅凭重传次数无法确定是否发生 ENA 整形，也无法确定丢包位置。未采集 ENA 容量限制计数器。
4. **负载下的 TCP RTT 高于空闲时的 ICMP RTT。** 单流发送端报告约 **5.6 / 5.4 ms**，拥塞窗口约 4.3 MB，而空闲 ping 平均值为 0.34 / 0.54 ms。排队是一个可能的解释，但协议、采样和负载均不同。测试没有测量队列位置，也没有测量每个多路复用 RPC 是否会固定增加 5 ms。

报告中的 MSS 8949 与 9001 字节 MTU 以及观测到的 IPv4/TCP 开销相符；有效 MSS 还取决于标头和路径 MTU。下表的发送字节数是应用传输量，并非经独立核实的可计费流量。

> 对于这条普通 EC2 路径，并行流比单个流使用了更多实例可用的突发带宽。提高并行度也会改变 CPU 负载、拥塞和成本。修改 Kafka fetcher 或传输并发度前，应检查实际的实例/路径限制；这些测量既不支持“每个连接都受 5 Gbps 限制”，也不支持“一个 AZ 总会让带宽翻倍”。

### 3 分钟持续传输和突发积分

报告中的 m5.xlarge 基准值为 1.25 Gbps，尽力而为的峰值最高可达 10 Gbps。历史上的 4 流跨 AZ 测试持续 180 s，每 10 s 记录一次（`iperf3 -c 10.0.3.65 -p 5201 -t 180 -P 4 -i 10 -J`）。该 IP 属于记录中的测试装置；开始任何新测试前都应获取当前 Pod IP。

| 项目 | 值 |
|---|---|
| 每 10 s 区间的 Gbps（18 个区间） | 9.94、9.93 ×12、9.92、9.93 ×4（**最小值 9.92，最大值 9.94**） |
| 总发送量 | 223,376,179,200 B = 180.0 s 内 **223.4 GB**（9.93 Gbps） |
| 重传数 | 44,842（约 249/s；每 10 s 区间为 2,273–2,669） |
| CPU | 客户端 30.7 %（system 30.1 %），服务器 54.2 %（system 52.2 %） |

**在 180 s 内没有观察到速率降至 1.25 Gbps 的情况。** 这不能证明积分没有上限，也不能证明可保证持续维持峰值带宽。AWS 记录了可变的尽力而为突发，以及积分耗尽后会向基准值限速的情况。规划长时间备份和重新平衡时，应采用适用的基准值及实测负载需求，而不是根据这次短时测试进行外推。

## 测量 3. 跨 AZ 数据传输成本模型

本节保留报告中的成本计算，将其作为估算。基准测试提供了有效载荷字节数和公开标价，而非成本与使用情况报告（CUR）或账单。

对于同一 Region 内 AZ 之间通过 EC2 私有 IP 进行的直接传输，[EC2 定价页面](https://aws.amazon.com/ec2/pricing/on-demand/)列出的费用为每一端 $0.01/GB。报告引用的公开 Pricing API 项为 `APN2-DataTransfer-Regional-Bytes`，价格为 **$0.0100000000 USD/GB**。`get-products` 返回的是目录定价，不是特定账户的实际付费费率。单向有效载荷可能在发送端产生“out”费用，并在接收端产生“in”费用；并不要求存在同等规模的反向传输。其他 AWS 服务路径可能采用不同的计费规则。

| 场景 | 历史十进制 GB 模型中的有效载荷量 | 估算成本（模型 GB × $0.01 × 2） |
|---|---|---|
| 180 s 测试（实测有效载荷；估算成本） | 223.4 GB | 223.4 × $0.01 ≈ **每一端 $2.23，总计 $4.47** |
| 测量 2 中的跨 AZ iperf3 传输（12.41 + 24.85 + 223.38 GB） | 260.6 GB | 每一端约 $2.61，**总计约 $5.21**（不含其他流量） |
| 30 天内平均有 1 Gbps 流量跨 AZ（**假设**） | 0.125 GB/s × 86,400 s × 30 天 = 324,000 GB ≈ **324 TB** | 324,000 × $0.02 ≈ **$6,480 / 月** |
| RF3 StatefulSet 分布在 3 个 AZ 中，leader 接收流量为 100 MiB/s（**假设**，仅含复制流量） | 两个 follower 均位于另一个 AZ → 2 × 100 MiB/s = 209,715,200 B/s × 2,592,000 s ≈ 543,600 GB ≈ **544 TB / 月** | 543,600 × $0.02 ≈ **$10,870 / 月** |

以上四行成本估算均使用原始的**十进制换算，即 1 GB = 10⁹ 个有效载荷字节**，作为建模假设。本次审核没有确认 EC2 的计费流量数量采用相同换算方式。持续传输测试的原始总量为 223,376,179,200 B，三次跨 AZ iperf3 测试的总量为 260,633,264,128 B。请根据 [CUR 数据传输记录](https://docs.aws.amazon.com/cur/latest/userguide/cur-data-transfers-charges.html)，核对实际计量单位、费率、两个被收费的端点、协议开销/重传，以及适用的抵扣或折扣。最后两行还假设连续传输 30 天；复制流量不包括生产者/消费者流量。**$4.47 和 $5.21 是估算值，并非已证实的实际支出金额。**

**运维人员应采取的措施。**

- **在有支持的情况下优先选择合适的本地端点。** 当前 Kubernetes 文档使用 `Service.spec.trafficDistribution: PreferSameZone`；`PreferClose` 是其已弃用的别名。这是一种带回退机制的偏好设置，而非严格的区域限制。请检查 API server、kube-proxy 版本和功能支持情况；本次记录的集群使用 1.36 控制平面和 1.35 kube-proxy。此偏好设置和应用 Service 路径均未经过测量，而且不会影响直接使用 Pod IP 的流量。
- **兼顾本地性和容错能力。** 按区域感知的读取或客户端可以减少可避免的传输，但将所有 RF3 副本都移至同一个 AZ 会牺牲 AZ 故障保护。请保留所需的副本/故障切换设计；参见[区域集群运维](../ops/15-zonal-operations-guide.md)。
- **测量两个被收费的端点。** 跟踪备份、重新平衡和重放的源/目标 AZ 及计量流量。汇总相关的“in”和“out”使用记录，这些记录可能属于不同账户；不要仅凭有效载荷字节推断最终账单。

## 测量 4. DNS：ndots:5 导致的查询放大

![在 ndots:5 下，一次 glibc 查询会遍历四个搜索后缀，每个后缀查询 A+AAAA（8 次 NXDOMAIN，共 10 次查询），之后绝对域名才得到响应；末尾带句点的查询则只需 2 次查询。](../.gitbook/assets/en-networking-06-pod-network-benchmark-1.png)

[🔍 查看交互式示意图](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-06-pod-network-benchmark-1.html)

该示意图展示了记录到的 glibc 搜索顺序。图中的 4.37 ms 截止于报告的 A 响应，而非完整的 `getaddrinfo` 调用；图中指向上游的箭头仅用于说明，因为 Pod 抓包没有观察到该链路。“cache 30”是 TTL 上限，并不保证缓存命中 30 秒。

记录中的 Pod 有四个搜索域，且 `ndots:5`；此配置并不适用于所有 EKS、DNS 策略、操作系统或节点设置。对于这次 glibc `AF_UNSPEC` 查询，每个候选名称都请求了 A 和 AAAA 记录；四个搜索候选名称均返回 NXDOMAIN，之后绝对 STS 名称才查询成功。A/AAAA 请求的并发情况和查询数量可能随解析器选项、地址族、提前成功、重试和 TCP 回退而变化。历史抓包使用了 `tcpdump -i eth0 -nn udp port 53`，因此只能观察 UDP DNS。报告描述的是一次首进程查询，之后再进行 20 次计时重复；首进程调用并不能证明 CoreDNS 或上游缓存当时为空。请参阅 [Kubernetes Pod DNS 配置](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)。

### 单次解析的查询数和预热延迟（重复 20 次），单位：ms

| Pod / ndots | 名称（点号数） | 发送的查询数 | NXDOMAIN 响应数 | 预热最小值 | **中位数** | p90 | 最大值 |
|---|---|---|---|---|---|---|---|
| default / 5 | `kubernetes.default`（1） | 4 | 2 | 0.87 | **1.71** | 1.97 | 2.61 |
| default / 5 | `kubernetes.default.svc.cluster.local`（4） | **10** | 8 | 1.53 | **3.63** | 4.45 | 6.41 |
| default / 5 | `kubernetes.default.svc.cluster.local.`（末尾带句点） | 2 | 0 | 0.33 | **0.46** | 1.09 | 1.58 |
| default / 5 | `sts.ap-northeast-2.amazonaws.com`（3） | **10** | 8 | 3.08 | **3.78** | 4.66 | 4.84 |
| default / 5 | `sts.ap-northeast-2.amazonaws.com.`（末尾带句点） | 2 | 0 | 0.42 | **0.80** | 1.25 | 2.17 |
| default / 5 | `www.amazon.com`（2） | **10** | 8 | 2.51 | **3.46** | 3.74 | 5.86 |
| ndots1 / 1 | `kubernetes.default`（1） | **6** | 4 | 1.16 | **2.04** | 2.80 | 4.54 |
| ndots1 / 1 | `kubernetes.default.svc.cluster.local`（4） | 2 | 0 | 0.35 | **0.97** | 1.08 | 1.35 |
| ndots1 / 1 | `kubernetes.default.svc.cluster.local.` | 2 | 0 | 0.34 | **0.40** | 0.97 | 1.17 |
| ndots1 / 1 | `sts.ap-northeast-2.amazonaws.com`（3） | 2 | 0 | 0.45 | **0.54** | 1.22 | 1.42 |
| ndots1 / 1 | `sts.ap-northeast-2.amazonaws.com.` | 2 | 0 | 0.47 | **0.75** | 1.20 | 1.30 |
| ndots1 / 1 | `www.amazon.com`（2） | 2 | 0 | 0.63 | **0.90** | 1.27 | 2.74 |

报告的首进程耗时为：default / `sts` 6.22 ms、default / `sts.` 2.87 ms、default / `www.amazon.com` 9.58 ms、default / `kubernetes.default.svc.cluster.local` 7.40 ms、ndots1 / `kubernetes.default` 10.52 ms、ndots1 / `sts` 2.84 ms。这些耗时包括解析器初始化工作，与下方线上的时间线不同。

**如何解读。** 在这些样本中，不带末尾句点的外部域名和集群 FQDN 均产生了 **10 次查询 / 8 次 NXDOMAIN**。STS 名称末尾加句点后，其中位数从 3.78 降至 0.80 ms；集群 FQDN 则从 3.63 降至 0.46 ms。`kubernetes.default` 在第二个搜索候选名称上查询成功，因此只需要四次查询：搜索扩展并不总会遍历完整列表。[CoreDNS 缓存](https://coredns.io/plugins/cache/)可以缓存否定响应，但 `cache 30` 设置的是最大 TTL；响应 TTL 和最小 TTL 仍然适用，而且每个副本都有自己的缓存。除非进行配置，否则 Kubernetes 插件的默认 TTL 为 5 s。即使缓存命中，顺序查询仍会继续；不过这次抓包无法证明所有预热查询都避免了上游流量。

### 查询遍历过程：对 `sts.ap-northeast-2.amazonaws.com` 进行一次冷查询（ndots:5，tcpdump，从首个数据包起计时，单位：ms）

| t（ms） | 发送至 172.20.0.10 的候选名称（A + AAAA 并行） | 响应 |
|---|---|---|
| 0.00 | `sts.ap-northeast-2.amazonaws.com.bench-net.svc.cluster.local.` | 在 0.92 / 1.14 时返回 NXDomain（权威响应，来自 CoreDNS kubernetes 插件） |
| 1.21 | `sts.ap-northeast-2.amazonaws.com.svc.cluster.local.` | 在 2.01 / 2.26 时返回 NXDomain |
| 2.32 | `sts.ap-northeast-2.amazonaws.com.cluster.local.` | 在 3.15 / 3.41 时返回 NXDomain |
| 3.47 | `sts.ap-northeast-2.amazonaws.com.ap-northeast-2.compute.internal.` | 在 3.68 / 3.93 时返回 NXDomain（转发至 VPC 解析器，非权威响应） |
| 3.99 | `sts.ap-northeast-2.amazonaws.com.` | 在 4.37 时返回 **A 10.0.x.x、A 10.0.x.x**（AAAA：无数据） |

该表记录了 10 次查询和 8 次 NXDOMAIN。**4.37 ms** 是从首次查询到报告的 A 响应所花的时间；未列出 AAAA 完成时间，因此这不是首进程完整的 6.22 ms 调用耗时。各候选名称的 RTT 并非都为 0.8–1.1 ms：第四组请求耗时 0.21 / 0.46 ms，最后一个 A 请求耗时 0.38 ms。对于新的 conntrack 流，kube-proxy iptables 会为整个流选择一个端点，而不是为每个数据包独立选择；A/AAAA 请求可能共享该流。如果两个端点的选中概率相同，那么新流中一半流量会访问某个端点，这只是一个示例性预期，**并非跨 AZ DNS 查询比例的实测值**。显示 Service VIP `172.20.0.10` 的 Pod 抓包无法识别所选后端所在的 AZ。原始报告将两个 STS 私有地址归因于接口端点 ENI，并记录了集群 FQDN 的 2.2 ms 转发候选名称 / 5.6 ms 线上遍历时间，以及末尾带句点时的 0.4–0.5 ms；这些是另外的观测结果。

### `ndots:1` 的效果及副作用

- **这些样本中的外部名称**：查询数从 10 降至 **2**，中位数约从 3.5–3.8 ms 降至 **0.5–0.9 ms**。此收益取决于域名和解析器行为。
- **短名称可能会多出一次失败尝试。** 此处 `kubernetes.default` 含有一个点，符合 `ndots:1` 的条件，因此 glibc 首先尝试了 `kubernetes.default.`。CoreDNS 将其转发，并在报告的 1.6 ms 后收到 NXDOMAIN；随后它尝试了命名空间后缀，最终通过 `svc.cluster.local` 在 `172.20.0.1` 查询成功：总计六次查询、四次 NXDOMAIN，中位数为 2.04 ms，而原先为 1.71 ms。这可能会将看似内部的名称透露给上游解析器。更改 `ndots` 前，应测试每个应用的服务命名方式；使用完整 Service 名称可以减少这种歧义。
- **末尾加句点会使名称成为绝对名称**，在此解析器中可避免搜索扩展。但在重试、地址族设置不同或存在缓存的情况下，这并不保证只产生两次线上查询，也不保证延迟固定。

### 查询放大的计算（推导值）

在**响应模式相同**、没有应用 DNS 缓存且每个请求都执行一次查询的前提下，1,000 次解析/s × 10 次查询 = 10,000 次查询/s；而两次查询的形式会产生 2,000 次查询/s。在这 10,000 次查询中，有 8,000 次（80 %）会收到 NXDOMAIN。这只是查询数量模型，不是 CoreDNS CPU 或跨 AZ 流量比例的测量值。观测到的中位数差值为：STS 3.78 − 0.80 = 2.98 ms，集群 FQDN 3.63 − 0.46 = 3.17 ms；它们不是固定的单请求惩罚。

**使用实际应用测试以下选项：**

- 在客户端支持时使用绝对 DNS 名称。不要不加判断地在 HTTPS 或 AWS SDK 端点 URL 后追加句点：Host 处理、SNI、证书验证和请求签名仍必须正常工作。
- 结合短名称行为和应用 DNS 缓存，评估 `dnsConfig: {options: [{name: ndots, value: "1"}]}`。
- 在适当的情况下评估 [NodeLocal DNSCache](https://kubernetes.io/docs/tasks/administer-cluster/nodelocaldns/)。缓存命中会保留在本地；缓存未命中仍可能访问上游。当前 [EKS Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html) 已将节点本地 CoreDNS 作为系统服务运行；纯 Auto Mode 集群不需要 CoreDNS Deployment，而混合集群中非 Auto Mode 节点仍然需要。
- [CoreDNS autopath](https://coredns.io/plugins/autopath/) 可在服务器端完成搜索扩展，但其 Kubernetes 集成要求使用 `pods verified`、能够查看发起请求的 Pod IP，以及具备相关 Pod 监听所需的 RBAC 和内存。记录中的 `pods insecure` 配置不满足这些要求。此优化未在此处测试。

## 如何复现：修订后的流程

使用经批准的隔离实验环境和专用于本次测试的未使用命名空间。保存调整后的首个测试装置为 `bench-net.yaml`，并将两个 DNS 对象保存为 `bench-dns.yaml`；保持命名空间名称一致。应用前检查 NodePool 容量、AZ、调度情况和抓包权限。不要为了运行测试而放宽生产环境的准入或安全控制。这些有时限的命令仍可能使节点达到饱和并产生费用。

所有命令都从**运维人员的 Bash shell** 中运行；不要进入 `cli` 的交互式 shell。本次审核检查了语法和部分本地工具行为，但没有部署此测试装置，也没有在 EKS 上运行这些网络负载。

**1. 部署调整后的测试装置并验证 Pod 放置情况。**

```bash
set -euo pipefail
BENCH_NS=bench-net
kubectl apply -f bench-net.yaml
kubectl -n "$BENCH_NS" wait --for=condition=Ready \
  pod/cli pod/srv-same pod/srv-a pod/srv-b --timeout=300s
kubectl -n "$BENCH_NS" get pods -o wide
kubectl get nodes -L topology.kubernetes.io/zone,node.kubernetes.io/instance-type,karpenter.sh/nodepool

SAME_IP=$(kubectl -n "$BENCH_NS" get pod srv-same -o jsonpath='{.status.podIP}')
AZ_IP=$(kubectl -n "$BENCH_NS" get pod srv-a -o jsonpath='{.status.podIP}')
CROSS_IP=$(kubectl -n "$BENCH_NS" get pod srv-b -o jsonpath='{.status.podIP}')
: "${SAME_IP:?missing srv-same IP}" "${AZ_IP:?missing srv-a IP}" "${CROSS_IP:?missing srv-b IP}"
for bench_pod in srv-same srv-a srv-b; do
  kubectl -n "$BENCH_NS" logs "$bench_pod" --tail=30
  kubectl -n "$BENCH_NS" exec "$bench_pod" -- ss -lnt
done
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- \
    curl --fail --silent --show-error --max-time 5 "http://$bench_ip:8080/" >/dev/null
done
```

继续前，请验证 `cli` 和 `srv-same` 位于同一节点，`srv-a` 位于同一 AZ 的不同节点，而 `srv-b` 位于另一个 AZ。检查服务器是否在 5201/8080/8079 端口监听，以及是否存在启动错误：Pod Ready 本身并不能证明这些进程正在监听，因为历史测试装置没有 readiness probe。记录节点 ID、IP、镜像 ID 和实际的 `iperf3 --version` / `fortio version`。如果 Pod 被重新创建，应停止测试并更新地址。

**2. RTT 和一次参考 HTTP 请求。**

```bash
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- ping -c 200 -i 0.05 -q "$bench_ip"
done
kubectl -n "$BENCH_NS" exec cli -- curl --fail --silent --show-error --max-time 5 \
  -o /dev/null -w 'connect=%{time_connect} total=%{time_total}\n' "http://$CROSS_IP:8080/"
```

**3. 吞吐量测试：限制运行时长，并将输出文件保存在运维人员本地。**

```bash
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- iperf3 -c "$bench_ip" -p 5201 -t 20 -P 1 -J > "t1-$bench_ip-P1.json"
  kubectl -n "$BENCH_NS" exec cli -- iperf3 -c "$bench_ip" -p 5201 -t 20 -P 8 -J > "t1-$bench_ip-P8.json"
done
kubectl -n "$BENCH_NS" exec cli -- \
  iperf3 -c "$CROSS_IP" -p 5201 -t 180 -P 4 -i 10 -J > t1-cross-sustained180-P4.json
```

除了退出状态外，还要检查 JSON 错误。查看 `end.sum_sent.bits_per_second`、`end.sum_sent.retransmits`、`end.cpu_utilization_percent.host_total` / `remote_total` 和 `end.streams[].sender.mean_rtt` / `max_snd_cwnd`。iperf3 3.19 中的进程 CPU 使用率按实际经过时间计算；一个 CPU 的使用率为 100 %，多个线程可以超过 100 %。TCP RTT 字段的单位为微秒。

**4. 请求延迟。对每个已验证的服务器地址重复执行。**

```bash
for bench_ip in "$SAME_IP" "$AZ_IP" "$CROSS_IP"; do
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -qps 100 -c 4 -t 60s "http://$bench_ip:8080/" > "http-$bench_ip.json"
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -qps 100 -c 4 -t 30s -keepalive=false "http://$bench_ip:8080/" > "new-connection-$bench_ip.json"
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -qps 0 -c 16 -t 20s "http://$bench_ip:8080/" > "closed-loop-$bench_ip.json"
  kubectl -n "$BENCH_NS" exec cli -- fortio load -quiet -r 0.00001 -json - \
    -grpc -ping -qps 100 -c 4 -t 30s "$bench_ip:8079" > "grpc-$bench_ip.json"
done
```

在 Fortio 1.69.5 中，`-r` 是直方图最小区间的分辨率，单位为秒：默认值 `0.001` 为 1 ms，`0.00001` 为 10 µs；较大的区间可能会扩大。百分位数在区间边界内插值，边界包括观测到的最小值/最大值。因此，只有一个区间有数据**并不意味着 p50 = 0.5 ms**。报告放弃了首次以较粗分辨率计算的百分位数，并以 10 µs 分辨率重新运行；应保留这段历史，但不要将所有插值百分位数称为虚假数据。表中的若干尾延迟值和新建连接中位数都超过 1 ms。除平均值外，还应保存完整直方图和错误计数器。

**5. DNS：将单次查询抓包与计时重复查询分开。**

```bash
kubectl apply -f bench-dns.yaml
kubectl -n "$BENCH_NS" wait --for=condition=Ready pod/dns-default pod/dns-ndots1 --timeout=300s
for bench_pod in dns-default dns-ndots1; do
  kubectl -n "$BENCH_NS" exec "$bench_pod" -c app -- cat /etc/resolv.conf
  kubectl -n "$BENCH_NS" exec "$bench_pod" -c app -- ldd --version
done
```

在终端 1 中，先开始抓包，再执行单次查询。此过滤器包含 53 端口上的常规 UDP 和 TCP DNS；不包括加密 DNS 或 CoreDNS 的上游链路。完成这次查询后，先按 Ctrl-C 停止抓包，再进行预热后的重复查询。

```bash
kubectl -n bench-net exec -it dns-default -c sniffer -- \
  tcpdump -l -i eth0 -nn '(udp or tcp) and port 53'
```

在终端 2 中，创建以下本地辅助脚本，并通过 **`kubectl exec -i`** 将其传入。第一种模式只执行一次解析器调用。预热模式会先进行一次不计时的预热查询，再在同一进程中执行 20 次调用；此修订流程明确了抓包的时间范围。

```bash
cat > dns-probe.py <<'PY'
import json
import socket
import statistics
import sys
import time

name, mode = sys.argv[1:3]
if mode not in ("first", "warm"):
    raise SystemExit("mode must be first or warm")

def one():
    started = time.perf_counter()
    socket.getaddrinfo(name, 80, socket.AF_UNSPEC, socket.SOCK_STREAM)
    return (time.perf_counter() - started) * 1000

first = one()
if mode == "first":
    print(json.dumps({"name": name, "first_process_ms": first}))
else:
    samples = [one() for _ in range(20)]
    ordered = sorted(samples)
    print(json.dumps({
        "name": name, "warmup_ms": first, "samples_ms": samples,
        "min_ms": ordered[0], "median_ms": statistics.median(ordered),
        "p90_ms": ordered[17], "max_ms": ordered[-1],
    }))
PY
BENCH_NS=bench-net
DNS_POD=dns-default
DNS_NAME=sts.ap-northeast-2.amazonaws.com
kubectl -n "$BENCH_NS" exec -i "$DNS_POD" -c app -- \
  python3 - "$DNS_NAME" first < dns-probe.py
```

停止抓包后：

```bash
kubectl -n "$BENCH_NS" exec -i "$DNS_POD" -c app -- \
  python3 - "$DNS_NAME" warm < dns-probe.py
```

对表中的名称重复测试，并设置 `DNS_POD=dns-ndots1`；同时更改抓包目标。只统计首轮查询窗口中的查询/响应对；不要将 21 次查询算作一次。使用匹配的摘要、解析器版本和配置，但要预期耗时和缓存状态可能有所不同。本页没有提供原始镜像摘要和完整数据包/JSON 工件，因此无法保证完全复现。

**6. 只清理本次测试的资源。** 如果 `bench-net` 是专为本次测试创建的，保存结果后使用 `kubectl delete namespace bench-net` 将其删除。另行核实剩余节点和费用。Karpenter 的整合行为取决于其策略、预算和其他工作负载；删除命名空间并不能保证节点立即移除。`do-not-disrupt` 不能防止所有强制中断方式。

## 注意事项

- **节点是全新的，但并非完全独占。** Karpenter 为本次测试启动三个 m5.xlarge 节点后不久，整合操作将其他命名空间中的几个小型 Pod 迁移到了这些节点上（一个迁至 `cli` 节点，三个迁至 `srv-b` 节点；这些是与基准测试流量无关的小型内部服务和控制器）。测试期间它们处于空闲或低流量状态，负载仅限于最长 180 s 的突发。`cli` 节点显示 CPU *请求量*为 3901m / 3920m（99 %），但这并不能说明实际利用率。
- **每个单元格只运行一次（n = 1，为期一天）。** 没有独立重复测试来估计方差。样本量也限制了排名、比率和因果解释；这些都不是 SLA。
- **未测量应用 ClusterIP 和流量分布。** 报告称，在基准测试命名空间中创建 Service 失败，并出现错误 `failed calling webhook "mservice.elbv2.k8s.aws": … no endpoints available for service "aws-load-balancer-webhook-service"`。失败的 `failurePolicy: Fail` webhook 会拒绝与之匹配的请求；其规则、命名空间/对象选择器和匹配条件决定作用范围。这一历史事件并不表示当前集群无法创建任何 Service。基准测试没有绕过 webhook。DNS 仍使用了预先存在的 `kube-dns` Service。请参阅[故障排查手册](../ops/16-troubleshooting-playbook.md)。
- **未采集 ENA 容量限制计数器。** `ethtool -S` 必须以适当权限针对主机实际的 ENA 接口运行；Pod 自身的 `eth0` 通常是 veth，而仅使用 `hostNetwork` 并不能证明选对了设备或具备相应权限。相关计数器包括 `bw_in_allowance_exceeded`、`bw_out_allowance_exceeded`、`pps_allowance_exceeded`、`conntrack_allowance_exceeded` 和 `linklocal_allowance_exceeded`。重传数据不能替代这些测量。
- **只是没有在 180 s 内观察到突发积分耗尽。** 对“最高可达”实例而言，较长时间的持续传输可能会被限速至基准值（1.25 Gbps）。没有测试超过 180 s 的情况。
- **未控制 DNS 缓存状态。** 首进程查询和重复查询不同，但 `cache 30` 并不能确保 30 s 内命中缓存。副本选择和上游状态可能影响两组耗时；报告中的比较仅为观察结果。
- **同节点 CPU 压力是合理的推测。** 客户端进程 CPU 为 99.8 %，支持对 29.97 Gbps 结果作出这种解释；但这并未证明所有瓶颈，也不意味着 29.97 / 48.15 Gbps 可以直接推广至其他实例。
- **未比较其他 CNI 模式和策略实施方式。** 未启用前缀委派和适用于 Pod 的安全组；该命名空间没有 NetworkPolicy。这些普通 Pod 也不能证明 VPC CNI 已对受支持的控制器所管理工作负载正确实施 NetworkPolicy。

## 延伸阅读

- [Amazon VPC CNI](./01-vpc-cni.md)：这些测量所依赖的数据平面（Pod 直接获取 VPC IP、前缀委派、ENI/IP 预留）
- [区域集群运维](../ops/15-zonal-operations-guide.md)：按区域对齐的放置和 AZ 故障切换设计，可减少测量 3 中的账单
- [故障排查手册](../ops/16-troubleshooting-playbook.md)：诊断 webhook 故障；此处事件为历史情况
- [Sidecar 与 Ambient 模式选择指南](../service-mesh/istio/comparison/03-sidecar-vs-ambient.md)：独立的硬件/工作负载实验；其中的 +1.29 ms 是整个场景的差值
- [EBS gp2 与 gp3 实测基准测试](../storage/01-ebs-gp2-gp3-benchmark.md)：同一集群的存储路径实测结果
- [EKS 上的 Kafka 实测基准测试](../data-on-eks/kafka/09-kafka-benchmark.md)：复制流量、流量限制和可用性取舍
- [指南路线图：实测基准测试系列](../roadmap.md)
- [测验：Pod 网络基准测试](../quizzes/networking/06-pod-network-benchmark-quiz.md)


### 审核中使用的主要参考资料

- [Fortio 1.69.5 直方图实现](https://github.com/fortio/fortio/blob/v1.69.5/stats/stats.go) · [CLI 标志](https://github.com/fortio/fortio/blob/v1.69.5/cli/fortio_main.go)
- [glibc 2.41 搜索顺序](https://github.com/bminor/glibc/blob/glibc-2.41/resolv/res_query.c) · [A/AAAA 传输](https://github.com/bminor/glibc/blob/glibc-2.41/resolv/res_send.c)
- [CoreDNS Kubernetes / autopath 要求](https://coredns.io/plugins/kubernetes/)
- [Kubernetes Service 流量分布](https://kubernetes.io/docs/concepts/services-networking/service/) · [虚拟 IP 处理](https://kubernetes.io/docs/reference/networking/virtual-ips/)
- [EC2 ENA 网络指标](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/monitoring-network-performance-ena.html)
- [Karpenter 中断和清理条件](https://karpenter.sh/docs/concepts/disruption/)
