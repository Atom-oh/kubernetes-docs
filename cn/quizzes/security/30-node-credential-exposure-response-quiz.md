# 阻止 Pod 访问节点凭证并撤销会话测验

1. 关于使用 Pod Identity 的 Pod 的 IMDS 路径，哪项说法正确？
   - A) Pod Identity 会自动阻止该路径
   - B) 节点角色会被删除
   - C) 仅阻止 IMDSv1
   - D) 除非阻止该路径，否则仍可获取节点角色凭证

<details>
<summary>显示答案</summary>

**答案：D) 除非阻止该路径，否则仍可获取节点角色凭证**

**解释：**
SDK 只是优先使用专用角色。

</details>

2. 跳数限制为 1 时，无法阻止什么？
   - A) 使用 hostNetwork 的 Pod
   - B) 普通 Pod 发起的 IMDSv2 令牌请求
   - C) 所有命名空间中的普通 Pod
   - D) 使用 IRSA 的普通 Pod

<details>
<summary>显示答案</summary>

**答案：A) 使用 hostNetwork 的 Pod**

**解释：**
hostNetwork 会直接使用节点网络。

</details>

3. 如果先撤销会话，却让 IMDS 保持开放，会发生什么？
   - A) 不会签发任何凭证
   - B) 可以再次获取新凭证
   - C) 节点会变为 NotReady
   - D) 角色会被禁用

<details>
<summary>显示答案</summary>

**答案：B) 可以再次获取新凭证**

**解释：**
截止时间之后仍会签发新会话。应先阻止该路径。

</details>

4. 撤销会话后，所有节点都显示为 Ready。接下来该怎么做？
   - A) 撤销失败了
   - B) S3 访问正常
   - C) 启动一个新 Pod，并检查镜像拉取、IP 和 Pod Identity
   - D) 没有问题

<details>
<summary>显示答案</summary>

**答案：C) 启动一个新 Pod，并检查镜像拉取、IP 和 Pod Identity**

**解释：**
无法拒绝 getCallerIdentity 请求，因此节点会保持 Ready。

</details>

[返回文档](../../security/30-node-credential-exposure-response.md)
