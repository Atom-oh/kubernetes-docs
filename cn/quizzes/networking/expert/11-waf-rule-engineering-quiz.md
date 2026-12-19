# 11. WAF 规则工程：规则剖析、OWASP CRS 与 AWS WAF 调优测验

> **最后更新**：2026年12月15日

返回[练习册](../../../networking/expert/11-waf-rule-engineering.md)。
每题选择一个答案，并说明练习册中的哪条规则支持该答案。
这些是设计推理练习，并不表示某条规则已部署或某个请求已发送。

1. 某条规则会查找查询参数中的单引号，而它检查的值总共只进行了一次 URL 解码（包括引擎解码和转换）。其后端应用会对该值解码两次。输入 `%2527` 会发生什么？
   - A) 规则会匹配，因为 URL 解码总会重复进行，直到不再有 `%` 为止。
   - B) 规则看到的是 `%27`，因此不会匹配；而应用最终得到 `'`：规则被绕过。
   - C) 规则会拒绝该请求，因为 `%25` 无效。

<details>
<summary>显示答案</summary>

**答案：B) 规则看到的是 `%27`，因此不会匹配；而应用最终得到 `'`：规则被绕过。**

**说明：**`%25` 是经过编码的百分号，因此对 `%2527` 解码一次会得到 `%27`，再解码一次会得到 `'`。规则必须按照应用的方式进行规范化。解码次数多于应用也可能造成误报，因此 Coraza 警告不要解码两次，除非你确实有此意图。

</details>

2. 某条规则应检测隐藏在 `%26lt%3B` 中的 `<`。哪种转换顺序能找到它？
   - A) 先执行 `URL_DECODE`，再执行 `HTML_ENTITY_DECODE`。
   - B) 先执行 `HTML_ENTITY_DECODE`，再执行 `URL_DECODE`。
   - C) 两种顺序都可以，因为转换满足交换律。

<details>
<summary>显示答案</summary>

**答案：A) 先执行 `URL_DECODE`，再执行 `HTML_ENTITY_DECODE`。**

**说明**：URL 解码会生成 `&lt;`，随后实体解码会生成 `<`。如果顺序相反，实体解码器找不到实体，URL 解码器则会留下 `&lt;`。AWS WAF 按照从最低到最高的 `Priority` 执行转换，而 SecLang 则按照书写顺序执行 `t:` 操作。

</details>

3. CRS 规则 942100 的操作是 `block`，但在默认 CRS 安装中，它本身并不会阻止请求。为什么？
   - A) `block` 会执行 `SecDefaultAction` 中指定的中断操作，而 `crs-setup.conf.example` 将其设为 `pass`；该规则会增加异常分数，随后规则 949110 才使用 `deny`。
   - B) `block` 只在阶段 5 生效。
   - C) CRS 规则始终处于 `DetectionOnly` 模式。

<details>
<summary>显示答案</summary>

**答案：A) `block` 会执行 `SecDefaultAction` 中指定的中断操作，而 `crs-setup.conf.example` 将其设为 `pass`；该规则会增加异常分数，随后规则 949110 才使用 `deny`。**

**说明**：这是异常评分机制。检测规则会记录日志，并通过 `setvar` 增加分值。`REQUEST-949-BLOCKING-EVALUATION.conf` 中的拦截评估规则会在阶段 2 将总分与入站阈值进行比较，达到阈值时便拒绝请求。阶段 5 是日志记录阶段，无法拦截请求。

</details>

4. 使用 CRS 默认设置时，以下哪组入站匹配会导致请求被拒绝？
   - A) 一次 `WARNING` 匹配。
   - B) 一次 `WARNING` 匹配和一次 `NOTICE` 匹配。
   - C) 一次 `NOTICE` 匹配。

<details>
<summary>显示答案</summary>

**答案：B) 一次 `WARNING` 匹配和一次 `NOTICE` 匹配。**

**说明**：默认入站阈值为 5。`WARNING` 增加 3 分，`NOTICE` 增加 2 分，因此两者合计达到 5 分；由于比较条件是“大于或等于”，请求会被拒绝。单独一次 `WARNING`（3 分）或一次 `NOTICE`（2 分）都低于 5 分。单独一次 `CRITICAL`（5 分）就足够了，这就是 942100 表现得像立即拦截的原因。

</details>

5. 某团队想试用 PL2，但不想新增任何拦截。CRS v4 中哪项设置可以做到这一点？
   - A) 将 `tx.blocking_paranoia_level` 提高到 2，并将入站阈值设为 10。
   - B) 移除所有 PL1 规则并启用 PL2。
   - C) 将 `tx.blocking_paranoia_level` 保持为 1，并将 `tx.detection_paranoia_level` 设为 2，这样 PL2 规则会运行并记录日志，但不会计入阈值。

