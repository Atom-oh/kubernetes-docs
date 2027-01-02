# EKS 工作负载身份：颁发、访问控制与外部 API 身份验证测验

1. 同一个 ServiceAccount 的三个 Pod 从默认模板获取身份。结果是什么？
   - A) 不会颁发任何身份
   - B) 三者获得相同的身份
   - C) 每个 Pod 名称对应不同的身份
   - D) 每个节点对应不同的身份

<details>
<summary>显示答案</summary>

**答案：B) 三者获得相同的身份**

**说明：**
默认方式是按 ServiceAccount 分配身份。

</details>

2. 存储桶策略应同时检查哪两个条件键？
   - A) `aws:PrincipalArn` 和 `s3:prefix`
   - B) `sts:RoleSessionName` 和 `aws:Region`
   - C) `aws:OriginIdentity/Subject` 和 `aws:OriginIdentity/Issuer`
   - D) `aws:SourceIp` 和 `aws:UserAgent`

<details>
<summary>显示答案</summary>

**答案：C) `aws:OriginIdentity/Subject` 和 `aws:OriginIdentity/Issuer`**

**说明：**
名称只有在同一个提供方内才是唯一的。

</details>

3. 你将某个工作负载从证明策略中排除。对于正在运行的 Pod，以下哪项是正确的？
   - A) 所有令牌都会立即被撤销
   - B) 只有 JWT 会立即失效
   - C) Pod 会自动删除
   - D) 在续期之前，它们可以继续使用该身份，最长可达 6 小时

<details>
<summary>显示答案</summary>

**答案：D) 在续期之前，它们可以继续使用该身份，最长可达 6 小时**

**说明：**
已颁发的凭证无法撤销。

</details>

4. 如何只阻止新的 JWT，同时让 AWS 调用继续正常工作？
   - A) 在角色上拒绝该 Subject 和 Issuer 的 `sts:GetWebIdentityToken`
   - B) 在证明策略中排除它
   - C) 删除提供方
   - D) 删除模板

<details>
<summary>显示答案</summary>

**答案：A) 在角色上拒绝该 Subject 和 Issuer 的 `sts:GetWebIdentityToken`**

**说明：**
其他方法也会影响 AWS 凭证。

</details>

5. 某项服务验证了 JWT 签名。它还必须做什么？
   - A) 请求 CSR
   - B) 检查 `iss`、`aud`、`exp` 和 `sub` 以进行授权
   - C) 每次都向 AWS 发起请求
   - D) 将令牌存储在日志中

<details>
<summary>显示答案</summary>

**答案：B) 检查 `iss`、`aud`、`exp` 和 `sub` 以进行授权**

**说明：**
签名只能表明令牌确实由该方颁发。

</details>

[返回文档](../../security/22-eks-workload-identity-for-agents.md)
