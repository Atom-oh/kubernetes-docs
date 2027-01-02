# 使用 CVSS、EPSS 和 KEV 进行漏洞补丁优先级排序测验

1. 应优先处理哪一个：列入 KEV 的、CVSS 评分为 6.1 且暴露于互联网的服务器漏洞，还是未列入 KEV 的、CVSS 评分为 9.8 且位于内部服务器的漏洞？
   - A) 6.1 的漏洞
   - B) 9.8 的漏洞
   - C) 只有两者同时处理
   - D) 缺少 EPSS 时无法判断

<details>
<summary>显示答案</summary>

**答案：A) 6.1 的漏洞**

**解释：**
漏洞已确认遭到利用，攻击者也能直接访问它。

</details>

2. 为什么应使用截至各个日期的 CVSS 评分？
   - A) 与 EPSS 的单位相匹配
   - B) 当前评分可能纳入了列入 KEV 后的分析
   - C) 旧评分总是更高
   - D) NVD 会将其删除

<details>
<summary>显示答案</summary>

**答案：B) 当前评分可能纳入了列入 KEV 后的分析**

**解释：**
NVD 会优先分析 KEV 条目。

</details>

3. 对 112 与 101（p=0.33）的正确解读是什么？
   - A) EPSS 明显更好
   - B) 两者检测到了相同的 CVE
   - C) 无法断言两者有差异
   - D) CVSS 明显更好

<details>
<summary>显示答案</summary>

**答案：C) 无法断言两者有差异**

**解释：**
只有 54 个 CVE 被两者都检测到，差距也处于随机误差范围内。

</details>

4. 每月排序中最大的差距是什么？
   - A) CVSS 有小数
   - B) EPSS 每天都会变化
   - C) KEV 需要付费
   - D) 约有一半当时尚未发布

<details>
<summary>显示答案</summary>

**答案：D) 约有一半当时尚未发布**

**解释：**
排序时，494 个条目中有 251 个尚未发布。

</details>

5. 如果 KEV 下载失败，脚本应如何处理？
   - A) 标记为未知
   - B) 将所有条目视为未列入
   - C) 最终仅按 CVSS 排序
   - D) 退出码为 0

<details>
<summary>显示答案</summary>

**答案：A) 标记为未知**

**解释：**
“未列入”和“未知”必须保持区别。

</details>

[返回文档](../../security/25-patch-prioritization.md)
