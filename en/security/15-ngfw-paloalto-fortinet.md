# Palo Alto and Fortinet NGFW Design and Operations on AWS/EKS

> **Review basis**: Official VM-Series/FortiGate-VM AWS GWLB integration guides and vendor security advisories. Review examples against the chosen supported branch and deployment mode.
> **Last Updated**: December 16, 2026

An NGFW applies configured policies to traversing sessions. Adding an appliance does not establish inspection of every VPC or Pod flow. This chapter compares integration requirements, management, TLS, sessions and capacity, then connects to [GWLB path validation](./16-gwlb-geneve-inspection.md).

## 1. Choose the deployment model

| Model | Structure | PoC evidence |
|---|---|---|
| Distributed inspection | Paths and appliances in workload VPCs | Local paths, AZ separation and policy consistency across fleets |
| Central inspection | Selected multi-VPC traffic through TGW/inspection VPC | Symmetry, TGW appliance mode, NAT and exceptions |
| GWLB insertion | GWLBE delivers to a GENEVE-compatible fleet | Encapsulation, health, flow reassignment and appliance policies |
| Vendor-managed service | Supported managed-NGFW deployment | Product-specific routing, policies, logging and account responsibility |

Central inspection covers traffic routed into TGW. Verify VPC-local, node-local and other connectivity separately. GWLB endpoints and TGW appliance mode do not provide inspection without an appliance. [S24] [S29] [S30]

VM-Series differs from Palo Alto Cloud NGFW; FortiGate-VM differs from FortiWeb. Match support, features and advisories to the actual product. The Cloud NGFW exclusion in CVE-2026-0322 applies to that advisory. [S03]

### December 2026 Update: AWS Network Firewall options to compare

A vendor PoC is usually compared with AWS Network Firewall. Several late-2026 changes alter that comparison, so record which of them the baseline actually uses.

| Change | What AWS states | Comparison note |
|---|---|---|
| [Next generation firewall (NGFW) policy][S79] (Nov 10) | A `FirewallPolicyV2` policy with a **firewall engine** for access control and an **IPS engine** for managed or custom IPS rule groups, each with its own capacity. Embedded rule groups draw capacity on demand; all rules are stateful. Existing (Classic) policies keep working, and a firewall uses one policy type or the other. All commercial and AWS GovCloud (US) Regions, no additional charge. [S79] [S80] | Compare zone or security policy plus threat profiles on the appliance with the firewall and IPS sections, not with a single Classic rule list. |
| [Agentic Offensive Frameworks in active threat defense][S81] (Dec 14) | The active threat defense managed rule group (`AttackInfrastructure`) now includes indicators for agentic offensive framework infrastructure, updated by AWS. In a Next Generation policy it is an IPS-typed managed rule group in the IPS section, so the `ActionOrder` variant applies. Available wherever Network Firewall runs, including GovCloud (US) and China. [S81] [S82] | Record which threat-intelligence feeds the vendor fleet and the AWS baseline each subscribe to before comparing block rates. |
| [Explicit proxy and NAT Gateway association][S83] (Nov 19) | Network Firewall associated with a NAT Gateway acts as an explicit proxy and as a transparent firewall with native NAT under one policy. VPCs, including ones with overlapping CIDRs, reach it through VPC endpoints, and filtered traffic leaves from the NAT Gateway's address. Listed in 16 Regions; **Asia Pacific (Seoul) is not listed**. [S83] | Traffic exits through the NAT Gateway, so treat it as an outbound path. Compare it with vendor explicit-proxy modes, including how client proxy settings are distributed. |
| [Automated internet firewall][S84] (**preview**, Nov 20) | Network Firewall with native NAT enforced at the Internet Gateways of VPCs in scope (selected VPCs, an account, an organization or an OU), for inbound and outbound IGW traffic, without routing changes. It ships a default policy that uses Amazon managed rule groups, including active threat defense, and can extend to future VPCs and subnets. Preview in all Regions except "MXP", AWS GovCloud and China, as the post words it. Started from the Amazon VPC or Network Security Manager console. [S84] | A guardrail for IGWs that already exist. It does not change this guide's exposure model: the only public entry stays CloudFront to an internal load balancer through a VPC origin, with no public IPs on compute. Preview terms apply. |
| [VPC IPAM policies][S85] (Nov 20) | IPAM policies can allocate the public IPv4 addresses that automated internet firewall uses from chosen IPAM pools (BYOIP or Amazon-provided contiguous blocks), in all commercial Regions. If a pool runs out, resources fall back to Amazon-provided addresses. [S85] | Partners who allowlist your egress addresses must also be told about the fallback case. |

