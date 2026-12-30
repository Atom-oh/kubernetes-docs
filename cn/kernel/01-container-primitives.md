# 容器背后的内核特性

> **支持的版本**：Linux 6.1 / 6.12 / 6.18（Amazon Linux 2023）、Kubernetes 1.25+（cgroup v2）
> **最后更新**：2026年10月16日

## 本文涵盖的内容

- 哪些内核特性组合起来构成了容器，以及内核中并不存在“容器”内核对象这一事实
- 从 cgroup v1 迁移到 v2 在运维层面实际带来了哪些变化（尤其是 OOM 诊断）
- netfilter 和 conntrack 在 Kubernetes 网络中的位置

## 首先：内核中没有“容器”

这是理解容器的出发点。内核中没有 `struct container`，也没有哪个单一系统调用能创建容器。

容器是**通过组合多个彼此独立的内核特性而形成的一种约定**。运行时（containerd、runc）启动进程时，会将这些特性一并应用。

| 用途 | 内核特性 |
|---|---|
| **能看到什么**（隔离） | namespaces |
| **能使用多少资源**（限制） | cgroups |
| **能做什么**（权限） | capabilities、seccomp、LSM（AppArmor/SELinux） |
| **文件系统如何组成** | overlayfs（联合挂载） |
| **流量如何传输** | veth、bridge/route、netfilter |

由此可以得出两个实用结论。

**第一，隔离并非非此即彼。** 某些 namespace 可以共享，而其他 namespace 则相互隔离。Kubernetes Pod 正是如此：同一 Pod 中的容器**共享**网络和 IPC namespace，而挂载和 PID namespace 通常是**分开的**。因此，Pod 中的容器可以通过 `localhost` 相互访问（共享网络），却无法看到彼此的文件系统（挂载彼此隔离）。

**第二，忘记配置隔离会留下不易察觉的漏洞。** 内核并不理解“创建一个容器”这种操作，因此如果运行时没有应用 seccomp 配置文件，工作负载就会在没有 seccomp 的情况下运行。这就是为什么容器安全取决于运行时和策略配置。

## Namespaces：能看到什么

namespace **隔离了内核资源的“命名空间”**，因此同一个名称或编号在不同 namespace 中指向不同的对象。

| Namespace | 隔离内容 | 在 Pod 中的情况 |
|---|---|---|
| **mnt** | 挂载点 | 每个容器各自独立 |
| **pid** | 进程 ID | 每个容器各自独立（`shareProcessNamespace: true` 时在 Pod 内共享） |
| **net** | 接口、路由表、netfilter 规则、套接字、端口 | **每个 Pod 内共享** |
| **ipc** | System V IPC、POSIX 消息队列 | 每个 Pod 内共享 |
| **uts** | hostname、domainname | 每个 Pod 内共享 |
| **user** | UID/GID 映射 | 默认不使用（见下文） |
| **cgroup** | cgroup 根路径 | 每个容器各自独立 |
| **time** | 启动时间、单调时钟（5.6+） | 不使用 |

### 为什么 net namespace 是 Pod 的边界

Pod 的身份由此确定。Kubernetes 为每个 Pod 创建一个 net namespace（由 pause 容器持有），并将该 Pod 的**所有容器放入同一个 net namespace**。

由此可知：

- Pod 中的容器共享**同一个 IP 和同一个端口空间** → 同一 Pod 中的两个容器不能同时绑定 8080
- `localhost` 通信可用 → 这是 sidecar 模式的基础
- **netfilter 规则也按 net namespace 隔离** → 因此 sidecar 网格的 init 容器可以在 Pod 的 net namespace 内安装 iptables 规则，而且这些规则不会影响整个节点（参见 [VPC Lattice 内核数据路径](../service-mesh/vpc-lattice/07-kernel-datapath.md)）
- 路由表也彼此独立 → Pod 内部的 `ip route` 与节点上的不同

### user namespaces：它们为何长期以来不是默认设置

user namespace 会将容器的 UID/GID 映射到主机上的另一个范围。这会降低许多逃逸操作的权限，但**无法保证**防范内核漏洞或其他权限提升途径。

然而，长期以来它并不是默认设置。原因在于**文件所有权**。卷上的文件记录的是主机 UID；如果容器看到的是不同的 UID，权限就无法匹配。要解决这个问题，需要在挂载时转换 UID（idmapped mounts，内核 5.12+），而且存储驱动和 CSI 也必须支持这项功能。

