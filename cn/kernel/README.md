# Linux 内核概述

> **支持的版本**：Linux 6.1 / 6.12 / 6.18（Amazon Linux 2023），Kubernetes 1.33+（Amazon EKS）
> **最后更新**：2026年9月12日

## 本节内容

- 容器和 Kubernetes 实际运行在什么之上：支撑 namespaces、cgroups、netfilter 和 conntrack 的内核功能
- 数据包在内核中从 Pod 到网卡的传输路径，以及你可以在各个环节观察和调整的内容
- 内核参数如何影响 EKS 节点上工作负载的性能和稳定性，以及哪些参数应该调整、哪些应该保持不变

## 本节的目的

大多数 Kubernetes 文档都讲解**声明式 API 之上的内容**。创建 Pod，容器就会启动；创建 Service，流量就会得到分发；设置资源限制，容器的使用量就不会超出限制。

但在诊断事故时，你需要的知识其实位于更底层。

| 生产环境中遇到的现象 | 内核层面的实际情况 |
|---|---|
| “Pod 被 OOMKilled，但容器内存使用量低于限制” | cgroup v2 的 `memory.current` 包含页缓存。只看 RSS 并不足够 |
| “节点上的新连接被悄无声息地丢弃” | 除了调查其他数据包丢弃原因，还要检查 conntrack 的计数/最大值、插入/丢弃计数器以及内核日志 |
| “我设置了 CPU 限制，结果 p99 延迟变得不稳定” | CFS/EEVDF 限流。利用率虽然很低，但任务每个周期都会被强制停止 |
| “同一节点上的 Pod-to-Pod 通信异常快” | 流量只经过 veth 对，不会触及网卡 |
| “Service 规则有数千条，延迟也上升了” | 使用 iptables 模式的 kube-proxy 会线性地评估规则 |

**这些现象在 Kubernetes API 层都没有明显的原因**。本节旨在弥合这一认知差距。

## 目标读者和前提

- 有 EKS/Kubernetes 运维经验、需要直接诊断资源限制和网络故障的基础设施工程师
- 假设你了解基本的 Linux 命令和进程概念
- 阅读内核源代码或编写模块不在讨论范围内。我们重点讲解**运维人员可以观察和调整的内容**

## 文档结构

| # | 文档 | 解答的问题 |
|---|----------|---------------------|
| 引言 | [cat 读取文件时内核做了什么](./00-cat-system-calls.md) | 谁决定进程能否读取文件？ |
| 1 | [容器背后的内核功能](./01-container-primitives.md) | 容器由什么组成？cgroup v1 → v2 的变化为何会影响运维？ |
| 2 | [内核网络栈](./02-network-stack.md) | 数据包从套接字到网卡会经过什么路径？可以在哪里挂载钩子？ |
| 3 | [EKS 节点内核调优](./03-eks-node-tuning.md) | 哪些参数应该在何时调整？什么时候保持默认值才是正确选择？ |

## 如何阅读本节

文档 1 是文档 2 和 3 的前置内容。如果不了解 cgroups 和 namespaces，就无法理解文档 3 中各项调优内容的适用场景。

如果你是来诊断网络问题的，**文档 2 加上文档 3 的网络部分**就足够了。对于资源问题（OOM、CPU 限流），阅读路径是**文档 1 的 cgroup 部分 → 文档 3 的内存/CPU 部分**。

## 相关文档

- [Linux 基础](../basics/01-linux-basics.md) / [Linux 运维](../basics/02-linux-advanced.md)：命令和基本操作
- [容器技术](../basics/03-container-technology.md)：容器运行时和镜像层
- [eBPF 基础](../basics/05-ebpf-fundamentals.md)：eBPF 程序类型和用途
- [网络基础，第 1 部分](../basics/06-network-fundamentals-part1.md)：从分层模型到云
- [Pod 网络基准测试](../networking/06-pod-network-benchmark.md)：与本节理论相对应的测量数据
- [资源优化](../ops/10-resource-optimization.md)：request/limit 设计
- [VPC Lattice 内核数据路径](../service-mesh/vpc-lattice/07-kernel-datapath.md)：链路本地拦截的内核层

## 关于准确性的说明

内核行为会随版本变化，尤其是**可调参数的位置和名称会因内核版本而异**（例如从 sysctl 移至 debugfs）。本节以 AL2023 随附的内核系列（6.1 / 6.12 / 6.18）为准，并会注明与版本相关的内容所针对的版本。

凡是未经官方文档确认的内容，都会用 `Needs verification` 标记，而不会作为事实陈述。**在生产集群应用任何参数之前，请直接检查该节点内核版本上的实际值。**
