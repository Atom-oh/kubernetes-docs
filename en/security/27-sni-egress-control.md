# Blocking SNI Spoofing in Network Firewall with Route 53 Resolved IP Validation

> **re:Invent 2026 Series · Part 14**\
> **Test environment**: Seoul Region, AWS Network Firewall (strict order, Classic policy), AWS CLI 2.44.8, `jq`, Amazon Linux 2023 (arm64)\
> **Measured on**: December 27, 2026\
> **Last Updated**: December 28, 2026

Domain-based egress firewalls usually look at the SNI in the TLS ClientHello. The client writes SNI, so it **is not tied to the destination IP.** This page covers narrowing that gap with [Route 53 Resolved IP Validation](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html) ([October 2026](https://aws.amazon.com/about-aws/whats-new/2026/10/network-firewall-route-53-ip-validation/)), when legitimate connections break, and what remains open.

## 1. Two points of inspection

The IPs answered by the VPC Resolver are recorded and the firewall compares destination IPs against them.

```mermaid
flowchart TB
    D[DNS lookup] -->|record answered IPs| R[(lookup records)]
    S[SYN] --> P{policy check<br/>was this IP ever resolved}
    P --> H[ClientHello] --> Q{rule condition<br/>SNI, and IP resolved<br/>for that name}
    R -.-> P
    R -.-> Q
```

| Setting | Question |
|---|---|
| Policy `Route53ResolvedIPValidation` | Resolved under **any name**? |
| Rule `aws_route_53_resolved_domain` | Resolved under **this name**? (needs the policy setting) |

```json
"Route53ResolvedIPValidation": {
  "Action": "REJECT",
  "DNSFirewallRuleGroupId": "<rule-group-id>",
  "DNSExpiryExceptionPolicy": "CONTINUE"
}
```

```text
pass tls $HOME_NET any -> any 443 (tls.sni; content:"example.com"; nocase; startswith; endswith; aws_route_53_resolved_domain:"example.com"; flow:to_server,established; sid:20;)
```

Domain list rule groups use `"TargetTypes": ["TLS_SNI", "AWS_ROUTE_53_RESOLVED_DOMAIN"]`. The DNS Firewall rule group is only the channel for lookup records: it may be empty but must be associated with the VPC.

## 2. Results

SNI set to an allowed domain while connecting to a different server (60 attempts).

| Setup | Passed |
|---|---|
| SNI only | 60/60 |
| SNI + policy check, target's name never resolved | 0/30 |
| SNI + policy check, after resolving the target's real name once | **30/30** |
| SNI + name condition in rule | 0/60 |

The policy check alone is a layer against **hard-coded IP connections**; SNI spoofing is stopped by the name-condition rule. Using only the IP condition without SNI lets other names sharing the IP pass (CDNs). Lookup records are [shared](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html) by every VPC associated with the rule group. `route53_resolved_ip: true` in the alert log means "resolved under some name", not "legitimate". With `REJECT`, connections to IPs that were never looked up are refused even when not TLS; a UDP 53 query to `8.8.8.8` was blocked despite a pass rule.

## 3. Legitimate connections that break

| Situation | Result | Fix |
|---|---|---|
| IP resolved before enabling | 15/15 blocked | Enable `ALERT` first to build records |
| S3 IP from another resolver (`8.8.8.8`) | 24/50 blocked (intermittent) | Use the VPC default DNS |
| Server in an AZ different from the firewall | 20/20 blocked | A firewall endpoint per AZ (records are per AZ) |
| Rule lists only the CNAME target | 10/10 blocked | List the **name the program asks for** |

These conditions were chosen to provoke failures; they are not production false-positive rates. Connecting immediately after lookup to services with rotating IPs such as S3, and reusing IPs past TTL for 3 hours under `CONTINUE`, was not blocked (cause not determined).

## 4. What stays open

- **Other tenants under an allowed domain**: requests to someone else's bucket through the allowed S3 endpoint reach S3. Use bucket/account-aware controls such as an [S3 VPC endpoint policy](https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html).
- **ECH (Encrypted Client Hello)**: the plaintext SNI is the provider's outer name, so allowing it hides which site follows. Do not allow-list outer names; disable ECH on managed servers and browsers.
- Block external DNS and DoH egress and pair with a [DNS allow list](./26-dns-exfiltration-firewall.md).

## 5. Rollout

Use a current AWS CLI. An older one (2.35.11) does not know this setting, and `update-firewall-policy` overwrites the whole policy, which can erase it. Check IaC tool support too.

1. **Pre-checks**: FLOW and ALERT logs, whether policy and rule group are shared (`NumberOfAssociations`), all VPCs that resolve. First enable or disable [may restart the engine](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-policy-setting.html); existing flows follow [`StreamExceptionPolicy`](https://docs.aws.amazon.com/network-firewall/latest/developerguide/stream-exception-policy.html) (API default `DROP`), so use a maintenance window. Strict order needs drop and alert default actions.
2. Associate an empty DNS Firewall rule group with the VPC (if DNS Firewall does not answer, [lookups are blocked by default](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html)).
3. Set the policy to `ALERT` and [observe about 24 hours](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-recommendations.html).

```bash
# destinations never resolved = sources to fix
find fwlogs -path '*flow*' -name '*.gz' -exec zcat {} + \
  | jq -r '.event | select(.netflow.route53_resolved_ip == false)
      | [.src_ip, .dest_ip, .dest_port, .proto] | @tsv' | sort | uniq -c | sort -rn
```

4. First confirm CloudWatch `DnsAzUnavailableFlows` is 0: in an unsupported AZ the name rule drops traffic even while the policy is `ALERT`. Then add the name condition to rules. **Rules block immediately even while the policy is `ALERT`.**
5. Switch the policy to `REJECT` and verify with real connections; a few seconds after a change can mix old behavior.
6. To roll back, **remove the rule's name condition first**, then remove the setting.

`BypassDestinationValidationIPRanges` (destinations to skip) and `SourceIPRanges` (sources to check) have opposite meanings, and `SourceIPRanges: []` [checks nothing](https://docs.aws.amazon.com/network-firewall/latest/APIReference/API_Route53ResolvedIPValidation.html) (only storage of the setting was verified). If `SourceIPRanges` is omitted, only the CIDRs of the firewall's VPC and attached VPCs are validated, so a central Transit Gateway firewall must list every client range plus its own. Alarm on `DnsUnresolvedFlows`. Connections blocked at SYN by the policy check leave no alert log, and flow logs appeared more than 10 minutes late. The read-only [`check-egress.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress) finds rules trusting names alone.

## 6. Operating example

At re:Invent 2026 [SEC364](https://youtu.be/N22qT-aULaE), Coupang described gathering egress from many accounts through a Transit Gateway into an inspection VPC, default deny with domain allows, pairing `alert` with `pass`, and automating allow requests through PR and CI/CD. Documentation says a central design needs the [firewall attached to the Transit Gateway](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-how-it-works.html) to pass AZ information (not tested; this is not a reproduction of their setup).

## Cost and limits

The feature has no extra charge. In Seoul the firewall costs USD 0.395 per endpoint-hour and USD 0.065 per GB ([pricing](https://aws.amazon.com/network-firewall/pricing/), checked December 27, 2026). Record expiry behavior, DoH, central designs, IPv6/QUIC, Next Generation policy and production false-positive rates were not verified.

## References

- [Source article (Korean)](https://blog.atomai.click/sni-spoofing-egress/) · [Raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/sni-spoofing-egress)
- [AWS Security Blog](https://aws.amazon.com/blogs/security/introducing-route-53-resolved-ip-validation-for-aws-network-firewall/) · [Troubleshooting](https://docs.aws.amazon.com/network-firewall/latest/developerguide/route53-resolved-ip-validation-troubleshooting.html) · [SNI, RFC 6066](https://www.rfc-editor.org/rfc/rfc6066#section-3)
- [DNS exfiltration blocking](./26-dns-exfiltration-firewall.md) · [Quiz](../quizzes/security/27-sni-egress-control-quiz.md)
