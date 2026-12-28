# 08. Elastic Load Balancing for Envoy: a Managed Envoy Data Plane

> **Last Updated**: December 28, 2026
> **Lab boundary**: Desk exercise only. You write a migration decision record on paper; this chapter creates no proxy, load balancer, CloudFront distribution, security group, IAM role or Kubernetes object, and sends no traffic to any system. The YAML below is for reading, not for applying.
> **Verification status**: The AWS What's New post of November 25, 2026, the *ELB for Envoy User Guide* (what it is, how proxies work, how the proxy runs Envoy, configuration limits, AWS WAF, metrics, logs, encryption, quotas, view proxy metrics, TLS with an ACM certificate, Use ELB for Envoy with Kubernetes, Kubernetes overview and getting started), the Elastic Load Balancing FAQ and pricing pages, the CloudFront VPC origins page, the AWS-owned `elb-envoy-remote-infra-provider` v1.0.0 documentation and CRD reference, the Envoy Gateway v1.10.0 API types, the Network Load Balancer CloudWatch metrics page, and the Envoy xDS protocol, health checking, command line, Wasm, cluster statistics and HTTP connection manager statistics pages were read on December 15, 2026. **Not verified**: that an ELB for Envoy proxy can be a CloudFront VPC origin (the CloudFront page lists only ALB, NLB and EC2 instances, so this chapter treats it as unsupported); how long each node drains during an AWS-applied patch (only the 60-second drain for your own configuration updates is documented); how an existing proxy moves to a newer Envoy minor version; how a target group is used as a proxy target; and any relation to AWS App Mesh end of support. Nothing was deployed or measured. The [Tokyo appendix](#measured-tokyo) at the end, added December 28, 2026, reports the published measurements of a series post and is outside this statement.

After this chapter, you should be able to say what AWS operates and what you still own when Envoy runs as an Elastic Load Balancing (ELB) for Envoy proxy, how configuration reaches the proxy, where it fits next to ALB, NLB, GWLB, VPC Lattice, self-managed Envoy Gateway and an Istio ingress gateway, how an Envoy Gateway install moves its data plane to it, and which facts make a migration a **no-go** today.

This chapter does not re-teach Gateway API objects (see [Kubernetes Gateway API](./04-gateway-api.md)) or the AWS Load Balancer Controller (see [AWS Load Balancer Controller](./03-aws-lb-controller.md)). The course's edge path (CloudFront → VPC origin → internal ALB or NLB) is in [expert workbook 08](./expert/08-cdn-edge-delivery.md#edge-origin-path), edge WAF design in [expert workbook 09](./expert/09-edge-security-waf-ddos.md) and [WAF, Edge and API Security](../security/14-waf-edge-api-security.md). Where L4 and L7 load balancing sit in the cloud is summarized in [Network Fundamentals Part 4](../basics/06-network-fundamentals-part4.md). Sibling chapters on L4 load balancer internals ([expert workbook 10](./expert/10-l3-l4-switching-load-balancing.md)) and WAF rule authoring ([expert workbook 11](./expert/11-waf-rule-engineering.md)) go deeper on those layers.

**Readiness:** a text editor and the AWS and Envoy Gateway documentation. No AWS account is needed. Building this yourself incurs ELB for Envoy hourly and Load Balancer Capacity Unit (LCU) charges, EC2 or EKS charges for targets and the control plane, data transfer, and CloudWatch charges; **that cost and the cleanup are the learner's own**. The product is not offered in Asia Pacific (Seoul) at GA (section 11).

## 1. Read with a question to answer

Numbers and behavior in this chapter come from the pages in the first column. Read each with the question in the last column.