### Kubernetes 对 user namespace 的支持状态

根据 [Kubernetes 特性门控参考](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/)和 [v1.36 GA 公告](https://kubernetes.io/blog/2026/04/23/kubernetes-v1-36-userns-ga/)，其成熟度阶段如下（设计文档：[KEP-127](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/127-user-namespaces/kep.yaml)）：

| 阶段 | 版本 |
|---|---|
| alpha | v1.25 |
| beta | v1.30（自 v1.33 起默认启用） |
| **稳定版（GA）** | **v1.36** |

此特性门控为 `UserNamespacesSupport`，适用于 kubelet 和 kube-apiserver。**从 1.36 起，该功能已达到 GA，因此无需启用特性门控即可使用 `hostUsers: false`。**

::: warning 需要核实
这些成熟度阶段指的是上游 Kubernetes。**EKS 是否提供相应版本，以及你的容器运行时和 CSI 驱动是否支持 idmapped mounts，是另外两个问题。** 在采用之前，请确认 EKS 支持的版本，以及你的运行时与存储组合。
:::

我曾在 Linux 上亲自测试过，但没有在集群上测试：[挂载 namespace 如何让两个进程打开同一路径并读取不同文件，以及如何将其应用于 EKS Pod 中的 ConfigMap 卷](https://blog.atomai.click/eks-root-user-mode/)（韩语）。

## cgroups：能使用多少资源

cgroups（控制组）**用于衡量和限制一组进程的资源使用量**。Kubernetes 的 `requests`/`limits` 最终会落实到这里。

### v1 和 v2 的结构差异

| 项目 | cgroup v1 | cgroup v2 |
|---|---|---|
| **层级结构** | **每个控制器各自一棵树**（cpu、memory、blkio……） | **一棵统一的树** |
| **进程成员关系** | 可在不同控制器中属于不同组 | 恰好属于一个组 |
| **内存 + IO 协作** | 困难（不同的树无法协调） | 可以（处于同一棵树中） |
| **压力信息** | 无 | **PSI**（`cpu.pressure`、`memory.pressure`、`io.pressure`） |
| **CPU 限制的表示方式** | `cpu.cfs_quota_us` / `cpu.cfs_period_us` | `cpu.max`（一个文件：“quota period”） |
| **内存限制的表示方式** | `memory.limit_in_bytes` | `memory.max`，以及 `memory.high`（软压力） |
| **AL2023 EKS AMI** | - | **默认** |

v1 中“每个控制器各自一棵树”真正带来问题的地方，是**协调内存回收和 IO**。内存不足、必须丢弃页缓存时，回收本身会造成磁盘 IO，而在 v1 中，两个控制器互不了解。v2 的统一树则在同一层级中处理二者。

### 2026 年 10 月更新：推进弃用 cgroup v1

Kubernetes 博客总结了 cgroup v1→v2 迁移的现状（[Kubernetes 中向 cgroup v2 的转变](https://kubernetes.io/blog/2026/10/06/kubernetes-cgroups-v2-shift/)，2026-10-06）。自 v1.25 起，cgroup v2 管理功能已稳定；自 v1.31 起，cgroup v1 支持已进入维护模式；**从 v1.35 起，kubelet 的 `failCgroupV1` 默认值为 `true`，因此 kubelet 默认不会在 cgroup v1 节点上启动。** 在 kubelet 配置中设置 `failCgroupV1: false` 是一种临时覆盖方式；彻底移除此功能的工作由 KEP-5573 跟踪。对于 kubeadm 集群，使用 v1.35 或更高版本 kubelet 时，SystemVerification 预检会将 cgroup v1 视为错误（在较旧版本的 kubelet 上则视为警告）。如果你使用的版本早于 v1.35，请在升级前将所有 Linux 节点迁移到 cgroup v2。

### 最大的运维变化：OOM 诊断

这是使用 cgroup v2 时必须了解的一点。

> **`memory.current` 包含页缓存。**

因此，即使应用实际持有的内存（anon/RSS）远低于限制，读取大量文件也会堆积页缓存，使 `memory.current` 达到限制。

这里有一个重要区别。**页缓存是可回收的。** 在正常情况下，内核触及限制后会丢弃页缓存腾出空间，不会发生 OOM。问题出现在**回收速度跟不上内存分配速度时**。这时 OOM killer 才会采取行动。

实际影响：

| 误解 | 实际情况 |
|---|---|
| “`memory.current` 接近限制意味着马上要发生 OOM” | 它可能包含可回收的文件缓存；应检查 anon/file/kernel 使用量和压力，而不是想当然地认为它由哪些部分组成 |
| “只看 RSS 就行” | RSS 较低时也可能发生 OOM（当回收跟不上时） |
| “提高限制就能解决问题” | 如果原因是回收速度慢，问题还会再次出现 |

**诊断时要查看的值：**

| 文件/值 | 含义 |
|---|---|
| `memory.current` | 当前使用量（包含页缓存） |
| `memory.stat` → `anon` | 匿名内存（应用实际持有的内存） |
| `memory.stat` → `file` | 页缓存 |
| `memory.events` → `oom` / `oom_kill` | OOM 发生次数 / 终止次数 |
| `memory.events` → `high` / `max` | 触及软限制/硬限制的次数 |
| `memory.pressure`（PSI） | 内存压力导致**停滞的时间比例** |

**PSI 尤其有用**，因为它报告的是**压力（因此等待了多长时间）**，而不是使用量（使用了多少）。`memory.pressure` 中的 `some avg10` 持续上升，意味着时间正在耗费于回收；单靠使用量图表无法看出这一点。

### CPU 限制与节流：为什么利用率低也可能很慢

CPU 限制是**带宽限制**。`cpu.max` 为 `20000 100000` 意味着“每 100ms 周期最多使用 20ms”。

由此会出现一个反直觉的现象。如果应用通过多个线程在短时间内突发完成工作，它会**在周期早期耗尽全部配额，随后被强制暂停，直到周期结束**。平均利用率看起来只有 20%，但延迟却会激增。

多线程时情况更糟。4 个线程并发运行时，20ms 配额只需 5ms 实际时间就会耗尽。剩下的 95ms 都要等待。

**诊断：** `cpu.stat` → `nr_throttled`（被节流的周期数）和 `throttled_usec`（总节流时间）。如果 `nr_throttled` 占 `nr_periods` 的比例不小，限制就是原因。

**应对方向**（关于 request/limit 设计，请参阅[资源优化](../ops/10-resource-optimization.md)）：

- 提高或移除限制（代价是节点稳定性可能降低）
- 让应用的线程数与限制相匹配（JVM `-XX:ActiveProcessorCount`、Go `GOMAXPROCS` 等）；**容器感知到的 CPU 数量与实际配额不匹配，往往是根本原因**
- 使用 `cpu.pressure` PSI 检查实际停滞时间

## 权限：能做什么

即使已经设置了隔离（namespaces）和限制（cgroups），限制进程可以执行的**操作**仍然是另一个独立层面。

| 特性 | 功能 | 在 Kubernetes 中 |
|---|---|---|
| **capabilities** | 以细粒度单位授予/移除 root 权限（`CAP_NET_ADMIN`、`CAP_SYS_ADMIN`……） | `securityContext.capabilities.add/drop` |
| **seccomp** | 限制允许使用的**系统调用**集合 | `securityContext.seccompProfile`（建议使用 `RuntimeDefault`） |
| **LSM**（AppArmor/SELinux） | 通过策略控制文件和网络访问 | `securityContext.appArmorProfile` 等 |
| **no_new_privs** | 阻止通过 setuid 二进制文件提升权限 | `allowPrivilegeEscalation: false` |

这三个层面回答的是不同问题：capabilities 询问“你是否拥有这项权限”，seccomp 询问“你能否调用这个系统调用”，LSM 询问“你能否访问这个对象”。**单独使用其中任意一项都不够；通常需要分层组合使用。**

值得一提的是 `CAP_NET_ADMIN`。sidecar 网格的 init 容器需要它来安装 iptables 规则，因此采用网格时会引出这样的安全审查问题：“为什么这个 Pod 持有 NET_ADMIN？”

## netfilter 和 conntrack：Kubernetes 网络的实际情况

### netfilter

netfilter 是一个框架，在内核网络栈的指定位置提供**钩子**。`iptables`、`nftables` 和 `ipvs` 都是使用这些钩子的用户空间工具，或构建在这些钩子之上的实现。

主要钩子位置：

| 钩子 | 时机 |
|---|---|
| `PREROUTING` | 数据包到达时，**路由决策之前**（DNAT 位置） |
| `INPUT` | 发往本地进程的数据包 |
| `FORWARD` | 转发中的数据包 |
| `OUTPUT` | 本地发出的数据包 |
| `POSTROUTING` | 路由之后、即将离开之前（SNAT/MASQUERADE 位置） |

这些钩子在 Kubernetes 中的用途：

- **Service ClusterIP → Pod IP 转换**：在 `PREROUTING`/`OUTPUT` 执行 DNAT
- **Pod → 外部流量的源地址转换**：在 `POSTROUTING` 执行 MASQUERADE
- **NetworkPolicy**：CNI 在 `FORWARD` 等位置插入规则（Calico 的 iptables 数据平面）
- **sidecar 网格流量拦截**：在 Pod 的 net namespace 内通过 `OUTPUT`/`PREROUTING` 执行 REDIRECT

### kube-proxy 模式：iptables、IPVS、nftables

Service 有三种实现方式，**整个格局在 2025–2026 年发生了变化。**

| 模式 | 规则评估方式 | 状态 |
|---|---|---|
| **iptables** | 规则链查找成本取决于规则布局；当前 kube-proxy 会优化更新 | 在未明确更改的情况下为默认模式；请核实已安装的实现 |
| **IPVS** | 内核中的 L4 负载均衡器，基于哈希，复杂度为 O(1) | **在 Kubernetes 1.35（2025 年 12 月）中弃用**；计划在 1.40 默认禁用，并在 1.43 移除 |
| **nftables** | O(1) 查找，并支持**增量规则更新** | **在 Kubernetes 1.33 中达到 GA**（1.29 alpha → 1.31 beta）。工作节点需要 **kernel 5.13+** |

解读方式如下：

- **在大型集群中，iptables 模式的瓶颈在于规则数量和更新成本。** Service 和 Endpoint 越多，kube-proxy 同步所需时间就越长；在此期间，规则并非最新状态。
- **如果你在使用 IPVS，就需要制定迁移计划。** 上游计划在 1.40 默认禁用，并在 1.43 移除；规划时请确认最新维护的 [KEP-5495 时间表](https://github.com/kubernetes/enhancements/blob/master/keps/sig-network/5495-deprecate-ipvs-mode-in-kube-proxy/README.md)。建议替换为 nftables 模式。
- AL2023 节点运行的是 kernel 6.x，因此满足 nftables 模式的内核要求。
- 即使 nftables 已达到 GA，**默认模式仍然是 iptables**；必须明确切换。

### conntrack：最常见的故障来源

netfilter 要执行 NAT，就必须**记住连接**。如果你在流出时重写了地址，就必须在返回时还原它。内核中保存这些信息的表就是 `nf_conntrack`。

在 kube-proxy 的 netfilter 模式中，Service NAT 依赖连接跟踪。不过，**非 NAT 流量也可能被跟踪**，而 headless Service、外部 Endpoint 和 eBPF 实现走的路径各不相同。不要把每个 Kubernetes Service 都等同于必须经过同一条 DNAT 路径。

**耗尽时的情况才是问题的关键。** 不会出现醒目的错误。新连接会被**静默丢弃**，应用看到的则是连接超时或连接被拒绝。从应用侧无法知道原因。

| 观测位置 | 含义 |
|---|---|
| `/proc/sys/net/netfilter/nf_conntrack_count` | 当前条目数 |
| `/proc/sys/net/netfilter/nf_conntrack_max` | 上限 |
| `conntrack -S` → `insert_failed` | 插入失败；应结合 count/max、丢包和内核日志分析，不要单凭此项就认定已耗尽 |
| `conntrack -S` → `drop` | 丢弃的数据包 |
| `dmesg` → `nf_conntrack: table full, dropping packet` | 内核警告 |

**一个针对 EKS 的注意事项。** kube-proxy 也会管理 conntrack 值，而且**EKS 默认提供 `kube-proxy-config` ConfigMap，其优先级高于命令行参数。** 因此，你可能提高了节点上的 sysctl 值，却又被 kube-proxy 改回去。正确做法是在 ConfigMap 中调整 `conntrack.maxPerCore`/`conntrack.min`，然后重启 kube-proxy DaemonSet。

提高 `nf_conntrack_max` **会增加节点内存使用量**。每个条目都会消耗内存，因此不能无限提高；该值必须与节点规格相匹配。具体设置见 [EKS 节点内核调优](./03-eks-node-tuning.md)。

::: warning 核实生效的 kube-proxy 配置
一份历史 Bottlerocket 报告显示，节点 sysctl 值会被 kube-proxy 覆盖。使用 `--config` 时，应编辑**当前生效的配置**（`conntrack.maxPerCore` 和 `conntrack.min`），而不是修改会被其覆盖的 CLI 参数。将二者都设为 0，表示有意将上限交由节点 sysctl 控制；请根据已部署的附加组件/版本确认其行为，并核实节点上最终生效的值。请保留充足的节点内存预算。
:::

这项历史问题并不能证明所有当前 Bottlerocket 版本都有相同的行为。部署后，请查看生效配置和实际 sysctl 值。

### 降低 conntrack 压力

有一些方法可以减少负载本身。

- Headless Service 可以避免 Service VIP DNAT，但**并不会自动绕过 conntrack**。
- Cilium 可以通过 eBPF 映射替代 kube-proxy/netfilter 功能；请衡量其自身的跟踪/映射压力，以及仍在使用的 netfilter 路径。
- 复用连接可以减少连接 churn；请确认已建立连接容量和超时行为。

## overlayfs：容器镜像层如何组成

容器镜像由多层组成，这些层呈现为一个文件系统，这种方式称为**联合挂载**，具体实现为 `overlayfs`。

包含三个部分：

| 层 | 作用 |
|---|---|
| **lowerdir** | 只读：镜像层（可叠加多层） |
| **upperdir** | 可写：容器所做的更改 |
| **merged** | 容器看到的合并视图 |

运维上重要的特性是**写时复制（copy-up）**。修改 lowerdir 中的文件时，会先将**整个文件复制到 upperdir**，然后再修改。因此：

- **即使只稍微修改一个大文件，也要承担完整的复制成本。** 修改 1GB 文件中的一个字节，也会复制 1GB
- 在容器内进行大量写入会消耗节点磁盘（临时存储）
- **大量写入的路径应放在卷上**（emptyDir、PVC 等）

## 总结

- 内核中没有“容器”。容器是 namespace（隔离）+ cgroups（限制）+ capabilities/seccomp/LSM（权限）+ overlayfs（文件系统）+ netfilter（网络）的**组合**。这就是隔离可以有选择地应用，而遗忘配置的隔离会留下不易察觉漏洞的原因。
- **net namespace 是 Pod 的边界。** 共享 IP/端口空间、`localhost` 通信以及 Pod 范围内的 netfilter 规则都由此而来。
- 在 cgroup v2 中，**`memory.current` 包含页缓存**。OOM 诊断需要结合查看 `memory.stat` → `anon`、`memory.events` 和 **PSI（`memory.pressure`）**。
- CPU 限制是**带宽限制**，因此即使利用率较低，节流也会造成延迟激增。`cpu.stat` → `nr_throttled` 是判断依据。
- 对于 kube-proxy，**nftables 在 1.33 中达到 GA，IPVS 在 1.35 中弃用**；上游计划在 1.40 默认禁用 IPVS，并在 1.43 移除。默认模式仍然是 iptables。
- conntrack 耗尽可能导致新连接被丢弃。诊断时应查看 count/max、drop/insert 计数器和日志；修改限制前，请先检查实际生效的 kube-proxy 配置。

下一篇：[内核网络栈](./02-network-stack.md)将介绍数据包经过的完整路径。

## 参考资料

- [Control Group v2：Linux 内核文档](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [PSI - 压力停滞信息](https://docs.kernel.org/accounting/psi.html)
- [namespaces(7)：Linux 手册](https://man7.org/linux/man-pages/man7/namespaces.7.html)
- [KEP-127：支持 User Namespaces](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/127-user-namespaces/README.md)
- [bottlerocket-os/bottlerocket#4221：conntrack 限制未生效](https://github.com/bottlerocket-os/bottlerocket/issues/4221)
- [kube-proxy 的 NFTables 模式（Kubernetes 博客）](https://kubernetes.io/blog/2025/02/28/nftables-kube-proxy/)
- [KEP-5495：弃用 kube-proxy 中的 IPVS 模式](https://github.com/kubernetes/enhancements/blob/master/keps/sig-network/5495-deprecate-ipvs-mode-in-kube-proxy/README.md)
- [在 nftables 模式下运行 kube-proxy：EKS 最佳实践](https://docs.aws.amazon.com/eks/latest/best-practices/nftables.html)
- [提高 EKS 节点上的 nf_conntrack_max 限制](https://repost.aws/knowledge-center/eks-increase-nf-conntrack-max-limit)
- [Amazon EKS 优化的 Amazon Linux 2023 AMI](https://aws.amazon.com/blogs/containers/amazon-eks-optimized-amazon-linux-2023-amis-now-available/)
