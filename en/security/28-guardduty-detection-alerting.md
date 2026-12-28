# GuardDuty From Detection to Alert: Latency, Aggregation and Gap Checks

> **re:Invent 2026 Series · Part 15**\
> **Test environment**: Ohio Region (us-east-2), existing detector unchanged (S3 and Lambda protection on, 6-hour finding publishing frequency)\
> **Measured on**: December 27, 2026\
> **Last Updated**: December 28, 2026

Having GuardDuty on and receiving an alert are separate things. This page times detection and alerting with harmless actions, shows where information drops out of alerts, and how to check. For Runtime Monitoring see [Runtime Security](./08-runtime-security.md).

## 1. The path

```mermaid
flowchart LR
    E[CloudTrail, S3 data events,<br/>Lambda network logs, S3 object scan] --> D[Detector<br/>per Region]
    D --> F[Finding]
    F --> B[EventBridge rule] --> T[SNS, SQS, tickets]
```

- **No EventBridge rule, no alert** (Security Hub CSPM and S3 export are separate paths).
- Inputs are enabled at different scopes: CloudTrail management events are [always on](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_data-sources.html), S3 data events need S3 protection, and **S3 object content scanning needs a per-bucket [Malware Protection plan](https://docs.aws.amazon.com/guardduty/latest/ug/gdu-malware-protection-s3.html)**.

## 2. Results

Each action ran 5 times at 12-minute intervals (the test file is the [EICAR](https://www.eicar.org/download-anti-malware-testfile/) standard string; action time, `CreatedAt` and SQS arrival recorded).

| Action | Finding type (severity) | Finding created, median (min–max) | Alert arrival |
|---|---|---|---|
| EICAR upload | `Object:S3/MaliciousFile` (8.0) | 1.1s (0.8–1.5) | 26.2s |
| Public Access Block disabled | `Policy:S3/BucketBlockPublicAccessDisabled` (2.0) | 8m58s (7:32–9:28) | 9m6s |
| Server access logging disabled | `Stealth:S3/ServerAccessLoggingDisabled` (2.0) | 8m55s (7:18–9:28) | 9m7s (round 1) |

AWS says [log-based detection takes about 15 minutes](https://aws.amazon.com/blogs/security/get-to-know-amazon-guardduty-runtime-monitoring-for-amazon-ec2/) with no SLA. These are one day's samples.

**Same end state, different result.** A bucket whose logging was turned off was detected 5/5; one that never had it was 0/5. Files uploaded before the plan existed, or into buckets without a plan, were also 0/5. Findings describe **actions**: check existing misconfiguration with [Security Hub CSPM S3 controls](https://docs.aws.amazon.com/securityhub/latest/userguide/s3-controls.html) or AWS Config, and existing objects with [on-demand scan](https://docs.aws.amazon.com/guardduty/latest/ug/malware-protection-s3-on-demand.html).

## 3. Finding aggregation

When one role disabled logging on 5 buckets, only the first produced a new alert; the rest were [merged into the existing finding](https://docs.aws.amazon.com/guardduty/latest/ug/finding-aggregation.html) (`Count` 5). One update arrived at a [scheduled time](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html) naming **only the last bucket**. Buckets 2–4 appeared in no alert. Aggregation criteria differ by type.

So silence is not an end: query CloudTrail for every such call.

```bash
aws cloudtrail lookup-events --region us-east-2 --start-time 2026-12-27T03:10:00Z \
  --lookup-attributes AttributeKey=EventName,AttributeValue=PutBucketLogging \
  --query 'Events[].CloudTrailEvent' --output json |
jq -r '.[] | fromjson
  | select(.errorCode == null and .requestParameters.BucketLoggingStatus.LoggingEnabled == null)
  | [.eventTime, .requestParameters.bucketName,
     .userIdentity.sessionContext.sessionIssuer.userName // .userIdentity.arn] | @tsv'
```

The publishing frequency can be 15 minutes or 1 hour; [Detective documentation](https://docs.aws.amazon.com/detective/latest/userguide/detective-recommendations.html) recommends 15 minutes (no GuardDuty cost impact; not changed here).

```bash
# not run. In Organizations only the administrator account can change it
aws guardduty update-detector --detector-id <detector-id> --finding-publishing-frequency FIFTEEN_MINUTES
```

## 4. Severity filters

With the [documented example](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html) `"severity": [{"numeric": [">=", 4]}]`, the Low bucket-configuration findings never arrive. Excluding them is valid, but "no alert" is not "nothing happened". Rather than dropping by severity, **route**: High and above to paging, Low and Medium to a daily channel.

## 5. Actions that produced no finding

Bulk read and delete by a new role, test-domain lookup from a Lambda outside a VPC, and connecting to a threat-list entry holding a documentation-reserved address produced no finding in 5 runs. **This does not mean GuardDuty cannot detect them.** Anomaly findings compare with learned behavior ([S3 types](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_finding-types-s3.html)), [Lambda protection](https://docs.aws.amazon.com/guardduty/latest/ug/lambda-protection.html) currently reads flow logs, and threat lists apply [only to publicly routable addresses](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_upload-lists.html). Do not reuse EC2 test procedures for Lambda. re:Invent 2026 [SEC501](https://youtu.be/OJh5UYolGPM) explains that with rare malicious events even an accurate detector mostly raises false alarms, so alerts are raised for **clusters**, not single events.

## 6. Checking your account

[`check-gaps.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing) (read-only, Python and boto3) finds disabled protections, unscanned buckets and severities with no alert route. Exit codes 0/10/30 (ok/gap/read failure). Detectors are per Region, so run per Region; it reads only the default event bus and does not check receivers. Its output is in Korean.

```bash
python3 check-gaps.py --region us-east-2 --bucket <bucket-name>
```

A minimal alert setup is an SNS topic, a topic policy limiting publish to that rule with `aws:SourceArn`, and an input transformer including `detail.service.count`. If `count` grew, look for repeated calls in CloudTrail.

### Limits of sample findings

`create-sample-findings` proves only that rule and receiver are connected. API and EventBridge titles carried no `[SAMPLE]`, so check `service.additionalInfo.sample`. Repeated samples arrive at once, so **update delay is not reproduced**, nor scan coverage or detection time.

## Suggested order

1. Check each used Region for detector and alert gaps.
2. Enable Malware Protection plans on upload buckets, [confirm `ACTIVE`](https://docs.aws.amazon.com/guardduty/latest/ug/how-malware-protection-for-s3-gdu-works.html), then test ([cost](https://aws.amazon.com/guardduty/pricing/)).
3. Decide the publishing frequency.
4. Find existing misconfiguration with Security Hub CSPM or Config.
5. For organization-specific forbidden actions review [Custom Detection Rules](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html) (not tested).

## Limits

11 actions, 5 times each (Lambda repeats are not independent), one Region, waiting at least 180 minutes. Update time and repeated sample alerts were observed once. Conditions that trigger anomaly findings, threat lists with public addresses, and [preview features](https://docs.aws.amazon.com/guardduty/latest/ug/what-is-guardduty.html) (Investigation) were not verified.

## References

- [Source article (Korean)](https://blog.atomai.click/guardduty-detection-gaps/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing)
- [IND3350 Visa session](https://youtu.be/U-u1nGpLzyY) · [Quiz](../quizzes/security/28-guardduty-detection-alerting-quiz.md)
