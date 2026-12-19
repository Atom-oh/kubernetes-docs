# WAF and Origin Protection Quiz

> **Last Updated**: December 19, 2026

[Read the chapter and primary sources](../../security/14-waf-edge-api-security.md)

### 1. Which API Gateway resource supports the documented direct WAF association?

- A) REST API
- B) Every HTTP API
- C) Every WebSocket API
- D) Any NLB listener

<details>
<summary>Show Answer</summary>

**Answer: A) REST API**

**Explanation:** Use the supported-resource list. CloudFront protection in front of a resource is different from direct association.

</details>

### 2. What happens after an early broad Allow matches?

- A) Later rules always continue
- B) Evaluation terminates, possibly skipping later protection
- C) Only Count rules stop
- D) Default Block always overrides it

<details>
<summary>Show Answer</summary>

**Answer: B) Evaluation terminates, possibly skipping later protection**

**Explanation:** Allow and Block terminate; Count continues. Review rule priority and narrowly scoped exceptions.

</details>

### 3. Which body-limit comparison is correct?

- A) ALB always inspects 64 KB
- B) All resources have identical limits
- C) ALB defaults to 8 KB and AppSync is fixed at 8 KB; CloudFront defaults to 16 KB; both ALB and CloudFront can be raised to 64 KB
- D) Body limits equal upload limits

<details>
<summary>Show Answer</summary>

**Answer: C) ALB defaults to 8 KB and AppSync is fixed at 8 KB; CloudFront defaults to 16 KB; both ALB and CloudFront can be raised to 64 KB**

**Explanation:** Per the AWS WAF body inspection page, ALB defaults to 8 KB with settings of 16, 32, 48 or 64 KB, while AppSync stays fixed at 8 KB. Inspection sizes are distinct from application upload limits; gRPC body inspection is also excluded in the AWS documentation.

</details>

### 4. Does oversize MATCH always block the request?

- A) Yes, regardless of action
- B) Yes, even inside NOT
- C) Yes, even after an earlier Allow
- D) No; it matches the statement and final behavior depends on action/composition

<details>
<summary>Show Answer</summary>

**Answer: D) No; it matches the statement and final behavior depends on action/composition**

**Explanation:** Check action, logical composition and earlier terminating rules. MATCH is not an independent Block action.

</details>

### 5. Why is the CloudFront address range insufficient to identify your distribution?

- A) Other CloudFront paths can use the same infrastructure
- B) CloudFront cannot use HTTPS
- C) ALB has no listener rules
- D) All origin headers are cryptographic signatures

<details>
<summary>Show Answer</summary>

**Answer: A) Other CloudFront paths can use the same infrastructure**

**Explanation:** Combine network restrictions with a protected origin-header/listener condition or supported VPC-origin design, and test bypasses.

</details>

### 6. What happens to a direct forwarded-IP statement when its header is absent, without an enclosing NOT?

- A) Fallback always blocks
- B) The statement has no match; absence differs from malformed fallback
- C) The header is automatically authenticated
- D) It always uses the last address

<details>
<summary>Show Answer</summary>

**Answer: B) The statement has no match; absence differs from malformed fallback**

**Explanation:** Missing headers do not invoke malformed fallback. An enclosing NOT could invert a no-match result into a match. Geo/ASN/rate use the first address; IP sets use their configured FIRST/LAST/ANY selection.

</details>

### 7. Which statement about rate rules is correct?

- A) They are exact per-second quotas
- B) Changing the window preserves every counter
- C) Tracking is approximate and relevant setting changes reset counters
- D) Client-controlled aggregation keys prevent evasion

<details>
<summary>Show Answer</summary>

**Answer: C) Tracking is approximate and relevant setting changes reset counters**

**Explanation:** Test window, aggregation, resets, shared NAT and attacker-controlled key variation; enforce business quotas in the application.

</details>

### 8. What does WAF log redaction automatically establish?

- A) All sampled requests are redacted
- B) No sensitive data can appear anywhere
- C) No log loss is possible
- D) Only configured log-field handling; sampling/data protection need separate review

<details>
<summary>Show Answer</summary>

