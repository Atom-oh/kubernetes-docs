# 专家级网络学习路径

> **资源核查日期**：2026年9月15日
>
> **环境**：用于主机练习的一次性 Ubuntu Server 24.04 LTS 或 Rocky Linux 9 虚拟机。路由/EVPN 工具和云环境有单独的章节前置要求。

这些进阶练习手册承接[入门课程](../beginner/README.md)。将协议原理与代码和数据包联系起来，然后依据证据评估路由策略、Linux 性能和云设计。

专家级目标是**明确应当满足的条件、通过观察检验假设，并解释变更的影响和恢复方式**。仅仅投入固定的学习时间或获得认证，并不能保证具备这种能力。

## 入门检查 {#entry-check}

能够解释并复现以下内容后，再进入第 1 章：

- 区分 IP、子网、网关和 DNS 与 MAC/ARP 各自的作用。
- 阅读 `ip route get`、`ss` 和有时间范围限制的 `tcpdump` 抓包，并指出观察点。
- 验证 SSH 密钥访问和实验防火墙策略，然后恢复到之前的状态。
- 区分 HTTP 错误、连接失败和名称解析失败。
- 解释交换机、路由器、防火墙和负载均衡器的作用，以及 VLAN 和 LAN/WAN 边界。进入第 7 章前，请对照[网络基础第 5 部分](../../basics/06-network-fundamentals-part5.md)检查这一项。
- 将管理路径与实验路径分开，并识别属于自己的文件、虚拟机和容器。

