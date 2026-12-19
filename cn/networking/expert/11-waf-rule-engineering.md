# 11. WAF 规则工程：规则剖析、OWASP CRS 与 AWS WAF 调优

> **最后更新**：2026 年 12 月 15 日
> **实验边界**：仅限桌面练习。你将阅读一段虚构的日志摘录，并在纸上编写排除项、规则和测试用例；本工作簿不会创建 Web ACL、规则组、WAF 引擎、负载均衡器或 Kubernetes 对象，也不会向任何系统发送请求、测试流量或攻击流量。
> **核验状态**：已核查 OWASP CRS 文档（异常评分、偏执级别、误报与调优、规则 ID、插件、引擎集成、测试）、CRS 仓库文件 `crs-setup.conf.example`、`REQUEST-942-APPLICATION-ATTACK-SQLI.conf`、`REQUEST-949-BLOCKING-EVALUATION.conf`、`REQUEST-901-INITIALIZATION.conf` 以及一项回归测试（在 `v4.31.0` 发布标签下阅读；这是最新的 GitHub 发布版本，于 2026 年 11 月 23 日发布；文中引用的规则在 `main` 上未改变，而 `main` 将自身标识为 `4.32.0-dev`。CRS 安装页面仍标注 v4.25.0；目前为 v4.25.2 的 4.25.x 系列是 LTS 系列）；go-ftw README；Coraza SecLang 文档和 JSON 正文处理器源代码；ModSecurity v2 和 v3 参考手册 wiki 页面（项目已将其标记为弃用）及 `modsecurity.conf-recommended`；AWS WAF 开发人员指南（包括 2026 年 7 月 29 日发布的预解析和文本转换页面、动态标签插值页面及 `LATEST` 版本页面）；以及 AWS WAF API 参考。2026 年 7 月 29 日发布的十种文本转换类型的名称取自 [AWS WAF API 参考中的 `TextTransformation` 页面](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html)，该页面列出了所有有效的 `Type` 值；公告和指南的文档历史只给出了数量和部分名称。AWS SDK for Python（botocore）的 `wafv2` 模型也印证了这一区别：其 `TextTransformationType` 枚举在 1.42.97 版本中有 21 个值，在 1.43.126 版本中有 31 个值。**未经核验**：AWS WAF 用于检测 SQL 注入和 XSS 语句的引擎（AWS 未说明）；练习中的搜索短语是否确实触发 libinjection 或 AWS 规则（这是场景设定）；ModSecurity 如何命名 JSON 参数（此处显示的命名来自 Coraza 源代码）；以及 `NONE` 文本转换是否会增加 WCU。没有部署任何规则，也没有发送任何请求；本工作簿中的每一行日志都是虚构的。

完成本工作簿后，你应能把任意 WAF 规则理解为四项决策（检查哪里、如何规范化、如何匹配、采取什么操作），编写并阅读小型 SecLang 规则，解释 OWASP Core Rule Set (CRS) 如何将许多较弱的信号汇总为一个阻断决策，使用 AWS WAF 语句和标签表达相同意图，并通过尽可能精确的排除项和回归测试消除误报，同时证明没有留下漏洞。

**前两章已涵盖的内容（此处不再重复）：**

- [工作簿 09](./09-edge-security-waf-ddos.md)：威胁层及各类攻击会在哪里被拦截，OWASP Top 10 2021 到托管规则组的映射，AWS WAF 模型（Web ACL、范围、优先级、操作、基于速率的规则、标签、两个覆盖开关、WCU 和传播），Shield Standard 和 Advanced、源站隐藏、日志信号，以及包含回滚触发条件的 Count 模式规则计划。
- [WAF、边缘与 API 安全](../../security/14-waf-edge-api-security.md)：WAF 与 NGFW、应用程序授权的区别，源站保护选项，规则排序和终止操作，请求正文和超限处理限制，客户端 IP 和基于速率的规则，日志字段和故障策略，以及使用金丝雀规则进行安全发布。

**本工作簿新增内容**：规则剖析、请求组件和文本转换、运算符和检测库、SecLang 语法和阶段、CRS 异常评分和偏执级别、CRS 规则排除项、AWS WAF 语句类型、作为组合工具的范围缩小语句和标签、托管规则组覆盖项和版本、WCU 预算、CRS 到 AWS WAF 的映射及其局限、误报调优方法，以及规则回归测试。

相关资料：AWS WAF 也可以保护的托管 Envoy 负载均衡器，见[适用于 Envoy 的 Elastic Load Balancing](../08-elb-for-envoy.md)；L3/L4 交换和服务器负载均衡内部机制，见[工作簿 10](./10-l3-l4-switching-load-balancing.md)。参考边缘路径（CloudFront、VPC 源站、**内部** ALB）见[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)；本章不会改变这一路径。

**准备情况**：需要一个文本编辑器和下方链接的文档。不需要 AWS 账户、WAF 引擎或测试服务器。如果你之后要构建其中任何内容，费用、清理工作以及测试计划的审批都由学习者自行负责；包含攻击字符串的回归测试只能在你拥有的隔离测试实例上运行。

## 1. 带着问题阅读

考试范围只用于决定阅读内容。数字和行为依据第一列中的官方页面。