The managed AWS options remove appliance patching and GENEVE handling but not the evidence this chapter asks for: route coverage, NAT location, Pod attribution and log retention still need the same PoC records. For Transit Gateway context sharing, which AWS Network Firewall and Palo Alto Networks Software Firewalls can consume, see [GWLB and GENEVE](./16-gwlb-geneve-inspection.md#tgw-network-function-attachment).

### Connecting a new account: does its traffic pass the inspection firewall?

When a new account or VPC joins an existing network, the connection type decides whether central inspection sees its traffic at all. Two questions settle it: must this flow pass the central firewall, and does it start in the data center or office, or in another VPC?

| Connection | Passes central inspection? | Fits when |
|---|---|---|
| Transit Gateway attachment (TGW shared through AWS RAM) | Yes, when the TGW route tables send the flow through the inspection VPC [S91] | The flow must be inspected and existing firewall policy and route-table design should be reused. Each attachment adds cost. |
| VPC peering | No. Peering is not transitive and does not support edge-to-edge routing, so traffic cannot hairpin through the inspection VPC [S91] [S92] | Only VPC-to-VPC traffic between a few VPCs that security groups and NACLs alone may govern |
| Direct Connect gateway associated with the new VPC's virtual private gateway | No for TGW-based inspection: on-premises traffic reaches the VPC directly over the private virtual interface. A Direct Connect gateway that is already associated with a TGW cannot also take a virtual private gateway, so this needs a separate Direct Connect gateway, and VPCs on one Direct Connect gateway cannot have overlapping CIDRs [S95] | Latency matters more than central inspection, and the data center firewall or controls in the VPC inspect the flow |
| AWS PrivateLink (NLB endpoint service) | Not for the endpoint-to-service hop. Clients that reach the interface endpoint through the TGW can still pass the inspection VPC on the way to it. Only the service's listener ports are exposed, connections start from the consumer side only, and CIDRs may overlap [S93] | The account offers a single service, such as one internal API, and nothing else needs to be reachable |

Route advertisement is a separate control from inspection. With a TGW associated to a Direct Connect gateway, on-premises receives **only the allowed prefixes** configured on that association, not the attached VPC CIDRs. The usual surprise is an existing summary prefix (for example a `/8` or `/16`) that already covers the new VPC's range, so the data center can route to it from the first day; whether the traffic then arrives is decided by the TGW route-table association and propagation. To keep the new range separate, use its own route table on the shared TGW and adjust the allowed prefixes if a more specific advertisement is needed. A second TGW joined by peering also isolates routes, but it adds a hop and another set of route tables to operate. [S94]

Record the chosen connection in the PoC plan (section 8) with a flow test that proves which path is used: a flow that should be inspected must appear in the firewall's logs, and a flow that should not must be explained by the table above.

## 2. Vendor-specific GWLB integration

| Review item | Palo Alto VM-Series | Fortinet FortiGate-VM |
|---|---|---|
| Integration | PAN-OS GWLB integration, vendor templates or manual configuration | GENEVE interfaces and single/multi-AZ deployment guides |
| Data path | Decapsulation followed by interface/zone/security policy | Decapsulation followed by interface/policy processing |
| Encapsulation | UDP 6081 and supported release/mode | UDP 6081, GWLB-node GENEVE configuration and AWS TLV handling [S42] |
| Policy prerequisites | Interfaces, zones, allowance and security profiles | GENEVE interfaces, firewall policies and UTM/security profiles |
| Management | Applicable Panorama/management structure and change audits | Applicable FortiManager/FortiAnalyzer structure and change audits |
| Failure/scaling | GWLB registration/deregistration and appliance session/configuration handling | GWLB registration/deregistration and appliance session/configuration handling |

Sources: [VM-Series overview][S19], [manual configuration][S20], [enabling integration][S21], [Fortinet interface configuration][S22] and [FortiGate deployment guide][S23]. AWS defines the GWLB GENEVE TLV format and Option Class `0x0108` separately in its [target-group documentation][S42]. The referenced Fortinet 7.0.0 guide establishes deployment mechanics; **it is not a recommended production version**. Check the guide, PSIRT and image for the supported branch actually selected.

### Palo Alto: integration, interfaces and default zone policy

Match GWLB integration support with actual interfaces, zones, health checks and policies. The enable guide describes management/data interface swapping and enabling GWLB inspection. A minimum feature-support version is not a current safe patch or production-version recommendation. [S21]

The manual guide says HTTP health checks cannot be used and recommends HTTPS/TCP, but later includes an HTTP-enablement sentence in the management-profile step. **Do not turn that ambiguity into automatic configuration.** Verify supported protocols and responses in the chosen version/template and seek vendor clarification. Health success does not establish functioning signatures, licensing or inspection policies. [S20]

AWS also documents HTTPS-health failure for targets supporting only TLS 1.3; the health endpoint must support an earlier version such as TLS 1.2. This health requirement is separate from inspected application TLS support. [S26]

The same guide states that GWLB traffic is treated as intrazone and that the default intrazone rule allows all traffic. Review the default action and applied profiles so traffic outside intended policies is denied. Enabling interfaces alone does not complete the blocking policy. [S20]

### Fortinet: validate interfaces and policies together

Fortinet's post-deployment guide uses the same-AZ GWLB interface IPv4 address as the GENEVE peer and configures egress back through the receiving GENEVE interface. Do not substitute a management/application address. Check required encapsulation metadata and the selected mode's support against deployment documentation. [S22] [S23]

A GENEVE interface without the intended allow/deny policies and inspection profiles is insufficient. A separate FGCP HA design and independent GWLB targets are also different constructs. Select a supported vendor HA/session-sharing mode and validate it.

## 3. Protect the appliance management plane

```mermaid
flowchart TB
    M["Approved management path + administrator authentication"] --> C["Panorama / FortiManager etc."]
    M --> F["Appliance management interface"]
    C --> F
    G["GWLB data path UDP 6081"] --> P["Appliance inspection interface"]
    F -. "Configuration changes" .-> P
    F --> L["External audit / log storage"]
    P --> L
```

This is a logical responsibility split; actual ENI/subnet counts follow the chosen vendor template.

Proposed management criteria:

- Restrict appliance/manager HTTPS, SSH and APIs to approved management paths and sources.
- Manage individual accounts, least privilege, supported MFA and a separate recovery account.
- Audit administrative/configuration changes for automation tokens, SSO and central management.
- Check public IPs, EIPs, listeners, alternate ports and other ENIs for actual exposure.
- Preserve logs/configuration revisions externally and verify time synchronization.
- Inventory supported branches, hotfixes, signatures and manager compatibility.

PAN-OS advisories recommend restricting management to trusted internal addresses. The 2026 RCE includes authenticated attackers, so review both source restrictions and administrator authentication. [S03] [S04]

The manual deployment guide assigns an EIP to the management ENI. Treat that as a sample setup step, not a default exposure requirement: reconcile actual access with the advisories' trusted-internal-source restriction before production adoption. [S20] [S03] [S04]

The FortiCloud SSO incident included cross-account logins and administrator/VPN changes. The official correction excludes third-party SAML IdPs and FortiAuthenticator from that issue; do not generalize it to every SSO mechanism. [S05] [S06]

## 4. TLS visibility

| Inspection point | Default visibility | Payload-inspection review |
|---|---|---|
| NGFW before HTTPS termination | Packets, connections and exposed TLS metadata | Supported decryption, keys/certificates and client compatibility |
| WAF-associated CloudFront/ALB | Request portions supplied to WAF by the resource | Body/gRPC/oversize limits |
| NGFW on reencrypted ALB→Pod path | TLS connection on that segment | Separate decryption or endpoint-layer inspection |
| Mesh mTLS segment | Observable peer/transport metadata | Mesh trust, authorization and supported inspection location |

GWLB encapsulates with GENEVE rather than terminating TLS. GENEVE itself is not encryption. Network Firewall TLS inspection also requires separate policy/certificate configuration. Appliance traversal and successful decryption are different facts. [S24] [S31] [S35]

A decryption PoC should cover TLS versions/ciphers, HTTP/2, gRPC, WebSocket, mTLS, certificate pinning, client CA trust and regulatory exceptions. Record compensating controls for exemptions. A setting named “SSL inspection” does not prove that all encrypted payloads were inspected.

An HTTPS ALB target group does not prove backend certificate trust validation. AWS states that ALB does not validate target certificates; design any required server-identity checks separately. [S38]

### December 2026 Update: Resolved IP validation for domain rules

A domain rule normally matches the name the client asserts: the TLS SNI or the HTTP `Host` header. Since [October 21, 2026][S86], AWS Network Firewall can also check whether your VPC's Route 53 Resolver actually returned the connection's destination IP address. That closes the gap where a client sends an allowed SNI or `Host` value to an unrelated IP address, and it lets domain-based rules cover protocols without a domain field, such as SFTP and SSH. [S86] [S87]

- **Policy level** (resolved IP validation): a firewall policy setting that checks that the Resolver resolved the destination for any domain and applies an enforcement action to connections that fail. It can be used on its own.
- **Rule level** (resolved-domain rules): matches specific domains with the `AWS_ROUTE_53_RESOLVED_DOMAIN` domain list target type or the `aws_route_53_resolved_domain` Suricata keyword. It requires the policy-level setting.

The post lists all commercial Regions where Network Firewall and Route 53 Resolver DNS Firewall are available, at no additional charge. When comparing it with a vendor's SNI or URL filtering, include clients that resolve names somewhere other than the VPC Resolver (custom resolvers, DNS over HTTPS, hard-coded addresses) in the PoC, because the check is defined against the VPC Resolver's answers. [S86] [S87]

## 5. NAT, original addresses and Pod attribution

Correlate these observations for each session:

| Segment | Record |
|---|---|
| Application/Pod | Workload/namespace, request ID, Pod/node addresses and time |
| Node/CNI | SNAT behavior/mode and effective NetworkPolicy |
| Appliance | Observed five-tuple, policy/profile, action and decryption outcome |
| NAT/external | Translated address, destination, responses and retries |
| TGW/GWLBE | Attachment, AZ, route table and endpoint identity |

After node SNAT the appliance may see a node address rather than a Pod address. For default VPC CNI IPv4 egress outside VPC CIDRs, EKS documents translation to the node's primary address; verify actual external-SNAT, OS and routing configuration rather than treating this as universal. [S44]

Even preserved Pod addresses can change when Pods are replaced. Distinguish IP policy from Kubernetes label/identity policy and correlate with CNI/IPAM observations. [S33]

Requests and responses arriving at different appliances or with incompatible tuples can break stateful inspection. Validate stickiness, NAT location, TGW appliance mode and the selected deployment mode together. TGW appliance mode requires five-tuple stickiness; two/three-tuple modes are unsupported. Do not add arbitrary SNAT to a transparent GWLB design. [S25] [S29] [S30]

### December 2026 Update: Container attribute filters in Network Firewall

AWS Network Firewall [container associations][S90] keep a dynamic IP set of running Amazon EKS Pods or Amazon ECS tasks, learned from lifecycle events, which rule groups reference instead of hard-coded addresses. They are the AWS-side answer to the Pod attribution problem above, and they inherit its limits: they match IP addresses, and **for Amazon EKS, SNAT must be disabled**, otherwise traffic reaches the firewall with the node IP and the rules do not match. [S90] [S44]

- [Wildcards][S88] (Oct 8) allow values such as `app=payments-*` in one filter. [S88]
- [Logical operators][S89] (Dec 14) add OR and NOT through `AttributeFilterGroups`: up to 10 groups of 1 to 10 filters, a container must match every filter in at least one group, and `"Negated": true` excludes a match. A container without the filter's key matches neither the filter nor its negation. A monitoring configuration uses `AttributeFilters` or `AttributeFilterGroups`, not both. [S89] [S90]
- Each association has up to 5 monitoring configurations, each for one cluster in the same Region and account. [S90]
- A rule group references either regular IP sets (up to 5) or container associations (up to 30), never both. In a Next Generation policy, **firewall** rule groups do not support container association references; **IPS** rule groups do. [S90]

```json
{
  "ClusterArn": "arn:aws:eks:REGION:ACCOUNT:cluster/CLUSTER",
  "AttributeFilterGroups": [
    { "AttributeFilters": [
        { "Key": "namespace", "Value": "payments" },
        { "Key": "tier", "Value": "debug", "Negated": true } ] },
    { "AttributeFilters": [
        { "Key": "app", "Value": "checkout" } ] }
  ]
}
```

This monitoring configuration, adapted from the AWS example, tracks Pods in the `payments` namespace whose `tier` label is not `debug`, plus Pods labelled `app=checkout` in any namespace. A `payments` Pod without a `tier` label does not match the first group; it is tracked only if it also carries `app=checkout` and so matches the second. When comparing with a vendor's Kubernetes tag or label integration, compare how quickly each one sees a new Pod IP and what it does with an IP that has just been reused. [S90]

## 6. Sessions, scaling, licensing and capacity

GWLB provides target selection, health and flow failover, not automatic state replication between independent appliances. Test **existing and new sessions** during target addition/removal, `rebalance`, reboot and AZ loss. Where HA/session sharing is needed, verify the supported vendor mode and failure conditions. [S25]

Proposed measurement plan:

| Measurement | Conditions to hold constant |
|---|---|
| Throughput/packet rate | Packet size, bidirectional ratio, small packets and large bodies |
| Connection rate/concurrent sessions | TCP/UDP, keepalive and long-lived gRPC/WebSocket |
| Inspection-enabled throughput | Actual IPS, malware, URL, logging and TLS-decryption profiles |
| p50/p95/p99/errors | Application/appliance/TGW/AZ path and baseline |
| N-1/AZ loss | Remaining instance/license capacity, CPU/memory and policy readiness |
| Maintenance/scaling | Registration readiness, draining, policy/signature deployment and session interruption |

Datasheet values are not a controlled cross-vendor comparison. Record port, CPU, cryptographic and license/subscription limits. Total cost includes appliance EC2/EBS/licenses, GWLB/GWLBE, TGW, NAT, AZ transfer, logs and operations, priced separately for the real Region. This research includes no price quotation or measured performance.

## 7. Patching versus removing compromise

| State | Required checks |
|---|---|
| Affectedness established | Product, branch, hotfix, features, exposure and advisory revision |
| Patch completed | Actually deployed fixed release and manager/template/signature compatibility |
| Compromise removed | Administrator/VPN/system/configuration changes and related credential use |
| Recovery demonstrated | Inspection/business functions, restricted management, old/new sessions and external logs |

Fortinet’s 2025 analysis describes access persisting after earlier SSL-VPN patches. Its 2026 SSO analysis recommends configuration audit/restoration and credential rotation when compromise is confirmed. A current version alone does not complete eradication. [S07] [S05]

For that historical symlink issue, Fortinet identified 7.6.2, 7.4.7, 7.2.11, 7.0.17 and 6.4.16 as releases that remove the link on upgrade, while still requiring configuration review. These are historical remediation references, not 2026 version recommendations. [S07]

PAN-OS fixed-release/ETA tables can change by branch. Rather than turning a static version in this chapter into a deployment instruction, recheck the advisory at change time. [S03]

## 8. PoC acceptance criteria

These are proposed common criteria; compare usability, operating costs and performance after mandatory checks pass.

1. Supported image, license, branch and official integration agree.
2. Restricted management access and administrator/configuration changes are observable.
3. Request/response tuples and applied profiles can be correlated for allowed and denied sessions.
4. Decryption scope/exceptions and legitimate-client compatibility are explained.
5. All-unhealthy, single-target failure, AZ loss, scale-in and upgrade are tested with old/new sessions.
6. N-1 capacity and application latency/error SLOs are measured.
7. Advisory review, patching, eradication and rollback have named owners and evidence.

## Continue learning

- [GWLB and GENEVE Inspection](./16-gwlb-geneve-inspection.md)
- [WAF and Origin Protection](./14-waf-edge-api-security.md)
- [Incident Response](./13-defense-in-depth-incident-response.md)
- [Chapter quiz](../quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)

## References and Research Basis

Primary sources accessed on 2026-10-15; S79 to S90 were accessed on 2026-12-15 and S91 to S95 on 2026-12-16. Recheck advisories and constraints for the selected product/branch before changes.

- [S03: Palo Alto: CVE-2026-0322][S03]
- [S04: Palo Alto: CVE-2025-0108][S04]
- [S05: Fortinet: Analysis of SSO abuse on FortiOS][S05]
- [S06: CISA: Known Exploited Vulnerabilities Catalog][S06]
- [S07: Fortinet: Analysis of threat actor activity][S07]
- [S19: VM-Series: GWLB integration][S19]
- [S20: VM-Series: Manual GWLB integration][S20]
- [S21: VM-Series: Enable GWLB integration][S21]
- [S22: FortiGate: GWLB post-deployment configuration][S22]
- [S23: FortiGate: Security inspection with GWLB integration][S23]
- [S24: AWS: Gateway Load Balancers][S24]
- [S25: AWS GWLB: Target group attributes][S25]
- [S26: AWS GWLB: Health checks][S26]
- [S29: AWS: Centralized inspection with GWLB and TGW][S29]
- [S30: AWS: NAT Gateway scenarios][S30]
- [S31: RFC 8926: GENEVE][S31]
- [S33: EKS: Network security][S33]
- [S35: AWS Network Firewall: TLS inspection configurations][S35]
- [S38: ALB: Target groups][S38]
- [S42: AWS GWLB: Target groups][S42]
- [S44: EKS: Outbound internet access and SNAT][S44]
- [S79: AWS What's New: Network Firewall next-generation firewall policy (2026-11-10)][S79]
- [S80: AWS Network Firewall: Next Generation policies][S80]
- [S81: AWS What's New: Network Firewall detects Agentic Offensive Frameworks (2026-12-14)][S81]
- [S82: AWS Network Firewall: Active threat defense][S82]
- [S83: AWS What's New: Network Firewall explicit proxy and NAT Gateway association (2026-11-19)][S83]
- [S84: AWS What's New: Network Firewall automated internet firewall, preview (2026-11-20)][S84]
- [S85: AWS What's New: VPC IPAM policies support automated internet firewall (2026-11-20)][S85]
- [S86: AWS What's New: Network Firewall Route 53 Resolved IP Validation (2026-10-21)][S86]
- [S87: AWS Network Firewall: Resolved IP validation][S87]
- [S88: AWS What's New: Network Firewall wildcards for container attribute filters (2026-10-08)][S88]
- [S89: AWS What's New: Network Firewall logical operators for container attribute filters (2026-12-14)][S89]
- [S90: AWS Network Firewall: Container associations][S90]
- [S91: AWS Prescriptive Guidance: VPC peering and Transit Gateway][S91]
- [S92: AWS Knowledge Center: VPC peering connectivity][S92]
- [S93: AWS blog: Connecting networks with overlapping IP ranges][S93]
- [S94: AWS Direct Connect: Allowed prefixes interactions][S94]
- [S95: AWS Direct Connect: Virtual private gateway associations][S95]

[S03]: https://security.paloaltonetworks.com/CVE-2026-0322
[S04]: https://security.paloaltonetworks.com/CVE-2025-0108
[S05]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-sso-abuse-on-fortios
[S06]: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json
[S07]: https://www.fortinet.com/blog/psirt-blogs/analysis-of-threat-actor-activity
[S19]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer
[S20]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/manually-integrate-the-vm-series-with-a-gateway-load-balancer
[S21]: https://docs.paloaltonetworks.com/vm-series/deployment/public-cloud/set-up-the-vm-series-firewall-on-aws/vm-series-integration-with-gateway-load-balancer/enabling-vm-series-integration-with-a-gwlb
[S22]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/337773/post-deployment-configuration
[S23]: https://docs.fortinet.com/document/fortigate-public-cloud/7.0.0/aws-administration-guide/571235/security-inspection-with-gateway-load-balancer-integration
[S24]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/gateway-load-balancers.html
[S25]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html
[S26]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/health-checks.html
[S29]: https://aws.amazon.com/blogs/networking-and-content-delivery/centralized-inspection-architecture-with-aws-gateway-load-balancer-and-aws-transit-gateway/
[S30]: https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-scenarios.html
[S31]: https://www.rfc-editor.org/info/rfc8926/
[S33]: https://docs.aws.amazon.com/eks/latest/best-practices/network-security.html
[S35]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/tls-inspection-configurations.html
[S38]: https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html
[S42]: https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/target-groups.html
[S44]: https://docs.aws.amazon.com/eks/latest/userguide/external-snat.html
[S79]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-launches-ngfw-policy/
[S80]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/firewall-policies-v2.html
[S81]: https://aws.amazon.com/about-aws/whats-new/2026/12/aws-network-firewall-agentic-offensive-frameworks/
[S82]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/aws-managed-rule-groups-atd.html
[S83]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-proxy-nat-gateway/
[S84]: https://aws.amazon.com/about-aws/whats-new/2026/11/network-firewall-automated-internet/
[S85]: https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-ipam-policies-firewall-lambda/
[S86]: https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/
[S87]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation.html
[S88]: https://aws.amazon.com/about-aws/whats-new/2026/10/aws-network-firewall-container-attributes-wildcard/
[S89]: https://aws.amazon.com/about-aws/whats-new/2026/12/network-firewall-logical-operators/
[S90]: https://docs.aws.amazon.com/network-firewall/latest/developerguide/container-associations.html
[S91]: https://docs.aws.amazon.com/prescriptive-guidance/latest/secure-outbound-network-traffic/vpc-region-communication.html
[S92]: https://repost.aws/knowledge-center/vpc-peering-connectivity
[S93]: https://aws.amazon.com/blogs/networking-and-content-delivery/connecting-networks-with-overlapping-ip-ranges/
[S94]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/allowed-to-prefixes.html
[S95]: https://docs.aws.amazon.com/directconnect/latest/UserGuide/virtualgateways.html
