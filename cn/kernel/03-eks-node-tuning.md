# EKS 节点内核调优

> **支持的版本**：Amazon Linux 2023（内核 6.1 / 6.12 / 6.18），Kubernetes 1.33+（Amazon EKS）
> **最后更新**：2026年9月13日

## 本文涵盖的内容

- 在 EKS 节点上应更改哪些设置、哪些应保留默认值，以及如何作出判断
- 在 EKS 上应用内核参数的实际路径，以及每种路径的注意事项
- AL2023 内核从 6.1 升级到 6.18 在运维上的影响

## 首先：大多数设置都应保持原样

这是本文最重要的建议。

内核默认值旨在**适用于各种各样的工作负载**，而且许多设置会在负载下由内核自动调优（例如 TCP 缓冲区自动调优）。没有依据的调优会带来三方面的代价。

| 问题 | 示例 |
|---|---|
| **配置无法复现** | 各节点的值不一致，因此无法复现事故 |
| **内核升级后出现故障** | 在 6.1 上有效的可调参数，在 6.18 上可能被重命名、迁移或移除 |
| **破坏自动调优** | 显式设置每个套接字的 SO_RCVBUF/SO_SNDBUF 会关闭该套接字的自动调整；sysctl 边界值是另一种控制方式 |

**调优的前提是测量**。请按以下顺序操作。

1. 确认症状（延迟？丢包？吞吐量？）
2. **先查看丢弃计数器**：`conntrack -S` 中的 `insert_failed`、`tc -s qdisc` 中的 `dropped`、`ethtool -S` 中的网卡丢弃计数
3. 只调整对应计数器正在增长的环节中的参数
4. 在相同条件下测量调整前后的结果
5. 将更改及其理由记录为代码（见下文的应用路径）

有关测量方法，请参阅 [Pod 网络基准测试](../networking/06-pod-network-benchmark.md)中的测试配置。

## 应用路径：如何在 EKS 上更改内核参数

有多种方式，**每种方式的作用范围和注意事项都不同**。在实践中，弄清楚这些区别很重要。

| 路径 | 作用范围 | 持久性 | 备注 |
|---|---|---|---|
| **节点引导**（User Data / `nodeadm`） | 整个节点 | 更换节点时重新应用 | AL2023 使用 `nodeadm` 配置。这是最标准的方式 |
| **Bottlerocket 设置**（`settings.kernel.sysctl`） | 整个节点 | 作为节点设置管理 | Bottlerocket 不可变，因此这是唯一可用的路径 |
| **Pod `securityContext.sysctls`** | **仅 Pod 的 net 命名空间** | Pod 规格 | **仅限命名空间级 sysctl**。许多 `net.*` 参数符合条件 |
| **特权 init DaemonSet** | 整个节点 | Pod 重启时重新应用 | 常见做法，但需要特权权限（需经过安全审查） |
| **`kube-proxy-config` ConfigMap** | 与 conntrack 相关 | 由 kube-proxy 管理 | **在 EKS 上，此配置的优先级高于命令行参数** |
| **Karpenter `EC2NodeClass`** | 节点组 | 节点配置时 | 以声明式方式管理 User Data |

### 两个容易忽略的要点

**第一，要区分命名空间级和非命名空间级 sysctl**。许多 `net.*` 值可以按 net 命名空间分别设置，因此可以通过 Pod `securityContext.sysctls` 更改。相比之下，`vm.*`、`fs.*` 以及**某些值（例如 `net.netfilter.nf_conntrack_max`）是节点全局级别的**，不能通过 Pod 规格更改。

此外，kubelet 默认会拒绝“不安全”的 sysctl。如果需要使用某个不安全 sysctl，需通过节点设置 `--allowed-unsafe-sysctls` 显式允许。

