# Lambda Web Functions 中的并发、全局状态与成本

> **re:Invent 2026 系列 · 第 23 篇**\
> **测试环境**：首尔区域、Node.js 24、Express 5.3.0、通过 CloudFront 访问 `IamAuth` 端点\
> **测量日期**：2026年12月26日\
> **最后更新**：2026年12月28日

在默认的 Lambda 计算环境中，事件函数的执行环境一次处理一个请求（[Managed Instances](./02-lambda-managed-instances-break-even.md) 环境可以同时处理多个请求）。[Lambda Web Functions](https://docs.aws.amazon.com/lambda/latest/dg/web-functions.html) 支持每个环境同时处理多个请求（上限为 1–128，默认值为 64；每个环境配备 2 个 vCPU 和 2 GB 内存）。

## 1. 动态限制

配置的上限**并非保证值**。Lambda 会[选择实际限制](https://docs.aws.amazon.com/lambda/latest/dg/web-functions-scaling.html)，新函数启动时会从较低值开始。

| 处理 200 个并发请求的环境数量 | 数量 |
|---|---|
| 事件函数 | 191–198 |
| 新创建的 Web Function | 59–73 |
| 持续负载数分钟后 | 2–3 |

新函数每个环境处理了 2 个并发请求，并启动了 142–145 个环境；持续负载后，每个环境处理 64 个并发请求，环境数量为 5 个。槽位数量（环境数 × 每个环境的并发数）约为请求数的 1.4–1.6 倍，这与新环境在占用率约为 70% 时启动的情况一致（根据结果推算，并非文档所述）。默认的区域配额为 2,000 个 vCPU，即 1,000 个环境，因此，并发请求数接近 1,400 时，每个环境并发数限制为 2 的函数就会达到该配额（计算所得）。

`maxEnvironments` 限制并发数，`rateLimit` 限制每秒请求数。根据文档，当函数达到并发上限时，满载请求会收到 429 响应，且不会排队；未带有 `lambda-web-error-type` 标头的 503 响应则表示 Lambda 正在进行负载削减。仅对幂等请求重试，并使用退避和抖动。

## 2. 全局状态缺陷

```js
// Bug: shared by every request
let currentUser;
app.get('/me', async (req, res) => {
  currentUser = req.user;
  await loadProfile();            // another request overwrites it here
  res.json({ user: currentUser });
});
// Fix: request scope
app.get('/me', async (req, res) => {
  const user = req.user;
  await loadProfile();
  res.json({ user });
});
```

40 个不同的并发用户中，有多少人收到其他用户的值：

| 状态 | 环境数 | 全局变量 | 修复后的代码 |
|---|---|---|---|
| 新函数 | 18 | 20–22 | 未测量 |
| 200 个请求刚结束后 | 40 | 0 | 0 |
| 持续负载后 | 4–5 | 33–36 | 0 |

**大量存活的环境会掩盖这个缺陷。** 使用固定名称的 `/tmp` 文件也会出现同样的问题；请为每个请求使用唯一名称。部署前，先以**单进程**运行服务器，并模拟不同用户并发调用（原文文章中的 `scripts/local.sh` 可复现 39/40 次混用）。临时解决办法是设置 `maxConcurrencyPerEnvironment: 1`。

## 3. 成本（按首尔区域标价估算）

事件函数按请求数以及运行时长 × 内存计费。Web Functions 按请求数、实际 CPU 时间，以及**环境存活期间的内存用量**计费。

- 200 个持续 90 秒的 SSE 连接：Web Function 的成本约为事件函数（512 MB）的 1/8；环境缩减后约为 1/73。
- 等待 I/O 0.2 秒的短时突发请求：持续负载前，Web Function 的成本约高出 33–35 倍；请求结束后环境仍存活约 300 秒，内存费用约占总账单的 90%。
- 持续负载后，成本约高出 1.4–1.5 倍。未测量全天流量的情况。

## 4. CPU 密集型处理程序

使用 `pbkdf2Sync` 阻塞事件循环时，轻量请求耗时 149–321 毫秒；使用异步 `pbkdf2` 时，耗时为 27–42 毫秒。长时间运行的 JavaScript 计算需要使用 `worker_threads` 或降低并发数（未测量）。

## 5. 部署与安全

- 使用 `AuthType: IamAuth`、CloudFront OAC，以及通过 `aws:SourceArn` 限定为你的分配的策略。这只会将访问路径限制为 CloudFront，因此还应在应用中对用户进行身份验证（例如验证令牌）。如果运行 `aws lambda-web deploy` 时未指定身份验证类型，将创建 `ApplicationManaged`（公开）端点。
- 新修订版不会继承任何设置；请复制当前设置。使用加权修订版转移流量，从 10% 开始。状态在 2.2–3.2 秒内变为 `Successful`，但流量切换到 100% 后，仍有旧版本的响应持续到达，最长为 3.3–6.9 秒（回滚后，v2 的响应最长持续到 8.2–8.6 秒）。
- 修订版会从 S3 中读取原始代码，因此删除构件会导致无法回滚（[文档](https://docs.aws.amazon.com/lambda/latest/dg/web-functions-code-s3.html)）。
- 流式传输超时会保留 200 状态码，但截断响应正文，因此请验证结束标记。不能保证会发送 `SIGTERM`；不要依赖关闭过程来持久化数据。

## 限制

未测量限制的确切条件、内存情况、上限为 128 的情形、Python 和其他区域。62,865 个请求中有 2 个返回了 500，原因未知。

## 参考资料

- [原文文章（韩语）](https://blog.atomai.click/lambda-web-functions-200-requests/) · [应用、模板、脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-web-functions-200-requests)
- [测验](../quizzes/serverless/01-lambda-web-functions-concurrency-quiz.md)
