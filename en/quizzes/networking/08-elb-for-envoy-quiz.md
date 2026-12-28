# 08. Elastic Load Balancing for Envoy Quiz

> **Last Updated**: December 15, 2026

Return to the [chapter](../../networking/08-elb-for-envoy.md).
Choose one answer per question and explain which section of the chapter supports it.
These are design reasoning exercises, not claims that a proxy was deployed.

1. Which split of responsibilities matches the ELB for Envoy documentation?
   - A) AWS runs an xDS control plane for every proxy, and you patch the operating system.
   - B) AWS operates and scales the fleet, applies OS patches and Envoy patch releases within the minor version you chose; you own the Envoy configuration, its tuning, and your own xDS control plane if you use one.
   - C) AWS rewrites your Envoy configuration to remove unsupported filters, and you size the instances.

<details>
<summary>Show Answer</summary>

**Answer: B) AWS operates and scales the fleet, applies OS patches and Envoy patch releases within the minor version you chose; you own the Envoy configuration, its tuning, and your own xDS control plane if you use one.**

**Explanation:** The user guide lists configuration correctness, debugging tools and performance tuning as yours, and scaling, availability, OS patches and qualifying Envoy releases as the service's. Patch releases within a version are applied for you; the automatic Envoy CVE patching is stated in the What's New post and the FAQ. "You run your own xDS control plane; ELB for Envoy doesn't provide one." The service rejects invalid configuration rather than rewriting it, and there are no instances for you to size.

</details>

2. You call `UpdateProxyConfiguration` with a bootstrap that passes schema validation but references a file that is not in the configuration archive. What happens?
   - A) The update fails the `envoy --mode validate` stage, is not applied, and the previous configuration keeps serving traffic.
   - B) Envoy restarts with the new configuration and returns 503 for the missing file.
   - C) The service removes the reference and applies the rest of the configuration.

<details>
<summary>Show Answer</summary>

**Answer: A) The update fails the `envoy --mode validate` stage, is not applied, and the previous configuration keeps serving traffic.**

**Explanation:** Validation has two stages. The API checks the schema synchronously; before starting or restarting Envoy, the service runs `envoy --mode validate` on the full configuration, which catches startup checks such as missing files. A configuration that fails the second stage is not applied, and the proxy can show `action-required` with `InvalidCustomerConfigurationContents`.

</details>

3. The course's only public entry is CloudFront through a VPC origin to an internal load balancer. What do the documents read for the chapter say about putting an ELB for Envoy proxy behind it?
   - A) VPC origins support every Elastic Load Balancing type, so the proxy works as an origin.
   - B) The CloudFront page lists ALB, NLB and EC2 instances as VPC origins; ELB for Envoy is not listed, so the course does not use it at the edge and does not make it internet-facing to work around that.
   - C) Make the proxy internet-facing and restrict it with a security group that allows `0.0.0.0/0` on port 443.

<details>
<summary>Show Answer</summary>

**Answer: B) The CloudFront page lists ALB, NLB and EC2 instances as VPC origins; ELB for Envoy is not listed, so the course does not use it at the edge and does not make it internet-facing to work around that.**

**Explanation:** The VPC origins page names ALBs, NLBs and EC2 instances and excludes GWLBs; no ELB for Envoy page read mentions CloudFront. An internet-facing proxy would be an origin the internet can reach directly, which breaks origin cloaking and the course rule that CloudFront is the only public entry. `0.0.0.0/0` ingress is never acceptable in this course.

</details>

4. An `ELBProxyConfiguration` sets `ipv4Addressability: internal` and leaves `ingressCidrs` and `securityGroups` unset. Who can reach the listener ports?
   - A) Only the Envoy Gateway pods.
   - B) Nobody until you add a rule by hand.
   - C) Anyone in the VPC or connected networks, because the controller-managed frontend security group defaults to `0.0.0.0/0` (plus `::/0` with IPv6).

<details>
<summary>Show Answer</summary>

**Answer: C) Anyone in the VPC or connected networks, because the controller-managed frontend security group defaults to `0.0.0.0/0` (plus `::/0` with IPv6).**

**Explanation:** The controller documentation states the default and spells out what it means for an internal proxy. Set `ingressCidrs` to the client ranges (`ingressPrefixLists` only adds sources on top of them and does not replace the `0.0.0.0/0` default), or bring your own security groups. Rules added by hand to the controller-managed frontend group are removed on the next reconcile.

</details>

5. Why does the controller's migration guide insist on a second Envoy Gateway install instead of switching the existing one to the remote provider?
   - A) `infrastructure.type: Remote` applies to the whole install; every Gateway then needs an `ELBProxyConfiguration` or gets no data plane, and the old Envoy Services keep sending to the in-cluster port, so the old Gateways stop serving traffic while still showing `Programmed`.
   - B) The remote provider can only run in the `default` namespace.
   - C) Gateway API resources must be rewritten in a new API group.

