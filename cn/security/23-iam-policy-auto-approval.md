# 自动批准 IAM 策略变更的标准

> **re:Invent 2026 系列 · 第 8 部分**\
> **测试环境**：首尔区域，boto3 1.42.97，AWS CLI 2.35.11，Python 3.9\
> **测量日期**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

人工审核每一项 IAM 策略变更请求会造成延误；不审核则会带来风险。本页结合 IAM Access Analyzer 的附加前检查，**仅自动批准预先批准范围内的变更**，其他所有变更都交由人工处理。

## 1. 背景：Netflix 案例

re:Invent 2026 [IND379 会议](https://youtu.be/VZPGkBVRnzA)介绍了 1,400 个 AWS 账户、40,000 个 IAM 角色和 10 名云安全管理员（通过自动字幕核对）。开发人员提交的是**意图**，而不是 JSON；工具会将其转换成策略，并使用 `CheckNoNewAccess` 将其与管理员定义的低风险策略进行比较。根据演讲内容，70% 的新角色无需进一步申请；在剩余的 30% 中，24% 会自动批准，76% 会经过审核，而且这一比例变化很大。以下示例并未复现该方案：演讲中只提到其中一项检查，其余检查都是后来添加的。

## 2. 附加前检查 API

| 问题 | API | 价格 |
|---|---|---|
| 语法和最佳实践 | `ValidatePolicy` | 免费 |
| 是否存在参考策略中没有的访问权限？ | `CheckNoNewAccess` | 每次调用 $0.002 |
| 是否允许被禁止的操作或关键资源？ | `CheckAccessNotGranted` | 每次调用 $0.002 |
| 是否允许公开访问？ | `CheckNoPublicAccess` | 每次调用 $0.002 |

自定义检查不会比较字符串，而是[将策略转换为逻辑](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html)。调整语句顺序仍是同一项策略；一个扩大范围的通配符就代表新增访问权限；对于少见的疑难情况，检查结果会是失败，而不是通过。

通过调用确认的 API 限制：`CheckAccessNotGranted` 中的 `access` 一次只能接受一项，因此被禁止的操作和关键资源需要分开调用。`CheckNoNewAccess` 的参考策略不能为空。对于身份策略，`policyType` 是 `IDENTITY_POLICY`；对于存储桶策略和信任策略，则是 `RESOURCE_POLICY`。

```python
allowed = document((listed(current) if current else []) + listed(low_risk))   # current policy + low-risk list
c.check_no_new_access(existingPolicyDocument=allowed, newPolicyDocument=proposed, policyType=policy_type(kind))
c.check_access_not_granted(policyDocument=proposed, policyType=policy_type(kind), access=[access])
c.check_no_public_access(policyDocument=proposed, resourceType=RESOURCE_TYPE[kind])
```

## 3. 组合检查结果

```mermaid
flowchart TD
    C[current + proposed policy] --> V{ValidatePolicy<br/>fail?}
    V -- yes --> REJ[reject 20]
    V -- no --> B{forbidden/critical/public fail<br/>AND new access fail?}
    B -- yes --> REJ
    B -- no --> A{all required checks pass?}
    A -- yes --> OK[auto-approve 0]
    A -- no --> REV[human review 10]
```

```python
def decide(results):
    states = {n: r["state"] for n, r in results.items()}
    if states.get("validate") == "fail":
        return REJECT, ...
    blocked = [n for n in ("forbidden action", "critical resource", "public access") if states.get(n) == "fail"]
    if blocked and states.get("new access") == "fail":
        return REJECT, ...
    if "validate" in states and "new access" in states and all(s == "pass" for s in states.values()):
        return APPROVE, ...
    return REVIEW, ...
```

（此处已翻译状态名称；示例脚本使用韩语键名。）批准要求每项条件都满足，**默认处理方式是人工审核**。如果被禁止项检查命中，但没有新增访问权限，则不会拒绝；因此，已存在的权限本身不会导致拒绝。`warn` 也会阻止批准。

### 单独检查是否移除了 Deny 语句

一个角色可以附带多项策略，因此只比较变更后的文档时，移除 Deny 会得到 `PASS`。仅保留两个文档中的 `Deny` 语句，在两者前面加上相同的“允许所有内容”语句，然后进行比较。

```python
def denies_kept(c, kind, current, proposed):
    everything = {"Effect": "Allow", "Action": "sts:*" if kind == "trust" else "*"}
    if kind != "identity":
        everything["Principal"] = "*"
    if kind != "trust":
        everything["Resource"] = "*"
    def only_denies(doc):
        return document([everything] + [s for s in listed(doc) if s.get("Effect") == "Deny"])
    return no_new_access(c, kind, only_denies(current), only_denies(proposed))
```

同一项移除 Deny 的变更，按原样检查时返回 `PASS`，采用这种形式检查时则返回 `FAIL`。这会增加一次付费调用，仅当当前策略包含 Deny 时才需要。

## 4. 实验结果

针对虚构订单应用的 36 项变更（13 项自动批准、12 项审核、11 项拒绝），预期结果依据团队规则得出；这些规则[在测量前已固定](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/iam-policy-auto-approval/plan.md)。另有 37 项权限事实通过 IAM 策略模拟器单独核查。每项变更都使用相同结果判定了 5 次。

- 低风险列表本身就是一项 IAM 策略（包含条件）。禁止列表列出 16 项操作和 3 个资源。
- 仅依据 `ValidatePolicy` 批准，会自动批准 23 项本应被阻止的变更中的 19 项。对于对所有内容开放的 `s3:*` 或公开存储桶策略，它都没有发出安全警告。“没有警告”并不意味着“安全”。
- 使用低风险参考策略进行 `CheckNoNewAccess` 检查，漏掉了 4 项（2 项移除了 Deny，2 项无法仅根据文档判定）。
- 五项检查的组合正确判定了 36 个案例中的 31 个。2 项错误批准属于仅凭文档无法判断的案例（见限制），2 项被过度拦截，还有 1 项被送去审核而不是拒绝。在 34 个仅凭文档即可判定的案例中，没有错误批准。
- 不在禁止列表中的权限会**通过**；不在低风险列表中的权限会进入**人工审核**，例如更改生产环境 Lambda 代码的权限。
- 组合检查的耗时中位数为 0.24 秒（0.10–0.55），平均每项变更成本为 $0.0063。

两项过度拦截分别是：`s3:ListAllMyBuckets`（似乎将 `Resource: *` 判定为包含关键资源），以及留在策略中的 KMS 密钥删除权限（`CheckAccessNotGranted` 检查的是整个文档，而不是变更内容）。这两项都进入了审核，而非被拒绝。没有仓库条件的 GitHub OIDC 信任策略（预期结果：拒绝）进入了审核，因为 `CheckNoPublicAccess` 返回了 `InvalidParameterException`。

### 任何检查都无法判定的事项

相同的文档可能对应不同的正确答案，例如报表存储桶开始存放客户联系方式时。

- 业务是否需要该权限，以及存储桶目前存放什么内容
- 其他附加的策略（API 只能看到你发送的内容）
- 组织和账户条件：根据[文档](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html)，它无法比较 `aws:PrincipalOrgID`/`aws:PrincipalAccount` 的值，因此示例会将此类变更送去审核
- `PassRole` 目标的权限范围有多广

## 5. 防止失败变成通过

只接受 `PASS`/`FAIL`；所有异常以及截至截止时间（总计 15 秒）仍未获得答案的检查，都记录为 `error`。在**22 种故障情形（凭证错误、端点无法访问、403、429、500、无响应、未知答案）中，没有任何一项被自动批准。**

| 故障 | 得出判定所需时间 |
|---|---|
| 403、未知或空答案 | 0.3 秒 |
| 429 | 7.9 秒、8.7 秒 |
| 500 | 5.6 秒、9.6 秒 |
| 连接被拒绝 | 11.7 秒、12.1 秒 |

SDK 重试使用 `retries={"total_max_attempts": 5, "mode": "standard"}`。如果候选策略包含重复的 JSON 键，则会被拒绝；如果当前策略包含重复键，则会进入审核；`Version` 不是 `2012-10-17` 时也会进入审核。

**限流。** 首轮测试中（尝试 2 次），并发检查 4 项变更时，有 98/180 次判定在两次尝试中都遇到 `TooManyRequestsException`（混入了 900 次比较调用，因此这并非示例自身的速率）。两项付费检查在每秒最多 5 次调用时均成功；每秒 8 次调用时，40 次中有 5 次被拒绝（针对该账户，各进行了 1 次、持续 5 秒的测试）。[配额表](https://docs.aws.amazon.com/general/latest/gr/access-analyzer.html)未列出每秒调用限制。如果变更会突发到达，请将请求排队。

## 6. 运行方式

所需权限：`access-analyzer:ValidatePolicy`、`CheckNoNewAccess`、`CheckAccessNotGranted`、`CheckNoPublicAccess`（应用示例还需要 `iam:GetRolePolicy` 和 `iam:PutRolePolicy`）。

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/iam-policy-auto-approval
cd assets/data/iam-policy-auto-approval && export AWS_DEFAULT_REGION=ap-northeast-2
jq .current cases/A01.json > current.json
python3 scripts/make_policy.py intents/A01.json --current current.json > proposed.json
python3 scripts/check_policy.py --type identity --current current.json --proposed proposed.json
```

退出代码：批准为 0，审核为 10，拒绝为 20。应用时**只能使用确切获批的文件**。

```bash
# ROLE: role name, W: temporary folder
ROLE=<role-name>; W=$(mktemp -d)
aws iam get-role-policy --role-name $ROLE --policy-name app --query PolicyDocument --output json > "$W/current.json"
python3 scripts/make_policy.py intents/A01.json --current "$W/current.json" > "$W/proposed.json"
if python3 scripts/check_policy.py --type identity --current "$W/current.json" --proposed "$W/proposed.json"; then
  aws iam put-role-policy --role-name $ROLE --policy-name app --policy-document "file://$W/proposed.json"
fi
```

不要仅凭单次 CLI `check-no-new-access` 得到的 `PASS` 就批准；移除 Deny 的案例运行该命令时也会通过。

## 7. 采用顺序和控制措施

此顺序是建议，并非测量结果。

1. 从简短的低风险列表开始（内容可以安全变更的存储桶读取权限、应用自身的指标权限）。
2. 初期只记录结果，并与人工判定进行比较。
3. 收集始终通过检查的审核请求，将其作为加入列表的候选项。
4. 最后再将移除 Deny 和信任策略加入自动批准范围。

低风险列表和检查脚本应来自**请求者无法编辑的受保护分支**，并从 IAM 读取当前策略。如果检查后文件或策略发生变更，则应重新检查。

## 测量范围和限制

36 项变更、规则和工具均由同一人编写，因此这项测试展示的是**各项检查会漏掉哪些类型的变更，而非真实环境中的准确率**。未验证 8 项存储桶和信任策略的行为、失败或限流调用的计费情况，以及其他区域和账户中的限制。测量过程中提高了重试次数并加入了 `Version` 处理逻辑；之后又加入了组织/账户条件规则（36 项判定结果未变）。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/iam-policy-auto-approval/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/iam-policy-auto-approval)
- [CheckNoNewAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoNewAccess.html) · [CheckAccessNotGranted](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckAccessNotGranted.html) · [CheckNoPublicAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoPublicAccess.html) · [ValidatePolicy](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_ValidatePolicy.html) · [定价](https://aws.amazon.com/iam/access-analyzer/pricing/)
- [Kubernetes 身份验证和授权](./02-kubernetes-auth-authz.md) · [测验](../quizzes/security/23-iam-policy-auto-approval-quiz.md)
