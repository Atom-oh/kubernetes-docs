# AWS Lambda 概览

> **最后更新**：2026年12月28日

关于 AWS Lambda 执行选项的实测指南。这些选项的并发模型和成本模型各不相同，适合将 Lambda 与 Kubernetes 工作负载并行运行的团队。只要一个执行环境服务于多个请求，**就不要将每个请求的状态存放在全局变量中**。

| 文档 | 内容 |
|----------|----------------|
| [Lambda Web Functions 中的并发](./01-lambda-web-functions-concurrency.md) | 用于处理 200 个并发请求的环境、全局状态缺陷、定价、加权发布 |
| [Lambda Managed Instances 的盈亏平衡分析](./02-lambda-managed-instances-break-even.md) | 按平均并发量计算的成本、429 错误和溢出 |