| Read | Why it matters | Question to answer in your own words |
|---|---|---|
| [What is ELB for Envoy?](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [What's New: GA](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) | Scope and responsibility split | Which three items does the user guide list as your responsibility, and which four as the service's? |
| [How the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html), [Envoy configuration](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) | Configuration delivery | Which bootstrap fields are accepted, and what happens to a configuration that passes the API but fails `envoy --mode validate`? |
| [Configuration limits and unsupported features](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) | Extension compatibility | Which Envoy features must you remove before a migration, and which Wasm runtime is the only one accepted? |
| [How proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html), [Restrict access with VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) | Network placement | Can the proxy be `internal`, and is it on the list of resources a CloudFront VPC origin can point to? |
| [Kubernetes overview](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html), [controller migration guide](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md) | EKS path | Why is the migration side by side instead of switching the existing Envoy Gateway install? |
| [Proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html), [Proxy logs](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html) | Evidence | Which ALB metric has no equivalent name, and in which unit is `UpstreamResponseTime` reported? |
| [ELB pricing: ELB for Envoy](https://aws.amazon.com/elasticloadbalancing/pricing/), [Quotas](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html) | Cost and limits | Which LCU dimension grows when you add Wasm or external authorization? |

After reading, draw the request path for one Gateway and mark on it who owns each box: AWS, your platform team, or your application team. Section 4 gives the answer to compare with.

## 2. Why a managed Envoy

Teams that run Envoy themselves as Kubernetes ingress (Envoy Gateway, Contour, an Istio ingress gateway, or plain Envoy) own four kinds of work that have nothing to do with routing:

| Work | What it means for a self-managed fleet |
|---|---|
| **Patching cadence** | Every Envoy security release must be rolled through every proxy, and the OS or node image underneath it too. The repository's [Istio overview](../service-mesh/istio/README.md) shows the pattern: a single Istio security bulletin covered a batch of Envoy vulnerabilities, and the fix is an upgrade you schedule |
| **CVE exposure window** | Between disclosure and your rollout, the edge proxy runs a known-vulnerable binary |
| **Scaling** | Replica counts, HPA, PodDisruptionBudgets, node capacity across Availability Zones, and the NLB in front |
| **Blast radius** | A proxy that shares nodes with workloads shares their kernel; a zero-day in the proxy is a node-level problem |

The usual escape is ALB, which AWS operates and patches. The price is Envoy's programmability: ALB evaluates its own rules and actions, but you cannot load a Lua script, a Wasm filter or an external processing service into it.

ELB for Envoy targets the space between. AWS describes it as running open-source Envoy on **dedicated EC2 instances with Nitro hardware isolation** per load balancer, so "a zero-day in Envoy stays contained to your load balancer", while you **bring your existing Envoy configurations, extensions and control planes** ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)). The product page adds that it uses "the same single-tenant architecture as Application Load Balancer" and has VPC encryption enabled by default ([product page](https://aws.amazon.com/elasticloadbalancing/elbproxy/)). The user guide's own framing is narrower and worth keeping: ALB and NLB "are the right choice for most standard load balancing needs"; ELB for Envoy is for customers who need Envoy's full feature set as a managed service ([what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)).

## 3. What you hand to the service

A **proxy** is the resource you create. It is the single point of contact for clients and runs Envoy with your configuration. At creation you supply ([what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)):

| Input | Notes from the user guide |
|---|---|
| Configuration file | Your Envoy **bootstrap YAML** (`configurationFile`) |
| Configuration archive (optional) | A ZIP of files the bootstrap references, extracted to the directory Envoy sees as its filesystem root. A root `envoy.yaml` in the archive is ignored |
| Proxy version | Envoy major.minor (`proxyVersion`). At launch only `1.40` is accepted; AWS applies patch releases and OS updates within that version |
| Proxy role | IAM role the proxy uses to publish logs and call AWS services (for example Lambda through the `aws_lambda` filter) |
| Subnets | At least two, in different Availability Zones of one VPC |
| Security groups | At least one |
| IP addressing | Separate IPv4 and IPv6 settings (section 5) |

Configuration then reaches Envoy in one of three ways, all on the same fleet ([how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)):

1. **Static bootstrap** through the console, AWS CLI (`aws elb-proxy`) or CloudFormation (`AWS::ElasticLoadBalancingProxy::Proxy`). You change it by updating the proxy.
2. **Your own xDS control plane.** The bootstrap declares the control-plane cluster in `static_resources` and points `dynamic_resources` (LDS, CDS or ADS) at it. "You run your own xDS control plane; ELB for Envoy doesn't provide one" ([Envoy configuration](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)).
3. **Envoy Gateway on Amazon EKS**, where the remote infrastructure provider creates the proxy and Envoy Gateway serves xDS (section 8).

The bootstrap is restricted. Only these top-level fields are accepted, and any other field fails the call: `static_resources`, `dynamic_resources`, `hds_config`, `stats_sinks`, `stats_config`, `admin`, `application_log_config`, `cluster_manager`, and `node.cluster` (no other `node` field). The service owns the Envoy command line: it sets `--service-node` to the instance ID, `--service-cluster` to the proxy name (unless `node.cluster` is set), `--service-zone` to the AZ, the drain timers and the log level; **you cannot set Envoy CLI flags** ([how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)).

Validation has **two stages**. `CreateProxy` and `UpdateProxyConfiguration` check the YAML synchronously against the chosen version's schema (unknown fields, `typed_config` types, proto constraints) and fail with a `ValidationException` that names the field. Before starting or restarting Envoy, the service also runs `envoy --mode validate` on the full configuration; a configuration that fails this stage is not applied, and on an update **the previous configuration keeps serving traffic**. This second stage also covers the checks Envoy makes at startup, for example that a referenced file exists: a bootstrap that points at a file missing from the configuration archive passes the API call and fails here ([how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)). Schema acceptance does not prove that an extension is compiled into the service's Envoy build; a missing extension fails at the second stage ([limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)).

**TLS with ACM.** You associate an ACM certificate (same account and Region) with the proxy in the console or with `aws elb-proxy associate-certificate`, not through CloudFormation, and wait until `aws elb-proxy list-certificate-associations` shows it `active`. The listener's `DownstreamTlsContext` then names the certificate by its ARN in `common_tls_context.tls_certificate_sds_secret_configs`, with no `sds_config`; the proxy supplies the certificate at runtime, so no private key sits in your configuration ([Terminate TLS with an ACM certificate](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)).

### Worked example: classify a bootstrap before migration

A self-managed bootstrap for an edge Envoy contains the five items below. Mark each against the pages above.

| Item in the existing bootstrap | Verdict | Why |
|---|---|---|
| `static_resources` with an `xds_cluster` and `dynamic_resources.ads_config` | Keep | Both fields are accepted; xDS is supported without restricting update types |
| `node.id: edge-1` | Remove | Only `node.cluster` is accepted; the service sets the node ID to the instance ID |
| `envoy.access_loggers.file` on the HTTP connection manager | Replace | File, stderr and stdout loggers are rejected, even when delivered over xDS; use OpenTelemetry, HTTP or TCP gRPC, or Fluentd loggers |
| `--concurrency 4` in the container args | Drop | CLI flags are owned by the service |
| A Wasm filter with `vm_config.runtime: envoy.wasm.runtime.wamr` | Change | Only V8 (`envoy.wasm.runtime.v8`) is accepted; an empty runtime defaults to V8 |

## 4. Responsibility split and the request path

<a id="responsibility-split"></a>

| Concern | AWS | You | Source |
|---|---|---|---|
| Proxy compute and fleet | Runs and operates the fleet "in the ELB for Envoy account", dedicated EC2 instances with Nitro isolation | Nothing to size; no replicas or HPA | [Use ELB for Envoy with Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html), [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) |
| Scaling and availability | Measures load, scales, runs across at least two AZs | Choose the subnets; keep free IP addresses in them | [what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| OS patches | Applies regular OS patches | Nothing | [what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) |
| Envoy patches and CVEs | Monitors CVEs and applies Envoy patch releases within your chosen minor version; qualifies new open-source releases; rolling updates across AZs with automatic rollback on traffic degradation (FAQ) | Choose the minor version; plan upgrades when the AWS Health Dashboard warns of end of support | [how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html), [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/), [product page](https://aws.amazon.com/elasticloadbalancing/elbproxy/) |
| Version lifecycle | Supports each Envoy version on the service for two years (the FAQ compares this with one year upstream) | Move before end of support | [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Envoy configuration | Validates it in two stages; injects a TLS inspector with JA3/JA4, health and management extensions, and, if a web ACL is attached, the AWS WAF filter | Correctness, performance tuning, debugging and visibility tools | [what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| Control plane | None provided | Your xDS server (for example Envoy Gateway): its availability, certificates and upgrades | [Envoy configuration](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) |
| Extensions and their services | Runs the Envoy build | Lua scripts, Wasm modules, `ext_proc` and `ext_authz` services, and their capacity | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Network | Places data-plane ENIs in your subnets | Subnets, security groups, routing to targets, the proxy role, ACM certificates, the web ACL, the optional KMS key | [how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html), [encryption](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html) |

Note the attribution. The user guide's responsibility list says "applying regular operating system patches" and "qualifying new open source Envoy releases"; the automatic **Envoy** CVE patching comes from the What's New post, the FAQ and the statement that patch releases are applied within a version. Treat the FAQ's rollback promise as a service behavior you verify in your own change records, not as a substitute for your own canary.

<a id="request-path"></a>

The diagram contrasts the course's verified edge path for a self-managed Envoy Gateway with the path ELB for Envoy supports today. The dashed line is the gap discussed in section 5.

```mermaid
flowchart LR
  subgraph today["Today: self-managed Envoy Gateway (course edge pattern)"]
    CF1["CloudFront"] --> VO1["VPC origin"] --> NLB1["internal NLB<br/>security group attached"] --> EP1["Envoy proxy pods<br/>you patch and scale"] --> BP1["Backend pods"]
  end
  subgraph managed["ELB for Envoy: VPC-internal clients"]
    CL2["Clients in the VPC<br/>or connected networks"] --> PX2["internal proxy ENIs<br/>your subnets, your SGs"]
    PX2 -->|"pod IPs from EDS"| BP2["Backend pods"]
    PX2 -->|"xDS, mTLS, TCP 18000"| EG2["Envoy Gateway pod<br/>plus provider sidecar"]
    EG2 -->|"ELB for Envoy and EC2 APIs"| API2["ELB for Envoy API"]
  end
  CF2["CloudFront"] -.->|"not a documented VPC origin type"| PX2
```

Read the managed path from left to right: clients resolve the proxy's DNS name, traffic enters the data-plane ENIs in your subnets subject to your security groups and optional web ACL, Envoy runs your configuration, and it connects to targets ([how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)). With Envoy Gateway, the proxy fetches configuration from the Envoy Gateway pod IPs on TCP 18000 with mutual TLS, downloads Wasm modules on TCP 18002, and sends traffic **directly to pod IPs**, which requires pod IPs routable in the VPC, such as with the Amazon VPC CNI ([controller: how it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)).

## 5. Network placement: scheme, security groups and the CloudFront gap

<a id="edge-gap"></a>

**Scheme.** Each proxy has an IPv4 and an IPv6 setting, each `off`, `internal` or `internet-facing`. Both cannot be `off`, and mixing `internal` with `internet-facing` across the two families is rejected. The setting is **immutable**: changing it means a new proxy with a new DNS name. An internal proxy's primary name is `internal-<dnsName>`; internal IPv4 addresses come from the subnet's primary CIDR ([how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)). So an internal, VPC-only scheme exists, which this course requires.

**Security groups.** At least one, in the proxy's VPC, controlling what reaches the proxy and what it may send. The user guide's IPv6 example mentions a `::/0` source for an internet-facing proxy; this course does not use internet-facing proxies, so your inbound sources are private CIDRs, prefix lists or security-group references only. The Envoy Gateway controller adds a trap of its own: when it manages the frontend security group, **an unset `ingressCidrs` defaults to `0.0.0.0/0` (plus `::/0` with IPv6), which for an internal proxy means anyone in the VPC or connected networks** ([controller: security groups](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)). Always set `ingressCidrs` to the client ranges, or bring your own security groups. `ingressPrefixLists` adds managed prefix lists as sources in addition to the CIDRs; it does not replace the `0.0.0.0/0` default when `ingressCidrs` is unset. The controller keeps the frontend group's inbound rules exactly in sync with the listeners and these sources, and **removes any rule added by hand on the next reconcile**, so an extra port (such as `19001` for Prometheus) needs your own security groups.

**Connection tracking.** Flows that need security-group connection tracking are bounded by fixed timeouts that Envoy settings cannot raise: 4,000 seconds idle for established TCP, 30 seconds for a single UDP request-response flow, 60 seconds for a UDP stream.

**Client address.** The controller's migration guide states that backends see an **AWS-owned address**, not the client's, in `X-Forwarded-For` and `X-Envoy-External-Address`. Any authorization, rate limiting or audit logic keyed on the client IP must be redesigned before a migration.

**Addresses and integrations not offered yet.** The same guide lists **no static IP addresses (such as Elastic IPs), no AWS PrivateLink endpoint service and no AWS Global Accelerator endpoint**, and tells NLB users who depend on them not to migrate yet ([migration guide](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#nlb-features-that-arent-supported-yet)).

**The CloudFront gap.** The course's only public entry is CloudFront through a VPC origin to an internal load balancer. The CloudFront page lists **Application Load Balancers, Network Load Balancers and EC2 instances** as VPC origins, and excludes Gateway Load Balancers ([VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)). ELB for Envoy is not on that list, and no ELB for Envoy page read for this chapter mentions CloudFront. Therefore:

- **Do not** expose an ELB for Envoy proxy as `internet-facing` to put CloudFront in front of it. That breaks the course rule that only CloudFront is public and leaves an origin the internet can reach directly ([expert workbook 09, origin cloaking](./expert/09-edge-security-waf-ddos.md)).
- Chaining an internal ALB or NLB in front of the proxy (for example IP targets that point at proxy ENIs) is **not documented**. The service scales the proxy and manages its addresses, so such targets could go stale. Treat it as unverified and out of scope.
- For edge traffic, the supported design today stays CloudFront → VPC origin → internal ALB or NLB, with the Envoy data plane either self-managed behind it, or not used. ELB for Envoy fits **VPC-internal** traffic: internal APIs, east-west entry points between VPC-connected networks, and platform ingress that clients reach privately.

Re-check the VPC origins page before each design review; the answer changes only when AWS documents it.

## 6. Extensibility: what carries over and what does not

| Capability | Status on ELB for Envoy | Source |
|---|---|---|
| Lua (`envoy.filters.http.lua`, Lua cluster specifier, Lua string matcher) | Supported with a restricted standard library: `io`, `debug`, `package`, `ffi`, `jit` unavailable; `load`, `require`, `collectgarbage` and similar unavailable; `os` limited to `clock`, `date`, `difftime`, `time`; source text only, no bytecode | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| WebAssembly | V8 runtime only, for filters, access loggers, bootstrap extensions and stat sinks | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| External processing (`ext_proc`) | Named as a supported customization | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/), [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| External authorization (`ext_authz`) | Not in the unsupported list; the pricing page names "external authorization" as a compute-intensive configuration, and the Envoy Gateway controller opens node security group rules for `ext_authz` services of a `SecurityPolicy`. Prove it per configuration at the `envoy --mode validate` stage | [pricing](https://aws.amazon.com/elasticloadbalancing/pricing/), [controller: how it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md) |
| Lambda invocation (`envoy.filters.http.aws_lambda`) | Documented, signed with the proxy role | [invoke Lambda](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html) |
| Dynamic modules (`envoy.*.dynamic_modules`) | **Not supported** | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| File, stderr, stdout access loggers and `admin.access_log_path` | **Rejected**, including over xDS; the update carrying them is not applied | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Network namespace fields, Envoy CLI flags | **Not supported** | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Admin interface | Not exposed; if enabled, only the access controls, paths and methods the service documents apply | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| Global rate limiting (Envoy Gateway) | **Not supported** with the remote provider; use `type: Local` (counted per proxy instance) | [controller: compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |

**Upstreams and targets.** There are no ALB-style target groups or target types to choose: upstreams are Envoy clusters in your configuration or from xDS. The architecture section lists EKS pods, EC2 instances "or target groups" as examples of targets; how a target group is referenced is not described in the pages read, so it is left out here. Target health checking is therefore Envoy's own (active checks on clusters, outlier detection, or a health discovery service through the accepted `hds_config` field), configured by you ([Envoy health checking](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)).

**AWS WAF.** Optional, with your own regional web ACL. The service inserts the WAF filter immediately before the router filter of every `HttpConnectionManager`, so it inspects requests **after your own HTTP filters run**; it sends headers and up to the first 64 KB of the body (how much of that AWS WAF inspects is still the protection pack's body inspection limit, 16 KB by default and configurable up to 64 KB, per the [AWS WAF Developer Guide](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html)); traffic through other network filters such as plain `tcp_proxy` is not inspected; HTTP/3 cannot use JA3/JA4 fingerprints; and **by default requests are blocked when AWS WAF is unavailable** (`waf.fail_open.enabled` is `false`) ([AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)). The filter order matters for a custom `ext_authz`: your authorization filter sees a request before WAF does.

## 7. Decision matrix

<a id="decision-matrix"></a>

Cells for ALB, NLB, GWLB, VPC Lattice and Istio are kept qualitative and point to the course pages that cover them; the ELB for Envoy column is sourced in sections 3 to 6 and 11.

| Option | Layer | Extensibility | Control plane | Who patches the data plane | Cost model | Kubernetes integration | Behind a CloudFront VPC origin |
|---|---|---|---|---|---|---|---|
| **ALB** | L7 HTTP/HTTPS | Listener rules and actions, built-in authentication; no custom filters | AWS (ELB API) | AWS | Hourly plus LCU ([pricing](https://aws.amazon.com/elasticloadbalancing/pricing/)) | Ingress and Gateway API through the [AWS Load Balancer Controller](./03-aws-lb-controller.md) | Yes |
| **NLB** | L4 TCP/UDP/TLS | None at L7 | AWS | AWS | Hourly plus NLCU (Network Load Balancer Capacity Unit) | `Service` type `LoadBalancer` through the controller ([internal NLB](./03-aws-lb-controller.md)) | Yes, with a security group attached |
| **GWLB** | Steers traffic through third-party virtual appliances ([FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/)) | Whatever the appliance does | AWS plus the appliance vendor | AWS (LB), you or the vendor (appliances) | Hourly plus GLCU (Gateway Load Balancer Capacity Unit), endpoints billed separately | Not an ingress controller target | No (excluded) |
| **ELB for Envoy** | L4 and L7 as your Envoy listeners define | Lua (restricted), Wasm (V8), `ext_proc`, `ext_authz` (validate per build); no dynamic modules, no file loggers, no CLI flags | **Yours**: static bootstrap or your xDS server | AWS: OS and Envoy patch releases within your minor version | Hourly plus LCU on processed bytes, flows, compute and memory | Envoy Gateway remote infrastructure provider (`v1alpha1`) | **Not documented** (section 5) |
| **Self-managed Envoy Gateway** | L4 and L7 | Full Envoy Gateway feature set, including global rate limiting and file access logs | Envoy Gateway in your cluster | **You** (Envoy Gateway and Envoy releases, node OS) | Node compute plus the NLB or ALB in front | Native Gateway API ([Gateway API](./04-gateway-api.md)) | Yes, through the NLB in front |
| **Istio ingress gateway** | L4 and L7 | `EnvoyFilter`, `WasmPlugin` and Istio policy ([EnvoyFilter](../service-mesh/istio/advanced/03-envoy-filter.md)) | istiod | **You**, through Istio releases ([Istio overview](../service-mesh/istio/README.md)) | Node compute plus the load balancer in front | Istio APIs and Gateway API | Yes, through an NLB or ALB in front |
| **VPC Lattice** | Service-to-service application networking; HTTP/HTTPS/gRPC services and separate TCP resource access | Routing rules and IAM auth policies, no custom filters | AWS | AWS | Request, data and resource charges (see [VPC Lattice](./02-vpc-lattice.md)) | AWS Gateway API Controller | Not on the VPC origin list; not an internet front door |

How to read it: if you need **no** custom Envoy code, ALB or NLB remain the default, as the user guide itself says. If you need Envoy extensions **and** a public edge, the course pattern today keeps CloudFront → VPC origin → internal NLB → a self-managed Envoy data plane, and you keep patching it. ELB for Envoy is the strongest fit for **private** Envoy entry points where the patching and scaling burden is the main cost and every extension passes validation.

## 8. EKS path: moving an Envoy Gateway data plane

<a id="eks-migration"></a>

**What stays and what changes.** An open-source controller, `elb-envoy-remote-infra-provider`, implements Envoy Gateway's remote infrastructure provider API. It runs as a sidecar in the Envoy Gateway pod and talks to Envoy Gateway over a Unix domain socket. For each Gateway with an attached `ELBProxyConfiguration`, it creates one proxy (one per GatewayClass in merged-gateways mode), generates a bootstrap that points the proxy back at Envoy Gateway's xDS server, manages subnets and security groups, and publishes the proxy's DNS name as the Gateway address. Envoy Gateway keeps translating your Gateway API resources and keeps pushing routes over xDS ([Kubernetes overview](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)). **The integration is in early development; the API version is `v1alpha1`.**

The phrase "without rewriting your Gateway API resources" needs the migration guide's detail:

| What the announcement implies | What the controller's migration guide says |
|---|---|
| Install the provider "alongside Envoy Gateway" | `infrastructure.type: Remote` applies to a **whole Envoy Gateway install**. Every Gateway it manages then goes through the provider, and a Gateway without an `ELBProxyConfiguration` gets **no data plane at all** |
| No rewrite | HTTPRoutes and policies stay as they are, but you create a **copy of each Gateway** (new name, new GatewayClass) and **add a second `parentRef`** to each route during the move |
| Move proxies | The proxy has a **new DNS name**; cut over and roll back with DNS weights, not in place |
| (not stated) | **Do not switch an existing install in place**: the old Envoy Services keep sending to the in-cluster port (for example `10080` for listener 80) while remote Envoy listens on the listener's own port, so the old Gateways stop serving traffic while still showing `Programmed` |

The FAQ's sentence that Envoy Gateway users "install the ELB for Envoy Extension Server ... with no migration required" does not match the user guide's controller name or the side-by-side procedure; plan with the user guide and the controller documentation.

**Version lock.** Controller v1.0.0 is tested with Envoy Gateway **v1.10**, Envoy **1.40**, Gateway API **v1.6.1** and Kubernetes **v1.34 to v1.37**; it creates every proxy with the Envoy version of the Envoy Gateway release it was built against, and never changes the version of an existing proxy. Upgrade Envoy Gateway and the controller together ([controller: compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)). The course's [Gateway API chapter](./04-gateway-api.md) pins Envoy Gateway 1.9.2 for its own examples; a migration therefore includes an Envoy Gateway upgrade to the controller's row first.

**Other prerequisites** from the same pages: EKS nodes in the proxy's VPC; pod IPs routable in the VPC (overlays such as VXLAN do not qualify); Envoy Gateway's **own leader election disabled** on the remote install (the sidecars elect their own leader); controller IAM permissions through IRSA or EKS Pod Identity; all standard-channel Gateway API CRDs installed; for an internal proxy, subnets tagged `kubernetes.io/role/internal-elb`; and an access log that is not a file sink. Envoy Gateway's default access log writes to `/dev/stdout`, a file sink the controller rejects (the Gateway gets a `FailedDeployModel` event and no proxy is created), so the new GatewayClass's `EnvoyProxy` must use an OpenTelemetry or ALS sink or set `telemetry.accessLog.disable: true`, as the getting-started walkthrough does ([controller: compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md), [observability: file sinks](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md#file-sinks), [getting started, Step 3](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)).

**The remote install's Envoy Gateway configuration** (the `config.envoyGateway` section of its Helm values, from the migration guide's Step 1; field names checked against the Envoy Gateway v1.10.0 API types, where `infrastructure.type` accepts `Host` or `Remote` and `remote.service` is an extension service):

```yaml
# Envoy Gateway configuration for the SECOND, remote install (side by side)
gateway:
  controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller   # must differ from the existing install
provider:
  type: Custom
  custom:
    resource:
      type: Kubernetes
      kubernetes:
        leaderElection:
          disable: true          # required: the provider sidecars elect the writer
    infrastructure:
      type: Remote
      remote:
        service:
          unix:
            path: /var/run/elb-envoy-remote-infra-provider/server.sock
```

Install this second Envoy Gateway in a **new namespace** (`envoy-gateway-elb` in the guide) with `--skip-crds`, because the existing install already owns the CRDs, and grant the controller IAM policy to the `envoy-gateway` service account in that namespace. Then create the new GatewayClass (`elb-proxy-aws` in the guide) with `spec.controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller`. The existing install keeps its own controller name (the Envoy Gateway default is `gateway.envoyproxy.io/gatewayclass-controller`), so each install manages only its own GatewayClass ([migration guide, Steps 1 and 2](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#step-1-install-a-second-envoy-gateway)).

**An internal `ELBProxyConfiguration` that meets the course rules.** The official examples set `internet-facing` so a laptop can reach them; this one is internal and replaces the controller's default open ingress with a private range, here the VPC CIDR from [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) space. Every field below is in the CRD reference ([controller: spec](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)).

```yaml
apiVersion: gateway.elbproxy.aws/v1alpha1
kind: ELBProxyConfiguration
metadata:
  name: orders-gateway-elb
  namespace: orders                  # same namespace as the Gateway it targets
spec:
  targetRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: orders-gateway-elb       # the NEW copy of the Gateway
  roleArn: arn:aws:iam::111122223333:role/orders-proxy-role   # treat any change as a replacement with a new address (sources differ, section 10)
  networkConfiguration:
    ipConfiguration:                 # immutable: changing it replaces the proxy and its DNS name
      ipAddressingConfiguration:
        ipv4Addressability: internal
        ipv6Addressability: "off"    # quote "off" so YAML does not read it as false
  ingressCidrs:
    - 10.0.0.0/16                    # VPC CIDR is the widest acceptable source; prefer the client subnets. Never leave unset: the default is 0.0.0.0/0
  attributes:
    # set at creation only: to change it, run aws wafv2 associate-web-acl on the proxy ARN first, then update this value
    - key: waf.web_acl_arn           # optional, regional web ACL in the same Region
      value: arn:aws:wafv2:us-east-1:111122223333:regional/webacl/orders-acl/EXAMPLE
```

Subnets come from discovery on `kubernetes.io/role/internal-elb` unless you list at least two in `networkConfiguration.vpcConfiguration.subnets`. If you list your own `securityGroups`, the controller ignores `ingressCidrs` and adds no node rules; you then allow the proxy to reach Envoy Gateway on TCP 18000 (and 18002 for Wasm), backend pods, mirror targets, and `ext_authz` and `ext_proc` services yourself. Even with controller-managed groups, the node rules apply only to node security groups: pods that have their own security groups (security groups for pods, or VPC CNI custom networking) need TCP 18000 (and 18002) on the Envoy Gateway pods' group and the backend ports on the backend pods' group, with the backend security group as the source. Without them the proxy gets no configuration or requests to backends fail, and **nothing in the cluster reports an error** ([controller: security groups](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md#node-security-group-rules)).

**Changing the web ACL later.** The service does not change `waf.web_acl_arn` through an attribute update. To move to another web ACL, run `aws wafv2 associate-web-acl --web-acl-arn <new-arn> --resource-arn <proxy-arn>` (or `disassociate-web-acl` to remove it) with your own credentials, then set the attribute to the new ARN or remove the entry so the spec matches the proxy ([controller: AWS integrations](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl)). `waf.fail_open.enabled`, by contrast, can change at any time.

**Routes during the move.** Each HTTPRoute keeps its rules and gains the new Gateway as a second parent, exactly as the migration guide shows:

```yaml
spec:
  parentRefs:
    - name: orders-gateway           # existing in-cluster Envoy Gateway
    - name: orders-gateway-elb       # new Gateway on the remote install
```

**Relation to the AWS Load Balancer Controller.** The remote provider creates the proxy itself through the ELB for Envoy and EC2 APIs, not through the [AWS Load Balancer Controller](./03-aws-lb-controller.md). It also creates "a Kubernetes Service that carries the proxy's address" and writes the proxy's DNS name into that Service's load balancer status, which is how Envoy Gateway learns the Gateway address ([controller: how it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)). The pages read do not state that Service's type or how the AWS Load Balancer Controller treats it; check for a conflict in a non-production cluster where both controllers run (unverified). The AWS Load Balancer Controller stays relevant for the old path: the NLB in front of in-cluster Envoy, usually created from Service annotations, is what you map to `ELBProxyConfiguration` fields (scheme to `ipAddressingConfiguration`, subnets to `vpcConfiguration.subnets`, `loadBalancerSourceRanges` to `ingressCidrs`) and remove after cut-over.

## 9. Observability: what each signal proves

| Signal | Where | What it proves | What it does not |
|---|---|---|---|
| CloudWatch metrics, namespace `AWS/ProxyELB`, dimension `LoadBalancer` = proxy ARN ([view proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)) | Your account | Request volume, downstream and upstream HTTP classes, upstream connect and TLS errors, `UpstreamResponseTime` | Anything during idle periods: metrics are reported only while requests flow |
| `HTTPCode_Downstream_*` vs `HTTPCode_Upstream_*` | CloudWatch | Roughly whether a status came from the proxy or the target | Exact attribution; classes do not sum to `RequestCount`, and there are no 1XX counts |
| Envoy process (application) logs, log group `/aws/elb-proxy/<proxy-name>`, one stream per ENI | CloudWatch Logs, published with the proxy role | Startup, configuration and connection errors per proxy interface | Per-request access logs |
| Access logs | Your collector, through an OpenTelemetry, HTTP/TCP gRPC (ALS) or Fluentd logger | Per-request records | Anything if the proxy cannot reach the collector; a missing security-group rule fails silently |
| Envoy statistics | `stats_sinks` you configure (for example OpenTelemetry), or a Prometheus pull on port 19001 with your own security groups (controller docs) | Envoy's own counters | Nothing unless you build the path |

Two migration traps from [proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html): there is no `HTTPCode_ELB_4XX_Count` or `HTTPCode_ELB_5XX_Count`, and `UpstreamResponseTime` is in **milliseconds** where ALB's `TargetResponseTime` is in seconds. An alarm copied from ALB with the same threshold is off by a factor of 1,000. Application logs default to the `warn` level; raise it with the `envoy.log_level` or `envoy.component_log_level` proxy attributes, not CLI flags ([proxy logs](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)). The VPC needs a path to CloudWatch Logs (a VPC endpoint, in this course's private-subnet design).

## 10. Failure modes and operations

<a id="failure-modes"></a>

| Event | Documented behavior | Your evidence | Source |
|---|---|---|---|
| You update the configuration file | Envoy hot restart: the new process takes the listeners, the old one drains for a **fixed 60 seconds**; HTTP/1.1 gets `Connection: close`, HTTP/2 gets `GOAWAY`. TCP and WebSocket connections are **not** actively closed; draining relies on clients recycling them | Change record, `HTTPCode_Downstream_5XX_Count`, client reconnect errors | [how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| Two updates within 60 seconds | The oldest Envoy process is terminated immediately, which can force-close its connections; space updates by at least the drain period | Update timestamps | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| You update only the archive | Files move into place without a restart; `watched_directory` data sources pick them up (certificate rotation, file-based xDS) | No restart, new files served | [how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| A configuration fails `envoy --mode validate` | Not applied; the previous configuration keeps serving; state may become `action-required` with `InvalidCustomerConfigurationContents` | `status.reasons` from `aws elb-proxy get-proxy`, application logs | [how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| AWS patches Envoy or the OS | Rolling update across AZs with automatic rollback on traffic degradation (FAQ). **Per-node drain time during a patch is not documented**; do not assume the 60-second value applies | AWS Health notices, error-rate graphs around the event | [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| The xDS control plane is unreachable | Standard Envoy: "the last known configuration received by Envoy will persist until the connection is reestablished" | Envoy Gateway availability, xDS connection errors in application logs | [Envoy xDS protocol](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) |
| Control plane down while the proxy scales or restarts | **Inference, not documented by AWS**: a new Envoy process starts from its bootstrap only, so it has no routes until it reaches xDS; run the control plane with more than one replica and treat its availability as part of the data plane's | Test in a non-production environment before relying on it | Inference from the Envoy bootstrap and xDS model |
| AWS WAF unreachable | Requests are blocked by default; `waf.fail_open.enabled: true` lets them through uninspected | A downstream error spike that coincides with a WAF outage (the status code of a fail-closed block is not documented; a request a rule blocks gets `403 Forbidden`) | [AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html), [controller: AWS integrations](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md) |
| Subnet runs out of addresses, SG deleted, KMS key disabled | State `action-required` with a reason such as `InsufficientFreeAddressesInSubnet`, `InvalidSecurityGroupID.NotFound` or `CustomerKmsKeyInaccessible`; clears after you fix the cause | `status.reasons` | [how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| Global rate limit left in a `BackendTrafficPolicy` | Envoy Gateway still points the proxy at its in-cluster rate limit service, which does not resolve from the proxy. With `failClosed: false` (the default) requests pass and **the limit is silently not enforced**; with `true`, every request on the affected routes gets **HTTP 500** while other routes keep working. The controller reports neither | With `false`, none (test the limit); with `true`, 500s on the affected routes only | [controller: troubleshooting](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md#global-rate-limiting-doesnt-work), [compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |
| `name`, `roleArn` or IP configuration changed in the CRD | The controller v1.0.0 docs and CRD reference say it deletes and recreates the proxy and the Gateway gets a **new address**. For `roleArn` the sources conflict: the user guide's Kubernetes overview says the CRD rejects a change to the proxy role after creation. Treat any change as a replacement with a new address and plan it like a cut-over | Gateway status address changes, or a rejected `kubectl apply` | [controller: how it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md), [API reference](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md), [Kubernetes overview](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html) |
| `waf.web_acl_arn` changed only in the spec | The controller stops with `attribute "waf.web_acl_arn" is read-only` and, until the spec matches the proxy's web ACL again, applies **none of the proxy's other changes** (network or Envoy configuration); it retries about twice a second, each retry calling the ELB for Envoy API | `FailedDeployModel` Warning event on the Gateway | [controller: AWS integrations](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl) |

**Health checks** are two separate things. The service health-checks its own nodes through injected management extensions you cannot configure. Target health is whatever your Envoy configuration (or Envoy Gateway policy) defines; with no active checks configured, Envoy only learns about failed endpoints from xDS updates and outlier detection, if enabled.

## 11. Regions, pricing and quotas

<a id="regions-pricing-quotas"></a>

**Regions at GA (14):** US East (N. Virginia), US East (Ohio), US West (Oregon), Europe (Ireland), Europe (Frankfurt), Europe (Stockholm), Europe (Spain), Asia Pacific (Sydney), Asia Pacific (Hong Kong), Asia Pacific (Tokyo), Asia Pacific (Singapore), Asia Pacific (Mumbai), Asia Pacific (Malaysia) and Asia Pacific (Thailand) ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)). **Asia Pacific (Seoul), `ap-northeast-2`, is not on the list**; the AWS regional availability data for the `AWS::ElasticLoadBalancingProxy::Proxy` CloudFormation resource also reported it as not available in `ap-northeast-2` on December 15, 2026. A Seoul-based EKS cluster cannot use it in-Region today.

**Pricing model** ([ELB pricing](https://aws.amazon.com/elasticloadbalancing/pricing/)): an hourly charge per proxy (partial hours billed as full hours, from `active` until you request deletion) plus LCUs measured **every minute** and billed on the single highest of four dimensions:

| Dimension | 1 LCU |
|---|---|
| Processed bytes | 1 GB per hour |
| Flows | 3,000 flows per minute (an established TCP connection, or a distinct session used in the last 60 seconds) |
| Compute | 0.05 vCPU, normalized to a standard vCPU |
| Memory | 0.1 GiB |

The pricing page notes that custom filters, external authorization and Wasm use more vCPU per request and can make compute the highest dimension. Its examples use US East (Ohio) rates of **$0.0275 per hour** and **$0.01 per LCU**; check the page for your Region.

### Worked example: what an ext_authz filter does to the bill

Assume one proxy in US East (Ohio), 1.5 GB processed per hour, 2,400 flows per minute, 0.08 vCPU and 0.09 GiB before adding authorization, and 0.16 vCPU after adding an `ext_authz` call per request (a worked scenario, not a measurement):

| | Bytes | Flows | Compute | Memory | Billed LCU | Hourly total |
|---|---|---|---|---|---|---|
| Before | 1.5 | 0.8 | 1.6 | 0.9 | 1.6 (compute) | $0.0275 + 1.6 × $0.01 = $0.0435 |
| After | 1.5 | 0.8 | 3.2 | 0.9 | 3.2 (compute) | $0.0275 + 3.2 × $0.01 = $0.0595 |

Over 30 days (720 hours) that is about $31.32 versus $42.84 for this proxy. The lesson is the dimension, not the amount: once extensions dominate, CPU per request, not traffic volume, sets the cost, and the `ext_authz` service's own compute is billed separately.

**Quotas** ([quotas](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)):

| Quota | Default | Adjustable |
|---|---|---|
| Proxies per Region per account | 25 | Yes |
| Availability Zones per proxy | At least 2 | No |
| Configuration file size | 128 KB | No |
| Configuration archive size | 10 MB compressed, 50 MB uncompressed | No |
| Configuration archive entries | 50 | No |
| ACM certificates per proxy | 25 | Yes |
| Proxies per ACM certificate | 100 | No |
| Proxies per AWS WAF web ACL | 100 | Yes |

With the Envoy Gateway provider, every non-merged Gateway is a proxy, so 25 proxies per Region is a planning number for a multi-team cluster; merged-gateways mode trades that for a shared proxy per GatewayClass.

## 12. Desk exercise: a migration decision record

<a id="desk-exercise"></a>

**Scenario.** An EKS team in `us-east-1` runs self-managed Envoy Gateway as ingress for an orders API. A custom gRPC `ext_authz` service validates partner tokens and also checks that the caller's source IP is on a partner allowlist. Exposure is internal only behind CloudFront: CloudFront → VPC origin → internal NLB (created by the AWS Load Balancer Controller) → Envoy pods. Access logs go to stdout and are scraped by the node agent. One `BackendTrafficPolicy` uses global rate limiting. The platform team wants to stop patching Envoy and asks you for a go/no-go decision on ELB for Envoy.

**Write a decision record** with these parts:

1. **Context**: the current path and what the team wants to stop doing.
2. **Go/no-go criteria**: each a yes/no question with the page that answers it.
3. **Verification evidence**: what you would collect, from where, before any production traffic moves.
4. **Rollback trigger**: a measurable condition and the action.
5. **Decision and re-check date**.

### Worked answer (one acceptable record)

| # | Criterion | Finding | Blocks? |
|---|---|---|---|
| 1 | Can the proxy sit behind CloudFront through a VPC origin while staying internal? | Not documented: VPC origins list ALB, NLB and EC2 only (section 5) | **Yes**, for the edge path |
| 2 | Is the Region offered? | `us-east-1` is in the 14 GA Regions | No |
| 3 | Do all extensions pass both validation stages? | `ext_authz` is not on the unsupported list, but the build may omit extensions; must be proved with `envoy --mode validate` on a non-production proxy | Open until proved |
| 4 | Does the authorization logic depend on the client IP? | Yes (partner allowlist); backends see an AWS-owned address in `X-Forwarded-For` | **Yes**, until the allowlist moves to a token claim or to the edge |
| 5 | Are file or stdout access logs used? | Yes; must move to an OpenTelemetry or ALS sink with a security-group path to the collector | No, after the change |
| 6 | Is global rate limiting used? | Yes; must move to `type: Local` and accept per-instance counting | No, after the change |
| 7 | Are pod IPs routable in the VPC and is EG leader election disabled on the new install? | VPC CNI yes; leader election to be disabled on the second install | No |
| 8 | Is the Envoy Gateway version in the controller's row? | Course examples are on 1.9.2; controller v1.0.0 needs v1.10 | No, after the upgrade |
| 9 | Are static IPs, PrivateLink or Global Accelerator used on the NLB? | No | No |

**Decision:** **No-go for the edge path** (criteria 1 and 4). A conditional **go for a pilot** on a separate, VPC-internal Gateway used by internal callers, to collect the evidence below. Re-check the CloudFront VPC origins page and the ELB for Envoy user guide each quarter, or when AWS announces VPC origin support.

**Verification evidence for the pilot** (collect, do not assume):

- `CreateProxy` or `UpdateProxyConfiguration` result and the proxy state `active`, with no `InvalidCustomerConfigurationContents` reason, for the exact bootstrap Envoy Gateway generates including the `ext_authz` filter.
- Application log lines showing the xDS stream to Envoy Gateway on TCP 18000 established from every proxy ENI.
- `HTTPCode_Downstream_*` and `HTTPCode_Upstream_*` baselines for 7 days, plus `UpstreamResponseTime` in milliseconds, compared with the old path's Envoy statistics: `downstream_rq_5xx` and `downstream_rq_total` from the HTTP connection manager and the cluster's `upstream_rq_time`, also in milliseconds, using the same statistic (for example the average) on both sides. The internal NLB reports flow, byte, connection and target health metrics, not HTTP status classes or response time, so it gives no HTTP baseline; no unit conversion is needed (that applies only when the old path is an ALB with `TargetResponseTime` in seconds).
- Authorization decisions from the `ext_authz` service's own logs matching expectations for a fixed test set of allowed and denied tokens.
- A security-group review: frontend sources are the internal client CIDRs only (no `0.0.0.0/0`), no internet-facing addressing, no public IPs.
- One planned configuration update observed end to end (60-second drain), with long-lived gRPC streams checked for reconnect behavior.

**Rollback trigger:** during any DNS weight step, if the proxy's 5XX rate (`HTTPCode_Downstream_5XX_Count` / `RequestCount`) exceeds the old path's 5XX rate from Envoy statistics (`downstream_rq_5xx` / `downstream_rq_total`) by more than an agreed margin (for example 0.5 percentage points) for 10 minutes, or any authorization decision differs from the expected test set, set the weight of the new record to 0 and leave the old Gateway untouched. Write the command and its owner into the record before the first weight change.

## 13. Deliverables and completion criteria

| Deliverable | Completion criteria |
|---|---|
| Responsibility map | Every box on your request path assigned to AWS, platform or application, with the page that says so; Envoy CVE patching attributed to the What's New post and FAQ, OS patching to the user guide |
| Configuration audit | Each item of an existing bootstrap or Envoy Gateway setup marked keep, change or remove against sections 3 and 6 |
| Network review | Internal addressing, explicit `ingressCidrs` or own security groups with private sources only, no public IPs, and the CloudFront VPC origin gap stated |
| Decision record | Go/no-go table with sources, evidence list, rollback trigger with owner, decision and re-check date |
| Cost note | The dimension expected to dominate LCUs and why, using the pricing page's dimensions |

You are done when you can explain, with sources, what AWS patches and what you still own, how configuration reaches the proxy and what happens when it is invalid or when the control plane is gone, why the Envoy Gateway move is side by side, why the course's CloudFront edge cannot front this product today, and which Regions offer it. Then take the [quiz](../quizzes/networking/08-elb-for-envoy-quiz.md).

<a id="measured-tokyo"></a>

## Appendix: published Tokyo Region measurements — how far it replaces an Istio ingress gateway

> **re:Invent 2026 Series · Part 26**\
> **Source**: [ELB for Envoy and the Istio Ingress Gateway](https://blog.atomai.click/elb-envoy-istio-gateway/) (November 26, 2026, updated December 27, 2026) and its [public raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/elb-envoy-tokyo)\
> **Scope**: The numbers here are the measurements, translations and local reproductions of that post. This chapter did not re-measure them, and Tokyo results are not generalized to other Regions, versions or loads.

The measured entry path was `CloudFront → internal NLB → internal ELB for Envoy`, with Envoy 1.40 sending to an HTTP server on EC2, an ECS Fargate task and a Pod on EKS 1.37 (Istio 1.30.2 sidecar). As [section 5](#edge-gap) concludes, the AWS documentation this chapter read on December 15, 2026 does not describe putting an NLB in front of the proxy. Treat it as observed behavior, not as a supported design.

### Results and the kind of evidence

| Item | Configuration | Result | Evidence |
|---|---|---|---|
| Prefix rewrite, header `add`/`set` | Route | All three backends received the same path and header values | Measured |
| Ingress local limit (16 requests per destination) | `local_ratelimit` | 200 × 4 and 429 × 12 on all three | Measured |
| Weights 60:30:10, 120 requests | `weighted_clusters` | 70 / 35 / 15 | Measured |
| Weights 10:30:60, 120 requests | `weighted_clusters` | 10 / 33 / 77 | Measured |
| Route update | Replace only the configuration archive (ZIP) | Response went from `v1` to `v2`; the only changed property was `Proxy.ConfigurationArchive`. Apply time was not measured | Measured |
| Shared limit of 2 through an external RLS | HTTP ratelimit filter | 24 requests over two proxy instances: 200 × 2, 429 × 22 | Measured |
| Gateway API → xDS translation | Envoy Gateway 1.10 `egctl x translate` | 90:10 weights, rewrite, 3 s timeout, direct response and a 100 tokens/s bucket | Offline translation |
| Backend mTLS | `BackendTLSPolicy` + `clientCertificateRef` | At 95:5 with only the Green CA wrong, Green's 10 of 200 requests returned 503 and the Green app received none | **Local Envoy 1.40.0** |

A weight is a per-request selection ratio, so 120 requests do not split exactly 72:36:12. Certificate delivery and rotation for mTLS on the managed proxy were not measured.

### Splitting by Ready Pod count with `STRICT_DNS`

If the goal is an equal share per Pod rather than a fixed share per site, put two headless Service names into one cluster. The expected share is `Ready Pods in the site / all Ready Pods`.

```yaml
name: hybrid-demo
type: STRICT_DNS
lb_policy: ROUND_ROBIN
dns_lookup_family: V4_ONLY
dns_refresh_rate: 2s
connect_timeout: 2s
load_assignment:
  cluster_name: hybrid-demo
  endpoints:
    - lb_endpoints:
        - endpoint:
            address:
              socket_address: {address: fixed-site.order.svc.cluster.local, port_value: 8080}
        - endpoint:
            address:
              socket_address: {address: elastic-site.order.svc.cluster.local, port_value: 8080}
```

With a fixed site (one ECS task) and one EKS Pod the split was 60:60; scaling EKS to three gave 30 to the task and 30 to each Pod. It requires that the proxy can reach the Pod IPs of both sides, has a resolver for the cluster DNS names, and receives every Ready address. DNS response size at hundreds of Pods and inter-site latency were not measured. To control the site ratio itself, keep separate upstreams and use `weighted_clusters`.

### Policies that do not end at the ingress

| Requirement | Why the ingress proxy alone cannot do it | Options |
|---|---|---|
| Apply Istio CRDs unchanged | It reads no CRDs and provides no control plane | Gateway API + Envoy Gateway, or write xDS yourself |
| A limit per destination Pod | Ingress tokens are consumed before a Pod is chosen | Sidecar `local_ratelimit` on `SIDECAR_INBOUND` |
| Mesh `STRICT` mTLS backends | No automatic workload certificate issuance | Supply a certificate the mesh trusts, or go through an in-cluster Istio gateway |
| Global limit with the EKS integration | Not supported by the remote provider | Configure the proxy yourself and call an external RLS |

In a test with a per-Pod 100 TPS `EnvoyFilter` (`max_tokens: 100`, refilled every second), 140 requests to each of two Pods produced 107 and 102 responses with status 200 in the first burst. A token bucket is not a sliding window that caps every 1-second interval, so set it with headroom if the cap is absolute.

### Authentication and authorization for your own xDS server

These are the design rules from the post and its [xDS authentication guide](https://blog.atomai.click/elb-envoy-xds-auth-guide/). They were reproduced with local Envoy 1.40.0 and go-control-plane v0.14.0, not on the managed proxy.

- Issue a different client certificate per proxy, ship it in the configuration archive and load it with `watched_directory`. The archive holds a private key, so separate `elasticloadbalancing:GetProxyConfigurationContents` (`includeConfigArchive`) from metadata reads. The `Get*` in `ElasticLoadBalancingReadOnly` (v3, as checked in the post on November 27, 2026) includes this action, so consider a customer managed KMS key together with an explicit `Deny`.
- On **every request that carries `node`**, match the certificate SAN against `node.cluster`. The proxy asserts `node` values itself.
- Apply the same authorization to SotW and Delta xDS, and reject the one you do not use.
- In the deployment pipeline, reject routes that reference a control-plane cluster (`xds_cluster`). A security group applies to the whole proxy and cannot tell the xDS connection from ordinary upstream connections.
- An open ADS stream keeps the old certificate after rotation. Set both `MaxConnectionAge` and `MaxConnectionAgeGrace` on the gRPC server, and accept both certificates during the overlap.

## References

AWS: ELB for Envoy

- [What's New: Elastic Load Balancing for Envoy is now generally available](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) (November 25, 2026; Nitro isolation, CVE patching, 14 Regions)
- [ELB for Envoy product page](https://aws.amazon.com/elasticloadbalancing/elbproxy/) (single-tenant architecture, VPC encryption by default, Health Dashboard version notices)
- [What is ELB for Envoy?](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) (inputs, responsibilities, features)
- [How proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) (architecture, subnets, security groups, states, `action-required` reasons, IP address types, DNS names, connection tracking timeouts)
- [Envoy configuration](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html), [How the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) (versions, bootstrap fields, validation, archive, hot restart and drain, xDS, injected elements)
- [Envoy configuration limits and unsupported features](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)
- [Invoke Lambda functions from a proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html)
- [Protect a proxy with AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)
- [Encrypt a proxy configuration with a customer managed key](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html)
- [Terminate TLS with an ACM certificate](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)
- [Proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html), [View proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html) (`AWS/ProxyELB` namespace, `LoadBalancer` dimension), [Proxy logs](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html), [Troubleshoot ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/troubleshooting.html)
- [Quotas for ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)
- [Use ELB for Envoy with Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html), [Overview](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html), [Getting started](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)
- [Elastic Load Balancing FAQs](https://aws.amazon.com/elasticloadbalancing/faqs/) (ELB for Envoy section: two-year version support, rolling updates with rollback)
- [Elastic Load Balancing pricing](https://aws.amazon.com/elasticloadbalancing/pricing/) (ELB for Envoy LCU dimensions and examples)

AWS: controller for Envoy Gateway (aws/elb-envoy-remote-infra-provider, v1.0.0 docs)

- [Repository](https://github.com/aws/elb-envoy-remote-infra-provider), [live docs](https://aws.github.io/elb-envoy-remote-infra-provider/)
- [How it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md), [Compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md), [Migrating from in-cluster Envoy](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md), [Security groups](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md), [API reference](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md), [Observability](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md), [AWS integrations](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md), [Troubleshooting](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md)

AWS: related services

- [Amazon CloudFront Developer Guide: Restrict access with VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) (supported origin resources, GWLB exclusion, NLB security group requirement)
- [CloudWatch metrics for your Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-cloudwatch-metrics.html) (flow, throughput, connection, TLS and target health metrics; no HTTP status classes)

Envoy and Envoy Gateway

- [Envoy: xDS REST and gRPC protocol](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) (last known configuration persists while the management server is unreachable)
- [Envoy: health checking](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking) (active checks per upstream cluster, passive checks through outlier detection), [command line options](https://www.envoyproxy.io/docs/envoy/latest/operations/cli) (`--concurrency`), [Wasm configuration](https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/wasm/v3/wasm.proto) (runtime names), [cluster statistics](https://www.envoyproxy.io/docs/envoy/latest/configuration/upstream/cluster_manager/cluster_stats) (`upstream_rq_time` in milliseconds), [HTTP connection manager statistics](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_conn_man/stats) (`downstream_rq_5xx`, `downstream_rq_total`)
- Further reading, not used as a source for specific claims here: [Envoy hot restart](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart), [draining](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining), [external authorization filter](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter)
- [Envoy Gateway API types at v1.10.0](https://github.com/envoyproxy/gateway/tree/v1.10.0/api/v1alpha1) (`infrastructure.type: Remote`, `SecurityPolicy.extAuth`), [External authorization task](https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/), [compatibility matrix](https://gateway.envoyproxy.io/news/releases/matrix/)

Standards

- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) (private address space used in the examples)
