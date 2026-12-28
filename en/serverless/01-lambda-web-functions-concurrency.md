# Concurrency, Global State and Cost in Lambda Web Functions

> **re:Invent 2026 Series · Part 23**\
> **Test environment**: Seoul Region, Node.js 24, Express 5.3.0, CloudFront to an `IamAuth` endpoint\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

On default Lambda compute, an event function's execution environment handles one request at a time ([Managed Instances](./02-lambda-managed-instances-break-even.md) environments serve several). [Lambda Web Functions](https://docs.aws.amazon.com/lambda/latest/dg/web-functions.html) accept several concurrent requests per environment (cap 1–128, default 64; 2 vCPU and 2 GB per environment).

## 1. The dynamic limit

The configured cap is **not a guarantee**. Lambda [chooses the effective limit](https://docs.aws.amazon.com/lambda/latest/dg/web-functions-scaling.html), starting low on a new function.

| Environments answering 200 concurrent requests | Count |
|---|---|
| Event function | 191–198 |
| Freshly created Web Function | 59–73 |
| After minutes of sustained load | 2–3 |

The new function took 2 concurrent requests per environment and started 142–145 environments; after sustained load, 64 and 5. Slot count (environments × concurrency per environment) was about 1.4–1.6 times the request count, consistent with starting a new environment at about 70% occupancy (derived from results, not documented). The default Regional quota of 2,000 vCPUs is 1,000 environments, so a function limited to 2 would reach it near 1,400 concurrent requests (calculated).

`maxEnvironments` caps concurrency and `rateLimit` caps requests per second. Per documentation, a full function at its cap returns 429 without queueing, and a 503 without the `lambda-web-error-type` header is Lambda load shedding. Retry only idempotent requests, with backoff and jitter.

## 2. Global-state defects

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

How many of 40 distinct concurrent users received someone else's value:

| State | Environments | Global variable | Fixed code |
|---|---|---|---|
| New function | 18 | 20–22 | not measured |
| Right after 200 requests | 40 | 0 | 0 |
| After sustained load | 4–5 | 33–36 | 0 |

**Many live environments hide the defect.** Fixed-name `/tmp` files behave the same; use a unique name per request. Before deploying, run the server as **one process** and call it concurrently as different users (the source article's `scripts/local.sh` reproduces 39/40 mixed). A stopgap is `maxConcurrencyPerEnvironment: 1`.

## 3. Cost (estimated at Seoul list prices)

Event functions bill requests and duration × memory. Web Functions bill requests, actual CPU time and **memory for as long as environments live**.

- 200 SSE connections of 90 s: the Web Function cost about 1/8 of the event function (512 MB), about 1/73 once environments shrank.
- Short bursts waiting 0.2 s on I/O: before sustained load the Web Function cost about 33–35 times more; environments stayed about 300 s after requests and memory was about 90% of the bill.
- After sustained load it was about 1.4–1.5 times. All-day traffic was not measured.

## 4. CPU-bound handlers

With `pbkdf2Sync` blocking the event loop, light requests took 149–321 ms; with async `pbkdf2`, 27–42 ms. Long JavaScript computation needs `worker_threads` or lower concurrency (not measured).

## 5. Deployment and security

- Use `AuthType: IamAuth`, CloudFront OAC and a policy limited by `aws:SourceArn` to your distribution. This only restricts the path to CloudFront, so also authenticate users in the application (for example, verify a token). `aws lambda-web deploy` without an auth type creates an `ApplicationManaged` (public) endpoint.
- A new revision inherits no settings; copy the current ones. Shift traffic with weighted revisions starting at 10%. Status turned `Successful` in 2.2–3.2 s, yet after moving to 100%, old-version responses still arrived up to 3.3–6.9 s (after rollback, v2 responses up to 8.2–8.6 s).
- Revisions read the original code in S3, so deleting the artifact removes your rollback ([documentation](https://docs.aws.amazon.com/lambda/latest/dg/web-functions-code-s3.html)).
- A streaming timeout leaves the 200 status and truncates the body, so verify an end marker. `SIGTERM` is not guaranteed; do not rely on shutdown to persist data.

## Limits

The exact conditions and memory of the limit, a cap of 128, Python and other Regions were not measured. 2 of 62,865 requests returned 500 with unknown cause.

## References

- [Source article (Korean)](https://blog.atomai.click/lambda-web-functions-200-requests/) · [App, template, scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-web-functions-200-requests)
- [Quiz](../quizzes/serverless/01-lambda-web-functions-concurrency-quiz.md)