<details>
<summary>显示答案</summary>

**答案：C) 将 `tx.blocking_paranoia_level` 保持为 1，并将 `tx.detection_paranoia_level` 设为 2，这样 PL2 规则会运行并记录日志，但不会计入阈值。**

**说明**：CRS 文档将此称为执行中的偏执级别。高于拦截级别的规则会执行，但绝不会计入阈值。团队会通过排除项调优这些规则的误报，然后再提高拦截级别。CRS 将提高阈值以容忍误报视为不良实践。

</details>

6. CRS 操作人员需要一个**运行时**排除项（`ctl:ruleRemoveTargetById`）和一个**配置时**排除项（`SecRuleRemoveById`）。两者分别应放在哪里？
   - A) 两者都放在 `crs-setup.conf` 中。
   - B) 运行时排除项放在 CRS 之前的 `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf` 中；配置时排除项放在 CRS 之后的 `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf` 中。
   - C) 运行时排除项放在 CRS 之后，配置时排除项放在 CRS 之前。

<details>
<summary>显示答案</summary>

**答案：B) 运行时排除项放在 CRS 之前的 `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf` 中；配置时排除项放在 CRS 之后的 `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf` 中。**

**说明**：运行时排除项是一条必须在被修改的规则之前运行的 `SecRule`。配置时指令只能在规则定义之后移除该规则，因此 Coraza 指出，`SecRuleRemoveById` 必须放在加载规则的 `Include` 之后。

</details>

7. 规则 942100 在 `/api/search` 上将合法字段 `json.query` 标记为问题。哪种修改造成的保护损失最小？
   - A) `SecRuleRemoveById 942100`。
   - B) `SecRuleUpdateTargetById 942100 "!ARGS:json.query"`。
   - C) 添加一条仅针对路径 `/api/search` 的运行时规则，应用 `ctl:ruleRemoveTargetById=942100;ARGS:json.query`。

<details>
<summary>显示答案</summary>

**答案：C) 添加一条仅针对路径 `/api/search` 的运行时规则，应用 `ctl:ruleRemoveTargetById=942100;ARGS:json.query`。**

**说明**：选项 A 会在所有位置移除该规则，选项 B 会在所有路径上将该字段从规则中移除。选项 C 只针对一条规则、一个路径移除一个变量，因此其他所有字段和路径仍受 942100 保护。该字段仍存在剩余风险，回归语料库必须记录这一点。

</details>

8. 为什么在某些 SecLang 设置中，像 `query` 这样的 JSON 字段根本不会显示为参数？
   - A) SecLang 无法检查 JSON。
   - B) JSON 请求体处理器不会隐式启用：对于 `application/json`，必须由类似 ModSecurity 推荐规则 200001 的规则设置 `ctl:requestBodyProcessor=JSON`；CRS 自身的初始化规则只涵盖 `application/x-amz-json-*` 和 `+json` 类型。
   - C) JSON 参数只能在阶段 1 中使用。

<details>
<summary>显示答案</summary>

**答案：B) JSON 请求体处理器不会隐式启用：对于 `application/json`，必须由类似 ModSecurity 推荐规则 200001 的规则设置 `ctl:requestBodyProcessor=JSON`；CRS 自身的初始化规则只涵盖 `application/x-amz-json-*` 和 `+json` 类型。**

**说明**：Coraza 文档指出，JSON 和 XML 处理器绝不会隐式启用。请求体参数在阶段 2 中存在，而不是阶段 1。排除项中应使用的变量名，以引擎日志记录的名称为准；Coraza 将 JSON 值命名为 `json.` 加上键路径。

</details>

9. 你向 `AWSManagedRulesSQLiRuleSet` 添加了一条范围缩小语句，将 `/api/search` 排除在外。对 `/api/search` 的请求会怎样？
   - A) 该请求会被视为不匹配整个规则组，因此包括标头、Cookie 和查询参数规则在内的所有 SQL 数据库规则都不会检查该请求。
   - B) 仅对该请求跳过 `SQLi_BODY`。
   - C) 范围缩小语句会应用自身的转换，然后规则组检查转换后的请求。

<details>
<summary>显示答案</summary>

**答案：A) 该请求会被视为不匹配整个规则组，因此包括标头、Cookie 和查询参数规则在内的所有 SQL 数据库规则都不会检查该请求。**

**说明**：范围缩小语句只用于筛选哪些请求会进入规则组。它不会将自身的转换传递给规则组，也无法改变规则组的检查方式。因此，对于单个 JSON 字段的问题，这种修复的范围过大。

</details>

10. 在 `RuleActionOverrides` 条目中，你写了 `"Name": "SQLI_BODY"`，而不是 `SQLi_BODY`。AWS WAF 会怎么做？
   - A) 它会返回验证错误并拒绝更新 Web ACL。
   - B) 它会静默忽略托管规则组的覆盖设置，因此 `SQLi_BODY` 仍会拦截。
   - C) 它会忽略名称大小写并应用覆盖设置。

