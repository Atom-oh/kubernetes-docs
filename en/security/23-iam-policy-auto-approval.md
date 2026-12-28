# Criteria for Auto-Approving IAM Policy Changes

> **re:Invent 2026 Series · Part 8**\
> **Test environment**: Seoul Region, boto3 1.42.97, AWS CLI 2.35.11, Python 3.9\
> **Measured on**: December 26, 2026\
> **Last Updated**: December 28, 2026

Human review of every IAM policy change request becomes a delay; no review becomes a risk. This page combines IAM Access Analyzer's pre-attachment checks to **auto-approve only changes inside a pre-approved scope** and send everything else to a person.

## 1. Background: the Netflix case

The re:Invent 2026 [IND379 session](https://youtu.be/VZPGkBVRnzA) describes 1,400 AWS accounts, 40,000 IAM roles and 10 cloud security administrators (checked through automatic captions). Developers state an **intent** instead of JSON; a tool turns it into a policy and compares it with an administrator-defined low-risk policy using `CheckNoNewAccess`. Per the talk, 70% of new roles need no further request, and of the remaining 30%, 24% are auto-approved and 76% reviewed, with that ratio moving a lot. The sample below does not reproduce it: only one of its checks appears in the talk and the rest were added.

## 2. Pre-attachment check APIs

| Question | API | Price |
|---|---|---|
| Grammar and best practices | `ValidatePolicy` | Free |
| Any access absent from the reference? | `CheckNoNewAccess` | $0.002 per call |
| Forbidden action or critical resource allowed? | `CheckAccessNotGranted` | $0.002 per call |
| Public access allowed? | `CheckNoPublicAccess` | $0.002 per call |

Custom checks do not compare strings; they [turn policies into logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html). Reordering statements is the same policy, one wildcard that widens scope is new access, and rare hard cases answer fail rather than pass.

API constraints confirmed by calls: `access` in `CheckAccessNotGranted` takes one item only, so forbidden actions and critical resources are separate calls. The `CheckNoNewAccess` reference cannot be empty. `policyType` is `IDENTITY_POLICY` for identity policies and `RESOURCE_POLICY` for bucket and trust policies.

```python
allowed = document((listed(current) if current else []) + listed(low_risk))   # current policy + low-risk list
c.check_no_new_access(existingPolicyDocument=allowed, newPolicyDocument=proposed, policyType=policy_type(kind))
c.check_access_not_granted(policyDocument=proposed, policyType=policy_type(kind), access=[access])
c.check_no_public_access(policyDocument=proposed, resourceType=RESOURCE_TYPE[kind])
```

## 3. Combining the answers

```mermaid
flowchart TD
    C[current + proposed policy] --> V{ValidatePolicy<br/>fail?}
    V -- yes --> REJ[reject 20]
    V -- no --> B{forbidden/critical/public fail<br/>AND new access fail?}
    B -- yes --> REJ
    B -- no --> A{all required checks pass?}
    A -- yes --> OK[auto-approve 0]
    A -- no --> REV[human review 10]
```

```python
def decide(results):
    states = {n: r["state"] for n, r in results.items()}
    if states.get("validate") == "fail":
        return REJECT, ...
    blocked = [n for n in ("forbidden action", "critical resource", "public access") if states.get(n) == "fail"]
    if blocked and states.get("new access") == "fail":
        return REJECT, ...
    if "validate" in states and "new access" in states and all(s == "pass" for s in states.values()):
        return APPROVE, ...
    return REVIEW, ...
```

(State names are translated here; the sample script uses Korean keys.) Approval requires every condition and **the default is human review**. A forbidden-check hit without new access is not rejected, so a permission that was already there cannot cause rejection by itself. A `warn` also blocks approval.

### A separate check for removed Deny statements

A role can carry several policies, so comparing only the changed document reports `PASS` for a removed Deny. Keep only `Deny` statements from both documents, prefix both with the same "allow everything" and compare.

```python
def denies_kept(c, kind, current, proposed):
    everything = {"Effect": "Allow", "Action": "sts:*" if kind == "trust" else "*"}
    if kind != "identity":
        everything["Principal"] = "*"
    if kind != "trust":
        everything["Resource"] = "*"
    def only_denies(doc):
        return document([everything] + [s for s in listed(doc) if s.get("Effect") == "Deny"])
    return no_new_access(c, kind, only_denies(current), only_denies(proposed))
```

The same Deny removal returned `PASS` as written and `FAIL` in this form. It adds one paid call, needed only when the current policy has a Deny.

## 4. Experiment results

For 36 changes to a fictional order app (13 auto-approve, 12 review, 11 reject), the expected answers came from team rules [fixed before measuring](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/iam-policy-auto-approval/plan.md), and 37 permission facts were checked separately with the IAM policy simulator. Each change was judged 5 times with identical results.

- The low-risk list is itself an IAM policy (conditions included). The forbidden list names 16 actions and 3 resources.
- Approving on `ValidatePolicy` alone auto-approves 19 of the 23 changes that should be stopped. It raised no security warning for `s3:*` on everything or a public bucket policy. "No warning" does not mean "safe".
- `CheckNoNewAccess` against the low-risk reference missed 4 (2 removed Denies, 2 not decidable from the document).
- The five-check combination got 31 of 36 cases right. The 2 wrong approvals were cases that documents alone cannot answer (see limits), 2 were over-blocked, and 1 was sent to review instead of rejected. Among the 34 cases answerable from documents alone it wrongly approved nothing.
- A permission missing from the forbidden list **passes**; one missing from the low-risk list goes to **human review**, for example the right to change production Lambda code.
- Median combined time 0.24s (0.10–0.55), mean cost $0.0063 per change.

The two over-blocks: `s3:ListAllMyBuckets` (apparently `Resource: *` was judged to include the critical resource) and a KMS key deletion permission left in the policy (`CheckAccessNotGranted` looks at the whole document, not the change). Both went to review, not rejection. A GitHub OIDC trust policy without a repository condition (expected: reject) went to review because `CheckNoPublicAccess` returned `InvalidParameterException`.

### What no check can decide

Identical documents can have different correct answers, for example when a reports bucket starts holding customer contacts.

- Whether the business needs the permission, and what the bucket holds today
- Other attached policies (the API sees only what you send)
- Organization and account conditions: per the [documentation](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-checks-validating-policies.html) it cannot compare `aws:PrincipalOrgID`/`aws:PrincipalAccount` values, so the sample sends such changes to review
- How broad the permissions of a `PassRole` target are

## 5. Keeping failures from becoming passes

Accept only `PASS`/`FAIL`, and record as `error` every exception and every check without an answer by the deadline (15s overall). Across **22 failure situations (bad credentials, unreachable endpoint, 403, 429, 500, no response, unknown answer), there were 0 auto-approvals.**

| Failure | Time to verdict |
|---|---|
| 403, unknown or empty answer | 0.3s |
| 429 | 7.9s, 8.7s |
| 500 | 5.6s, 9.6s |
| Connection refused | 11.7s, 12.1s |

SDK retries use `retries={"total_max_attempts": 5, "mode": "standard"}`. A policy with duplicate JSON keys is rejected if proposed and reviewed if current; a `Version` other than `2012-10-17` goes to review.

**Throttling.** In the first run (2 attempts), checking 4 changes concurrently hit `TooManyRequestsException` on both attempts in 98 of 180 verdicts (900 comparison calls were mixed in, so this is not the sample's own rate). The two paid checks succeeded up to 5 per second and rejected 5 of 40 at 8 per second (this account, one 5-second run each). The [quota table](https://docs.aws.amazon.com/general/latest/gr/access-analyzer.html) lists no per-second limit. Queue requests if changes arrive in bursts.

## 6. Running it

Permissions: `access-analyzer:ValidatePolicy`, `CheckNoNewAccess`, `CheckAccessNotGranted`, `CheckNoPublicAccess` (plus `iam:GetRolePolicy` and `iam:PutRolePolicy` for the apply example).

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/iam-policy-auto-approval
cd assets/data/iam-policy-auto-approval && export AWS_DEFAULT_REGION=ap-northeast-2
jq .current cases/A01.json > current.json
python3 scripts/make_policy.py intents/A01.json --current current.json > proposed.json
python3 scripts/check_policy.py --type identity --current current.json --proposed proposed.json
```

Exit codes: approve 0, review 10, reject 20. Apply **only the exact file that was approved**.

```bash
# ROLE: role name, W: temporary folder
ROLE=<role-name>; W=$(mktemp -d)
aws iam get-role-policy --role-name $ROLE --policy-name app --query PolicyDocument --output json > "$W/current.json"
python3 scripts/make_policy.py intents/A01.json --current "$W/current.json" > "$W/proposed.json"
if python3 scripts/check_policy.py --type identity --current "$W/current.json" --proposed "$W/proposed.json"; then
  aws iam put-role-policy --role-name $ROLE --policy-name app --policy-document "file://$W/proposed.json"
fi
```

Do not approve on a single CLI `check-no-new-access` `PASS`; the Deny removal case also passes that command.

## 7. Adoption order and controls

This order is a recommendation, not a measurement.

1. Start with a short low-risk list (reads of buckets whose content can safely change, the app's own metrics).
2. At first only record, and compare with human decisions.
3. Collect review requests that always pass as candidates for the list.
4. Add Deny removal and trust policies to auto-approval last.

Take the low-risk list and check script from a **protected branch the requester cannot edit**, and read the current policy from IAM. Check again if the file or policy changes after checking.

## Measurement scope and limits

One person wrote the 36 changes, the rules and the tool, so this shows **which kinds of change each check misses, not real-world accuracy**. The behavior of 8 bucket and trust policies, billing for failed or throttled calls, and limits in other Regions and accounts were not verified. During measurement the retry count was raised and `Version` handling added, and afterwards the organization/account condition rule (the 36 verdicts did not change).

## References

- [Source article (Korean)](https://blog.atomai.click/iam-policy-auto-approval/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/iam-policy-auto-approval)
- [CheckNoNewAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoNewAccess.html) · [CheckAccessNotGranted](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckAccessNotGranted.html) · [CheckNoPublicAccess](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_CheckNoPublicAccess.html) · [ValidatePolicy](https://docs.aws.amazon.com/access-analyzer/latest/APIReference/API_ValidatePolicy.html) · [Pricing](https://aws.amazon.com/iam/access-analyzer/pricing/)
- [Kubernetes Authentication and Authorization](./02-kubernetes-auth-authz.md) · [Quiz](../quizzes/security/23-iam-policy-auto-approval-quiz.md)
