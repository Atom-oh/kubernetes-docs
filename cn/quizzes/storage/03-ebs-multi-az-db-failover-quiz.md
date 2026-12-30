# 基于 EBS Multi-AZ 卷的 EC2 自管理数据库故障转移测验

1. 主实例宕机了。Multi-AZ 卷会自行做什么？
   - A) 自动进行故障转移
   - B) 启动数据库
   - C) 更改 DNS
   - D) 在另一个 AZ 中保留数据；你必须调用故障转移

<details>
<summary>显示答案</summary>

**答案：D) 在另一个 AZ 中保留数据；你必须调用故障转移**

**说明：**
你需要实现 `FailoverVolumes` 调用。

</details>

2. M 的 RTO 主要由什么决定？
   - A) 剩余 redo/WAL 的崩溃恢复
   - B) 卷故障转移时间
   - C) 仅 DNS TTL
   - D) 实例类型名称

<details>
<summary>显示答案</summary>

**答案：A) 剩余 redo/WAL 的崩溃恢复**

**说明：**
差距的 84–90% 来自恢复过程。

</details>

3. 应如何设置 `SourceActiveAvailabilityZone`？
   - A) 留空
   - B) 在配置中固定为主实例原先所在的 AZ
   - C) 每次都调用 DescribeVolumes 读取
   - D) 备用实例所在的 AZ

<details>
<summary>显示答案</summary>

**答案：B) 在配置中固定为主实例原先所在的 AZ**

**说明：**
重新读取该值可能会使卷切回去。

</details>

4. 为什么 TCP 检查不足以用于 PostgreSQL？
   - A) 防火墙总会阻止它
   - B) 端口会变化
   - C) 关闭期间它仍在监听，但会拒绝连接
   - D) 它不使用 TCP

<details>
<summary>显示答案</summary>

**答案：C) 关闭期间它仍在监听，但会拒绝连接**

**说明：**
应在协议层进行检查。

</details>

5. 在错误触发故障转移时，隔离机制不会做什么？
   - A) 阻止旧主实例的 I/O
   - B) 防止数据分歧
   - C) 在新主实例上写入
   - D) 切断客户端与旧主实例的连接

<details>
<summary>显示答案</summary>

**答案：D) 切断客户端与旧主实例的连接**

**说明：**
还需要客户端超时设置。

</details>

[返回文档](../../storage/03-ebs-multi-az-db-failover.md)