<details>
<summary>显示答案</summary>

**答案：B) 它会静默忽略托管规则组的覆盖设置，因此 `SQLi_BODY` 仍会拦截。**

**说明**：覆盖设置中的规则名称区分大小写。对于托管规则组，AWS WAF 会静默忽略名称无效的覆盖设置；只有客户自有规则组会导致更新失败。请从文档中复制名称，并在日志中确认覆盖设置（`overriddenAction`）。

</details>

11. 哪种 AWS WAF 设计最接近 CRS 异常评分？
   - A) 将 `SensitivityLevel` 设为 `HIGH` 的 `SqliMatchStatement`。
   - B) 限制为 5 次的基于速率的规则。
   - C) 设置为 Count 的规则添加标签，随后由一条使用 And、Or 和 Not 的 `LabelMatchStatement` 规则进行匹配；这只能实现布尔组合，无法实现带阈值的评分。

<details>
<summary>显示答案</summary>

**答案：C) 设置为 Count 的规则添加标签，随后由一条使用 And、Or 和 Not 的 `LabelMatchStatement` 规则进行匹配；这只能实现布尔组合，无法实现带阈值的评分。**

**说明**：AWS WAF 没有异常分数。可以组合较早规则生成的标签，但“5 个弱信号中任意 2 个”必须写成明确的组合。灵敏度会改变单个语句的检测方式，而基于速率的规则统计的是请求数量，不是信号数量。

</details>

12. 估算一个针对 `JsonBody`、灵敏度为 `LOW`，并应用 `URL_DECODE` 和 `HTML_ENTITY_DECODE` 转换的 `SqliMatchStatement` 所需的 WCU，并指出权威的核验方式。
   - A) 60（基础值 20，JSON 请求体使其翻倍至 40，每项转换再增加 10）；使用 `CheckCapacity` 确认。
   - B) 20，因为转换不收费。
   - C) 200，因为 SQL 注入的成本始终与托管规则组相同。

<details>
<summary>显示答案</summary>

**答案：A) 60（基础值 20，JSON 请求体使其翻倍至 40，每项转换再增加 10）；使用 `CheckCapacity` 确认。**

**说明**：开发者指南给出的基础值是 `LOW` 时为 20（`HIGH` 时为 30），JSON 请求体会使基础值翻倍，每项文本转换会增加 10。200 WCU 是托管 SQL 数据库规则组的固定容量。实际总量可能更低，因为 AWS WAF 可能只对共享转换计数一次，因此应以 `CheckCapacity` 的结果为准。

</details>

13. 你针对 `/api/search` 上 `json.query` 的排除项，其回归语料库通过了良性请求测试。还应添加哪个案例来记录排除项带来的保护损失？
   - A) 在 `/api/search` 的 `filters.category` 中放入已知恶意字符串，预期会被标记。
   - B) 在 `/api/search` 的 `json.query` 中放入已知恶意字符串，预期不会被已排除的规则标记，并将其记录为剩余风险。
   - C) 进行每秒 10,000 个请求的负载测试。

<details>
<summary>显示答案</summary>

**答案：B) 在 `/api/search` 的 `json.query` 中放入已知恶意字符串，预期不会被已排除的规则标记，并将其记录为剩余风险。**

**说明**：选项 A 可以证明排除项仅限于特定字段，这一点同样需要验证。只有选项 B 才能准确展示牺牲了什么，因此可以明确由另一项控制措施（例如后端的参数化查询）负责处理这一风险。负载测试不属于规则回归语料库，且语料库只会对隔离的测试实例运行。

</details>

14. 为什么在云模式下使用 go-ftw 对 AWS WAF 测试 Web ACL 进行测试，不能代替读取 WAF 日志？
   - A) 云模式仅根据 HTTP 状态码判定通过或失败，因此无法判断是哪个规则或标签导致了 403。
   - B) 云模式不会发送请求。
   - C) 云模式只能与 Coraza 配合使用。

<details>
<summary>显示答案</summary>

**答案：A) 云模式仅根据 HTTP 状态码判定通过或失败，因此无法判断是哪个规则或标签导致了 403。**

**说明**：go-ftw 的默认模式会读取 WAF 日志，以检查 `expect_ids` 和 `no_expect_ids`。没有日志访问权限时，云模式只能看到状态码是否为 403。请在测试 Web ACL 的日志中，将每项测试与 `terminatingRuleId`、`ruleGroupList` 和 `labels` 相关联。

</details>

完成条件：使用练习册中的规则解释每个答案，并将排除项和测试用例标记为**示例场景，未经测量**。
