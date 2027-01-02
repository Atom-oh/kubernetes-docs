# 在 ALB 和 AWS API 上验证后量子 TLS 测验

1. 通过 CLI 创建 HTTPS 监听器时，如果未指定策略，默认策略是什么？
   - A) ELBSecurityPolicy-2016-08
   - B) TLS13-1-2-Res-PQ-2025-09
   - C) TLS13-1-3-PQ
   - D) 创建失败

<details>
<summary>显示答案</summary>

**答案：A) ELBSecurityPolicy-2016-08**

**说明：**
该策略不支持 TLS 1.3，因此不支持后量子加密。

</details>

2. 启用后量子策略后，经典客户端会怎样？
   - A) 出现 TLS 错误
   - B) 仍然通过经典方式连接
   - C) 全部被拒绝
   - D) 它们会变成后量子客户端

<details>
<summary>显示答案</summary>

**答案：B) 仍然通过经典方式连接**

**说明：**
后量子策略不会强制使用后量子加密（仅支持 TLS 1.3 的策略会拒绝 TLS 1.2 客户端）。

</details>

3. 如何确定 ALB 到目标的策略？
   - A) 按监听器分别决定
   - B) 由客户端选择
   - C) 根据各监听器的策略按负载均衡器决定
   - D) 按目标组设置

<details>
<summary>显示答案</summary>

**答案：C) 根据各监听器的策略按负载均衡器决定**

**说明：**
只要有一个后量子监听器，就会应用后量子后端策略。

</details>

4. 为什么 AL2023 OpenSSL 3.5.8 默认不提供后量子加密？
   - A) 版本太旧
   - B) ALB 拒绝
   - C) 不支持 TLS 1.3
   - D) 系统加密策略缺少 ML-KEM

<details>
<summary>显示答案</summary>

**答案：D) 系统加密策略缺少 ML-KEM**

**说明：**
应用 `DEFAULT:PQ`。

</details>

5. 哪项能正确证明已协商后量子加密？
   - A) ALB 连接日志中的密钥交换字段，或 CloudTrail 中的 keyExchange
   - B) 看到 TLSv1.3
   - C) 密码套件名称
   - D) HTTP 200

<details>
<summary>显示答案</summary>

**答案：A) ALB 连接日志中的密钥交换字段，或 CloudTrail 中的 keyExchange**

**说明：**
TLS 1.3 密码套件名称不包含密钥交换信息。

</details>

[返回文档](../../security/29-post-quantum-tls-alb.md)