<details>
<summary>Show Answer</summary>

**Answer: A) `infrastructure.type: Remote` applies to the whole install; every Gateway then needs an `ELBProxyConfiguration` or gets no data plane, and the old Envoy Services keep sending to the in-cluster port, so the old Gateways stop serving traffic while still showing `Programmed`.**

**Explanation:** The side-by-side method copies each Gateway with a new name and GatewayClass, adds it as a second `parentRef` on routes, tests the new address, and moves traffic by DNS weight. Routes keep their rules; the rewrite that is avoided is of HTTPRoutes and policies, not the Gateway objects or DNS.

</details>

6. Envoy Gateway's default access log writes to `/dev/stdout`. What happens if that configuration reaches an ELB for Envoy proxy over xDS?
   - A) The logs appear in CloudWatch Logs automatically.
   - B) The resource is rejected and the update carrying it is not applied; use an OpenTelemetry or ALS sink, or disable access logging.
   - C) The proxy writes them to a local file that you download with the API.

<details>
<summary>Show Answer</summary>

**Answer: B) The resource is rejected and the update carrying it is not applied; use an OpenTelemetry or ALS sink, or disable access logging.**

**Explanation:** File, stderr and stdout access loggers are unsupported even when delivered over xDS. The proxy's CloudWatch Logs group holds Envoy application logs (startup, configuration, connection errors), not per-request access logs. The official getting-started example disables access logs for exactly this reason.

</details>

7. A Wasm filter in your configuration sets `vm_config.runtime` to a non-V8 runtime. What should you change?
   - A) Nothing; any Envoy Wasm runtime is accepted.
   - B) Rewrite the filter in Lua, because Wasm is unsupported.
   - C) Use `envoy.wasm.runtime.v8` or leave the runtime empty, which defaults to V8.

<details>
<summary>Show Answer</summary>

**Answer: C) Use `envoy.wasm.runtime.v8` or leave the runtime empty, which defaults to V8.**

**Explanation:** The service supports only the V8 runtime for Wasm filters, access loggers, bootstrap extensions and stat sinks, and Envoy rejects other runtimes. Wasm itself is supported; dynamic modules are the extension type that is not.

</details>

8. A web ACL is attached to a proxy that also runs your custom `ext_authz` filter. In what order do they see a request, and what happens by default if AWS WAF is unavailable?
   - A) Your `ext_authz` filter runs first, because the service inserts the WAF filter immediately before the router filter; requests are blocked by default when WAF is unavailable.
   - B) WAF runs first at the listener; requests pass by default when WAF is unavailable.
   - C) They run in parallel; WAF decisions are only logged.

<details>
<summary>Show Answer</summary>

**Answer: A) Your `ext_authz` filter runs first, because the service inserts the WAF filter immediately before the router filter; requests are blocked by default when WAF is unavailable.**

**Explanation:** The WAF filter goes at the end of every `HttpConnectionManager` chain, after your own HTTP filters. `waf.fail_open.enabled` defaults to `false`; setting it to `true` lets requests through uninspected. Traffic handled by plain `tcp_proxy` is not inspected at all.

</details>

9. You update the configuration file of a proxy that serves HTTP/2 APIs and long-lived WebSocket connections. What does the documentation say about connections during the change?
   - A) All connections are closed immediately.
   - B) Envoy hot restarts and the old process drains for a fixed 60 seconds; HTTP/1.1 gets `Connection: close` and HTTP/2 gets `GOAWAY`, but TCP and WebSocket connections are not actively closed and rely on clients recycling them.
   - C) The drain period is configurable with an Envoy CLI flag.

<details>
<summary>Show Answer</summary>

**Answer: B) Envoy hot restarts and the old process drains for a fixed 60 seconds; HTTP/1.1 gets `Connection: close` and HTTP/2 gets `GOAWAY`, but TCP and WebSocket connections are not actively closed and rely on clients recycling them.**

**Explanation:** The drain period is fixed and CLI flags cannot be set. A second update within the drain period terminates the oldest process immediately, so space updates by at least 60 seconds. Updating only the archive does not restart Envoy. The 60-second value is documented for your configuration updates, not for AWS-applied patches.

</details>

10. Envoy Gateway, your xDS control plane, becomes unreachable for ten minutes. What do the running proxies do, according to the source the chapter cites?
   - A) They drop all listeners until the control plane returns.
   - B) ELB for Envoy switches them to an AWS-provided control plane.
   - C) Standard Envoy behavior: the last known configuration received persists until the connection is reestablished.

<details>
<summary>Show Answer</summary>

**Answer: C) Standard Envoy behavior: the last known configuration received persists until the connection is reestablished.**

**Explanation:** This comes from the Envoy xDS protocol documentation, not from an AWS page. The chapter adds a labeled inference: a newly started Envoy process has only its bootstrap until it reaches xDS, so the control plane's availability is part of the data plane's availability. AWS provides no control plane.