**Answer: D) Only configured log-field handling; sampling/data protection need separate review**

**Explanation:** Inspect actual collected data. Log redaction does not automatically protect request sampling or Security Lake collection.

</details>

### 9. A data-center origin sits behind CloudFront. How should its perimeter firewall build the allow list?

- A) Reference the managed prefix list `com.amazonaws.global.cloudfront.origin-facing` directly
- B) Allow every range in `ip-ranges.json` whose service is `CLOUDFRONT`, both IPv4 and IPv6
- C) Build an address object from the `CLOUDFRONT_ORIGIN_FACING` entries in `ip-ranges.json` and update it automatically
- D) Allow only the client IPs in `X-Forwarded-For`

<details>
<summary>Show Answer</summary>

**Answer: C) Build an address object from the `CLOUDFRONT_ORIGIN_FACING` entries in `ip-ranges.json` and update it automatically**

**Explanation:** The managed prefix list is a VPC resource that an on-premises firewall cannot reference. Take both `prefixes` and `ipv6_prefixes`; the `AmazonIpSpaceChanged` SNS topic fires on any AWS range change, so the automation must filter for this service and diff before it changes the firewall. Pair it with a secret origin header or origin mTLS, because the ranges admit every distribution (section 2, Option C).

</details>

### 10. An AI Security call to Amazon Bedrock fails under the default rule actions. What happens to the message?

- A) It is blocked, because `Guardrails_CallFailed` blocks by default (fail-closed)
- B) It passes unassessed and is labeled `guardrails:call_failed` (fail-open)
- C) AWS WAF holds the message and retries until Amazon Bedrock answers
- D) AWS WAF queues the message until the Bedrock quota resets

<details>
<summary>Show Answer</summary>

**Answer: B) It passes unassessed and is labeled `guardrails:call_failed` (fail-open)**

**Explanation:** A failed call adds `guardrails:call_failed` plus a reason label, and `Guardrails_CallFailed` counts by default, so the message passes. Overriding it to Block blocks messages for as long as calls fail, including throttling and the pauses of up to a minute after repeated failures. Alarm on the `call_failed` label metrics either way (section 8).

</details>

### 11. A managed rule blocks a WebSocket handshake with `403`. Which fix keeps every other rule, including the rest of that rule group, inspecting the handshake?

- A) Add an Allow rule for `Upgrade: websocket` ahead of the managed rule groups, as in the AWS sample
- B) Remove the managed rule group that contains the blocking rule
- C) Raise the web ACL body inspection size limit so the handshake fits
- D) Override only the blocking rule to Count, then, after the group, block requests carrying its label that are not the handshake

<details>
<summary>Show Answer</summary>

**Answer: D) Override only the blocking rule to Count, then, after the group, block requests carrying its label that are not the handshake**

**Explanation:** Find the blocking rule from `terminatingRuleId` in the logs. The added rule blocks requests carrying that label unless they match the WebSocket path, `GET` and `Upgrade: websocket`, so no rule ends evaluation for a legitimate handshake and the other managed and rate-based rules still inspect it. The upgrade header is client-controlled and an Allow ends evaluation, so A skips every later managed and rate-based rule for any request carrying it (section 8).

</details>

### 12. New KnownBadInputs rules for a fresh CVE ship in a new static version. What is the safe path to Block?

- A) Use the default version, because emergency rules ship with the Block action
- B) Pin the latest static version with every rule for the CVE, review in Count, override to Block, and patch
- C) Pin the first static version that adds a rule for the CVE, then override it to Block
- D) Replace the managed rules with one broad regex rule in Block for the CVE

<details>
<summary>Show Answer</summary>

**Answer: B) Pin the latest static version with every rule for the CVE, review in Count, override to Block, and patch**

**Explanation:** Recent rules for a fresh CVE ship in a new static version with the Count action, sometimes across several versions: 1.28 added three rules for CVE-2026-114938 and 1.29 added a fourth, so pin the latest static version that contains every rule according to the changelog. The bulletin states these rules give only partial coverage, so patching is the complete fix (section 8).

</details>
