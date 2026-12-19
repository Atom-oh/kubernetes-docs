# AWS Continuum 测验

> **最后更新**：2026年12月15日

[阅读本章](../../security/18-aws-continuum.md)

### 1. 在 Continuum 代码漏洞中，什么是一个问题？

- A) Continuum 从你现有的安全工具中摄取的任何原始扫描结果
- B) 经确认后转化为工作项，并附有证据和补丁的发现
- C) 每次扫描完成后，Continuum 都会在代码库中创建的 GitHub issue
- D) Collector 转发的 Security Hub 发现

<details>
<summary>显示答案</summary>

**答案：B) 经确认后转化为工作项，并附有证据和补丁的发现**

**解释**：发现是指 Continuum 会验证其可利用性的单个已报告漏洞。经确认的发现会转化为问题，其中包含严重性、验证证据以及 Continuum 生成的补丁。API 参考中列出的其他资源还有环境、集成、collector 和扫描。

</details>

### 2. 首尔的一个团队想从亚太地区（首尔）运行 Continuum 渗透测试。以2026年12月15日为准，哪项说法正确？

- A) 首尔尚未提供此服务
- B) 要在首尔使用，必须通过 Continuum 预览页面申请受限预览
- C) 只有使用新版 Continuum 控制台体验时，才能在首尔使用
- D) 可以通过 AWS Security Agent 控制台和 API 使用

<details>
<summary>显示答案</summary>

**答案：D) 可以通过 AWS Security Agent 控制台和 API 使用**

**解释**：2026年9月30日的公告新增了首尔区域，AWS Security Agent 弹性页面列出了包括 ap-northeast-2 在内的15个区域。对比页面列出的 Continuum 控制台渗透测试区域则是美国东部（弗吉尼亚北部）和美国西部（俄勒冈）。

</details>

### 3. Continuum 代码漏洞在哪些区域正式推出？

- A) 所有提供 AWS Security Hub 的 AWS 商业区域
- B) 提供渗透测试的15个区域
- C) 美国东部（弗吉尼亚北部）和美国西部（俄勒冈）
- D) 美国东部（弗吉尼亚北部）、美国西部（俄勒冈）和亚太地区（首尔）

<details>
<summary>显示答案</summary>

**答案：C) 美国东部（弗吉尼亚北部）和美国西部（俄勒冈）**

**解释**：2026年10月22日的发布博客称，该服务在美国东部（弗吉尼亚北部）和美国西部（俄勒冈）推出。区域 API 目录中没有列出 ap-northeast-2 的 Continuum 代码 API。

</details>

### 4. 10月22日的公告称，你可以将代码漏洞从 Learn 模式切换到 Enforce 模式。目前的 API 参考中显示了什么？

- A) 补丁创建、焦点模式和问题预算设置，但没有 Enforce 设置
- B) 每个环境都有一个 operatingMode 字段，其值为 LEARN 或 ENFORCE
- C) 所有新创建的环境默认已启用 Enforce 模式
- D) 在 GitHub issue 上添加标签，即可按拉取请求启用 Enforce 模式

<details>
<summary>显示答案</summary>

**答案：A) 补丁创建、焦点模式和问题预算设置，但没有 Enforce 设置**

**解释**：update-environment 参考中提供了 patchCreationPolicy（ENABLED 或 DISABLED）、focusMode、issueBudget 和 network.allowedDomains。发布博客称，目前每项修复都需要人工批准。因此，应将 Enforce 视为已公告的功能，而不是可配置的设置。

</details>

### 5. Continuum 如何从已连接的 EKS 集群读取 Kubernetes 状态？

- A) Continuum 在 kube-system 中安装一个带只读服务账户的 agent DaemonSet
- B) 使用限制为 AWS 所有 IP 地址范围的公有集群端点
- C) 通过 EKS 集群通信服务和只读 RBAC
- D) 在 Continuum 管理的 VPC 与集群 VPC 之间建立 VPC 对等连接

<details>
<summary>显示答案</summary>

**答案：C) 通过 EKS 集群通信服务和只读 RBAC**

**解释**：用户指南指出，这种方式不需要公有端点、VPC 对等连接或 agent。访问方式是仅用于信任的角色 `ContinuumKubernetesReader-<collector-id>`、指向 continuum:readers 组的访问条目，以及不包含 Secrets 的 get/list/watch ClusterRole。

</details>

### 6. 当集群连接到 Continuum 时，为什么 Envoy Gateway 设置文件绝不能包含明文凭证？

- A) Collector 会完整保留该文件
- B) Continuum 会重写该文件，移除不需要的路由设置
- C) Envoy Gateway 会拒绝该文件
- D) 该文件会作为每项发现的一部分发布到 Security Hub

<details>
<summary>显示答案</summary>

**答案：A) Collector 会完整保留该文件**

**解释**：Collector 会按名称读取特定的 ConfigMap，并且只保留路由设置；但 Envoy Gateway 设置文件是例外，Collector 会完整保留。请改用带有 valueFrom 的 Kubernetes Secret 来引用凭证。

