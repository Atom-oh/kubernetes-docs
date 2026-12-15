# WAF, Edge and API Security with Origin Protection

> **Review basis**: Official AWS WAF, CloudFront and ALB documentation. Features and inspection limits are distinguished by associated resource.
> **Last Updated**: December 15, 2026

The goal is to demonstrate that protected requests traverse WAF, that inspection limits and exceptions are understood, and that the application processes requests safely. Application, origin and operational criteria below are design proposals.

## 1. Separate WAF, NGFW and application authorization

AWS WAF inspects requests only for resources associated with a web ACL (the console now calls it a protection pack). The Developer Guide lists Amazon CloudFront distributions and these regional resource types: API Gateway **REST APIs**, ALBs, Elastic Load Balancing for Envoy proxies, AppSync GraphQL APIs, Cognito user pools, App Runner services, Bedrock AgentCore Gateways, Verified Access instances, AWS Amplify Hosting apps and AWS Amplify Gen 3 apps. Do not assume the same direct association works for API Gateway HTTP/WebSocket APIs or NLB. CloudFront ACLs use `CLOUDFRONT` scope and the `us-east-1` API endpoint; ALB and the other regional resources use `REGIONAL` scope in the resource Region. **Amplify is the exception:** although it is listed as regional, a web ACL for an Amplify Hosting or Amplify Gen 3 app must be created in the Global (CloudFront) scope, and an existing regional web ACL is not compatible. [S09] [S44]

Distinguish VM-Series/FortiGate NGFW capabilities from separate Palo Alto/Fortinet WAF offerings. Application authorization remains another layer. Check cross-customer object access, business limits, duplicate payment processing and LLM tool permissions in the application.

| Flow | Primary control | Remaining verification |
|---|---|---|
| Public HTTP(S) | WAF associated with CloudFront/ALB | Direct origin, body limits, exceptions and application authorization |
| IP session retaining TLS | NGFW path and selected decryption | Actual payload visibility and exemptions |
| Internal admission webhook | Access restrictions, admission and RBAC | Pod reachability and controller privileges |
| Upload/gRPC/WebSocket | Supported path and application-specific handling | Coverage beyond the initial request and file processing |

The ingress-nginx admission CVE involves a webhook reachable from the Pod network; test it separately from public-URL WAF coverage. [S01]

### November 2026 Update: Simplified AWS WAF pricing

Per the [November 23, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/), AWS WAF pricing is being simplified to follow what you protect instead of how you configure it (previously separate charges applied per web ACL, rule, rule group subscription and capacity tier). The new bill follows three dimensions: the resources you protect, the traffic WAF inspects, and the level of protection you apply; adding or changing rules no longer changes your rate. It takes effect on **February 1, 2027** across commercial Regions (the announcement lists Seoul among them) plus GovCloud, China and AWS Isolated Regions; the existing pricing model applies until then. Revisit any rule-count-based cost estimates after the cutover.

### November 2026 Update: Automated discovery and protection for AI endpoints (LLM, MCP, A2A)

Per the [November 23, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/11/waf-ai-endpoint-discovery-protection/), AWS WAF adds an **AI Security** managed rule group that protects LLM, MCP and A2A endpoints. It performs protocol recognition and compliance checks to block malformed MCP and A2A messages, and with content inspection enabled it calls Amazon Bedrock Guardrails to inspect prompts and responses (additional fees apply, and Bedrock charges separately for inspection calls). Discovery happens through the new [API Gateway API Portal](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/), which recognizes AI endpoints automatically from traffic logs and service configuration; an undocumented public-facing MCP server appears as a shadow API. AI Security is available in US East (N. Virginia, Ohio), US West (Oregon), Europe (London, Stockholm) and Asia Pacific (Tokyo, Sydney); **Asia Pacific (Seoul) is not listed**. This adds an edge-level AI protocol inspection layer, distinct from the LLM tool permissions kept at the application layer in section 1. The companion API Security rule group from the same day is in section 5.

### November 2026 Update: Amplify apps and Lightsail distributions

The two Amplify entries in the resource list are two products with different ownership models.

