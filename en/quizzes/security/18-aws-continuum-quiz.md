# AWS Continuum quiz

> **Last Updated**: December 15, 2026

[Read the chapter](../../security/18-aws-continuum.md)

### 1. In Continuum code vulnerabilities, what is an issue?

- A) Any raw scanner result that Continuum ingests from your existing security tools
- B) A confirmed finding promoted to a work item with evidence and patches
- C) A GitHub issue that Continuum opens in the repository after every completed scan
- D) A Security Hub finding forwarded by the collector

<details>
<summary>Show Answer</summary>

**Answer: B) A confirmed finding promoted to a work item with evidence and patches**

**Explanation:** A finding is a single reported vulnerability that Continuum validates for exploitability. A confirmed finding is promoted to an issue, which carries severity, validation evidence and the patches Continuum produces. The environment, integration, collector and scan are the other resources in the API reference.

</details>

### 2. A team in Seoul wants to run Continuum penetration tests from Asia Pacific (Seoul). Which statement is correct as of December 15, 2026?

- A) Not offered in Seoul
- B) Seoul access requires a gated preview request through the Continuum preview page
- C) It is available in Seoul only in the new Continuum console experience
- D) Yes, through the AWS Security Agent console and API

<details>
<summary>Show Answer</summary>

**Answer: D) Yes, through the AWS Security Agent console and API**

**Explanation:** The September 30, 2026 post added Seoul, and the AWS Security Agent resilience page lists 15 Regions including ap-northeast-2. The comparison page lists the Continuum console's penetration testing Regions as US East (N. Virginia) and US West (Oregon).

</details>

### 3. Where is Continuum for code vulnerabilities generally available?

- A) All commercial AWS Regions where AWS Security Hub is available
- B) The 15 Regions where penetration testing is offered
- C) US East (N. Virginia) and US West (Oregon)
- D) US East (N. Virginia), US West (Oregon) and Asia Pacific (Seoul)

<details>
<summary>Show Answer</summary>

**Answer: C) US East (N. Virginia) and US West (Oregon)**

**Explanation:** The October 22, 2026 launch blog states availability in US East (N. Virginia) and US West (Oregon). The regional API catalog does not list the Continuum code APIs for ap-northeast-2.

</details>

### 4. The October 22 announcement says you can switch code vulnerabilities from Learn mode to Enforce mode. What does the current API reference show?

- A) Patch creation, focus mode and issue budget settings, but no Enforce setting
- B) An operatingMode field with LEARN and ENFORCE values on each environment
- C) Enforce mode is already the default for every newly created environment
- D) Enforce mode is turned on per pull request by adding a GitHub label to it

<details>
<summary>Show Answer</summary>

**Answer: A) Patch creation, focus mode and issue budget settings, but no Enforce setting**

**Explanation:** The update-environment reference exposes patchCreationPolicy (ENABLED or DISABLED), focusMode, issueBudget and network.allowedDomains. The launch blog says every fix currently requires human approval. Treat Enforce as announced, not configurable.

</details>

### 5. How does Continuum read Kubernetes state from a connected EKS cluster?

- A) An agent DaemonSet that Continuum installs in kube-system with a read-only service account
- B) A public cluster endpoint restricted to AWS-owned IP address ranges
- C) Through the EKS cluster communication service with read-only RBAC
- D) VPC peering between a Continuum-managed VPC and the cluster VPC

<details>
<summary>Show Answer</summary>

**Answer: C) Through the EKS cluster communication service with read-only RBAC**

**Explanation:** The user guide says there is no public endpoint, no VPC peering and no agent. Access is a trust-only role `ContinuumKubernetesReader-<collector-id>`, an access entry to the continuum:readers group and a get/list/watch ClusterRole without Secrets.

</details>

### 6. Why should the Envoy Gateway settings file never contain literal credentials when a cluster is connected to Continuum?

- A) The collector keeps that file in full
- B) Continuum rewrites the file to remove routing settings it does not need
- C) Envoy Gateway rejects it
- D) The file is published to Security Hub as part of each finding

<details>
<summary>Show Answer</summary>

**Answer: A) The collector keeps that file in full**

**Explanation:** The collector reads specific ConfigMaps by name and keeps only routing settings, except the Envoy Gateway settings file, which it keeps in full. Reference a Kubernetes Secret with valueFrom instead.

</details>

