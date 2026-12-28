# AWS Lambda Overview

> **Last Updated**: December 28, 2026

Measured guidance on AWS Lambda execution options whose concurrency and cost models differ, for teams running them next to Kubernetes workloads. Whenever one execution environment serves several requests, **keep per-request state out of globals**.

| Document | What it covers |
|----------|----------------|
| [Concurrency in Lambda Web Functions](./01-lambda-web-functions-concurrency.md) | Environments used for 200 concurrent requests, global-state defects, pricing, weighted rollout |
| [Break-Even for Lambda Managed Instances](./02-lambda-managed-instances-break-even.md) | Cost by average concurrency, 429s and spillover |
