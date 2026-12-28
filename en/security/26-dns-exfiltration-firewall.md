# Blocking and Detecting Data Exfiltration Through DNS Lookups

> **re:Invent 2026 Series · Part 13**\
> **Test environment**: Seoul Region, Route 53 Resolver DNS Firewall (including Advanced), Resolver query logging\
> **Measured on**: December 26, 2026\
> **Last Updated**: December 28, 2026

Even on a server with internet access removed, lookups to the VPC default DNS ([Route 53 VPC Resolver](https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html)) are not filtered by security groups or network ACLs. Data placed in the leading labels of a queried name reaches that domain's authoritative server (DNS tunneling). This page covers blocking and watching that path with [DNS Firewall](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-overview.html) and its limits. Evasion conditions are not discussed.

## 1. The path that remains

On a server whose only egress rule is 443 inside the VPC, `https://example.com` and `dig @1.1.1.1` timed out, but lookups through the VPC default DNS answered, and an `NXDOMAIN` for a freshly invented name had **travelled to the domain owner's DNS server**.

| Path | All egress allowed | Only VPC-internal 443 |
|---|---|---|
| VPC default DNS | works | **works** |
| Web (443) | works | blocked |
| External resolver directly (53) | works | blocked |
| DoH (443) | works | blocked |

## 2. Four layers

```mermaid
flowchart LR
    A[1 restrict egress<br/>external DNS and DoH] --> B[2 domain allow list]
    B --> C[3 Advanced detection]
    C --> D[4 query log analysis]
```

### 1. Close other paths

DNS Firewall sees only queries to the VPC default DNS. Do not allow port 53 in security groups; DoH uses 443, so narrow destinations or filter with [Network Firewall](./27-sni-egress-control.md).

### 2. Allow list

A deny list blocks only what it lists. An allow list blocks every unfamiliar domain, but **names under an allowed domain still pass**, so keep entries narrow.

```text
wide:    *.partner.example      # you do not know who receives lookups under it
narrow:  api.partner.example    # only names actually used
```

- List rules also apply to private hosted zone names, so include internal names and AWS endpoints such as SSM, STS and S3.
- CNAME targets are inspected by default, so [they need listing too](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-settings.html).
- If you do not know your domains, [Automated Allowlists](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-automated-allowlists.html) ([November 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/route-53-dns-firewall-auto-allowlists/)) builds candidates (Advanced pricing, not tested).

### 3. Advanced detection and rule order

Advanced tunneling and DGA detection have confidence levels. Results for queries the author built (3 runs; **not real attack detection rates**, and they change with the mix):

| Tunneling rule | Data-carrying shapes (1,080) | Benign names (300 long random + 380 real service) |
|---|---|---|
| HIGH | 30% detected | 0 false positives |
| LOW | 61% detected | 40% of the 300 long random names, 1 of 380 real service names |

Detection does not replace an allow list. DGA and tunneling rules do not substitute for each other, so enable both if needed.

DNS Firewall evaluates from the lowest priority number and **stops at the first match**. `ALERT` is not "warn and continue" but [**warn and pass**](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-rule-actions.html). Adding an `ALERT` ahead of a block undoes the block. Proposed order, based on documented behavior (the full setup was not tested):

```text
10  BLOCK  tunneling HIGH      # also evaluates exfiltration shapes under allowed domains
20  ALLOW  allowed domains
30  BLOCK  *
```

Start with alerting. Prepare [query logging](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-query-logs.html) or [EventBridge](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-firewall-eventbridge-integration.html) first, check existing priorities, then attach behind them.

```bash
aws route53resolver list-firewall-rule-group-associations --vpc-id "$VPC_ID"
G=$(aws route53resolver create-firewall-rule-group --name dns-tunnel-alert \
  --query FirewallRuleGroup.Id --output text)
aws route53resolver create-firewall-rule --firewall-rule-group-id "$G" \
  --name tunnel-low --priority 10 --action ALERT \
  --dns-threat-protection DNS_TUNNELING --confidence-threshold LOW
aws route53resolver associate-firewall-rule-group --firewall-rule-group-id "$G" \
  --vpc-id "$VPC_ID" --priority 9000 --name dns-tunnel-alert
```

- Alert events **do not include the confidence level**; use separate rule groups to count per level (Advanced pricing per group).
- Queries matched by an earlier `ALLOW` or `BLOCK *` never reach a later `ALERT`, so **0 alerts is not safety**.
- Testing tunneling detection with private hosted zone names detects nothing and looks "broken" (0 of 180 in the measurement, cause unconfirmed). Verify with a public domain you own.
- By default queries are blocked if the firewall fails (fail closed); configure this in [VPC settings](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver-dns-firewall-vpc-configuration.html).

### 4. Search the query logs

What detection misses is still logged. CloudWatch Logs Insights:

```text
filter ispresent(srcids.instance)
| parse query_name /(?<parent>[^.]+\.[^.]+)\.$/
| stats count_distinct(query_name) as names, count(*) as lookups by srcids.instance, parent
| sort names desc
| limit 20
```

This counts **distinct names** one server asked under one domain. The ranking is an order of inspection, not a culprit list; domains with many names such as `amazonaws.com` also rank high. Extend the regex for `co.kr`-style domains.

## 3. Removal

A VPC association of a group with an Advanced rule costs **USD 0.16 per hour**. Disassociate (`disassociate-firewall-rule-group`), wait for completion, then delete the rule and group. See the source [scripts](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall).

## Cost and limits

- List rules cost USD 0.60 per million queries and custom lists USD 0.0005 per domain per month ([pricing](https://aws.amazon.com/route53/pricing/), checked December 26, 2026). Query log storage is extra.
- Not verified: real malicious domains, two-way tunnels, long-running queries, other Regions, the full setup with `BLOCK *`. Condition files are not published, so readers cannot reproduce the percentages.
- Connections that use IP addresses directly skip DNS and are invisible here.

## References

- [Source article (Korean)](https://blog.atomai.click/dns-exfiltration-firewall/) · [Aggregates](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/dns-exfil-firewall)
- [Advanced protections](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/firewall-advanced-protections.html) · [AWS blog on egress control](https://aws.amazon.com/blogs/security/prevent-data-exfiltration-aws-egress-controls-for-cloud-workloads/)
- [Quiz](../quizzes/security/26-dns-exfiltration-firewall-quiz.md)