使用[入门课程综合项目](../beginner/08-container-cloud-capstone.md)回顾缺失的技能。如果主机上没有某个命令，请完成[访客机工具准备](../beginner/README.md#guest-tools)。

## 十一份练习手册 {#course-map}

每一行都遵循**阅读 → 实验或设计验证 → 证据 → 解答说明充分的测验**。外部课程提供阅读范围；这些练习手册则提供评估自身结果的方法。

| 顺序 | 练习手册 | 交付成果 |
|---|---|---|
| 1 | [协议与实现项目](01-protocol-projects.md) · [测验](../../quizzes/networking/expert/01-protocol-projects-quiz.md) | 请求路径、探测/响应关联、协议边界和边缘情况 |
| 2 | [路由策略与收敛](02-routing-policy-convergence.md) · [测验](../../quizzes/networking/expert/02-routing-policy-convergence-quiz.md) | 预期通告/选路、RIB/FIB 和转发证据、故障/恢复时间线 |
| 3 | [数据中心 EVPN/VXLAN](03-datacenter-evpn.md) · [测验](../../quizzes/networking/expert/03-datacenter-evpn-quiz.md) | Underlay/Overlay 映射、VRF 中允许/禁止的流量、路由和封装证据 |
| 4 | [Linux 数据包路径与性能](04-linux-performance.md) · [测验](../../quizzes/networking/expert/04-linux-performance-quiz.md) | 按时间关联的队列、计数器和数据包；测量限制与恢复 |
| 5 | [云与 CNI 设计](05-cloud-cni-design.md) · [测验](../../quizzes/networking/expert/05-cloud-cni-design-quiz.md) | 从 DNS 到后端及返回路径的设计和证据 |
| 6 | [自动化与最终评估](06-automation-capstone.md) · [测验](../../quizzes/networking/expert/06-automation-capstone-quiz.md) | 涵盖正常、禁止、故障和恢复状态的证据与变更审查 |
| 7 | [WAN 与混合连接设计](07-wan-hybrid-connectivity.md) · [测验](../../quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md) | 每个方向的预测路径、故障切换规则、链路故障时的时间和收缩项（带宽、MTU） |
| 8 | [CDN 与边缘交付设计](08-cdn-edge-delivery.md) · [测验](../../quizzes/networking/expert/08-cdn-edge-delivery-quiz.md) | 请求由何处响应（根据响应标头解释），以及只能通过 CloudFront 到达的边缘到源站路径 |
| 9 | [边缘安全：WAF 与 DDoS 防护](09-edge-security-waf-ddos.md) · [测验](../../quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md) | 各攻击层的拦截位置，以及采用计数模式的 WAF 规则计划和回滚触发条件 |
| 10 | [L3 和 L4 交换机：转发硬件与负载均衡](10-l3-l4-switching-load-balancing.md) · [测验](../../quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md) | 一次硬件查找演练（SVI、FIB、邻接项重写）、inline（目的地址）NAT、单臂 SNAT 和 DSR 的数据包标头，以及将 VIP 从本地部署的 L4 交换机对迁移到内部 NLB 或 ALB 的工作表 |
| 11 | [WAF 规则工程：规则剖析、OWASP CRS 与 AWS WAF 调优](11-waf-rule-engineering.md) · [测验](../../quizzes/networking/expert/11-waf-rule-engineering-quiz.md) | 针对 CRS 和 AWS WAF 中误报的最小范围排除项、回归测试语料库和晋级标准 |

现有参考资料仍然有用：[协议基础](../../basics/06-network-fundamentals-part1.md)、[内核网络](../../kernel/02-network-stack.md)、[Calico BGP](../calico/04-bgp-deep-dive.md)、[Cilium](../cilium/README.md) 和 [VPC CNI](../01-vpc-cni.md)。

## 选择专攻方向 {#tracks}

| 方向 | 优先顺序 | 进一步深入 |
|---|---|---|
| 云网络/SRE | 1 → 2 → 4 → 5 → 6 | 深入了解 CNI、DNS、负载均衡器和混合网络边界中的性能与故障 |
| 企业/数据中心 | 1 → 2 → 4 → 3 → 6 | 对照 Cisco 的官方范围检查剩余的 L2/L3、安全、虚拟化和自动化主题 |
| 协议/网络软件 | 1 → 2 → 4 → 6 | 建立 C/C++ 基础后，再开展传输层和内核实现项目 |

第 1、2、4 章是共同的前置内容。数据中心方向还需学习第 3 章，云方向则需学习第 5 章。协议/Linux 方向可以用第 4 章的主机实验完成第 6 章的相应评估。完成所选范围内的评估后，再增加另一专攻方向。除阅读外，还要为环境准备、失败尝试、复现和报告留出时间。

## 实验边界与资源归属 {#lab-contract}

不要在同一个环境中按顺序执行所有章节。

| 环境 | 准备与边界 | 完成前检查 |
|---|---|---|
| 主机观察 | 一次性入门课程虚拟机、已安装的工具、自有流量 | 接口/进程/抓包范围、持续时间、清理自有文件 |
| 路由/EVPN | 独立的 Linux 实验虚拟机，以及所选 netlab/provider 的安装和镜像要求 | 上游修订版本、工具/镜像版本、自有实验 ID/资源和恢复命令 |
| 云 | 已获批准的现有实验账号/集群和只读权限 | 账号、区域、上下文、命名空间、资源所有者、成本/权限/验证范围 |
| 设计/提供的证据 | 已陈述的假设和输入证据，不一定需要实际设备 | 区分设计审查与实时流量验证，并标明未观察到的项目 |

不要把 netlab/containerlab 设备的地址或名称复制到入门虚拟机的 NIC 上。一些练习需要商业 NOS 镜像、虚拟化支持或额外的开发板：**请先检查各章内容和上游前置要求**。全局 Docker prune、拆除其他实验环境以及在生产环境中注入故障，都不是本课程的默认步骤。

每次实验前都要创建以下记录。记录版本和修订版本意味着捕获实际输入，并不保证任意组合之间都兼容。

| 记录项 | 示例形式 |
|---|---|
| 实验 ID 和负责人 | 能够明确区分的 ID 和负责的角色 |
| 环境/权限 | 本地虚拟机、实验容器或获批的云只读访问 |
| 拓扑 | 节点、接口、地址、VRF、观察路径和管理路径 |
| 工具/输入 | OS、内核、工具和镜像版本；上游提交；输入文件哈希 |
| 流量范围 | 源、目的地、协议、端口和最长持续时间 |
| 基线 | 路由、策略、服务状态和恢复配置 |
| 假设/变更 | 预期结果和要更改的单一项目 |
| 停止/恢复标准 | 管理连接故障、意外资源、恢复和复查 |

## 选择官方资源 {#resources}

以下是截至2026年9月15日核查过的学习方向。请另行确认学期课程材料、注册、评分器和计划培训的可用性。

| 资源 | 在本课程中的作用 | 使用前须知 |
|---|---|---|
| [Berkeley CS168](https://www.cs168.io/) | 互联网架构、路由、传输、数据中心和项目的学习框架 | 选择内容完整的公开学期课程，并分别检查课程说明、代码和评分是否可访问 |
| [BGP Labs](https://bgplabs.net/) | 渐进式 BGP 配置、策略和故障练习 | 检查[安装说明](https://bgplabs.net/install/)、实验修订版本和 provider/镜像要求 |
| [netlab EVPN](https://netlab.tools/module/evpn/) | EVPN/VRF/IRB 设计和功能支持验证 | 确认所选设备支持所需功能和数据平面配置 |
| [Bootlin Linux Networking](https://bootlin.com/training/networking/) | 深入学习内核、驱动、用户空间和性能 | 区分公开材料和付费培训；检查 C/内核和开发板要求 |
| [Cisco Enterprise Infrastructure](https://www.cisco.com/site/us/en/learn/training-certifications/certifications/enterprise/ccie-enterprise-infrastructure/index.html) | 检查企业设计、运维和自动化覆盖范围 | 选择当前的官方考试大纲；FRR 无法复现所有商业设备或 ASIC 行为 |
| [AWS Advanced Networking](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01.html) | 云/混合设计、实施、运维和安全的范围参考 | 将考试准备与实际部署区分开；明确账号、访问权限、成本和清理条件 |
| [Stanford CS144](https://online.stanford.edu/courses/cs144-introduction-computer-networking) | 可选的 C/C++ 协议实现学习方向 | 确认当前的注册要求、公开作业和代码仓库是否可用 |

本仓库不提供私有课程材料或解答。请阅读项目要求，并自行实现、测试和说明设计理由。

## 解读证据 {#evidence-rules}

- **测量所得：** 在你注明的环境、时间窗口和流量中观察到的结果。
- **他人提供：** 由他人收集；记录其来源、范围以及与原始证据的关系。
- **示例/合成数据：** 用于说明计算过程或验证器的输入。不要将其报告为真实流量成功通过。
- **设计假设：** 尚未测试的设计条件。应继续标记为未验证。

没有观察到的内容属于 `unknown`。路由输出为空、缺少数据包以及单独出现的 `ping` 超时，都不足以证明策略拒绝或确定端到端根因。BGP 会话已建立，也不能证明前缀符合预期或转发行为正确。

## 最终作品集 {#portfolio}

在自己的环境中关联以下交付成果：

1. 一个请求的正向和返回路径，包括观察点。
2. 正常流量以及**必须禁止的流量**的证据。
3. 一次故障或策略变更前/中/后的记录。
4. 测量条件、缺失的证据和已否定的假设。
5. 一项范围明确的变更和恢复后的验证。
6. [最终评估](06-automation-capstone.md)的自动化结果及其人工审查的局限性。

将原始证据保存在获批的位置，并在公开说明中使用一致的别名。不要不加区分地发布原始数据包、日志、账号或拓扑清单。

**下一步：**[第 1 章：协议与实现项目](01-protocol-projects.md)