**第二，kube-proxy 会覆盖 conntrack 设置。**[容器内核特性](./01-container-primitives.md)中提到过这一点，但这是实践中最常遇到的陷阱，因此值得再次强调：EKS 默认会提供一个 `kube-proxy-config` ConfigMap，且**它的优先级高于命令行参数**。在节点引导时提高 sysctl 值，可能会被 kube-proxy 改回去。

::: warning 需要核实
在 Bottlerocket 上，通过 `settings.kernel.sysctl` 提高 conntrack 上限不会生效（[bottlerocket-os/bottlerocket#4221](https://github.com/bottlerocket-os/bottlerocket/issues/4221)，于 2024 年 9 月提交）。原因是**kube-proxy 配置文件（`/var/lib/kube-proxy-config/config`）的优先级高于命令行参数。**

使用 kube-proxy 配置文件时，如果有意将限制管理交由节点 sysctl 负责，请修改其中的 **`conntrack.maxPerCore`/`conntrack.min` 字段**。将两者都设为 0，并不意味着可以依赖被 `--config` 忽略的命令行标志。发布前请确认托管附加组件的协调状态以及内存余量。

**无法确认此问题是否已在某个特定的 Bottlerocket 版本中解决**。无论采用哪种路径，应用后都要在节点上核实实际值。

```bash
# Check the actually applied values on the node
cat /proc/sys/net/netfilter/nf_conntrack_max
cat /proc/sys/net/netfilter/nf_conntrack_count
conntrack -S | head
```
:::

## 内核版本：AL2023 从 6.1 升级到 6.18

这是目前需要了解的变化。

| 日期 | 内容 |
|---|---|
| 2023年3月 | AL2023 发布，搭载内核 **6.1** |
| 2025年4月 | 增加对内核 **6.12** 的支持 |
| **2026年8月17日** | **`al2023-ami-kernel-default` AMI 的默认内核从 6.1 改为 6.18** |

**这会带来两方面影响。**

默认内核 **AMI 系列**发生了变化，但更换节点时使用的是由启动模板或配置策略选定的 AMI。固定的 AMI ID 不会仅仅因为启动了新节点就自动更换内核。刷新最新版/默认 AMI 查询结果可能会选中采用新内核的 AMI；EKS 优化版 AMI 则有各自的版本选择方式。

如果必须固定内核，请显式使用**特定版本的 AMI**（例如 `al2023-ami-kernel-6.1-*`）。

[已安装内核与正在运行的内核原理](./06-installed-vs-running-kernel.md)解释了节点上已安装的内核和正在运行的内核为何可能不同，以及节点的 `kernelVersion` 代表什么。

**内核发生变化时的检查事项：**

| 项目 | 原因 |
|---|---|
| 可调参数是否存在及其位置 | 不同版本之间，名称可能变化，或从 sysctl 移至 debugfs |
| 依赖内核模块的组件 | eBPF 程序、特定 CNI 功能、GPU 驱动程序、自定义模块 |
| 调度器行为 | 6.6+ 中的 EEVDF（见下文）；可能会影响对延迟敏感的工作负载 |
| 性能退化 | 按内核版本重新测量基准性能 |

**建议**：将内核迁移**视为与 Kubernetes 版本升级同等重要的事项**。在暂存环境中使用相同的内核进行验证，重新测量性能基线，然后再部署到生产环境。

## CPU：调度器与节流

### EEVDF：6.6 中的变化

在 Linux 6.6 中，CFS 的任务选择逻辑被 **EEVDF**（最早符合条件的虚拟截止时间优先）取代。

需要准确理解的是**哪些方面发生了变化，哪些没有变化。**

| 发生变化 | 未发生变化 |
|---|---|
| **如何选择下一个任务**（基于虚拟截止时间） | vruntime 机制、权重计算 |
| 对被唤醒任务的抢占判断：由启发式方式（`sched_wakeup_granularity_ns`）改为**比较截止时间** | 组调度（cgroup cpu.weight）、负载均衡 |

因此，准确的说法是：**这是一次演进，替换的是任务选择逻辑，而不是彻底取代 CFS**。这一变化发生在 `fair_sched_class` 中。

在运维上，**对延迟敏感工作负载而言，唤醒延迟特性可能会发生变化**。通常会变得更好，但如果从内核 6.1 升级到 6.18 时 p99 指标发生偏移，这就是一个可能的原因。

### 可调参数实际所在位置

经内核源码（`kernel/sched/debug.c`）确认：

| 项目 | 状态 |
|---|---|
| `sched_latency_ns` | **已移除**：`kernel/sched/fair.c` 中已无相关引用 |
| `sched_wakeup_granularity_ns` | **已移除**（同上） |
| **`/sys/kernel/debug/sched/base_slice_ns`** | **当前对应项**。内部变量是 `sysctl_sched_base_slice`，在 debugfs 中以 `base_slice_ns` 暴露 |

因此，CFS 时代的延迟和抢占启发式可调参数已被移除，并合并为**单一的基本时间片（`base_slice_ns`）**。请注意，名称中没有 `sched_` 前缀；路径为 `/sys/kernel/debug/sched/base_slice_ns`。

此外，EEVDF 允许任务通过 `sched_setattr()` 系统调用**请求自己的时间片**。对于延迟敏感型应用，这种方式比修改全局可调参数更合适。

**仍不建议把调度器可调参数作为调优目标**。debugfs 是内核调试接口，生产环境中可能未挂载；多数情况下，调整应用线程数或 cgroup 限制是更好的解决方案。

### CPU 限制：节流才是真正的问题时

如[容器内核特性](./01-container-primitives.md)中所述，CPU 限制本质上是带宽限制，因此即使利用率不高，也会造成延迟。

**诊断：**

```bash
# cgroup v2: from the container's cgroup path
cat cpu.stat
# nr_periods, nr_throttled, throttled_usec
```

如果 `nr_throttled / nr_periods` 占有显著比例，说明限制就是原因。

**应对措施的优先顺序**（设计方案请参阅[资源优化](../ops/10-resource-optimization.md)）：

1. **让应用感知到的 CPU 数量与限制相匹配**。这是最常被忽略的根本原因：如果容器内的运行时看到的是节点上的所有核心，并据此创建相同数量的线程，就会立刻耗尽配额。设置 JVM `-XX:ActiveProcessorCount`、Go `GOMAXPROCS`、Node.js `UV_THREADPOOL_SIZE` 等，使其与限制相匹配
2. **提高限制**，但这会牺牲节点稳定性
3. **对于对延迟极度敏感的场景，可考虑移除限制**，但要通过 requests 和节点隔离来管理邻居噪声风险
4. 使用 `cpu.pressure` PSI 检查实际停顿时间

**CPU Manager 的 static 策略**（专用核心）是面向延迟敏感型工作负载的另一种有效机制。它会降低节点利用率，因此需要有充分理由。

## 内存：OOM 与压力

### 应调整和应保持不变的设置

| 参数 | 建议 |
|---|---|
| `vm.swappiness` | Kubernetes 传统上假定已关闭 swap。对 swap 的支持已日趋成熟，但**在 EKS 上启用前，请确认其支持状态** |
| `vm.overcommit_memory` | **保持默认值**。更改后，容器分配失败的情况将难以预测 |
| `vm.min_free_kbytes` | 提供回收余量。值过低时，突发分配可能导致 OOM。**仅在内存较大的节点出现强烈突发负载时考虑调整** |
| `vm.max_map_count` | **Elasticsearch/OpenSearch 及类似软件确实需要调整**；默认值较低，容易触及 mmap 上限 |
| `kernel.pid_max` | 适用于高密度节点上 PID 耗尽的情况 |

`vm.max_map_count` 是一个常见且真实的案例：OpenSearch 系列软件会对大量文件执行 mmap，在默认值下无法启动。这是“有依据的调优”的好例子：症状明确，参数是直接原因，且供应商提供了相应的数值建议。

### kubelet 预留：优先于内核参数调整

对节点稳定性影响更大的通常不是内核调优，而是 **kubelet 的资源预留**。

| 设置 | 用途 |
|---|---|
| `--system-reserved` | 为操作系统和系统守护进程预留资源 |
| `--kube-reserved` | 为 kubelet 和容器运行时预留资源 |
| `--eviction-hard` | 达到此阈值时驱逐 Pod |

如果预留不足，Pod 会耗尽节点上的所有内存，**导致内核或 kubelet 自身发生 OOM**。节点会变为 `NotReady`，其上的每个 Pod 都会受到影响；这远比单个 Pod OOM 严重。

**驱逐优于 OOM**。驱逐是 Kubernetes 以受控方式迁移 Pod；OOM killer 则是内核突然杀死一个进程。目标是设置 `--eviction-hard`，让 Kubernetes 在内核 OOM 发生前介入。

### 使用 PSI 观察压力

cgroup v2 的 PSI 比资源使用量更能反映压力。

```bash
# Whole node
cat /proc/pressure/memory
cat /proc/pressure/cpu
cat /proc/pressure/io

# A specific cgroup
: "${KERNEL_CGROUP_PATH:?Set the inspected cgroup directory}"
cat "$KERNEL_CGROUP_PATH/memory.pressure"
```

`some avg10` 表示过去 10 秒内，**至少有一个任务因该资源而停顿的时间占比**。如果资源使用量图表看起来平稳，但此值不断上升，说明时间正消耗在回收或争用上。

## 网络：有依据的调整

### conntrack

如前所述，**这是最常导致真实事故的项目。**

| 项目 | 内容 |
|---|---|
| 症状 | 新连接被静默丢弃。应用只能看到超时或拒绝连接 |
| 需要关联的证据 | `conntrack -S` 中的 **`insert_failed`** 持续增长；仅凭这一项无法证明 conntrack 表已耗尽 |
| 次级信号 | `dmesg` 中出现 `nf_conntrack: table full`，`nf_conntrack_count` / `nf_conntrack_max` 比率 |
| 调整路径 | `kube-proxy-config` ConfigMap 中的 **`conntrack.maxPerCore` / `conntrack.min`**（在 EKS 上优先级更高） |
| 代价 | 每个条目都会占用节点内存。上限不能无限提高 |
| 根本解决办法 | 减少连接抖动；调查数据平面或映射表压力。仅使用无头 DNS 并不会禁用跟踪 |

了解**为何使用 `maxPerCore`很重要**。它按核心数设置，而非绝对值，因此同一个设置会随节点规格按比例扩展。固定绝对值（`nf_conntrack_max`）会导致小型节点配置过高、大型节点配置不足。

也可以调整超时：降低 `nf_conntrack_tcp_timeout_established`（其默认值很长）可以更快回收条目。请谨慎操作，以免影响合法的长连接。

### 套接字缓冲区与队列

| 参数 | 适用情况 |
|---|---|
| `net.core.somaxconn` | **接受队列溢出时**。接收连接突发的服务器常需调整此项 |
| `net.ipv4.tcp_max_syn_backlog` | SYN 请求突发时 |
| `net.core.netdev_max_backlog` | **接收软中断处理速度跟不上时** |
| `net.ipv4.tcp_rmem` / `tcp_wmem` | TCP 缓冲区大小的上下限/默认值；更改这些值本身并不会禁用自动调优。只有在 BDP/内存测量证据支持时才调整 |
| `net.ipv4.ip_local_port_range` | **源端口耗尽时**。出口流量大的节点在实践中可能遇到此问题 |
| `net.ipv4.tcp_tw_reuse` | TIME_WAIT 累积时。调整前应充分了解其行为 |

**`somaxconn` 和 `ip_local_port_range` 是有依据地进行调整的典型案例。前者有可用于验证的证据计数器**（`nstat` 中的 `TcpExtListenOverflows`），后者则会直接表现为连接失败。

除非测量结果支持调整，否则应保留合理的 `tcp_rmem`/`tcp_wmem` 上下限。Linux 文档指出，显式设置**套接字的 SO_RCVBUF/SO_SNDBUF**会禁用对应套接字的自动调优；不要将其与设置 sysctl 的最小值/默认值/最大值混为一谈。

### qdisc

如果确认节点内存在丢弃（`tc -s qdisc` 中的 `dropped`），就应针对这一项采取措施。

- **`fq_codel`**：缓解缓冲膨胀（延迟是问题时）
- **`fq`**：流量整形（使用 bbr 时）
- 增大队列长度（`txqueuelen`）可以减少丢弃，但**会增加延迟**。决策时要了解其中的取舍

### 中断分布

如果 `/proc/interrupts` 显示中断集中在一个核心上，且 `mpstat -P ALL` 显示该核心的 `%soft` 突增，请检查 RSS/RPS/RFS。不过，**当前 ENA 驱动程序和实例类型默认使用带 RSS 的多队列**，因此很少会出现这个问题。

### kube-proxy 模式

这不是节点内核参数，但却是对数据平面性能影响最大的因素。

| 情况 | 建议 |
|---|---|
| Service 数量很多，且使用 iptables 模式 | **考虑 nftables 模式**：在 1.33 中已正式发布，支持 O(1) 查找和增量更新。需要内核 5.13+（AL2023 满足要求） |
| **正在运行 IPVS 模式** | **需要制定迁移计划**：该模式在 1.35 中已弃用；上游计划在 1.40 中默认禁用，并在 1.43 中移除。建议迁移到 nftables |
| 保持默认设置 | 即便 nftables 已正式发布，**默认模式仍然是 iptables**；切换模式需要明确决策 |

## 存储

| 参数 | 内容 |
|---|---|
| **I/O 调度器** | NVMe 通常使用 `none`（或 `mq-deadline`）。复杂调度器对 NVMe 的帮助不大 |
| `vm.dirty_ratio` / `dirty_background_ratio` | 写入缓冲量。会影响突发写入时的延迟表现 |
| **临时存储** | 相比内核参数，**真正的问题通常是 overlayfs 的 copy-up 开销**；将写入密集型路径移至卷中（[容器内核特性](./01-container-primitives.md)） |
| **EBS 性能** | 这与内核无关，取决于卷类型、IOPS 和吞吐量设置（[EBS gp2 与 gp3 基准测试](../storage/01-ebs-gp2-gp3-benchmark.md)） |

## 按工作负载分类

以下表格从症状出发。

| 工作负载 | 常见的必要调整 | 证据计数器 |
|---|---|---|
| **连接数高的网关/代理** | conntrack 上限、`somaxconn`、`ip_local_port_range` | `insert_failed`、`TcpExtListenOverflows`、端口耗尽 |
| **延迟敏感型（交易、实时）** | 重新审视 CPU 限制、CPU Manager static 策略、`fq_codel` | `cpu.stat` 节流、`cpu.pressure` |
| **高吞吐量（批处理、数据）** | 缓冲区上限（仅限长距离场景）、`netdev_max_backlog` | qdisc `dropped`、软中断分布偏斜 |
| **搜索/索引（OpenSearch 等）** | **`vm.max_map_count`**、文件描述符限制 | 启动失败日志 |
| **高密度节点** | `kernel.pid_max`、kubelet 预留、驱逐阈值 | PID 耗尽、节点 `NotReady` |
| **区块链节点** | 文件描述符、磁盘 IOPS、套接字缓冲区 | [EKS 上的区块链节点运维](../blockchain/02-nodes-on-eks.md) |

## 如何管理更改

从长远来看，**如何管理调优**比调优本身更重要。

| 原则 | 原因 |
|---|---|
| **以代码管理**（Karpenter `EC2NodeClass`、启动模板、Bottlerocket 设置） | 防止各节点的值不一致 |
| **在注释中记录理由** | 如果六个月后没人知道“为什么设置这个值”，就没人能将其恢复 |
| **分隔节点组** | 不同工作负载的特性需要不同的调优方式。不要强行让所有工作负载使用同一套设置 |
| **固定内核或规划迁移** | `kernel-default` AMI 可能会在不提示的情况下更换内核 |
| **应用后核实实际值** | 尤其是 conntrack（其他组件可能会覆盖设置） |
| **在相同条件下测量调整前后的结果** | 没有测量依据的调优会变成迷信 |

## 总结

- **大多数设置都应保持默认值**。内核会在负载下自动调优；没有依据的调优会导致配置无法复现，并在内核升级后引发故障。
- 调优的前提是测量。**先查看丢弃计数器**：`insert_failed`、qdisc `dropped`、网卡丢弃计数。
- 核实所选 AMI 和正在运行的内核。默认 AMI 系列可能会前进到新版本；固定的 AMI ID 不会在更换节点时自动改变。
- CPU 节流的根本原因通常是**应用感知到的 CPU 数量与其配额不匹配**。先检查 `GOMAXPROCS`/`ActiveProcessorCount`。
- 要保证节点稳定性，**kubelet 资源预留和驱逐阈值**比内核调优更重要。驱逐优于内核 OOM。
- 有依据的典型调整包括 **conntrack 上限、`somaxconn`、`ip_local_port_range` 和 `vm.max_map_count`**；这些设置都有直接的证据计数器。
- TCP sysctl 上下限与覆盖每个套接字的自动调优是两回事；只有在有测量证据时才进行调优。
- **如果正在运行 IPVS 模式，就需要制定迁移计划**（在 1.35 中已弃用；计划在 1.40 中默认禁用，并在 1.43 中移除）。发布前请确认下方链接的 KEP-5495 后续维护计划。

## 参考资料

- [Amazon Linux 2023：更新 Linux 内核](https://docs.aws.amazon.com/linux/al2023/ug/kernel-update.html)
- [Amazon EKS 优化版 Amazon Linux 2023 AMI](https://aws.amazon.com/blogs/containers/amazon-eks-optimized-amazon-linux-2023-amis-now-available/)
- [提高 EKS 节点上的 nf_conntrack_max 上限](https://repost.aws/knowledge-center/eks-increase-nf-conntrack-max-limit)
- [在 nftables 模式下运行 kube-proxy：EKS 最佳实践](https://docs.aws.amazon.com/eks/latest/best-practices/nftables.html)
- [KEP-5495：弃用 kube-proxy 中的 IPVS 模式](https://github.com/kubernetes/enhancements/blob/master/keps/sig-network/5495-deprecate-ipvs-mode-in-kube-proxy/README.md)
- [EEVDF 调度器：Linux 内核文档](https://docs.kernel.org/scheduler/sched-eevdf.html)
- [kernel/sched/debug.c：debugfs 可调参数定义](https://github.com/torvalds/linux/blob/master/kernel/sched/debug.c)
- [bottlerocket-os/bottlerocket#4221：conntrack 限制未生效](https://github.com/bottlerocket-os/bottlerocket/issues/4221)
- [PSI - 压力停顿信息](https://docs.kernel.org/accounting/psi.html)
- [为系统守护进程预留计算资源（Kubernetes）](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/)
- [在 Kubernetes 集群中使用 sysctl](https://kubernetes.io/docs/tasks/administer-cluster/sysctl-cluster/)
- [资源优化](../ops/10-resource-optimization.md) / [Pod 网络基准测试](../networking/06-pod-network-benchmark.md)