### 7. Continuum reports that a vulnerable handler is not reachable from the internet. How should you treat that result?

- A) As proof that no network path to the handler exists
- B) As equivalent to a Network Scanning finding from AWS-owned IP addresses
- C) As a penetration test result
- D) As a prioritization signal reasoned from configuration

<details>
<summary>Show Answer</summary>

**Answer: D) As a prioritization signal reasoned from configuration**

**Explanation:** The Adding AWS context page says Continuum does not perform a formal network reachability proof. Keep path tests, such as the direct-origin test from chapter 13, for proof.

</details>

### 8. With no customer policy, which packages does Continuum for software supply chain block?

- A) Any package that has at least one CVE with a published severity
- B) Packages listed in the CISA KEV catalog, which are blocked by default
- C) Packages matched by the malicious-package baseline
- D) None without a customer policy

<details>
<summary>Show Answer</summary>

**Answer: C) Packages matched by the malicious-package baseline**

**Explanation:** The baseline is always on, always ENFORCE and cannot be turned off. KEV and INSPECTOR_SEVERITY block only if you add a rule that uses them.

</details>

### 9. A supply chain rule in AUDIT mode matches a package and no exception applies. What is the decision?

- A) Evaluated action DENY, enforcement action ALLOW
- B) Evaluated action ALLOW, enforcement action DENY, reason NO_DENY_MATCH
- C) Both actions DENY
- D) No decision is recorded, because AUDIT rules are only logged in CloudWatch

<details>
<summary>Show Answer</summary>

**Answer: A) Evaluated action DENY, enforcement action ALLOW**

**Explanation:** AUDIT shows what would be blocked without stopping installs. The reason is POLICY_RULE_MATCHED, and your client acts on the enforcement action only.

</details>

### 10. What does Continuum for agents (gated preview) do with agents running on Amazon EKS?

- A) Deletes unregistered agents
- B) Moves agent Pods to Fargate to isolate them from other workloads
- C) Rewrites each agent's IAM role to remove permissions beyond its intended job
- D) Publishes them to AWS Agent Registry for owners to claim

<details>
<summary>Show Answer</summary>

**Answer: D) Publishes them to AWS Agent Registry for owners to claim**

**Explanation:** Per the December 1, 2026 announcement it inventories agents across AWS, Azure and Google Cloud with identity, permissions, models and tools, and publishes EKS agents to AWS Agent Registry. It is in gated preview in four Regions, not including Seoul.

</details>

### 11. Your app runs behind CloudFront, a VPC origin and an internal ALB. Which penetration test setup follows this course's conventions?

- A) Switch the ALB to internet-facing for the duration of the test window
- B) Test through the CloudFront domain; leave the ALB rules unchanged
- C) Temporarily add 0.0.0.0/0 to the ALB security group and remove it afterwards
- D) Assign a public IP to one Pod so the tester can reach it directly

<details>
<summary>Show Answer</summary>

**Answer: B) Test through the CloudFront domain; leave the ALB rules unchanged**

**Explanation:** Testing the CloudFront domain exercises the real public path, including AWS WAF. For internal-only services, use the VPC configuration and record any ingress exception with an owner and an expiry.

</details>

### 12. What does the AWS Security Agent resilience page say about inference for penetration testing in Asia Pacific (Seoul)?

- A) Inference stays in Seoul
- B) It uses no model inference
- C) It uses global cross-Region inference across commercial Regions
- D) An SCP can keep it in Seoul

<details>
<summary>Show Answer</summary>

**Answer: C) It uses global cross-Region inference across commercial Regions**

**Explanation:** Mumbai, Seoul, Singapore and Sao Paulo use global cross-Region inference. For penetration testing, cross-Region inference is always on and SCPs do not change the routing. Weigh this against data residency requirements.

</details>

### 13. Which statement about pausing and resuming penetration test runs is correct?

- A) Resumable within 7 days of creation; CI/CD runs cannot pause
- B) Any run can be resumed at any time, as long as its findings are kept
- C) Only CI/CD runs can be paused
- D) A run ended with Stop run can be resumed later with new credentials

<details>
<summary>Show Answer</summary>

**Answer: A) Resumable within 7 days of creation; CI/CD runs cannot pause**

**Explanation:** The AWS Security Agent guide counts the 7 days from creation. A run ended with Stop run cannot be resumed; pipelines start a new run for each change.

</details>
