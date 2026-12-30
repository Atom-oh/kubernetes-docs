# 账户结构和 IAM 边界测验

> 本测验检验你对[账户结构和 IAM 边界](../../governance/02-account-and-iam.md)的理解。

---

1. Identity Center 的 100 个组限制适用于什么范围？
   - A) 组织中的所有组
   - B) 账户中的所有组
   - C) 在一个账户中分配给一个权限集的组，或分配给一个应用程序的组
   - D) 同时登录的用户

<details>
<summary>显示答案</summary>

**答案：C) 在一个账户中分配给一个权限集的组，或分配给一个应用程序的组**

**说明：**
此限制针对每个权限集/账户组合，而不是账户中所有权限集的组数总和。它并非一概要求使用 ABAC。

</details>

---

2. 使用 Shared VPC 规划账户拆分时，需要考虑什么？
   - A) 所有资源都会立即删除
   - B) 规划迁移，以满足同一组织要求，并应对取消共享后的创建/替换限制
   - C) RAM 子网仍会与外部组织共享
   - D) EKS 会自动迁移 VPC

<details>
<summary>显示答案</summary>

**答案：B) 规划迁移，以满足同一组织要求，并应对取消共享后的创建/替换限制**

**说明：**
取消共享后，现有资源可以继续运行，但新建资源以及托管服务的扩展/替换可能会受到影响。离开前，应准备好一条可独立运行的路径。

</details>

---

3. Shared Cluster 如何访问另一个账户中的 AWS 资源？
   - A) 始终发放 IAM 用户密钥
   - B) 根据具体情况选择目标角色链式访问、受支持的资源策略或 IRSA
   - C) 为每个工作负载恰好创建两个角色
   - D) 编辑 aws-auth 即可授予 AWS 权限

<details>
<summary>显示答案</summary>

**答案：B) 根据具体情况选择目标角色链式访问、受支持的资源策略或 IRSA**

**说明：**
主 Pod Identity 角色必须与 Pod 位于同一账户，这并不意味着每个请求都必须使用目标角色。要区分集群所在的账户和仅拥有数据库的账户。

</details>

---

4. Access Policies 与 Kubernetes RBAC 结合使用时会发生什么？
   - A) 只有最新的策略生效
   - B) 允许权限会合并，二者不会相互限制
   - C) 二者不能结合使用
   - D) RBAC 总是优先

<details>
<summary>显示答案</summary>

**答案：B) 允许权限会合并，二者不会相互限制**

**说明：**
请检查有意授予的权限和权限重叠。自动化会有所帮助，但不是 API 的前置要求。

</details>

---

5. 某成员账户没有安全备用联系人。如何通过 AWS Organizations 集中设置？
   - A) 只能以每个成员账户的根用户身份分别登录，因为 Organizations 无法更改成员联系信息
   - B) 为 AWS Account Management 启用可信访问，然后从管理账户或委派管理员账户运行 `put-alternate-contact --account-id`
   - C) 附加一个 SCP，将管理账户的备用联系人复制到每个现有成员账户以及之后创建的每个账户
   - D) 将每个成员账户的根用户邮箱替换为安全团队别名，因为 AWS 只会向根用户邮箱发送安全通知

<details>
<summary>显示答案</summary>

**答案：B) 为 AWS Account Management 启用可信访问，然后从管理账户或委派管理员账户运行 `put-alternate-contact --account-id`**

**说明：**
组织还必须启用所有功能。管理账户不能传入自己的 ID；设置其联系人时无需使用 `--account-id`。备用联系人是根用户邮箱之外的附加联系人，根用户邮箱仍会接收所有通信；SCP 无法设置联系人。

</details>

---

6. 你在一个区域运行 `aws ec2 modify-instance-metadata-defaults --http-tokens required`。会发生什么变化？
   - A) 所有区域中的每个现有实例都会立即切换到 IMDSv2
   - B) 该区域中新建的实例默认使用 IMDSv2；现有实例保留原有设置
   - C) 整个组织都会拒绝使用通过 IMDSv1 获取的凭证发出的 API 调用
   - D) 该区域中新建实例的元数据端点会被关闭，因此 Pod 和节点代理都无法再读取节点凭证

<details>
<summary>显示答案</summary>

**答案：B) 该区域中新建的实例默认使用 IMDSv2；现有实例保留原有设置**

**说明：**
启动实例时可以覆盖此默认值；`--http-tokens-enforced enabled` 会使不符合要求的启动操作失败。使用 `ImdsV1Enabled` 查找仍在使用的实例，使用 `MetadataNoToken` 查找实际的 IMDSv1 调用，然后通过 `modify-instance-metadata-options` 更改实例设置。拒绝通过 IMDSv1 传递的凭证，需要使用 `NumericLessThan` 条件 `{"ec2:RoleDelivery": "2.0"}` 设置显式拒绝策略（Deny），而不是更改此默认设置。

</details>