| 阅读内容 | 对应的考试范围 | 用自己的话回答的问题 |
|---|---|---|
| [CRS：异常评分](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html)、[CRS：偏执级别](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html) | ANS-C01 领域 4，任务 4.1（常见威胁和缓解策略） | 为什么 CRS 检测规则即使带有 `block` 操作，也不会自行阻断请求？ |
| [CRS：误报与调优](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html) | 领域 4，任务 4.1 | 四种排除类型中，哪一种移除的保护最少？应该放在哪个文件中？ |
| [Coraza：SecLang 操作](https://coraza.io/docs/seclang/actions/)、[Coraza：转换](https://coraza.io/docs/seclang/transformations/)、[Coraza：执行流程](https://coraza.io/docs/seclang/execution-flow/) | 领域 4，任务 4.1 | 为什么 `t:` 转换的顺序会改变规则能够检测到的内容？ |
| [AWS WAF：文本转换](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html)、[SQL 注入攻击规则语句](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html)、[范围缩小语句](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html) | 领域 4，任务 4.1 | 对于不符合托管规则组的范围缩小条件的请求，范围缩小语句会如何处理？ |
| [AWS WAF：监控与调优](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html)、[带版本的托管规则组](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html) | 领域 4，任务 4.2（监控、日志记录、审计） | 哪种误报缓解方法可以让托管规则继续运行，并使其标签可供后续规则使用？ |

阅读后，任选一条你已经在运行的规则（任何引擎都可以），把第 2 节中的四项决策各用一行写出来。如果你说不出转换链，就无法说明规则会漏掉什么。

<a id="rule-anatomy"></a>

## 2. WAF 规则剖析

每条 WAF 规则，无论属于哪种产品，都会做出四项决策。将它们分别写下来，是发现绕过方式和误报最快的方法。

```mermaid
flowchart LR
    R["HTTP request"] --> C["1. Component<br/>where to look"]
    C --> T["2. Transformations<br/>how to normalise"]
    T --> O["3. Operator<br/>how to match"]
    O --> A["4. Action<br/>what to do, log, label"]
```

**1. 请求组件（检查哪里**）。规则检查请求的一部分：URI 路径、查询字符串或单个查询参数、某个命名标头或所有标头、Cookie、原始正文，或解析为 JSON 的正文（也可以是表单字段或 XML）。选择会同时决定覆盖范围和成本。SecLang 中针对 `ARGS`（所有参数）的规则，或 AWS WAF 中针对 `AllQueryArguments` 的规则，可以查看每个参数，但比针对单个命名参数的规则成本更高，也会产生更多误报。正文规则只能查看引擎转发的内容：AWS WAF 只会检查资源类型对应限制以内的正文（见 [security/14 第 4 节](../../security/14-waf-edge-api-security.md)）；只有引擎将正文解析为 JSON 时，JSON 字段才会存在（见第 3 节）。

**2. 转换（如何规范化**）。攻击者会对有效载荷进行编码，使字面模式无法匹配，而应用程序仍会对其解码。转换会在匹配前撤销这些编码：

| 用途 | SecLang（`t:`） | AWS WAF（`Type`） |
|---|---|---|
| 百分号解码 | `urlDecode`, `urlDecodeUni` | `URL_DECODE`, `URL_DECODE_UNI` |
| 大小写折叠 | `lowercase`, `uppercase` | `LOWERCASE`, `UPPERCASE` |
| HTML 实体（`&lt;`, `&#x3c;`） | `htmlEntityDecode` | `HTML_ENTITY_DECODE` |
| 将连续空白字符压缩为一个空格 | `compressWhitespace` | `COMPRESS_WHITE_SPACE` |
| 移除所有空白字符，或裁去首尾空白 | `removeWhitespace`, `trim`, `trimLeft`, `trimRight` | `REMOVE_WHITESPACE`, `TRIM`, `TRIM_LEFT`, `TRIM_RIGHT` |
| 空字节 | `removeNulls` | `REMOVE_NULLS` |
| Base64 | `base64Decode` | `BASE64_DECODE`, `BASE64_DECODE_EXT` |
| 命令行混淆 | `cmdLine` | `CMD_LINE`, `CMD_LINE_UNIX`, `CMD_LINE_WIN` |
| JavaScript 转义 | `jsDecode` | `JS_DECODE`, `JS_DECODE_EXT` |
| 注释序列（`/* */`, `--`, `#`） | `replaceComments`, `removeCommentsChar` | `REPLACE_COMMENTS`, `REMOVE_COMMENTS_CHAR` |
| 值的哈希 | `md5`, `sha1` | `MD5`, `SHA256` |
| 路径规范化（`/a/./b/../c`） | `normalizePath` | `NORMALIZE_PATH`, `NORMALIZE_PATH_WIN` |
| 不进行转换 | `t:none`（清除继承的转换） | `NONE` |

根据 [2026 年 7 月 29 日公告](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/)，AWS WAF 新增了十种文本转换，包括大写转换、Trim、移除空白字符和 SHA256，以及操作系统感知型命令行和 JavaScript 解码；与其他文本转换一样，每种转换都消耗 10 WCU。在 API 中，这些类型是 `UPPERCASE`、`TRIM`、`TRIM_LEFT`、`TRIM_RIGHT`、`REMOVE_WHITESPACE`、`REMOVE_COMMENTS_CHAR`、`SHA256`、`CMD_LINE_UNIX`、`CMD_LINE_WIN` 和 `JS_DECODE_EXT`（全部都在 [API 参考](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html)中列为有效的 `Type` 值；botocore 中 AWS SDK 的 `wafv2` 模型在 1.43.126 版本中包含这十种转换，而 1.42.97 版本中没有，与公告中的数量及所举名称相符）。这些变体不可互换：

- **命令行。**`CMD_LINE` 会一律删除 `\`、`"`、`'` 和 `^`。`CMD_LINE_UNIX` 会删除 `\`、`"` 和 `'`，但保留 `^`，并会裁去首尾空白。`CMD_LINE_WIN` 会删除 `"`、`'`、`^` 和反引号，将脱字符续行作为整体移除，并保留单个反斜杠，因此 `c:\windows\system32\cmd.exe` 会原样保留。应根据将要执行命令的 shell 选择相应类型。
- **JavaScript。**`JS_DECODE_EXT` 会解码 `\\`、`\/`、`\'` 和 `\"`，但保留无法识别的转义（如 `\d` 或 `\w`），因此不会改动 `\windows` 之类的 Windows 路径。
- **哈希**。Coraza 提供 `md5` 和 `sha1`，不提供 SHA-256。因此，比较哈希值的 SecLang 规则不能直接移植为 `SHA256`，反过来也一样。

**顺序很重要**。Coraza 会“按照规则中出现的顺序”应用转换，并警告说若以其他顺序执行，“就会让熟练的攻击者绕过检测”。AWS WAF 则按 `Priority` 值从低到高应用转换。以下两个例子说明了顺序为何重要：

- **双重编码**。单引号 `'` 编码一次是 `%27`，编码两次是 `%2527`（`%25` 本身就是百分号）。要计算路径上的每一次解码，**包括引擎自身的解码**。Coraza 对 `urlDecode` 的说明指出：“不应将其用于已经进行过 URL 解码的变量（例如请求参数），除非你有意再次执行 URL 解码！”因此在 SecLang 中，`ARGS` 到达时已经解码过一次，对它使用 `t:urlDecode` 就是第二次解码。如果应用程序的总解码次数多于 WAF（例如先由代理解码，再由框架解码），WAF 看到的是 `%27`，而应用程序看到的是 `'`，于是规则就会被绕过。解码次数多于应用程序则会造成相反的问题：包含字面值 `%25` 的合法数据会变成应用程序根本不会收到的内容，从而产生误报。解码次数应与应用程序一致。
- **分层编码。**`%26lt%3B` 是 HTML 实体 `&lt;` 的 URL 编码形式，而该实体代表 `<`。先进行 URL 解码，再进行 HTML 实体解码，规则就会看到 `<`。反过来处理时，实体解码器找不到实体；随后 URL 解码会得到 `&lt;`，查找 `<` 的规则就会漏掉。通用原则是：先按应用程序的处理顺序撤销外层编码，然后折叠大小写并处理空白，最后再匹配。

<a id="parser-differentials"></a>

**解析器差异和预解析转换**。解码并非唯一的不匹配来源。如果 WAF 和应用程序将同一查询字符串拆分为不同的参数，就存在*解析器差异*。AWS 将解析器差异攻击和 *HTTP 参数污染*（HPP）描述为攻击者通过编码或操纵查询字符串分隔符来绕过检查规则。AWS WAF 记录了两种不同于简单按 `&` 拆分的分隔符处理行为：会将重复键合并为数组的后端（AWS 举例列出 .NET、API Gateway 和 Express.js），以及会像处理 `&` 一样把 `;` 视为分隔符的服务（AWS 举例列出 API Gateway REST API）。

自[2026 年 7 月 29 日公告](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/)发布以来，`PreParseTextTransformations` 可以在 AWS WAF 将原始查询字符串解析为参数**之前**对其进行规范化。它只适用于 `SingleQueryArgument` 或 `AllQueryArguments`，每条语句最多可配置 10 项，每项增加 10 WCU，并且在标准 `TextTransformations` 之前运行。默认值 `NONE` 会将原始字符串原样传给解析器。选项如下：

| 预解析类型 | 效果 | 适用的后端行为 |
|---|---|---|
| `URL_DECODE`, `URL_DECODE_UNI` | 先解码 `%HH`（以及 `%uHHHH`），因此 `%26` 和 `%3D` 可能变成新的 `&` 和 `=` 边界 | 拆分前解码 |
| `COMBINE_DUPLICATE_QUERY_ARGS_BY_COMMA` | 在重复键首次出现的位置，将其值合并为一个以逗号分隔的值：`a=1&b=2&a=3` 会变成 `a=1,3&b=2` | 将重复项合并为数组 |
| `REPLACE_SEMICOLONS_WITH_AMPERSANDS` | 解析前将每个 `;` 替换为 `&` | 将 `;` 视为分隔符 |

解码次数讨论中的规则在此同样适用：应匹配后端的行为，而非最坏情况。根据以上说明推理，如果后端先拆分、再解码，那么在它前面进行预解析 `URL_DECODE` 会让 WAF 看到应用程序看不到的边界，从而制造解析差异，而不是消除差异。对于 JSON 正文，AWS WAF 会先解析 JSON 并提取要检查的元素，再对其应用你配置的转换。

**3. 运算符（如何匹配**）。从成本较低、精度较高到更通用的方式排列：

| 运算符类别 | SecLang | AWS WAF | 典型用途 |
|---|---|---|---|
| 精确匹配、前缀、后缀 | `@streq`, `@beginsWith`, `@endsWith` | 使用 `EXACTLY`、`STARTS_WITH`、`ENDS_WITH` 的 `ByteMatchStatement` | 路径、方法、标头值 |
| 子字符串或单词 | `@contains` | 使用 `CONTAINS`、`CONTAINS_WORD` 的 `ByteMatchStatement` | 已知字符串 |
| 多个字面字符串 | `@pm`（Aho-Corasick，不区分大小写） | `RegexPatternSetReferenceStatement` 或多个字节匹配 | 关键词列表 |
| 正则表达式 | `@rx`（Coraza 使用 RE2 语法） | `RegexMatchStatement`、`RegexPatternSetReferenceStatement`（libpcre 语法，但有例外） | 结构化模式 |
| 攻击检测库 | `@detectSQLi`, `@detectXSS`（libinjection） | `SqliMatchStatement`（敏感度为 `LOW` 或 `HIGH`）、`XssMatchStatement` | 正则表达式难以准确描述的注入类别 |
| 大小、地址、地理位置 | `@gt`, `@ipMatch` | `SizeConstraintStatement`、`IPSetReferenceStatement`、`GeoMatchStatement` | 限制和来源 |

正则表达式方言有所不同：适用于 Coraza 上 CRS 规则的模式（RE2）不一定也适用于 AWS WAF（libpcre，但有文档说明的例外），反过来也一样。应在实际运行规则的引擎中测试模式。

**libinjection** 是一个库，它会将输入标记化为 SQL 或 HTML，并判断标记序列是否看起来像注入；Coraza 说明 `@detectSQLi` 和 `@detectXSS` 使用该库，CRS 规则 942100 也调用 `@detectSQLi`。AWS 文档说明了其 SQL 注入和 XSS 语句会检测什么，但没有说明使用哪种引擎，因此“**AWS 使用 libinjection**”这一点应视为未知。

**4. 操作（采取什么操作、记录什么、添加什么标签**）。操作决定评估是结束（阻断、拒绝、允许）还是继续（通过、计数），会记录哪些内容，以及规则会留下哪些元数据供后续规则使用（CRS 异常评分变量、AWS WAF 标签）。组合是关键：一条**仅评分或添加标签**的规则可以与其他规则组合，形成任何单条规则都无法安全作出的决策。AWS 操作语义见[工作簿 09 第 5 节](./09-edge-security-waf-ddos.md)；排序中的易错之处见[security/14 第 3 节](../../security/14-waf-edge-api-security.md)。

<a id="seclang"></a>

## 3. ModSecurity 与 Coraza SecLang

ModSecurity（v2，以及作为库 libModSecurity 的 v3）和 Coraza 读取相同的规则语言 SecLang。CRS 将 ModSecurity v2 记为参考实现，指出 ModSecurity v3 的 CRS 单元测试失败率为 2% 到 4%，并称 Coraza 通过了完整的 CRS v4 测试套件。ModSecurity wiki 中的参考手册已被项目标记为弃用；本节在两者内容一致的地方引用 Coraza 文档。

**语法：**`SecRule VARIABLES OPERATOR [ACTIONS]`。变量是请求组件（`ARGS`、`ARGS_NAMES`、`REQUEST_HEADERS:User-Agent`、`REQUEST_COOKIES`、不含查询字符串的路径 `REQUEST_FILENAME`、包含查询字符串的 `REQUEST_URI`）。如果没有给出运算符，则默认使用 `@rx`。

**阶段**。每条规则都在五个阶段之一运行：

| 阶段 | 名称 | 可用数据 | 规则能否在此阻断？ |
|---|---|---|---|
| 1 | 请求标头 | 连接数据、URI 和查询参数、请求标头 | 可以 |
| 2 | 请求正文 | 表单字段、多部分内容、JSON 和 XML 参数、原始正文 | 可以 |
| 3 | 响应标头 | 响应状态和标头 | 可以（请求已经到达后端） |
| 4 | 响应正文 | 响应正文 | 可以（后端已经处理了请求） |
| 5 | 日志记录 | 所有内容 | **不可以**：Coraza 将其称为非中断阶段；它可能在响应发送后运行 |

检查 JSON 字段的规则必须在阶段 2 运行，因为阶段 1 不会解析正文。

**阅读 CRS 时需要了解的操作：**

| 操作 | 含义 |
|---|---|
| `id:N` | 必填，必须是数字且唯一。`1` 到 `99,999` 保留给本地使用；`900,000` 到 `999,999` 保留给 OWASP CRS |
| `phase:N` | 五个阶段之一；若未指定，Coraza 默认使用阶段 2 |
| `t:none,t:...` | `t:none` 移除继承的转换；其余转换按顺序运行 |
| `severity:'CRITICAL'` | 文本值范围从 `EMERGENCY` (0) 到 `DEBUG` (7)；CRS 使用 `CRITICAL`、`ERROR`、`WARNING`、`NOTICE` |
| `deny` | 停止规则处理并拦截事务（Coraza 默认返回 403，除非设置了 `status`） |
| `block` | 占位符：执行先前 `SecDefaultAction` 定义的中断操作 |
| `pass` | 即使匹配，也继续处理下一条规则 |
| `chain` | 下一条规则也必须匹配（逻辑 AND）；`id` 和中断操作只放在链的起始规则上 |
| `setvar` | 创建或更新变量，例如增加异常评分 |
| `ctl` | 仅为当前事务更改引擎配置，例如移除规则或检查目标 |
| `capture`, `msg`, `tag`, `log`, `nolog` | 捕获正则表达式组、消息、类别标签、记录日志 |

**`block` 和 `deny` 的区别是理解 CRS 的关键。CRS** 检测规则使用 `block`。CRS 的 `crs-setup.conf.example` 设置 `SecDefaultAction "phase:2,log,auditlog,pass"`（其他阶段也相同），因此检测规则中的 `block` 意味着“记录日志并放行”。只有阻断评估规则使用 `deny`（见第 4 节）。

**两条简短规则**。第一条规则来自 ModSecurity 的 `modsecurity.conf-recommended`，用于告知引擎解析 JSON 正文。Coraza 说明 JSON 和 XML 正文处理器“从不隐式使用”，因此如果没有这样的规则，JSON 字段就不会成为参数：

```apache
SecRule REQUEST_HEADERS:Content-Type "^application/json" \
     "id:'200001',phase:1,t:none,t:lowercase,pass,nolog,ctl:requestBodyProcessor=JSON"
```

CRS 本身（`REQUEST-901-INITIALIZATION.conf` 中的规则 901360 和 901370）会为 `application/x-amz-json-1.0` 和 `1.1` 以及 `+json` 媒体类型启用 JSON 处理器，但不会为普通的 `application/json` 启用；普通 JSON 依赖上述引擎配置。使用 JSON 处理器时，根据其正文处理器源代码，Coraza 会将每个值命名为 `json.` 加上以点连接的键路径（`{"filters":{"category":"books"}}` 会变为 `ARGS:json.filters.category`）。**务必从你自己的引擎日志中复制变量名**，不要想当然。

第二条是专为本工作簿编写的本地规则（ID 属于本地范围），展示阶段、链，以及放在链起始规则上的中断操作：

```apache
SecRule REQUEST_METHOD "@streq POST" \
    "id:10020,phase:1,deny,log,msg:'POST to retired API version',severity:'NOTICE',chain"
    SecRule REQUEST_FILENAME "@beginsWith /api/v1/" "t:none"
```

只有两个条件都匹配时才会拒绝请求：方法是 `POST`，**并且**路径以 `/api/v1/` 开头。由于使用了 `deny`，它会立即阻断，不参与 CRS 异常评分；这是策略规则的有意选择，而不是攻击检测规则。

**引擎模式。**`SecRuleEngine On` 会处理规则，`Off` 不会处理，`DetectionOnly` 会处理规则，但绝不执行中断操作。对于整个规则集而言，`DetectionOnly` 相当于 AWS WAF 的 Count。

<a id="crs-anomaly-scoring"></a>

## 4. OWASP CRS v4：异常评分与偏执级别

**异常评分**。CRS 检测规则不会阻断。每条匹配的规则都会通过 `setvar` 为每个事务的评分增加分值，另有一条独立评估规则会将总分与阈值比较：

1. 运行所有请求规则（阶段 1 和 2），每条规则都会增加入站评分。
2. `REQUEST-949-BLOCKING-EVALUATION.conf` 将入站评分与 `tx.inbound_anomaly_score_threshold` 比较。规则 949110（阶段 2）会在评分大于或等于阈值时使用 `deny`。
3. 运行所有响应规则（阶段 3 和 4）。
4. `RESPONSE-959-BLOCKING-EVALUATION.conf` 将出站评分与 `tx.outbound_anomaly_score_threshold` 比较。出站阻断意味着响应不会返回，但后端已经处理了请求。

| 默认值 | 数值 | 来源 |
|---|---|---|
| 入站阈值 | 5 | `crs-setup.conf.example` 中的规则 900110、CRS 异常评分页面 |
| 出站阈值 | 4 | 同上 |
| `CRITICAL` 增加 | 5（`tx.critical_anomaly_score`） | CRS 异常评分页面 |
| `ERROR` 增加 | 4（`tx.error_anomaly_score`） | 同上 |
| `WARNING` 增加 | 3（`tx.warning_anomaly_score`） | 同上 |
| `NOTICE` 增加 | 2（`tx.notice_anomaly_score`） | 同上 |

按默认值计算：一次 `CRITICAL` 匹配（5 分）达到 5 分，会被拒绝。一次 `WARNING` 匹配（3 分）单独不足以阻断。两次 `WARNING` 匹配（3 + 3 = 6）会被拒绝，`WARNING` 加 `NOTICE`（3 + 2 = 5）也会被拒绝。这正是评分的意义：多个较弱信号可以一起触发阻断，而单独出现时都可以容忍。可选的提前阻断设置（规则 900120 中的 `tx.early_blocking`）会在阶段 1 和阶段 3 后增加一次决策。

CRS 将较旧的“传统”模式（每条规则通过把 `SecDefaultAction` 改为 deny 来自行阻断）描述为已弃用：“从 3.0 版本起，异常评分就是默认检测模式。不建议使用传统检测模式。”

以下是 `v4.31.0` 发布标签中的规则 942100：

| 部分 | 值 |
|---|---|
| 变量 | `REQUEST_COOKIES`, `REQUEST_COOKIES_NAMES`, `REQUEST_HEADERS:User-Agent`, `REQUEST_HEADERS:Referer`, `ARGS_NAMES`, `ARGS`, `XML:/*`, `XML://@*` |
| 运算符 | `@detectSQLi`（libinjection） |
| 转换 | `t:none,t:utf8toUnicode,t:urlDecodeUni,t:removeNulls` |
| 操作 | `phase:2`、`block`、`capture`、`multiMatch`、`severity:'CRITICAL'`、标签 `paranoia-level/1` |
| 评分 | `setvar:'tx.inbound_anomaly_score_pl1=+%{tx.critical_anomaly_score}'` |

因此，在偏执级别 1 中，单次规则 942100 匹配就会增加 5 分，单独达到默认阈值：实际效果上，942100 就像立即阻断，这也是它经常造成误报的原因。

<a id="paranoia-levels"></a>

**偏执级别**。每条检测规则都属于四个级别之一：

| 级别 | CRS 描述 |
|---|---|
| PL1 | “基础安全性，只需最少程度地调优以消除误报”（默认值） |
| PL2 | “涉及真实用户数据时足够适用的规则” |
| PL3 | “网上银行级别的安全性，但误报很多” |
| PL4 | 强度足以保护“核心资产”的规则 |

v4 的 `crs-setup.conf.example` 使用两个变量。`tx.blocking_paranoia_level`（规则 900000）设置哪些级别会计入阈值。`tx.detection_paranoia_level`（规则 900001）设置运行哪些级别；它默认与阻断级别相同，且“不得低于”阻断级别。CRS 偏执级别页面将第二个概念称为**执行偏执级别**：高于阻断级别的规则会被执行并记录日志，“但绝不会计入异常评分阈值”。评分按级别分别保存：请求使用 `tx.inbound_anomaly_score_pl1` 到 `tx.inbound_anomaly_score_pl4`，响应使用 `tx.outbound_anomaly_score_pl1` 到 `tx.outbound_anomaly_score_pl4`。规则 949052 到 949063 会将不高于阻断级别的各级评分相加到 `tx.blocking_inbound_anomaly_score`，规则 949110 再将总分与入站阈值比较。CRS 异常评分页面的示例仍使用 v3 名称 `tx.anomaly_score_pl1`；v4 规则文件使用上述名称。

**为什么要先调优 PL1**。每个级别都会增加规则和误报。如果 PL1 还未清理干净就提高级别，你就无法判断各项排除对应哪个级别。文档建议按以下路径操作：

1. 使用 PL1 进行阻断，并通过排除项清理其误报（见第 5 节）。
2. 将检测级别设为比阻断级别高一级。新规则会记录日志，但不计入评分。
3. 根据这些日志，为新级别的误报编写排除项。
4. 提高阻断级别。

CRS 称另一种做法（提高阈值以容忍误报）“违反直觉，也是不良实践”。它警告说，阈值高于默认值会让“大量攻击”通过。它接受一种例外：在调优初期**暂时**将阈值设得很高（文档提到最高可达 10000），随后逐步降低。

**规则 ID 范围和文件布局**。CRS 保留 ID 900,000 到 999,999。每个文件有自己的一组 1,000 个 ID，文件编号包含在 ID 中：`REQUEST-942-...` 存放 `942xxx` 规则。调优人员最常查看的文件如下：

| 文件 | 内容 |
|---|---|
| `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf.example` | 你的运行时排除项（见第 5 节） |
| `REQUEST-901-INITIALIZATION.conf` | 默认值、正文处理器选择 |
| `REQUEST-911` 到 `REQUEST-922` | 方法约束、扫描器检测、协议约束和攻击、多部分内容 |
| `REQUEST-930` 到 `REQUEST-934` | LFI、RFI、RCE、PHP、通用规则 |
| `REQUEST-941-APPLICATION-ATTACK-XSS.conf` | XSS |
| `REQUEST-942-APPLICATION-ATTACK-SQLI.conf` | SQL 注入 |
| `REQUEST-943`, `REQUEST-944` | 会话固定、Java |
| `REQUEST-949-BLOCKING-EVALUATION.conf` | 入站决策 |
| `RESPONSE-950` 到 `RESPONSE-956` | 数据泄露 |
| `RESPONSE-959-BLOCKING-EVALUATION.conf` | 出站决策 |
| `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf.example` | 你的配置时排除项（见第 5 节） |

<a id="crs-exclusions"></a>

## 5. CRS 规则排除项：尽量少移除保护

规则排除项会指示 CRS 在指定上下文中不运行某条规则，或不让该规则检查某个变量。CRS 记录了四种类型：

| | 整条规则（或标签） | 规则（或标签）中的一个变量 |
|---|---|---|
| **配置时**（适用于每个请求） | `SecRuleRemoveById`, `SecRuleRemoveByTag` | `SecRuleUpdateTargetById`, `SecRuleUpdateTargetByTag` |
| **运行时**（通过 `ctl`，由 `SecRule` 按请求决定） | `ctl:ruleRemoveById`, `ctl:ruleRemoveByTag` | `ctl:ruleRemoveTargetById`, `ctl:ruleRemoveTargetByTag` |

**放置位置不能随意**。运行时排除项必须在受影响的规则**之前**运行，因此要放在 `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf` 中。配置时排除项必须在规则定义**之后**，因此要放在 `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf` 中。Coraza 指出，`SecRuleRemoveById` 必须写在加载规则的 `Include` 之后。

**最精确的排除项**是右下角的单元格，再加上条件：只针对**一个路径**（如果可以，也限定为一个方法），从**一条规则**中移除**一个变量**。CRS 文档自身的运行时示例就是这种形式：

```apache
SecRule REQUEST_URI "@beginsWith /dynamic/new_post" \
    "id:1020,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=941150;ARGS:text_input"
```

这表示对于 URI 以 `/dynamic/new_post` 开头的请求，规则 941150 不检查 `ARGS:text_input`。规则 941150 仍会检查所有其他变量；对于其他路径，它仍会检查 `text_input`。排除规则在阶段 1 运行，早于规则 941150 的阶段 2；它使用的是本地范围内的 ID。

以下按范围从最广（应避免）到最窄（优先选择）排列：

| 更改 | 会失去哪些保护 |
|---|---|
| `SecRuleEngine DetectionOnly` 或永久提高阈值 | 对所有请求禁用所有规则的阻断 |
| `SecRuleRemoveByTag "attack-sqli"` | 在所有位置禁用所有 SQLi 规则 |
| `SecRuleRemoveById 942100` | 在所有位置禁用一条规则 |
| 针对一个路径使用 `ctl:ruleRemoveById=942100` | 在一个路径上禁用一条规则，但该规则的所有变量都不再受检查 |
| `SecRuleUpdateTargetById 942100 "!ARGS:json.query"` | 在所有路径上将一个变量从一条规则中移除 |
| 针对一个路径使用 `ctl:ruleRemoveTargetById=942100;ARGS:json.query` | 在一个路径上将一个变量从一条规则中移除 |

CRS 和 Coraza 文档中的注意事项：

- 目标排除项只适用于链中的第一条规则。
- CRS 文档指出，`ctl` 不支持正则表达式。Coraza 的 `ctl` 文档确实展示了一个正则目标：`ARGS:/^json\.\d+\.jobdescription$/`。应将正则目标视为引擎特有的功能，并优先使用精确变量名。
- 按路径设置的排除项会与 WAF 看到的路径比较，因此应像处理其他内容一样先对路径进行规范化。`REQUEST_FILENAME` 不包含查询字符串，`REQUEST_URI` 则包含。
- 每个排除项都应记录规则、变量、路径、原因、负责人和到期时间。[security/14 第 3 节](../../security/14-waf-edge-api-security.md)对 AWS WAF 例外项也提出了相同建议。

**插件**。CRS v4 以插件系统取代了 v3 中的应用程序排除包。规则排除插件会针对已知应用程序禁用或调整规则。插件按以下顺序在核心规则周围加载：`crs-setup.conf`、`plugins/*-config.conf`、`plugins/*-before.conf`、`rules/*.conf`，然后是 `plugins/*-after.conf`。插件注册表位于 [coreruleset/plugin-registry](https://github.com/coreruleset/plugin-registry)。插件仍然是别人编写的排除项，因此加载前应审查它会移除什么。

<a id="aws-waf-statements"></a>

## 6. AWS WAF 语句、组件和容量

工作簿 09 介绍了 AWS WAF 模型。本节介绍规则语句的构建模块。

**语句类型**（API 名称；“可嵌套”表示可用于 And/Or/Not 中以及范围缩小语句中）：

| 语句 | 匹配内容 | 可嵌套 | 基础 WCU |
|---|---|---|---|
| `ByteMatchStatement`（控制台：字符串匹配） | 组件中的字符串，可使用 `EXACTLY`、`STARTS_WITH`、`ENDS_WITH`、`CONTAINS`、`CONTAINS_WORD` | 是 | 精确、前缀或后缀匹配为 2；包含匹配或整词包含匹配为 10 |
| `RegexMatchStatement` | 一个正则表达式 | 是 | 见指南 |
| `RegexPatternSetReferenceStatement` | 单独管理的正则表达式模式集中任意一种模式 | 是 | 25 |
| `SqliMatchStatement` | SQL 注入；`SensitivityLevel` 为 `LOW`（默认）或 `HIGH` | 是 | `LOW` 为 20，`HIGH` 为 30 |
| `XssMatchStatement` | 跨站脚本攻击 | 是 | 40 |
| `SizeConstraintStatement` | 与数值比较的组件大小 | 是 | 见指南 |
| `GeoMatchStatement` | 国家/地区代码；还会为检查的每个请求添加其所在国家/地区的标签 | 是 | 见指南 |
| `IPSetReferenceStatement` | IP 集中的来源地址 | 是 | 见指南 |
| `LabelMatchStatement` | 由较早规则添加的标签（`Scope: LABEL`）或命名空间（`Scope: NAMESPACE`） | 是 | 1 |
| `AndStatement`, `OrStatement`, `NotStatement` | 逻辑组合 | 是 | 取决于嵌套语句 |
| `RateBasedStatement` | 每个聚合实例的请求速率（见[工作簿 09](./09-edge-security-waf-ddos.md)） | 否 | 见指南 |
| `ManagedRuleGroupStatement`, `RuleGroupReferenceStatement` | 一个规则组 | 否：只能位于 Web ACL 规则的顶层 | 规则组的固定容量 |

**上述匹配语句的 WCU 附加项**：对于**所有查询参数**增加 10 WCU；对于 **JSON 正文**，基础成本**翻倍**；每项**文本转换**和预解析转换各增加 10 WCU。范围缩小语句的成本等于其中语句的 WCU，不另加其他费用。

**`FieldToMatch`** 每条语句恰好指定一个组件：`UriPath`、`QueryString`、`SingleQueryArgument`、`AllQueryArguments`、`Method`、`SingleHeader`、`Headers`、`Cookies`、`HeaderOrder`、`Body`、`JsonBody`、`JA3Fingerprint`、`JA4Fingerprint` 等。若要检查两个组件，就编写两条语句并将它们组合起来。检查所有标头（`Headers`）或所有 Cookie（`Cookies`）时，只会转发前 8 KB 和前 200 项。`SingleHeader` 语句会检查指定单个标头的完整内容。正文只会转发资源类型对应检查限额以内的内容；[security/14 第 4 节](../../security/14-waf-edge-api-security.md)列出了这些限额和超限处理方式。

**`JsonBody`** 是实现字段级规则的组件：

| 字段 | 值 | 含义 |
|---|---|---|
| `MatchPattern` | `All: {}` 或 `IncludedPaths: ["/a/b", ...]`（JSON Pointer） | 要检查哪些元素。**没有排除路径选项**：你必须列出要包含的路径。 |
| `MatchScope` | `ALL`, `KEY`, `VALUE` | 检查键、值或两者 |
| `InvalidFallbackBehavior` | `EVALUATE_AS_STRING`, `MATCH`, `NO_MATCH` | 解析失败时如何处理。如果不设置，AWS WAF 只会评估到首次解析失败的位置。 |
| `OversizeHandling` | `CONTINUE`（默认）、`MATCH`、`NO_MATCH` | 正文超过检查限额时如何处理 |

**文本转换**是由 `{ "Priority": n, "Type": "..." }` 对象组成的列表。AWS WAF 按优先级从低到高运行这些转换。各优先级必须互不相同，但不必连续。

**SQL 注入检测的敏感度**。默认值是 `LOW`。开发人员指南称 `HIGH` 是推荐设置，因为它能检测更多攻击，同时也会产生更多误报。API 参考建议：对于已有其他 SQL 注入保护措施或对误报容忍度较低的资源，使用 `LOW`。AWS 托管 SQL 数据库规则组在其 `SQLi_*` 规则中以 `LOW` 使用内置语句。

**WCU 预算示例**。Web ACL 最多可使用 5,000 WCU，基础价格包含 1,500 WCU（见[工作簿 09 第 5 节](./09-edge-security-waf-ddos.md)，该节还链接了 2027 年 2 月公布的价格调整）。根据文档中的成本：

| 项目 | WCU | 数值来源 |
|---|---|---|
| `AWSManagedRulesCommonRuleSet` | 700 | 托管规则组容量 |
| `AWSManagedRulesSQLiRuleSet` | 200 | 托管规则组容量 |
| `AWSManagedRulesKnownBadInputsRuleSet` | 200 | 托管规则组容量 |
| 一个针对 `JsonBody` 的 `SqliMatchStatement`，敏感度为 `LOW`，使用 `URL_DECODE` 和 `HTML_ENTITY_DECODE` | 20 × 2 + 2 × 10 = 60 | 语句基础成本、JSON 双倍成本、转换 |
| 一个 `LabelMatchStatement` | 1 | 语句成本 |
| 字节匹配和基于速率的规则之前的小计 | 1,161 | 总和 |

实际总成本可能**低于**上述合计，因为 AWS WAF 可能只对共享转换计费一次。文档没有说明 `NONE` 转换是否会增加 10 WCU。部署前，将规则列表提交给 `CheckCapacity`。只有该 API 返回的数值值得信赖。

<a id="managed-rule-groups"></a>

## 7. 托管规则组：覆盖项、范围缩小、标签和版本

托管规则是黑盒：你能看到规则名称、说明和标签，但看不到其模式。你可以通过四种开关调优，每种开关移除的保护范围各不相同：

| 开关 | 功能 | 保留的保护 |
|---|---|---|
| **规则操作覆盖项**（`RuleActionOverrides`，按规则设置） | 将该规则的匹配结果按覆盖操作处理，通常为 `Count`；规则组中的其余规则继续评估 | 保留所有其他规则；被覆盖的规则仍会为请求添加**标签** |
| 规则组上的**范围缩小语句** | 不匹配范围缩小条件的请求，会被视为不匹配**整个规则组** | 对被排除的请求，不保留该规则组的任何保护 |
| 规则组之后的**标签匹配规则** | 由你自己的规则读取被覆盖规则添加的标签并作出决策，例如：除存在误报的路径外，其余情况都阻断 | 保留除你明确排除的组合之外的所有保护 |
| **版本**固定 | 一直使用固定版本，直到你更改或版本过期 | 保留该版本包含的规则 |

API 参考和开发人员指南中的注意事项：

- **覆盖项中的规则名称区分大小写**；对于托管规则组，如果覆盖项使用了无效规则名，AWS WAF 会**静默忽略**它。拼写错误会使规则继续阻断，而且不会报告错误。应从规则组文档或 `DescribeManagedRuleGroup` 中复制名称，并在日志中确认覆盖状态（`overriddenAction`）。
- 引用规则组的规则中的 `OverrideAction` 通常应设为 `None`。如[工作簿 09](./09-edge-security-waf-ddos.md)所述，将其设为 `Count` 不会改变规则组内部规则的评估方式。
- 范围缩小语句只负责选择请求，无法改变规则组检查请求的方式；它自己的文本转换也不会传递给规则组。
- 标签匹配语句只能看到同一 Web ACL 中**较早**评估的规则所添加的标签。标签不会在本次评估之外持久保存，但会出现在日志和标签指标中；规则也可以通过动态标签插值将标签值复制到发往源站的标头中（见下文）。每个 AWS Managed Rules 组都会添加标签。例如，SQL 数据库规则组会为 `SQLi_BODY` 添加 `awswaf:managed:aws:sql-database:SQLi_Body`。
- **版本**。如果未指定版本，就会使用供应商的默认版本；AWS 会在将 AWS Managed Rules 默认版本切换到其他固定版本之前发送 SNS 通知。固定版本（例如 `Version_8.0`）会一直使用，直到你更改它或该版本过期。`ListAvailableManagedRuleGroupVersions` 会列出可用版本和当前默认版本。AWS Managed Rules 版本过期后会自动切换到默认版本；如果 Web ACL 仍在使用已过期版本，AWS WAF 会阻止对其进行其他更新。需要在生产环境部署前测试规则变更时，应固定一个版本，并跟踪版本到期指标、订阅通知。自 2026 年 11 月 17 日起，Bot Control 规则组（且仅此规则组）还提供 `LATEST`，AWS 每发布一个新的固定版本，该选项就会切换到该版本，且不提前通知，也没有候选版本阶段。相比之下，默认版本在切换前至少一周会收到 SNS 通知。`LATEST` 以牺牲本工作簿“先测试、再投入生产”的控制方式来换取更快的检测，因此要记录哪些规则组可能自动浮动（见[工作簿 09 第 5 节](./09-edge-security-waf-ddos.md)）。

以下示例展示了 SQL 数据库托管规则组，其中一条规则被覆盖为 Count，并固定了版本。它是**Web ACL 中的一条规则**，不是完整的 Web ACL；版本字符串是占位符，需要从 `ListAvailableManagedRuleGroupVersions` 中查找后替换：

```json
{
  "Name": "aws-sqli",
  "Priority": 20,
  "Statement": {
    "ManagedRuleGroupStatement": {
      "VendorName": "AWS",
      "Name": "AWSManagedRulesSQLiRuleSet",
      "Version": "<static version from ListAvailableManagedRuleGroupVersions>",
      "RuleActionOverrides": [
        { "Name": "SQLi_BODY", "ActionToUse": { "Count": {} } }
      ]
    }
  },
  "OverrideAction": { "None": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "aws-sqli" }
}
```

**将标签用作组合工具**。只添加标签的 Count 规则之后，再接一条使用 And、Or 和 Not 匹配标签组合的规则，这是 AWS WAF 根据多个信号构建决策的方式。AWS 针对误报记录了这种模式：将有问题的规则在规则组内保留为 Count，并在规则组之后保留标签匹配规则。你自己的规则可通过 `RuleLabels` 添加标签（每条规则最多 5 个命名空间；不允许使用 `aws` 和 `managed` 等保留字）。

<a id="label-interpolation"></a>

**转发标签：动态标签插值**。根据[2026 年 5 月 11 日公告](https://aws.amazon.com/about-aws/whats-new/2026/05/aws-waf-dynamic-label-interpolation/)，自定义请求标头、自定义响应标头和自定义响应正文可以接受 `${namespace:}` 占位符；AWS WAF 会在评估时根据请求上的标签解析这些占位符。不需要新增 API 字段，也不增加额外费用。开发人员指南说明的解析规则如下：

- **结尾的冒号**很重要：它表示获取命名空间中的所有标签。一个标签会解析为其最后一段（`${awswaf:managed:aws:bot-control:bot:category:}` 会得到 `scraping`）；多个标签会解析为以逗号分隔的列表；没有标签则解析为空字符串。
- 来自你自己规则的标签必须写成**完全限定形式**（`${awswaf:<account id>:webacl:<web ACL name>:app:tier:}`），但标签匹配语句可以接受简写形式。
- 每个字符串值最多可包含 **10 个占位符**；超出的占位符会以字面文本形式保留在输出中。
- **合成标签**会从请求本身解析：`${awswaf:request_id:}`、`${awswaf:ip:}`、`${awswaf:ja3:}` 和 `${awswaf:ja4:}`。显示请求 ID 的阻断页面能让报告误报的用户提供便于引用的信息。

这是 AWS WAF 最接近将 CRS 风格的信号集传递给应用程序的方式：WAF 在 Count 模式下添加标签，应用程序组合这些信号并作出决策，例如要求 MFA。以下片段专为本工作簿编写，是一条**Web ACL 中的规则**，放在上方 JSON 中 SQL 数据库规则组之后：

```json
{
  "Name": "forward-sqli-labels",
  "Priority": 23,
  "Statement": {
    "LabelMatchStatement": { "Scope": "NAMESPACE", "Key": "awswaf:managed:aws:sql-database:" }
  },
  "Action": {
    "Count": {
      "CustomRequestHandling": {
        "InsertHeaders": [
          { "Name": "sqli-labels", "Value": "${awswaf:managed:aws:sql-database:}" },
          { "Name": "request-id", "Value": "${awswaf:request_id:}" }
        ]
      }
    }
  },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "forward-sqli-labels" }
}
```

源站会收到 `x-amzn-waf-sqli-labels`（第 11 节请求对应的值是 `SQLi_Body`）和 `x-amzn-waf-request-id`，因为 AWS WAF 会为每个插入的请求标头添加 `x-amzn-waf-` 前缀。注意两点：

- **伪造**。只有在规则插入同名标头时，AWS WAF 才会覆盖该标头。对于没有被任何规则修饰的请求，客户端可以自行发送 `x-amzn-waf-*` 标头。AWS 文档说明可使用字符串匹配规则阻断标头名称已以 `x-amzn-waf-` 开头的请求（在 `Headers` 上使用 `MatchScope: KEY` 和 `STARTS_WITH`）；将此规则放在最前面，并让应用程序只在经过 WAF 的路径上信任这些标头。在参考设计中，这就是唯一的路径（见[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)）。
- **使用哪种操作**。自定义请求标头只能来自 Count 或 Allow 等非阻断操作；对于被阻断的请求，应通过自定义响应正文或响应标头返回这些值。

<a id="crs-aws-mapping"></a>

## 8. 将 CRS 概念映射到 AWS WAF，以及映射失效之处

| CRS 或 SecLang 概念 | 最接近的 AWS WAF 构造 | 保真度 |
|---|---|---|
| 变量（`ARGS`、`REQUEST_HEADERS`、`REQUEST_COOKIES`、JSON `ARGS`） | `FieldToMatch`（`AllQueryArguments`、`Headers`、`Cookies`、`JsonBody` 等） | 较接近，但每条语句只能指定一个组件，而且受第 6 节中的转发限制影响 |
| `t:` 转换链 | 按 `Priority` 设置的 `TextTransformations` | 较接近；各转换的名称和具体行为有所不同 |
| `@rx`、`@pm` | `RegexMatchStatement`、`RegexPatternSetReferenceStatement`、`ByteMatchStatement` | 意图较接近；正则表达式方言不同（Coraza 使用 RE2，AWS WAF 使用带例外的 libpcre） |
| `@detectSQLi`、`@detectXSS`（libinjection） | `SqliMatchStatement`（`LOW`/`HIGH`）、`XssMatchStatement` | **近似**：AWS 未说明其检测引擎，因此同一字符串可能得到不同结果 |
| `chain` | `AndStatement` | 较接近 |
| `deny` / `pass` | `Block` / `Count` | 较接近；注意，AWS 的 `Allow` 也会**终止**评估，因此提前出现的 Allow 会跳过所有后续规则 |
| 异常评分和阈值 | 没有等效项。使用 Count 和标签，然后用 And/Or/Not 配合 `LabelMatchStatement` | **近似**：标签支持布尔组合（“标签 A 且标签 B”），但不能进行带阈值的求和。“五个信号中有两个较弱信号”必须写成多个明确的组合。 |
| 偏执级别 | 由你选择托管规则组和 `SensitivityLevel` | **没有等效项**：没有可用于增删规则的级别开关 |
| `SecRuleRemoveById` | 将 `RuleActionOverrides` 设为 Count | 较接近，而且更利于观察：规则仍会添加标签 |
| `ctl:ruleRemoveTargetById`（一个变量、一个路径） | 托管规则没有直接等效项。将规则覆盖为 Count，添加一条排除该路径的标签规则，并使用 `JsonBody` 的 `IncludedPaths` 为其他字段恢复检查覆盖 | **较粗略**：排除范围按规则和路径设置，而且必须手动重建字段级覆盖（见第 11 节） |
| `SecRuleEngine DetectionOnly` | 对每条规则设置 Count 覆盖项，或为自有规则使用 Count 操作 | 较接近 |
| CRS 发布版本 | 托管规则组 `Version` | 较接近 |
| 参数分隔符（`SecArgumentSeparator`；ModSecurity 的 `modsecurity.conf-recommended` 将 `application/x-www-form-urlencoded` 的分隔符设为 `&`） | 预解析 `REPLACE_SEMICOLONS_WITH_AMPERSANDS`（见第 2 节） | **无法移植到 Coraza**：Coraza 的指令页面将 `SecArgumentSeparator` 列在会解析并丢弃的 ModSecurity 指令中 |
| 将评分或信号传给后端 | 通过动态标签插值将标签写入 `x-amzn-waf-` 请求标头（见第 7 节） | 近似：传递的是标签值，而非数值评分 |
| go-ftw 回归测试 | 在云模式下运行 go-ftw（只能检查 HTTP 状态），针对隔离的测试 Web ACL | 近似：结果中没有规则 ID，只有状态码 |

实际影响是：在 CRS 中一行就能完成的排除项，在 AWS WAF 中可能需要三条规则，而且每条规则都会消耗 WCU 并需要测试。

<a id="tuning-method"></a>

## 9. 误报调优方法

[工作簿 09 第 10 节](./09-edge-security-waf-ddos.md)已经介绍了包含预期匹配项和回滚触发条件的 Count 模式发布计划。本节介绍其中间步骤：如何根据匹配结果编写排除项。

1. **先建立不阻断的基线**。在 CRS 中使用 `SecRuleEngine DetectionOnly`，或使用文档说明的临时高阈值。在 AWS WAF 中，将托管规则覆盖为 Count。运行足够长的时间，以覆盖每周周期、批处理作业和发布活动。
2. **收集能够体现非阻断匹配的证据**。对于 CRS，查看引擎的错误日志和审计日志，记录规则 ID、匹配变量和值。对于 AWS WAF，查看日志（`nonTerminatingMatchingRules`、`ruleGroupList`、`labels`）和标签指标。采样请求和 Web ACL 指标可能不会显示托管规则组内的 Count 匹配（见工作簿 09 第 9 节）。
3. **将每条匹配归类**为真阳性（攻击或扫描器）、误报（合法流量）或未知。按规则 ID、变量和路径对误报分组。同一字段在同一路径上的匹配算作一个问题，无论它造成了多少请求。
4. **尽可能修复根本原因**。如果自有规则有误，就修正其组件、转换或模式。如果应用程序发送了异常内容（例如在标头中发送自由文本字段），可以考虑修改应用程序。
5. **编写范围最窄的排除项**：先限定规则，再限定字段、路径和方法。在 CRS 中，这是路径条件中的 `ctl:ruleRemoveTargetById`。在 AWS WAF 中，这是覆盖为 Count 加一条标签规则，并在需要时用自有规则补充覆盖。**绝不要为了修复单个字段而禁用整个规则组、整个标签或整个引擎**。记录负责人和到期时间。
6. 使用导致误报的良性请求以及与之相关的已知恶意请求，对排除项进行**回归测试**（见第 10 节）。
7. 按工作簿 09 中的回滚触发条件，**每次只将一项变更提升为阻断模式**。
8. **持续监控并重新评估**。新的应用程序字段、新的 CRS 发布版本和新的托管规则版本都可能带来新的误报。每次升级前都要重新运行测试样本集。

| 证据 | 能证明什么 | 不能证明什么 |
|---|---|---|
| 在已知合法请求中出现的规则 ID 和匹配变量 | 规则会针对该字段触发 | 该字段绝不会被用于攻击 |
| 排除后匹配数为零 | 良性请求不再匹配 | 该字段中的攻击仍会被捕获（按照设计，它们不会被捕获） |
| 同一路径上的已知恶意请求仍然匹配 | 其他字段和规则仍在保护该路径 | 未纳入测试的编码方式仍受覆盖 |

<a id="regression-testing"></a>

## 10. 规则回归测试

排除项是对安全控制的代码更改。如果有人以后扩大排除范围，测试必须能够失败并发出警示。

**go-ftw** 是 CRS 项目的测试运行器；CRS 测试页面称它是“此前使用的测试运行器 ftw 的后继者”（根据 go-ftw README，FTW 代表 Framework for Testing WAFs）。测试使用 YAML 文件，顶层字段包括 `meta`、`rule_id` 和 `tests`。每项测试包含 `test_id`、`desc` 和 `stages`。每个阶段都包含 `input`（方法、URI、标头、数据、目标地址）和 `output`。输出可以是状态检查（`status`）或日志检查（使用 `expect_ids` 或 `no_expect_ids` 的 `log`）。默认情况下，go-ftw 会读取 WAF 日志，查看哪些规则 ID 被触发。在**云模式**（`--cloud`，或配置文件中的 `mode: 'cloud'`）下，它只根据 HTTP 状态码作出判断；如果要针对无法读取其日志的 WAF（例如测试 Web ACL）运行测试，就需要使用这种模式。将测试 Web ACL 关联到测试用的内部 ALB，并从同一 VPC 内的主机运行 go-ftw；或者将其关联到带有 VPC 源站的测试 CloudFront 分配。测试时绝不要在它前面放置面向互联网的负载均衡器。CRS 自身针对规则 942100 的测试包含已知恶意正文 `var=1234 OR 1=1`。响应阶段测试使用 Albedo，这是一个简单的 WAF 测试后端服务器。

以下是专为本工作簿编写、结构与 CRS 测试文件相同的测试文件。它仅供在 `127.0.0.1` 上的隔离测试实例使用，绝不能用于生产系统或第三方系统：

```yaml
---
meta:
  author: "platform-team"
  description: "Exclusion 1100 for /api/search (worked scenario, not run)"
rule_id: 942100
tests:
  - test_id: 1
    desc: "Benign search phrase in json.query on /api/search is not flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"how to use union select in postgres","filters":{"category":"books"}}'
        output:
          log:
            no_expect_ids: [942100]
  - test_id: 2
    desc: "Known-bad string in another field on the same path is still flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"books","filters":{"category":"1234 OR 1=1"}}'
        output:
          log:
            expect_ids: [942100]
```

**围绕排除项的边界设计测试样本集**，而不是泛泛地围绕攻击设计：

| 情况 | 预期结果 | 原因 |
|---|---|---|
| 导致误报的合法请求 | 不应标记 | 修复有效 |
| 同一路径上**另一个字段**中的已知恶意内容 | 应标记 | 排除项限定了字段 |
| **另一条路径**上**同一字段**中的已知恶意内容 | 应标记 | 排除项限定了路径 |
| 同一路径上同一字段中的已知恶意内容 | 不应由被排除的规则标记（应记录**剩余风险**） | 明确说明你放弃了哪些保护；必须由其他规则或应用控制措施来弥补 |
| 与其相邻的路径（例如 `/api/search-export`）中同一字段的已知恶意内容 | 应标记 | 如果有人以后将精确路径匹配放宽为前缀匹配，该测试会失败，从而防止排除范围被悄然扩大 |

第四行是团队最容易忘记写的。如果没有它，就没人能说清排除项的代价。

<a id="fp-exercise"></a>

## 11. 桌面练习：JSON 搜索字段中的 SQLi 误报

桌面练习。**示例场景，未经测量**。下方日志均为虚构，地址来自文档专用地址范围；没有测试真实引擎是否会将这个确切短语标记为恶意。

**场景**。一个开发人员文档网站通过 `POST /api/search` 提供服务，正文为 JSON。正文中有一个自由文本字段 `query` 和一个 `filters.category` 字段。用户会搜索 SQL 教程，因此 `query` 经常包含 SQL 关键词。同一应用程序在两种技术栈后运行：

- **技术栈 A**：Coraza 搭配 CRS v4，运行于 PL1，位于集群内部、内部 ALB 之后。
- **技术栈 B**：CloudFront 分配上的 AWS WAF，`AWSManagedRulesSQLiRuleSet` 的优先级为 20。

边缘路径采用参考设计：CloudFront → VPC 源站 → 内部 ALB（见[工作簿 08](./08-cdn-edge-delivery.md#edge-origin-path)）。修复中不得新增面向互联网的负载均衡器，也不得新增公共 CIDR 规则。

**技术栈 A 日志摘录（虚构，简化字段）：**

| 时间（UTC） | 规则 | 阶段 | 匹配变量 | 匹配值 | 消息 | 效果 |
|---|---|---|---|---|---|---|
| 10:02:11 | 942100 | 2 | `ARGS:json.query` | `how to use union select in postgres` | 通过 libinjection 检测到 SQL 注入攻击 | PL1 入站评分 +5 |
| 10:02:11 | 949110 | 2 | `TX:BLOCKING_INBOUND_ANOMALY_SCORE` | `5` | 超出入站异常评分（总分：5） | `deny`，403 |

**技术栈 B 日志摘录（虚构，字段名真实，省略部分字段）：**

```json
{
  "timestamp": 1797328931000,
  "formatVersion": 1,
  "terminatingRuleId": "aws-sqli",
  "terminatingRuleType": "MANAGED_RULE_GROUP",
  "action": "BLOCK",
  "terminatingRuleMatchDetails": [
    { "conditionType": "SQL_INJECTION", "sensitivityLevel": "LOW", "matchedData": ["union", "select"] }
  ],
  "ruleGroupList": [
    { "ruleGroupId": "...", "terminatingRule": { "ruleId": "SQLi_BODY", "action": "BLOCK", "ruleMatchDetails": null } }
  ],
  "nonTerminatingMatchingRules": [],
  "httpRequest": { "clientIp": "203.0.113.45", "uri": "/api/search", "httpMethod": "POST" },
  "labels": [ { "name": "awswaf:managed:aws:sql-database:SQLi_Body" } ]
}
```

七天内，2,900 个不同客户端地址发出了 3,400 次此类阻断请求；支持团队确认抽样检查的请求均来自真实用户搜索。没有涉及其他规则或路径。

**任务：**

1. **(a) CRS 排除项。**
   - 为技术栈 A 编写范围最窄的运行时排除项。为其指定一个本地范围内的规则 ID，并说明应放在哪个文件以及在哪个阶段运行。
   - 解释为什么要排除 942100，而不是 949110。
   - 解释为什么 `SecRuleRemoveById 942100` 和 `SecRuleUpdateTargetById 942100 "!ARGS:json.query"` 的范围都比你的答案更广。
2. **(b) AWS WAF 等效设计。**
   - 为技术栈 B 编写规则：覆盖项、标签规则及其优先级。
   - 说明在此场景中，规则组上的范围缩小语句是否可接受，并解释原因。
   - 说明你的设计在 `/api/search` 上为 `filters.category` 保留了哪些检查覆盖；如果该覆盖被移除，则补充一条规则将其恢复。
   - 根据第 6 节估算新增 WCU。
3. (**c) 回归测试用例**。为两种技术栈编写第 10 节中的测试样本集。对于技术栈 B，说明 go-ftw 云模式可以检查什么，不能检查什么。
4. **(d) 发布条件。**
   - 定义每项变更进入阻断模式之前所需的证据和观察时长。
   - 指定由谁审批变更。
   - 定义回滚触发条件。使用工作簿 09 第 10 节的格式，但不要照抄其中的数值。
5. **剩余风险**。用一段文字说明攻击者在 `/api/search` 的 `query` 字段中仍能做什么，以及必须由哪种控制措施来防范，例如搜索后端中的参数化查询。

<details>
<summary>参考答案提纲（完成后再查看）</summary>

**(a)** 文件 `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`，阶段 1：

```apache
SecRule REQUEST_FILENAME "@streq /api/search" \
    "id:1100,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=942100;ARGS:json.query"
```

- **为什么是 942100**：949110 只负责将评分与阈值比较。排除 949110 会禁用所有规则的阻断。匹配该字段的是规则 942100。
- **为什么其他方案范围更广：**
  - `SecRuleRemoveById 942100` 会在所有路径上针对所有字段移除该规则。
  - `SecRuleUpdateTargetById` 会在所有路径上从 942100 中移除 `json.query`。
- **仍需检查：**
  - 确认你自己的引擎日志中显示的变量名称。
  - 确认 `REQUEST_FILENAME` 包含规范化后的路径。
  - 通过在 `REQUEST_METHOD` 上使用 `chain` 添加方法条件，可以让排除项范围进一步缩小。

**(b)**

- **优先级 20**：将 `SQLi_BODY` 覆盖为 Count 的托管规则组（见第 7 节中的 JSON）。
- **优先级 21**：一条在存在 `SQLi_Body` 标签且路径**不是** `/api/search` 时阻断的规则：

```json
{
  "Name": "sqli-body-except-search",
  "Priority": 21,
  "Statement": {
    "AndStatement": {
      "Statements": [
        { "LabelMatchStatement": { "Scope": "LABEL", "Key": "awswaf:managed:aws:sql-database:SQLi_Body" } },
        { "NotStatement": { "Statement": { "ByteMatchStatement": {
            "SearchString": "/api/search", "FieldToMatch": { "UriPath": {} },
            "TextTransformations": [{ "Priority": 0, "Type": "NORMALIZE_PATH" }],
            "PositionalConstraint": "EXACTLY" } } } }
      ]
    }
  },
  "Action": { "Block": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "sqli-body-except-search" }
}
```

在 `/api/search` 上，这种设计不再阻断正文中的任何 SQL 注入，而不仅仅是 `query` 中的内容。它比 CRS 方案粗略。若要恢复其他字段的检查覆盖：

- **优先级 22**：添加一条规则，要求路径严格等于 `/api/search`，并对 `JsonBody` 应用 `SqliMatchStatement`，设置如下：
  - `"MatchPattern": { "IncludedPaths": ["/filters/category"] }`
  - `"MatchScope": "VALUE"`
  - `"InvalidFallbackBehavior": "EVALUATE_AS_STRING"`
  - `"OversizeHandling": "MATCH"`
  - 文本转换使用 `URL_DECODE`（优先级 0）和 `HTML_ENTITY_DECODE`（优先级 1）。
  - 操作为 Block。
- **维护风险：**`IncludedPaths` 会列出要检查的字段，因此以后若 API 新增字段，在有人将其添加到列表之前，该字段不会受到检查。应将此项加入发布检查清单。
- **范围缩小**：如果规则组上的范围缩小语句排除了 `/api/search`，该路径上的所有 SQL 数据库规则都会被移除，包括标头、Cookie 和查询参数规则。不要采用这种做法。
- **可选的可见性**：在优先级 23 设置第 7 节中的 `forward-sqli-labels` 规则，可以让搜索后端记录托管规则原本会阻断哪些 `/api/search` 请求。它不会恢复任何保护。
- **其他规则**：检查 `SQLiExtendedPatterns_BODY` 的日志。如果它也匹配该字段，就需要采用相同处理方式。
- **WCU 估算：**
  - 优先级 21：标签匹配 1 WCU，精确字节匹配 2 WCU，加上一个转换 10 WCU。
  - 优先级 22：JSON SQLi 语句 60 WCU，加上路径匹配约 2 到 12 WCU。
  - 总计约为 75 到 85 WCU。使用 `CheckCapacity` 确认。

**(c)** 将第 10 节表格中的五种情况都写入两种技术栈的测试样本集：

- **技术栈 A**：使用上方的 go-ftw 文件，并扩展加入测试 3 到 5。
- **技术栈 B**：将隔离的测试 Web ACL 关联到测试用内部 ALB，并从同一 VPC 内的主机以云模式运行 go-ftw（或者使用带有 VPC 源站的测试 CloudFront 分配）；绝不要使用面向互联网的负载均衡器。这种方法可以检查响应是 403 还是非 403。
  - 无法判断究竟是哪条规则匹配。
  - 查看测试 Web ACL 的日志中的 `terminatingRuleId` 和标签。

**(d)** 条件示例：

- **时长**：在受影响规则仍处于检测或 Count 模式时，让排除项运行 7 天。
- **证据：**
  - `/api/search` 上 `ARGS:json.query` 的 942100 匹配次数为零。
  - 两种技术栈上的全部五个回归测试用例都通过。
  - 其他路径上的 Count 匹配与基线相比没有变化。
  - 其他路径上的 `SQLi_Body` 标签指标没有变化。
- **审批**：由应用程序安全负责人审批；排除项必须带有到期日期，并在每次升级 CRS 或托管规则版本时进行审查。
- **回滚**：如果发布后除 `/api/search` 以外任一路径上的请求阻断率在 15 分钟内超过 7 天基线，则值班工程师应将标签规则改回 Count，并记录这项更改。

</details>

**审查标准：**

- 每个排除项都指定一条规则、一个变量或标签，以及一条路径。不得全局禁用规则组。
- CRS 排除项应放在 CRS 之前，并在受影响规则运行前的阶段运行。
- AWS 设计应明确说明在 `/api/search` 上失去了哪些检查覆盖，以及如何恢复其余覆盖。
- 回归测试样本集包含剩余风险用例和相邻路径用例。
- 不得针对生产系统或第三方系统运行测试，也不得通过设计变更暴露源站。

## 12. 交付成果与完成标准

| 交付成果 | 完成标准 |
|---|---|
| 规则剖析表 | 针对你正在运行的三条规则，记录组件、转换链、运算符和操作，并为每项注明一种已知绕过风险或误报风险 |
| CRS 配置说明 | 记录阻断和检测偏执级别、阈值、`application/json` 的正文处理器，以及排除文件的位置 |
| 排除项登记表 | 为每项排除记录规则、变量或标签、路径、方法、原因、负责人、到期时间，以及覆盖它的测试文件 |
| AWS WAF 规则设计 | 记录覆盖项、标签规则、固定版本或使用默认版本及其理由，以及 `CheckCapacity` 结果 |
| 回归测试样本集 | 针对每项排除的五种边界情况，以及 942100 的已知恶意基线 |

能够结合来源解释以下内容，即表示已完成：

- 为什么带有 `block` 的 CRS 检测规则不会自行阻断。
- 默认阈值和严重级别评分如何组合。
- 为什么在提高偏执级别之前要先调优 PL1。
- 哪种排除项移除的保护最少。
- AWS WAF 标签如何近似实现评分，以及这种近似在哪些方面会失效。
- 为什么拼写错误的托管规则覆盖项很危险。

复习[工作簿 09](./09-edge-security-waf-ddos.md)中的 AWS WAF 模型以及[WAF、边缘与 API 安全](../../security/14-waf-edge-api-security.md)中的检查限制，然后完成[测验](../../quizzes/networking/expert/11-waf-rule-engineering-quiz.md)。

## 参考资料

OWASP CRS

- [CRS 文档](https://coreruleset.org/docs/)：[异常评分](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html)（阈值 5 和 4、严重级别评分、阻断评估文件、提前阻断）、[偏执级别](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html)、[误报与调优](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html)（四种排除类型、放置位置、示例）
- [规则 ID](https://coreruleset.org/docs/3-about-rules/ruleid/index.html)、[规则](https://coreruleset.org/docs/3-about-rules/rules/index.html)（文件布局）
- [插件](https://coreruleset.org/docs/4-about-plugins/4-1-plugins/index.html)、[安装](https://coreruleset.org/docs/1-getting-started/1-1-crs-installation/index.html)（标注最新发布版本，应用程序排除包已由插件取代）、[引擎集成选项](https://coreruleset.org/docs/1-getting-started/1-4-engine_integration_options/index.html)（ModSecurity v2、v3 和 Coraza 的兼容性）
- [传统检测模式（已弃用）](https://coreruleset.org/docs/5-advanced-topics/5-1-self-contained-mode/index.html)
- [测试规则集](https://coreruleset.org/docs/6-development/6-5-testing-the-rule-set/index.html)（go-ftw、Albedo）
- CRS 仓库 `v4.31.0` 发布标签中的文件：[crs-setup.conf.example](https://github.com/coreruleset/coreruleset/blob/v4.31.0/crs-setup.conf.example)、[REQUEST-901-INITIALIZATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-901-INITIALIZATION.conf)、[REQUEST-942-APPLICATION-ATTACK-SQLI.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-942-APPLICATION-ATTACK-SQLI.conf)、[REQUEST-949-BLOCKING-EVALUATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-949-BLOCKING-EVALUATION.conf)、[942100 回归测试](https://github.com/coreruleset/coreruleset/blob/v4.31.0/tests/regression/tests/REQUEST-942-APPLICATION-ATTACK-SQLI/942100.yaml)
- [go-ftw README](https://github.com/coreruleset/go-ftw)（YAML 格式、云模式）、[CRS 插件注册表](https://github.com/coreruleset/plugin-registry)

SecLang 引擎

- Coraza：[SecLang 语法](https://coraza.io/docs/seclang/syntax/)、[指令](https://coraza.io/docs/seclang/directives/)、[操作](https://coraza.io/docs/seclang/actions/)、[运算符](https://coraza.io/docs/seclang/operators/)、[转换](https://coraza.io/docs/seclang/transformations/)、[变量](https://coraza.io/docs/seclang/variables/)、[执行流程](https://coraza.io/docs/seclang/execution-flow/)、[简介](https://coraza.io/docs/tutorials/introduction/)、[JSON 正文处理器源代码](https://github.com/corazawaf/coraza/blob/main/internal/bodyprocessors/json.go)
- ModSecurity：[参考手册 v2.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v2.x)) 和 [v3.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v3.x))（项目已将其标记为弃用）、[modsecurity.conf-recommended](https://github.com/owasp-modsecurity/ModSecurity/blob/v3/master/modsecurity.conf-recommended)（规则 200001）

AWS WAF 开发人员指南

- [文本转换](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html)、[预解析文本转换](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-preparse-transformation.html)、[动态标签插值](https://docs.aws.amazon.com/waf/latest/developerguide/waf-dynamic-label-interpolation.html)、[插入自定义请求标头](https://docs.aws.amazon.com/waf/latest/developerguide/customizing-the-incoming-request.html)（`x-amzn-waf-` 前缀、防伪造前缀规则）、[文档历史](https://docs.aws.amazon.com/waf/latest/developerguide/doc-history.html)、[字符串匹配](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-string-match.html)、[正则表达式模式集匹配](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-regex-pattern-set-match.html)、[SQL 注入](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html)、[跨站脚本攻击](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-xss-match.html)、[标签匹配](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-label-match.html)、[AND 语句](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-and.html)、[托管规则组语句](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-managed-rule-group.html)、[范围缩小语句](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html)
- [标签匹配示例](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-match-examples.html)、[Web ACL 容量单位](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [带版本的托管规则组](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html)、[Bot Control 托管规则组的 LATEST 版本](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-latest.html)、[版本过期](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-expiration.html)、[版本最佳实践](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-best-practice.html)
- [特定用例的规则组](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html)（SQL 数据库规则组、200 WCU、规则名称和标签）
- [监控与调优](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html)（误报缓解方法）、[日志字段](https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html)、[日志示例](https://docs.aws.amazon.com/waf/latest/developerguide/logging-examples.html)（JSON 正文位置报告为 `UNKNOWN`）

AWS WAF API 参考

- [Statement](https://docs.aws.amazon.com/waf/latest/APIReference/API_Statement.html)、[Rule](https://docs.aws.amazon.com/waf/latest/APIReference/API_Rule.html)（`RuleLabels`、`OverrideAction`）、[OverrideAction](https://docs.aws.amazon.com/waf/latest/APIReference/API_OverrideAction.html)、[FieldToMatch](https://docs.aws.amazon.com/waf/latest/APIReference/API_FieldToMatch.html)、[JsonBody](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonBody.html)、[JsonMatchPattern](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonMatchPattern.html)、[TextTransformation](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html)、[SqliMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_SqliMatchStatement.html)、[LabelMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_LabelMatchStatement.html)、[ManagedRuleGroupStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_ManagedRuleGroupStatement.html)、[RuleActionOverride](https://docs.aws.amazon.com/waf/latest/APIReference/API_RuleActionOverride.html)、[ListAvailableManagedRuleGroupVersions](https://docs.aws.amazon.com/waf/latest/APIReference/API_ListAvailableManagedRuleGroupVersions.html)

标准

- [RFC 3986 第 2.1 节](https://www.rfc-editor.org/rfc/rfc3986.html#section-2.1)（百分号编码）、[RFC 6901](https://www.rfc-editor.org/rfc/rfc6901.html)（JSON Pointer，`IncludedPaths` 使用）、[RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html)（文档专用地址）

考试范围（仅用于选择主题）

- [AWS Certified Advanced Networking - Specialty (ANS-C01)：领域 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