</details>

### 7. Continuum 报告称，存在漏洞的处理程序无法从互联网访问。你应如何看待这一结果？

- A) 将其视为不存在任何通往该处理程序的网络路径的证明
- B) 将其视为等同于来自 AWS 所有 IP 地址的 Network Scanning 发现
- C) 将其视为渗透测试结果
- D) 将其视为根据配置推断出的优先级信号

<details>
<summary>显示答案</summary>

**答案：D) 将其视为根据配置推断出的优先级信号**

**解释：**“添加 AWS 上下文”页面指出，Continuum 不会正式证明网络可达性。要获得证明，请保留路径测试，例如第13章中的直接源站测试。

</details>

### 8. 如果没有客户策略，Continuum for software supply chain 会阻止哪些软件包？

- A) 至少存在一个已公布严重性级别的 CVE 的任何软件包
- B) CISA KEV 目录中列出且默认会被阻止的软件包
- C) 与恶意软件包基线匹配的软件包
- D) 没有客户策略时不会阻止任何软件包

<details>
<summary>显示答案</summary>

**答案：C) 与恶意软件包基线匹配的软件包**

**解释**：基线始终启用、始终处于 ENFORCE 模式，且不能关闭。只有在添加使用 KEV 和 INSPECTOR_SEVERITY 的规则后，这两项才会触发阻止。

</details>

### 9. 一条处于 AUDIT 模式的供应链规则与某个软件包匹配，且没有适用的例外。决策结果是什么？

- A) 评估操作为 DENY，强制执行操作为 ALLOW
- B) 评估操作为 ALLOW，强制执行操作为 DENY，原因是 NO_DENY_MATCH
- C) 两项操作均为 DENY
- D) 不会记录决策，因为 AUDIT 规则只会记录到 CloudWatch

<details>
<summary>显示答案</summary>

**答案：A) 评估操作为 DENY，强制执行操作为 ALLOW**

**解释**：AUDIT 会显示哪些内容会被阻止，但不会阻止安装。原因是 POLICY_RULE_MATCHED，客户端只会依据强制执行操作采取行动。

</details>

### 10. Continuum for agents（受限预览）会如何处理在 Amazon EKS 上运行的 agent？

- A) 删除未注册的 agent
- B) 将 agent Pod 移至 Fargate，以隔离它们与其他工作负载
- C) 重写每个 agent 的 IAM 角色，移除超出其预期职责的权限
- D) 将它们发布到 AWS Agent Registry，供所有者认领

<details>
<summary>显示答案</summary>

**答案：D) 将它们发布到 AWS Agent Registry，供所有者认领**

**解释**：根据2026年12月1日的公告，该服务会盘点 AWS、Azure 和 Google Cloud 上的 agent，包括其身份、权限、模型和工具，并将 EKS agent 发布到 AWS Agent Registry。该服务在四个区域提供受限预览，不包括首尔。

</details>

### 11. 你的应用通过 CloudFront、VPC 源站和内部 ALB 提供服务。哪种渗透测试设置符合本课程的惯例？

- A) 在测试窗口期间将 ALB 切换为面向互联网
- B) 通过 CloudFront 域名进行测试；保持 ALB 规则不变
- C) 临时将 0.0.0.0/0 添加到 ALB 安全组，测试后再移除
- D) 为一个 Pod 分配公有 IP，以便测试人员直接访问

<details>
<summary>显示答案</summary>

**答案：B) 通过 CloudFront 域名进行测试；保持 ALB 规则不变**

**解释**：测试 CloudFront 域名可以验证真实的公有访问路径，包括 AWS WAF。对于仅限内部访问的服务，请使用 VPC 配置，并记录任何入口例外及其负责人和到期时间。

</details>

### 12. AWS Security Agent 弹性页面如何说明亚太地区（首尔）渗透测试使用的推理服务？

- A) 推理在首尔进行
- B) 不使用模型推理
- C) 使用跨商业区域的全局跨区域推理
- D) SCP 可以确保推理在首尔进行

<details>
<summary>显示答案</summary>

**答案：C) 使用跨商业区域的全局跨区域推理**

**解释**：孟买、首尔、新加坡和圣保罗使用全局跨区域推理。对于渗透测试，跨区域推理始终启用，SCP 不会改变路由。请结合数据驻留要求权衡这一点。

</details>

### 13. 关于暂停和恢复渗透测试运行，哪项说法正确？

- A) 创建后7天内可恢复；CI/CD 运行不能暂停
- B) 只要保留其发现，任何运行都可以随时恢复
- C) 只有 CI/CD 运行可以暂停
- D) 以 Stop run 结束的运行可在之后使用新凭证恢复

<details>
<summary>显示答案</summary>

**答案：A) 创建后7天内可恢复；CI/CD 运行不能暂停**

**解释**：AWS Security Agent 指南从创建运行时开始计算这7天。以 Stop run 结束的运行无法恢复；流水线会针对每次更改启动新的运行。

</details>