- **Amplify Hosting** made firewall support generally available on [March 26, 2025](https://aws.amazon.com/about-aws/whats-new/2025/03/aws-amplify-hosting-web-application-firewall-protection/). You attach a web ACL from the Amplify console (one-click protection) or one you built in AWS WAF; it must be in the Global (CloudFront) scope. Amplify Hosting charges $15.00 per app per month, prorated hourly, on top of AWS WAF usage. [S48] [S53]
- **The new AWS Amplify** was [reintroduced on November 30, 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/reintroducing-aws-amplify-for-web-apps/) with hosting, PostgreSQL and sign-in in one service; the WAF guide calls it an Amplify Gen 3 app and added the association on the same date. It launched in nine Regions (N. Virginia, Ohio, Oregon, Ireland, London, Stockholm, Mumbai, Sydney, Tokyo); **Asia Pacific (Seoul) is not listed**. Every app is protected by an **Amplify managed firewall** at no additional cost: `AWSManagedRulesKnownBadInputsRuleSet`, `AWSManagedRulesAmazonIpReputationList` and `AWSManagedRulesCommonRuleSet`, plus Shield Standard. It hashes the `authorization`, `cookie`, `x-api-key`, `apikey` and `x-amplifygen3-session` headers and replaces the query string in its logs and samples. [S45]
- For rules the managed firewall lacks (SQL injection, IP or country restrictions, CAPTCHA, custom rate limits), you add a **custom firewall**: a protection pack you own, in `CLOUDFRONT` scope in `us-east-1` whatever the app's Region, applied to the whole app including all environments and custom domains. It needs the Pro plan or higher; Pro allows up to 5 web ACLs with up to 10 rules each and Pro Plus up to 10 with up to 20, and regex matching, JavaScript challenge and bot control need Pro Plus or higher. A plan-covered protection pack is dedicated to one app. Premium groups such as Targeted Bot Control and account takeover prevention are billed by AWS WAF on top of the plan, and a protection pack removed from the app falls back to standard AWS WAF pricing while the app reverts to the managed firewall. Roll out its rules in Count first, as in section 7. [S46] [S47]

**Lightsail CDN distributions are not on the AWS WAF resource list.** Per the [October 22, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/10/lightsail-cdn-waf-support/), you turn on WAF on the distribution itself, on its Security tab or through the Lightsail API (`enableWaf` [S54]), and toggle managed rule groups there. It is supported on the USD $10.00 and $35.00 per month distribution plans; the custom rule groups (account takeover prevention, account creation fraud prevention and Bot Control) only on the $35.00 plan. You monitor allowed and blocked requests through distribution metrics. Treat it as a Lightsail-managed feature, not a web ACL association you manage: the Lightsail guide does not describe a web ACL you edit, so the rule-ordering, logging and verification steps in this chapter do not map onto it directly. [S49]

## 2. Design origin protection with the request path

```mermaid
flowchart LR
    U["User"] --> C["CloudFront + Web ACL"]
    C --> O["Restricted ALB origin"]
    O --> K["Ingress / Gateway"]
    K --> A["Application authentication / authorization"]
    D["Direct-origin test"] -. "Verify rejection" .-> O
```

This is a logical design. Document whether only CloudFront WAF is used or the ALB also receives a regional ACL. Evaluate logging, false positives and costs before choosing dual inspection.

### Option A: Public ALB origin

Combine controls based on the AWS CloudFront-to-ALB restriction example. [S16]

1. Review the CloudFront origin-facing managed prefix list in the ALB security group.
2. Combine a CloudFront origin custom header with an ALB listener header condition.
3. Design the default listener action to reject requests outside the approved path.
4. Manage origin HTTPS, header-secret rotation and configuration-read permissions.
5. Test ALB DNS names, alternate domains, addresses, listeners, other load balancers and NodePorts.

**CloudFront address ranges do not identify your distribution.** The header adds a distinction from other CloudFront paths, but its value is a shared secret that loses effectiveness when disclosed. Keep real values out of source, screenshots and ordinary logs. An application trusting a forwarded header is different from a listener restricting origin access. [S16]

### Option B: CloudFront VPC origin

CloudFront VPC origins can deliver to supported origins in private VPC subnets. The Internet Gateway attachment requirement does not require a public IP on the origin. Check current Region, resource and protocol restrictions, subnet addresses and service-managed security group configuration. NLB origin support is separate from direct WAF-to-NLB association. [S17]

#### October 2026 Update: Dual-stack support for VPC origins

Per the [October 15, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/), CloudFront VPC origins now support dual-stack. Previously the VPC origin connection was IPv4-only, forcing a trade-off of moving the origin to a public subnet to serve IPv6; you can now keep the origin in a private subnet and configure IPv6 delivery to it. It is available in commercial Regions where VPC origins are supported, and the origin-bypass checks above still apply after a dual-stack migration.

#### December 2026 Update: Support for NLBs with TLS listeners

Per the [December 10, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-cloudfront-vpc-origins-nlb-tls/), CloudFront VPC origins now support NLBs with TLS listeners. Previously VPC origins supported only NLBs with TCP listeners, so terminating TLS at the NLB meant placing it in a public subnet and restricting access yourself with security groups, ACLs and similar controls. You can now keep an NLB with TLS listeners in a private subnet and make CloudFront the only entry point, with the NLB handling certificate management and decryption instead of your backend targets. Available in all commercial Regions where VPC origins are supported, at no additional cost.

For either option, review additional public Services, NodePorts and management endpoints exposing the same application. A private-origin label does not complete the entry-path inventory.

## 3. Rule ordering and terminating actions

AWS WAF evaluates lower numeric priorities first. `Allow` and `Block` terminate evaluation; `Count` continues. `CAPTCHA` and `Challenge` are non-terminating with valid tokens and terminating without an acceptable token. The ACL default action applies when no terminating rule decides the request. [S10]

| Pitfall | Consequence | Design proposal |
|---|---|---|
| Broad early `Allow` | Later managed/rate rules are not evaluated | Narrow the allowance and review ordering |
| Exempting an entire group | Other protections can be removed | Record individual rule, path, method, owner and expiry |
| Treating `Count` as blocking | Requests are only monitored | Inspect action, overrides and effective results |
| Challenge on every API | Automated-client compatibility issues | Test browser and machine APIs separately |

Managed-rule selection and updates require change control. Evaluate relevant baseline, known-bad-input and SQLi groups against legitimate traffic, and check supported version pinning/change notifications. A group name does not establish complete attack detection.

## 4. Request-body and oversize limits

| Associated resource | AWS WAF body inspection size |
|---|---|
| AppSync | Fixed 8 KB |
| ALB | Default 8 KB, configurable to 16, 32, 48 or 64 KB |
| CloudFront, API Gateway, Cognito, App Runner, Verified Access, Bedrock AgentCore Gateway, Elastic Load Balancing for Envoy | Default 16 KB, configurable to 32, 48 or 64 KB |
| gRPC requests | AWS documents that body inspection rules do not apply |

These are inspection limits, not upload allowances or whole-request limits. Increasing the limit requires reviewing support and cost: AWS WAF charges extra for inspecting request bodies larger than the resource type's default. A managed rule’s own size condition remains distinct from ACL inspection-size configuration. [S11]

Amplify is deliberately not a row: the WAF body-limit page does not list it. The new Amplify guide says its managed firewall inspects the request body up to the AWS WAF default for CloudFront, 16 KB, and recommends sending large uploads straight to Amazon S3 with presigned URLs. [S45] The older Amplify Hosting guide still describes body rules as limited to the first 8 KB, so confirm the effective limit for an Amplify Hosting association instead of assuming either number. [S48]

**HTTP/2 to ALB targets.** When an ALB target group uses the HTTP/2 protocol version, the target-group attribute **WAF HTTP/2 traffic inspection behavior** (`waf.http2.traffic_inspection_behavior`) decides when AWS WAF inspects the request body. **Inspect immediately**, the default, inspects each request with the data available so far; it suits bidirectional streaming where the server answers before the client finishes sending. **Inspect after sufficient data** (value `inspect_after_sufficient_data`) waits for enough HTTP/2 data frames; the ELB guide says this helps prevent bypasses that split a payload across frames, and the WAF guide recommends it for most request-response applications. The default is therefore not the recommended setting for ordinary APIs: read the attribute on every HTTP/2 target group behind a protected ALB. [S11] [S50]

When bodies, headers or cookies exceed inspection limits, the statement’s oversize handling matters. [S12]

- `CONTINUE`: Evaluate the available inspected portion.
- `MATCH`: Treat oversize as a match for that statement.
- `NO_MATCH`: Treat oversize as a non-match for that statement.

**`MATCH` is not a Block command.** Final behavior depends on the action and surrounding statements such as `NOT`. An earlier terminating allowance can also prevent a later oversize-blocking rule from running. [S10] [S12]

Validate full body size, schema, content type, decompression, file handling and authorization in the application. Consider separate large-upload paths and storage-based follow-up inspection. Compare benign JSON/multipart requests around the threshold and data after the inspected prefix. Attack payloads are unnecessary to establish limits and paths.

## 5. Client IP and rate-based rules

Connection-peer and forwarded-client addresses can differ along CloudFront→ALB→Ingress→application. Define trusted proxies and origin paths before using forwarded IP configuration. Geo match, ASN match and rate-based statements use the first address. IP set match uses the configured `FIRST`, `LAST` or `ANY` position; `ANY` checks up to 10 addresses, using the last 10 when more are present. [S13]

A missing header produces no match for the direct statement and does not invoke malformed-value fallback. An enclosing `NOT` can invert no match into a match, so test the complete statement tree as well as the forwarded-IP setting. [S13]

Proposed API-abuse controls:

| Request | Aggregation/application checks | Test cases |
|---|---|---|
| Login/password reset | Client IP, application account policy, path/method scope | Shared NAT, legitimate retries and unknown accounts |
| Search/expensive APIs | Supported custom aggregation and application quotas | Query cost, token issuance/rotation and client types |
| Crawling/bots | Browser tokens, supported bot rules and application checks | SDKs, mobile and accessibility clients |
| Upload/payment | Authorization, size, idempotency and business limits | Duplicate submission and retry after failure |

Rate rules use approximate tracking, not exact requests-per-second quotas. Supported evaluation windows are 60, 120, 300 and 600 seconds. Changing limits, windows, aggregation or scope resets counters and can pause enforcement for up to one minute. When using tokens or arbitrary headers as keys, test attacker-controlled key variation and missing values. [S14] [S37] [S43]

### November 2026 Update: API discovery and the API Security managed rule group

Per the [November 23, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/11/api-security-with-waf/), the API Gateway **API Portal** discovers APIs behind API Gateway, ALBs and CloudFront across an AWS Organization from traffic logs and service configuration records, classifies them, identifies zombie and shadow APIs and reports those missing WAF protection. The new **API Security** managed rule group (`AWSManagedRulesAPISecurityRuleSet`) then targets three API attack categories that look like legitimate calls, which overlap the login and search rows above: object-level authorization abuse (BOLA), broken authentication and credential stuffing, and reconnaissance and enumeration. Design points from the Developer Guide: [S52]

- **Two detection types.** Deterministic rules check JWT structure in the `Authorization` header (unsigned tokens, empty signatures, embedded keys or certificate chains, remote key URLs, path traversal or injection in the key identifier) and work from the first request, but they **do not verify signatures**. Behavioral detections score a client's activity across requests against a per-resource baseline: plan for about one day of traffic before the first baseline and one to two weeks before accuracy settles.
- **Confidence levels.** High defaults to Block; Medium and Low default to Count. A client identified only by IP address (no credential to hash) is never reported at High, so with the default actions, the behavioral rules never block unauthenticated clients.
- **What stays in the application.** Credential stuffing detection reads only the `Authorization` header; for credentials in a body, use Fraud Control account takeover prevention. One request for another user's record is not detected on its own, so per-request ownership checks stay in the application (section 1). Responses are not inspected.
- **Scope.** Supported only for CloudFront, ALB and API Gateway REST API web ACLs, and only REST APIs (no WebSocket or stream mode); AWS WAF rejects associating a web ACL that contains it with another resource type. Firewall Manager AWS WAF policies do not support it.
- **Cost.** Extra fees apply per evaluated request. A scope-down statement lowers cost but also removes that traffic from the baseline, so scope to the endpoints you protect, not to a sample.

API Security is available in all Regions where AWS WAF is available except the AWS GovCloud (US) Regions, the China Regions and the AWS European Sovereign Cloud. API Portal is available in 32 Regions listed in the [API Gateway FAQ](https://aws.amazon.com/api-gateway/faqs/), including Asia Pacific (Seoul); its resources are Regional, and APIs fronted by CloudFront are discovered only in US East (N. Virginia). Start the behavioral rules in Count and compare their labels with the test cases in the table above before enforcing.

## 6. Validate logging and failure policy

Review `terminatingRuleId`, `action`, `nonTerminatingMatchingRules`, internal managed-rule results, labels, `ruleMatchDetails`, `oversizeFields`, path, method and request ID. Count matches cannot be found solely through the terminating rule. Use the [official field definitions][S36].

Limit personal data, tokens and authentication headers. **Log redaction does not automatically protect request sampling or Security Lake collection.** Review sampling/data protection separately and inspect collected data. Monitoring delays/missing events alongside application logs is an operational proposal. [S15]

ALB's `waf.fail_open.enabled` controls whether to forward to targets when requests cannot be sent to WAF; it defaults to `false`. Read effective attributes and document expected allow/deny behavior. Association alone does not establish that every WAF failure blocks requests. Verify other proposed failure settings against the resource's current official attributes first. [S18]

### November 2026 Update: Security analytics dashboard

Per the [November 19, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/02/aws-waf-security-analytics-dashboard/) (the post is dated November 19, 2026, although its URL path says `2026/02`), the AWS WAF console has a **Security analytics** page that shows request log data from protection packs in multiple Regions and CloudFront in one view. It groups requests by action and breaks traffic down by country, Region, web ACL, resource, rule, label, client IP, ASN, JA4 fingerprint, path and host, with a request search and no log delivery to configure. You can block an IP address or a country directly from the page. Points for this chapter's evidence collection: [S51]

- **Look-back depends on pricing:** 21 days on pay-as-you-go; 7 days, limited filter fields and no request search on the CloudFront free flat-rate plan; 30 days on Pro flat-rate or higher. Log data cannot be exported.
- **Data location:** security analytics is off by default for regional protection packs, and enabling it transfers and stores full request logs outside the AWS Region for aggregation. Review it with the same data protection questions as sampling and Security Lake above, and decide before enabling it for a regulated workload.
- **Use and limits:** filtering by the labels that Count rules add shows what a rule would block before you enforce it. It does not replace log delivery when you need retention beyond the look-back, export or correlation with application logs, and a block added from the page is a web ACL change that belongs in the change record from section 7.

It is available at no additional cost in all commercial Regions where AWS WAF is available, not in the GovCloud (US) or China Regions.

## 7. Safe verification and rollout

This JSON is **one Rule inside a Web ACL**, not a complete ACL, association or deployment command. It counts a unique header on approved test requests to establish path and logging.

```json
{
  "Name": "DocumentedCanaryCount",
  "Priority": 0,
  "Statement": {
    "ByteMatchStatement": {
      "SearchString": "security-review",
      "FieldToMatch": { "SingleHeader": { "Name": "x-doc-waf-canary" } },
      "TextTransformations": [{ "Priority": 0, "Type": "NONE" }],
      "PositionalConstraint": "EXACTLY"
    }
  },
  "Action": { "Count": {} },
  "VisibilityConfig": {
    "SampledRequestsEnabled": false,
    "CloudWatchMetricsEnabled": true,
    "MetricName": "DocumentedCanaryCount"
  }
}
```

Coordinate priority and metric names with the existing ACL. This does not validate malicious-request detection or false positives. In staging, follow with a narrowly scoped benign Block canary and verify it does not reach the application; evaluate real protection rules with business-traffic replay. Record Count-to-Block changes, exception expiry and rollback owners.

| Verification | Expected result and retained evidence |
|---|---|
| Legitimate business/automated API clients | Success, error rate, p95 and token/Challenge outcomes |
| Count/Block canary | Non-terminating versus terminating result; WAF/application correlation |
| Direct origin/another distribution | Rejection at the configured origin boundary |
| Requests around body threshold/large uploads | Oversize behavior and application full-input validation |
| Missing/spoofed forwarded header | Trust boundary and rule applicability |
| Shared NAT/distributed keys/rate-rule updates | Legitimate-user impact, approximate limits and reset |
| ACL removal/exceptions/WAF failure | Change detection and documented failure behavior |

This documentation update did not deploy WAF/appliances, reproduce attacks or measure traffic performance.

## Continue learning

- [Defense in Depth and Incident Response](./13-defense-in-depth-incident-response.md)
- [Palo Alto and Fortinet NGFW](./15-ngfw-paloalto-fortinet.md)
- [GWLB and GENEVE](./16-gwlb-geneve-inspection.md)
- [Chapter quiz](../quizzes/security/14-waf-edge-api-security-quiz.md)

## References and Research Basis

Primary sources accessed on 2026-10-15; S44 to S54 and the dated update links accessed on 2026-12-15. Recheck advisories and constraints for the selected product/branch before changes.

- [S01: Kubernetes: CVE-2025-1974][S01]
- [S09: AWS WAF: Associating a web ACL][S09]
- [S10: AWS WAF: Rule action][S10]
- [S11: AWS WAF: Body inspection sizes][S11]
- [S12: AWS WAF: Oversize request components][S12]
- [S13: AWS WAF: Forwarded IP addresses][S13]
- [S14: AWS WAF: Rate-based rules][S14]
- [S15: AWS WAF: Logging][S15]
- [S16: CloudFront: Restricting access to ALB origins][S16]
- [S17: CloudFront: VPC origins][S17]
- [S18: ALB: Attributes][S18]
- [S36: AWS WAF: Log fields][S36]
- [S37: AWS WAF: Rate evaluation window][S37]
- [S43: AWS WAF: Rate rule caveats][S43]
- [S44: AWS WAF: Resources that you can protect][S44]
- [S45: AWS Amplify: Firewall (Amplify managed firewall)][S45]
- [S46: AWS Amplify: Add a custom firewall to your app][S46]
- [S47: AWS Amplify: Pricing and spend limits][S47]
- [S48: Amplify Hosting: Firewall support for hosted sites][S48]
- [S49: Amazon Lightsail: Distribution security controls][S49]
- [S50: ALB: WAF HTTP/2 traffic inspection behavior (target group attributes)][S50]
- [S51: AWS WAF: Security analytics for protection packs][S51]
- [S52: AWS WAF: API Security][S52]
- [S53: Amplify Hosting: Firewall pricing][S53]
- [S54: Amazon Lightsail API: UpdateDistribution][S54]

[S01]: https://kubernetes.io/blog/2025/03/24/ingress-nginx-cve-2025-1974/
[S09]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-associating-aws-resource.html
[S10]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-action.html
[S11]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html
[S12]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-oversize-request-components.html
[S13]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-forwarded-ip-address.html
[S14]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html
[S15]: https://docs.aws.amazon.com/waf/latest/developerguide/logging.html
[S16]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html
[S17]: https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html
[S18]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/application-load-balancers.html
[S36]: https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html
[S37]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-high-level-settings.html
[S43]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html
[S44]: https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html
[S45]: https://docs.aws.amazon.com/amplify/latest/userguide/WAF-integration.html
[S46]: https://docs.aws.amazon.com/amplify/latest/userguide/customize-your-app-firewall-custom.html
[S47]: https://docs.aws.amazon.com/amplify/latest/userguide/pricing.html
[S48]: https://docs.aws.amazon.com/amplify/hosting/userguide/WAF-integration.html
[S49]: https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-distribution-security.html
[S50]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html
[S51]: https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-security-analytics.html
[S52]: https://docs.aws.amazon.com/waf/latest/developerguide/waf-api-security.html
[S53]: https://docs.aws.amazon.com/amplify/hosting/userguide/waf-pricing.html
[S54]: https://docs.aws.amazon.com/lightsail/2016-11-28/api-reference/API_UpdateDistribution.html