</details>

11. A team copies its ALB alarm "`TargetResponseTime` average above 0.5" to the proxy's `UpstreamResponseTime`. What is wrong?
   - A) Nothing; the metrics are identical.
   - B) `UpstreamResponseTime` is reported in milliseconds while `TargetResponseTime` is in seconds, so the threshold should be 500, not 0.5.
   - C) `UpstreamResponseTime` is only available in access logs.

<details>
<summary>Show Answer</summary>

**Answer: B) `UpstreamResponseTime` is reported in milliseconds while `TargetResponseTime` is in seconds, so the threshold should be 500, not 0.5.**

**Explanation:** The proxy metrics page calls out this unit difference and also notes that `HTTPCode_ELB_4XX_Count` and `HTTPCode_ELB_5XX_Count` do not exist; use the `HTTPCode_Downstream_*` totals. Metrics are published only while requests flow.

</details>

12. A proxy's traffic stays the same, but you add an `ext_authz` call to every request. Which LCU dimension is most likely to grow, according to the pricing page?
   - A) Compute, because custom filters, external authorization and Wasm use more vCPU per request.
   - B) Flows, because each authorization call is a new client flow.
   - C) None; extensions are billed only through the authorization service's EC2 charges.

<details>
<summary>Show Answer</summary>

**Answer: A) Compute, because custom filters, external authorization and Wasm use more vCPU per request.**

**Explanation:** ELB for Envoy LCUs are measured every minute on processed bytes, flows, compute (0.05 vCPU per LCU) and memory (0.1 GiB per LCU), and you pay for the highest dimension plus the hourly charge. The pricing page notes that external authorization can make compute the highest dimension. The authorization service's own compute is billed separately as well.

</details>

13. A platform team in Seoul wants to run ELB for Envoy next to its EKS clusters in `ap-northeast-2`. What does the GA announcement say?
   - A) Seoul is one of the 14 GA Regions.
   - B) Asia Pacific (Seoul) is not among the 14 GA Regions; the listed Asia Pacific Regions include Tokyo, Hong Kong and Singapore.
   - C) The product is global and has no Region.

<details>
<summary>Show Answer</summary>

**Answer: B) Asia Pacific (Seoul) is not among the 14 GA Regions; the listed Asia Pacific Regions include Tokyo, Hong Kong and Singapore.**

**Explanation:** The What's New post lists the 14 Regions, and Seoul is not one of them. A proxy runs in subnets of one VPC in its Region and sends traffic directly to pod IPs, so a Seoul cluster cannot use it in-Region today. Re-check the Region list before planning.

</details>

14. In the desk exercise, the `ext_authz` service also checks that the caller's source IP is on a partner allowlist. Why is that a no-go item for migrating to ELB for Envoy?
   - A) `ext_authz` cannot read headers on ELB for Envoy.
   - B) The controller's migration guide states that backends see an AWS-owned address, not the client's, in `X-Forwarded-For` and `X-Envoy-External-Address`, so an IP allowlist would stop matching the real caller.
   - C) Partner allowlists require AWS PrivateLink, which ELB for Envoy replaces.

<details>
<summary>Show Answer</summary>

**Answer: B) The controller's migration guide states that backends see an AWS-owned address, not the client's, in `X-Forwarded-For` and `X-Envoy-External-Address`, so an IP allowlist would stop matching the real caller.**

**Explanation:** Logic keyed on the client IP must move to something the proxy preserves, such as a token claim, or to an earlier layer, before a migration. The same guide also lists static IP addresses, PrivateLink and Global Accelerator as not supported yet, which matters to partners that allowlist the load balancer's addresses.

</details>

15. In the Tokyo appendix setup, you want an equal share per Pod across two sites. Which configuration does the appendix use?
   - A) Fix 50:50 in `weighted_clusters`.
   - B) Put both headless Service names into one `STRICT_DNS` cluster with `ROUND_ROBIN`.
   - C) Put one ClusterIP address per site into a `STATIC` cluster.

<details>
<summary>Show Answer</summary>

**Answer: B) Put both headless Service names into one `STRICT_DNS` cluster with `ROUND_ROBIN`.**

**Explanation:** DNS returns every Ready Pod address, so the load is spread across individual endpoints. With only one address per site the share does not follow the Pod count.

</details>

16. When your xDS server matches the certificate SAN against `node.cluster`, which is correct?
   - A) Check once, on the first message.
   - B) Do not check, because the security group identifies the proxy.
   - C) Check every request that carries `node`, and apply the same rule to SotW and Delta.

<details>
<summary>Show Answer</summary>

**Answer: C) Check every request that carries `node`, and apply the same rule to SotW and Delta.**

**Explanation:** The proxy asserts `node` itself and it can change in later messages. A Delta path without authorization bypasses the SotW check.

</details>

Completion: explain every answer with a section of the chapter, and label any numbers you use as **sourced from the cited page** or **worked scenario, not measured**.
