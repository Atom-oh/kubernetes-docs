# AWS Continuum: Validated Exposure Management for EKS Teams

> **Review basis**: AWS Continuum User Guide, AWS Continuum API and AWS CLI references, AWS Security Agent User Guide, the AWS Continuum product, FAQ and pricing pages, the AWS News Blog launch post for code vulnerabilities and AWS What's New posts from June 17 to December 1, 2026. Press coverage was not used.
> **Last Updated**: December 15, 2026
> **Lab boundary**: Desk exercise only. This chapter creates no Continuum environment, collector, integration, penetration test, IAM role, EKS access entry, load balancer or security group, and sends no traffic to any system. The commands and manifests quoted below are for reading.
> **Verification status**: The pages listed under References were read on December 15, 2026, in full or in the sections cited (long pages such as the CI/CD pipeline guide and the EKS onboarding page were read in part), and Region availability was checked against the AWS regional services API catalog (Continuum code APIs are listed in `us-east-1`; AWS Security Agent APIs, including `ResumePentestJob`, are listed in `ap-northeast-2`). **Not verified**: a configuration setting for an Enforce mode in code vulnerabilities (the API reference has none, see [section 1](#what-is-continuum)); whether a collector can supply AWS context for workloads in a Region where code vulnerabilities is not offered; how Continuum for agents discovers agents on EKS; the Regions of the runtime container images and of the OpenAI Daybreak integration; the number of inference units one package evaluation consumes. Nothing was deployed or measured.

AWS Continuum is a security service that discovers, prioritizes, validates and remediates exposures. It does not replace the detectors you already run. It takes their findings and its own scan results, checks which ones are exploitable in your environment, ranks them by business impact and proposes a fix. This chapter explains the service model, records what is generally available and where as of December 15, 2026, and shows how the parts that touch an EKS platform fit with the rest of this course: [image security](./07-image-security.md), [runtime security](./08-runtime-security.md), [defense in depth and incident response](./13-defense-in-depth-incident-response.md) and [workload identity](./17-eks-workload-identity-migration.md).

## 1. What Continuum is and how it is organized {#what-is-continuum}

AWS announced Continuum on [June 17, 2026](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/), with code vulnerabilities in gated preview. In the same announcement AWS Security Agent penetration testing and code scanning became Continuum penetration testing and Continuum code scanning (preview), and threat modeling started in preview. The [user guide](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html) now describes three documented capabilities (code vulnerabilities, software supply chain in preview and penetration testing), and the [product page](https://aws.amazon.com/continuum/) adds agents, threats and a web app, all in preview.

For code vulnerabilities, the [API and CLI reference](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html) defines six resources:

| Term | Meaning in Continuum | Closest idea in this course |
| --- | --- | --- |
| Environment | Unit of analysis: the code sources you select, an operating policy that governs scanning and patch creation, and the state of Continuum's work | A scoped application boundary, like a namespace plus its repositories |
| Integration | Connection to a source provider. The user guide lists GitHub, GitLab and Amazon S3 | A read credential for a repository |
| Collector | Registers AWS Config in your account and forwards infrastructure state to associated environments | An inventory feed, comparable to what Security Hub reads |
| Scan | Builds the selected source and analyzes it | A CI security scan |
| Finding | One reported vulnerability, which Continuum validates for exploitability | A scanner result |
| Issue | A confirmed finding promoted to a work item with severity, validation evidence and patches | A ticket with proof attached |

Penetration testing uses its own resources. In the AWS Security Agent console a test belongs to an agent space; in the Continuum console it belongs to an environment. Each console keeps its own data, so [manage one application's tests in one console](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html).

The word "mode" appears in four unrelated places. Keep them apart when you write a runbook:

| Where | Modes | What the source says |
| --- | --- | --- |
| Code vulnerabilities | Learn, then Enforce | The [October 22, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) says Continuum starts in Learn mode, proposing fixes you approve, and that you switch to Enforce mode when you trust its precision. The [launch blog](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) published the same day says every fix requires human approval and that choosing autonomous actions is coming "in the future". The [`update-environment` reference](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html) exposes `patchCreationPolicy` (`ENABLED` or `DISABLED`), `focusMode`, `issueBudget` and a network allow list, but no Enforce setting. Treat Enforce as announced, not configurable |
| Threats (gated preview) | learn mode and enforce mode per response type | Each response type starts in learn mode with human approval of each action ([December 1, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)) |
| Software supply chain (preview) | `AUDIT` or `ENFORCE` per rule | `AUDIT` reports what would be blocked without blocking. The malicious-package baseline always runs in `ENFORCE` ([concepts](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)) |
| GuardDuty optional threat detection rules for Runtime Monitoring (Custom Detection Rules; not Continuum) | Dry run or live | Covered in [chapter 13](./13-defense-in-depth-incident-response.md#detection-evidence) |

## 2. Capability status and Regions {#capability-status}

Status as of December 15, 2026. "Not listed" means the announcement or user guide names Regions and Asia Pacific (Seoul) is not among them.

| Capability | Status and dates | Regions | Asia Pacific (Seoul) |
| --- | --- | --- | --- |
| Penetration testing, on demand (formerly AWS Security Agent) | Generally available. Six more Regions on [September 30, 2026](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/). A new Continuum console experience on [December 1, 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/) | 15 Regions through the AWS Security Agent console and API ([list](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)). The Continuum console experience: US East (N. Virginia) and US West (Oregon) | **Available** through the AWS Security Agent console and API only |
| Continuous penetration testing from CI/CD | Public preview [October 5, 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/); generally available December 1, 2026 | The 15 penetration testing Regions | **Available** in the AWS Security Agent console. The [comparison page](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html) lists it as not available in the Continuum console |
| Threat modeling (STRIDE) | Preview June 17, 2026; generally available December 1, 2026 | The 15 penetration testing Regions | **Available** through the AWS Security Agent console and API |
| Pause and resume a test run | [November 19, 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/) | All penetration testing Regions | **Available** in the AWS Security Agent web app and through the `StopPentestJob` and `ResumePentestJob` APIs; not in the Continuum console. The user guide distinguishes **Pause run**, which can be resumed, from **Stop run**, which cannot |
| Task-hour estimate before a run | [November 20, 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/) | All penetration testing Regions | **Available**, AWS Security Agent console only |
| Code vulnerabilities | Gated preview June 17, 2026; [generally available October 22, 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) | US East (N. Virginia) and US West (Oregon), per the [launch blog](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) | **Not available** (the Continuum code APIs are not listed for `ap-northeast-2`) |
| Code scanning (formerly AWS Security Agent code scanning) | Preview, June 17, 2026 | The comparison page lists code review as preview in the AWS Security Agent console and not available in the Continuum console | Not stated in the announcement; the AWS Security Agent code review APIs are listed for `ap-northeast-2` |
| Code vulnerabilities with OpenAI Daybreak | [December 1, 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/) | The announcement points to the AWS Region table | Not stated |
| Software supply chain: package blocking | Public preview [December 1, 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/) | US East (N. Virginia), US West (Oregon), Europe (Frankfurt) | Not listed |
| Software supply chain: secure-by-design runtime container images | Gated preview December 1, 2026 | Not stated in the announcement | Not stated |
| Agents | Gated preview [December 1, 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/) | US East (N. Virginia), US West (Oregon), Europe (Frankfurt), Europe (Ireland) | Not listed |
| Threats | Gated preview [December 1, 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/) | US East (N. Virginia), US West (Oregon), Europe (Frankfurt) | Not listed |
| Web app | Gated preview [December 1, 2026](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/) | US East (N. Virginia), US West (Oregon), Europe (Frankfurt), Europe (Ireland) | Not listed |

The September 30 post names the new Regions inconsistently (for example "US East (Columbus)" in one paragraph and "US East (Ohio)" in the next). Use the Region list on the [AWS Security Agent resilience page](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html), which includes `ap-northeast-2`.

Gated preview means you request access through the [Continuum preview page](https://pages.awscloud.com/continuum-Preview.html); AWS decides who gets in. Do not plan production controls on a gated preview capability.

Pricing, as shown on the [pricing page](https://aws.amazon.com/continuum/pricing/) on December 15, 2026 (USD): penetration testing is $50 per task-hour, metered per second, and the same rate applies to continuous tests and threat modeling. Task-hours add up across parallel tasks, so they usually exceed the wall-clock duration. Code vulnerabilities charges a monthly context fee per protected lines of code ($200 per million for the first 10 million) plus an inference fee of $10 per Continuum inference unit. Supply chain blocking is billed per package evaluation, in the same inference units. The page also lists a 2-month free trial for new penetration testing customers (up to 400 task-hours per trial month) and a 30-day free trial per account for supply chain. Check the page before you budget.

## 3. Where Continuum touches an EKS platform {#eks-integration}

### 3.1 AWS context: the collector and the read-only EKS connection

Continuum ranks a finding by what an attacker could reach from it, so it needs your infrastructure. You enable one [collector](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html) in the account and Region where your code runs (the [quota](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html) is one collector per account per Region). It gathers AWS Config resources, including EKS clusters, Fargate profiles and node groups, IAM roles and OIDC providers, Elastic Load Balancing listeners and target groups, CloudFront distributions, AWS WAF web ACLs and GuardDuty detectors. It also gathers Lambda data, EKS Kubernetes objects and ECR container images. An environment uses the inventory only after you associate the collector and pass a customer-managed role that trusts `continuum.amazonaws.com`, conditioned on `aws:SourceAccount` and `aws:SourceArn`. Cross-account collection also needs a grant in the collector's resource policy.

The user guide is careful about what the reachability result means: Continuum reasons over security groups, routes and load balancer configuration, and "does not perform a formal network reachability proof". Treat it as a prioritization signal. For proof that a path is or is not exposed, keep the tests from [chapter 13](./13-defense-in-depth-incident-response.md#traffic-inventory).

To see inside the cluster, [connect the EKS cluster](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html). The design matches the least-privilege pattern taught in [chapter 02](./02-kubernetes-auth-authz.md):

| Element | What it is | What to check |
| --- | --- | --- |
| Reader IAM role | `ContinuumKubernetesReader-<collector-id>`, created by the console, trust only, no permissions policy | One per account. Deleting it revokes access |
| EKS access entry | Maps the role to the Kubernetes group `continuum:readers`. The cluster must use `API` or `API_AND_CONFIG_MAP` authentication mode | The change from `CONFIG_MAP` is one-way |
| ClusterRole `continuum-reader` | `get`, `list`, `watch` on Pods, workloads, Services, EndpointSlices, Ingress, Gateway API, NetworkPolicies, RBAC, admission webhooks and the CRDs of Cilium, Calico, Istio, Envoy Gateway, kgateway, NGINX Gateway Fabric and Kyverno ClusterPolicies | No write verbs, no Secrets |
| Named ConfigMaps | `get` on `amazon-vpc-cni` in `kube-system` always, and on the Cilium, Istio, ingress-nginx or Envoy Gateway ConfigMap if you run them | The collector can read only these ConfigMaps, by name, and keeps only the settings that control traffic routing, except the Envoy Gateway settings file, which it keeps in full. Reference Secrets with `valueFrom`; never put credentials in it as literals |

Continuum reaches the cluster through the Amazon EKS cluster communication service: "no public endpoint, no VPC peering, and no agent to install". A private-only cluster stays private; you need a host with a path to the private endpoint only to apply the RBAC once. The mapping step from the user guide:

```bash
# From the user guide. Read only; this chapter does not run it.
aws eks create-access-entry \
    --region region \
    --cluster-name cluster \
    --principal-arn arn:aws:iam::account-id:role/ContinuumKubernetesReader-collector-id \
    --kubernetes-groups continuum:readers \
    --type STANDARD
```

Because the reader sees NetworkPolicies, mesh AuthorizationPolicies and Kyverno ClusterPolicies, Continuum can account for the controls from [chapter 04](./04-network-policies.md), the [service mesh chapters](../service-mesh/istio/README.md) and [chapter 01](./01-kyverno-policy-management.md) when it assesses reachability. A NetworkPolicy that your CNI does not enforce still looks like a policy in this inventory, so verify enforcement as chapter 04 describes.

For Seoul users this matters: the collector goes in the Region where the code runs, and code vulnerabilities is offered in N. Virginia and Oregon only. The user guide does not say whether a collector can feed context for workloads that run only in Seoul.

### 3.2 Agents running on EKS (gated preview)

Per the [December 1, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/), Continuum for agents finds AI agents across AWS, Microsoft Azure and Google Cloud, "including the shadow agents no one registered", with no tagging, registration or code change. For each agent it shows identity, permissions, models and tools, with evidence. Agents running on Amazon EKS are published to AWS Agent Registry, a capability of Amazon Bedrock AgentCore, where owners can claim them.

For an EKS team, the useful question is the permissions column: the effective AWS permissions of an agent Pod that still relies on the node IAM role are the node role's. Moving agents to per-workload identity, as in [chapter 17](./17-eks-workload-identity-migration.md), is what makes this inventory meaningful. The detection method is not documented in what we read.

### 3.3 Packages and MCP servers in build pipelines and AI coding agents (preview)

Continuum for software supply chain returns an allow or deny decision for a package before it is installed ([user guide](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html)). The [announcement](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/) says it checks open-source packages **and MCP servers**, and that you can connect it to developer workstations, build pipelines and AI coding agents. The documented ecosystems are cargo, gem, Go, Maven, npm, NuGet (on Linux) and pip; MCP servers appear in the announcement only.

What blocks by default and what does not, per the [concepts page](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html):

- The **malicious-package baseline** is service managed, always on, always `ENFORCE`, and cannot be turned off. An Amazon behavioral detection engine identifies the packages it blocks; the announcement adds that Amazon Inspector has contributed more than 195,000 reports to the OpenSSF Malicious Packages database.
- Known exploited vulnerabilities (`KEV`) and Inspector severity (`INSPECTOR_SEVERITY`) block **only if you add a rule** that uses them. One customer-managed policy per account per Region, five rules per policy.
- An exception needs a justification and expires within 365 days. An exception on the baseline lets a known-malicious package install.
- Protection covers only the installs that go through Continuum. The Continuum CLI "is not a sandbox", and an install run another way is not checked.
- When the only unsuppressed match is an `AUDIT` rule, the decision records the reason `POLICY_RULE_MATCHED`, evaluated action `DENY` and enforcement action `ALLOW`. Clients act on the enforcement action only ([concepts](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)).
- Each decision records the package URL, the caller principal, the decision and its evidence, kept 45 days.

This is a pre-install gate. It complements, and does not replace, the image scanning, signing and admission controls in [chapter 07](./07-image-security.md). The runtime container images (Python, Node.js, Java and Go, built on Amazon Linux 2027) are in gated preview and free during preview.

The [coding agent plugin](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html) for Claude Code and Codex lets an agent connect a repository, explain results and prepare fixes through `aws continuum` commands with your own credentials; you approve every AWS change and every pull request. The OpenAI Daybreak integration brings a finding and its evidence into Codex.

### 3.4 Penetration testing an EKS application without exposing it

The penetration tester can reach applications in AWS, on premises or in other clouds, and private applications in a VPC ([FAQ](https://aws.amazon.com/continuum/faqs/)). Two policy-safe ways to aim it at an EKS service:

1. **Through the public entry point you already have.** In this course that is CloudFront with a VPC origin to an internal ALB. Testing the CloudFront domain exercises the same path an attacker sees, including AWS WAF. Do not add the tester's security group to the internal ALB that serves as the VPC origin; that ALB admits only the CloudFront VPC origin.
2. **Inside the VPC for internal-only services.** For a [private target](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html), you pick the VPC, subnets and a security group, and the test runs from resources in those subnets. The security group needs outbound access to the target. In a design that admits only named security groups, the target's ingress rule then has to admit that group: record it as a time-bound exception with an owner, as chapter 13 recommends, and remove it after the run. Never open the target to `0.0.0.0/0` for a test.

Either way you first prove ownership of the target domain with a DNS TXT record or a verification file ([AWS Security Blog](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)). For the CI/CD gate, the [pipeline integration](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html) runs after deployment and can block promotion on a finding at or above a severity threshold. It authenticates with OIDC federation to an IAM role; never wildcard the repository part of the `sub` claim in that role's trust policy, the same principle as the `sub` condition of an IRSA trust policy in chapter 17. CI/CD runs cannot be paused or resumed, because the pipeline starts a new run for each change, and a manual run can be [resumed within 7 days of its creation](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html).

### 3.5 Security Hub, GuardDuty and Inspector

The June 17 and October 22 announcements say Continuum "works alongside" GuardDuty and Security Hub. What the sources actually describe:

| Service | Its job | How Continuum relates |
| --- | --- | --- |
| AWS Security Hub | Aggregates findings, correlates exposures, ranks by resource criticality | The Continuum web app (gated preview) combines Continuum findings with Security Hub findings. Security Hub changes through December 2026 are in [chapter 13](./13-defense-in-depth-incident-response.md#detection-evidence) |
| Amazon GuardDuty | Threat detection, including EKS Runtime Monitoring ([chapter 08](./08-runtime-security.md)) | Continuum for threats (gated preview) integrates GuardDuty, CloudTrail and AWS Config signals; in preview it can quarantine compromised IAM credentials and isolate EC2 instances. The collector inventories GuardDuty detectors |
| Amazon Inspector | Vulnerability management for EC2, ECR and Lambda | Supply chain rules can match on the `INSPECTOR_SEVERITY` signal, a package's highest vulnerability rating. Inspector also contributed the malicious-package reports cited in the supply chain announcement |

Code vulnerabilities also ingests findings from your existing tools, so it sits after the scanners, not beside them.

## 4. What leaves your account {#data-flows}

Before you connect anything, list the data each capability receives. The facts below come from the [data protection page](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html), the FAQ and the pages linked above.

| Data | Where it goes | Source detail |
| --- | --- | --- |
| Source code | Continuum reads it from GitHub, GitLab or an S3 bucket in the same account and Region, through an IAM role, and builds it for the scan | GitLab works only with private groups and projects; the [GitLab integration security page](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html) gives the reason: a patch discloses the vulnerability to anyone who can read the repository |
| AWS and cluster inventory | The collector sends AWS Config resources, Lambda data, ECR container images and the Kubernetes objects the read-only role allows (no Secrets; only the named ConfigMaps, with the Envoy Gateway settings file kept in full) to the environments it is authorized for | Adding AWS context and EKS onboarding pages |
| Build-time network access | The environment's `allowedDomains` list (up to 50) controls domains reachable for dependency resolution | `update-environment` reference |
| Exploit validation | Continuum runs reproducible exploits in an isolated sandbox and attaches proof-of-concept code and steps to the issue and the pull request | Anyone who can read the pull request sees the proof |
| Model inference (code vulnerabilities, penetration testing) | Cross-Region inference within your geography; requests from the United States stay in the United States. For penetration testing it is always on and SCPs do not change the routing | In Asia Pacific (Mumbai), Asia Pacific (Seoul), Asia Pacific (Singapore) and South America (São Paulo), AWS Security Agent uses **global** cross-Region inference, which can route to any commercial Region ([resilience page](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)). Weigh this against the September 30 post's data-residency framing |
| Penetration test logs | CloudWatch in your account | FAQ |
| Package decisions | Package URL, caller principal, decision and evidence, kept 45 days | Supply chain does not use content to train models |
| Service improvement | Continuum currently collects no content for service improvement; for code vulnerabilities you can opt out in advance with an AWS Organizations AI services opt-out policy | Data protection page |

## 5. Desk exercise: one finding through Learn mode {#desk-exercise}

The scenario is fictional. No resource is created and no traffic is sent.

**Setting.** `orders-api` runs on an EKS cluster in US West (Oregon), behind CloudFront, a VPC origin and an internal ALB. Its Pods use an EKS Pod Identity role that can read one S3 bucket of order exports. Node IMDS hop limit is 1. The repository is private on GitHub, and the cluster is connected with the read-only access described in section 3.1.

**Step 1: the finding.** An existing scanner reported a server-side request forgery in `orders-api`'s image-proxy handler. Continuum ingests it as a finding. Write down: file and line, CWE, the scanner's severity, and whether the handler is reachable without authentication.

**Step 2: context.** From the inventory, trace the path: CloudFront -> VPC origin -> internal ALB -> target group binding -> Pods. Then the blast radius: the Pod's role reaches the export bucket; IMDS is not reachable from the Pod; a NetworkPolicy limits egress to the payment service and the S3 endpoint. Which of these facts would raise or lower the priority? Which of them is a configuration claim that Continuum reasons over, not a proven path?

**Step 3: validation.** Continuum assigns an evidence level and, where it can reproduce the issue, runs the exploit in its sandbox. Decide what evidence your team requires before a fix is reviewed: a static proof, a reproduced exploit, or a penetration test of the deployed path through CloudFront.

**Step 4: the issue and the patch.** The finding is promoted to an issue with severity, evidence and a patch delivered as a pull request. In Learn mode a person reviews and merges it; Continuum tracks the pull request, and once all requests for the latest remediation run merge into their target branches it closes the issue to new findings. Your review checklist: does the patch add an allow list of hosts instead of a deny list, does it pass existing tests, and does it change any Kubernetes manifest, security group or load balancer setting? A patch must not introduce an internet-facing load balancer, a public IP or a `0.0.0.0/0` rule.

**Step 5: guardrails before any move toward Enforce.** Fill in the table. The left two columns come from the API reference; the rest is your policy.

| Guardrail | Available control today | Your decision |
| --- | --- | --- |
| No patches at all for this environment | `patchCreationPolicy: DISABLED` | |
| Pursue only higher-severity findings | `focusMode: FOCUSED` (default `COMPREHENSIVE`) | |
| Bound the work per scan | `issueBudget.maxIssuesPerScan` (1 to 1000; 0 removes the cap) | |
| Limit build-time egress | `network.allowedDomains` | |
| Human approval of every merge | Branch protection in your Git provider (not a Continuum setting) | |
| Which fix classes could ever run unattended | Not configurable in the current API; the launch blog names test coverage, scope bounds and historical success rate as future confidence gates | |
| Rollback owner and time limit | Process control | |

**Step 6: what leaves the account.** For this scenario, list from section 4 which items apply: source code, sandbox exploit, inference location, logs. Decide whether any of them conflicts with your data handling rules before you connect the repository.

**Step 7: close the loop.** After the merge, how do you show the exposure is gone? Point to a re-scan and a penetration test run through CloudFront. Separately, Security Hub Network Scanning should still show no reachable-port findings, which shows the patch opened no new public path; it does not test the CloudFront path itself ([chapter 13](./13-defense-in-depth-incident-response.md#traffic-inventory)).

Discussion points. Step 2: the internal ALB and NetworkPolicy lower the reach, but the CloudFront path still makes the handler internet reachable, and the bucket access is the real impact. Step 5: in this course a reasonable answer keeps `patchCreationPolicy` enabled, keeps branch protection, and allows no unattended class until there is a measured history of merged, non-reverted Continuum patches.

## 6. Limits to keep in mind {#limits}

- Code vulnerabilities, supply chain, agents, threats and the web app are not offered in Asia Pacific (Seoul). Penetration testing is, through the AWS Security Agent console and API.
- Enforce mode for code vulnerabilities is announced but has no setting in the API reference as of December 15, 2026.
- Reachability is reasoned from configuration, not proven.
- Supply chain blocking applies only to installs routed through it; KEV and severity blocking require your own rules.
- Agents, threats and the web app are gated previews: access is by request and behavior may change.

## Continue learning

- [Image security](./07-image-security.md)
- [Runtime security](./08-runtime-security.md)
- [Defense in depth and incident response](./13-defense-in-depth-incident-response.md)
- [Migrate EKS node IAM permissions to IRSA and Pod Identity](./17-eks-workload-identity-migration.md)
- [Chapter quiz](../quizzes/security/18-aws-continuum-quiz.md)

## References

All pages read on December 15, 2026.

- [What is AWS Continuum?](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html)
- [Code vulnerabilities](https://docs.aws.amazon.com/continuum/latest/userguide/code-vulnerabilities.html)
- [Adding AWS context](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html)
- [Connecting an Amazon EKS cluster to AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html)
- [Using AWS Continuum with coding agents](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html)
- [Software supply chain](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html) and [concepts](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)
- [Security for GitLab integrations in AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html)
- [Comparing Continuum for penetration testing and AWS Security Agent](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)
- [Data protection in AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html)
- [AWS Continuum quotas](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html)
- [AWS CLI: continuum](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html) and [update-environment](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html)
- [AWS Security Agent: resilience (Region list)](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html), [create a penetration test](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html), [CI/CD pipeline](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html), [pause and resume](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html)
- [AWS Continuum product page](https://aws.amazon.com/continuum/), [FAQ](https://aws.amazon.com/continuum/faqs/), [pricing](https://aws.amazon.com/continuum/pricing/)
- [AWS Security Blog: AWS Security Agent on-demand penetration testing now generally available](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)
- [AWS News Blog: AWS Continuum for code vulnerabilities is now generally available](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)
- What's New: [June 17](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/), [September 30](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/), [October 5](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/), [October 22](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/), [November 19](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/), [November 20](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/), December 1: [continuous pentest and threat modeling GA](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/), [OpenAI Daybreak](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/), [software supply chain](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/), [agents](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/), [threats](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/), [web app](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/)
