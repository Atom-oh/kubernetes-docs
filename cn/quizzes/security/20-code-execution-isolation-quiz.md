# 不可信代码执行隔离边界选择测验

1. 十个 MicroVM 只显示了两个启动 ID。这对设计意味着什么？
   - A) 无法使用挂起
   - B) 在镜像构建时创建的密钥会共享，因此应在 `/run` 钩子中创建
   - C) 这些 VM 实际上没有隔离
   - D) 必须更换区域

<details>
<summary>显示答案</summary>

**答案：B) 在镜像构建时创建的密钥会共享，因此应在 `/run` 钩子中创建**

**说明：**
这些 VM 从同一个快照继续运行。

</details>

2. 一个沙箱 Pod 卡在 0.11 Gbps。你首先检查什么？
   - A) `terminationGracePeriodSeconds`
   - B) 镜像摘要
   - C) 默认的限流注解（带宽和每秒数据包数）
   - D) CPU 请求

<details>
<summary>显示答案</summary>

**答案：C) 默认的限流注解（带宽和每秒数据包数）**

**说明：**
带宽和每秒数据包数分别受 100 Mbps 和 1,500 pps 的积分池限制，而且注解只会在创建 Pod 时读取。

</details>

3. 三个 Pod 共用一个 Pod Identity 角色。哪个 `Decrypt` 请求成功了？
   - A) 普通 Pod 的请求
   - B) 带有证明信息的隔离沙箱请求
   - C) 不带证明信息的机密沙箱请求
   - D) 带有证明信息的机密沙箱请求

<details>
<summary>显示答案</summary>

**答案：D) 带有证明信息的机密沙箱请求**

**说明：**
密钥策略要求 PCR17，而隔离 Pod 的测量值是固定值。

</details>

4. 比较容器 `docker pause` 和 MicroVM 挂起，哪项说法正确？
   - A) 暂停会继续占用主机内存
   - B) 暂停会释放计算资源和内存
   - C) 挂起会丢失内存
   - D) 两者都会隔离内核

<details>
<summary>显示答案</summary>

**答案：A) 暂停会继续占用主机内存**

**说明：**
恢复运行很快，但内存仍保留在主机上。

</details>

5. 普通 Pod 和沙箱 Pod 的内核版本号相同。这意味着什么？
   - A) 节点重启过
   - B) 仅凭版本号无法判断；应检查构建版本、启动 ID 和运行时间
   - C) 它们肯定使用相同的内核
   - D) 沙箱机制没有生效

<details>
<summary>显示答案</summary>

**答案：B) 仅凭版本号无法判断；应检查构建版本、启动 ID 和运行时间**

**说明：**
测量结果显示，版本号相同，但构建版本和启动 ID 不同。

</details>

[返回文档](../../security/20-code-execution-isolation.md)
