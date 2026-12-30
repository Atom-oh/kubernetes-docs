# 通过测量设定 CPU 目标跟踪阈值测验

1. 什么决定了 CPU 目标？
   - A) 仅实例价格
   - B) 仅 vCPU 数量
   - C) 内存大小
   - D) 延迟限制、获得新容量所需的时间、增长率

<details>
<summary>显示答案</summary>

**答案：D) 延迟限制、获得新容量所需的时间、增长率**

**解释：**
同一台服务器的 CPU 使用率范围为 49–80%。

</details>

2. Intel m7i 的 vCPU 是什么？
   - A) 一个 SMT 线程
   - B) 一个物理核心
   - C) 一个插槽
   - D) 一个 NUMA 节点

<details>
<summary>显示答案</summary>

**答案：A) 一个 SMT 线程**

**解释：**
Graviton 的 vCPU 是一个物理核心。

</details>

3. 使用 1 分钟指标时，等待时间主要由什么造成？
   - A) 应用程序构建
   - B) 检测（告警）时间
   - C) 实例启动
   - D) DNS

<details>
<summary>显示答案</summary>

**答案：B) 检测（告警）时间**

**解释：**
从告警触发到首次响应耗时 12–20 秒。

</details>

4. 什么原因导致告警处于 INSUFFICIENT_DATA 状态？
   - A) 空组
   - B) 详细监控的费用
   - C) 选择 OpenTelemetry 指标名称
   - D) TargetValue 过低

<details>
<summary>显示答案</summary>

**答案：C) 选择 OpenTelemetry 指标名称**

**解释：**
检查告警状态。

</details>

5. 在负载生成器中还必须验证什么？
   - A) 平均响应大小
   - B) TLS 版本
   - C) 区域数量
   - D) 请求是否按计划发出

<details>
<summary>显示答案</summary>

**答案：D) 请求是否按计划发出**

**解释：**
CPU 余量不足。

</details>

[返回文档](../../autoscaling/04-cpu-target-tracking-threshold.md)
