# EKS Workload Identity: Issuance, Access Control and External API Authentication

> **re:Invent 2026 Series · Parts 6 and 7**\
> **Status**: IAM agent and workload identity (IAM for agents in EKS docs) is in **preview** as of December 2026\
> **Last Updated**: December 28, 2026

When many Pods share one IAM role, the role alone does not identify the caller. A workload identity adds a [SPIFFE](https://spiffe.io/)-format name to the role session, and the same name authenticates to APIs outside AWS. This page summarizes issuance, policies, logging, token verification and revocation from AWS public documentation. It contains no preview measurements; check the linked documents before applying anything.

## 1. Division between role and identity

| Question | Answered by |
|---|---|
| **What** can the workload do in AWS | IAM role ([EKS Pod Identity](../eks/05-eks-security-pod-identity.md) or [IRSA](../eks/05-eks-security-irsa-oidc.md)) |
| **Who** is the workload doing it | Workload identity (SPIFFE ID) |

Enabling an identity leaves the existing Pod Identity association providing AWS credentials as before. Inside AWS, [session tags](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-abac.html) such as `kubernetes-namespace` and `kubernetes-pod-name` already work through `aws:PrincipalTag/…`. What the identity adds is one name used both inside and outside AWS.

| Resource | Role |
|---|---|
| provider | Issuer and trust boundary; determines the trust domain at the start of the name |
| template | Rule that builds a name from verified facts |
| attestation policy | Defines which AWS service may vouch for which facts. Without it nothing is issued |

## 2. Issuance sequence

```mermaid
sequenceDiagram
    participant Pod
    participant EKS
    participant STS
    participant Agent as Pod Identity Agent
    participant S as AWS service / external API
    EKS->>EKS: verify ServiceAccount token, collect Pod facts
    EKS->>STS: facts + template
    STS->>STS: evaluate attestation policy, build name
    STS-->>EKS: role session carrying the name
    EKS-->>Agent: credentials
    Agent-->>Pod: used by the SDK unchanged
    Pod->>S: call (SigV4 or JWT-SVID / X.509-SVID)
```

EKS verifies the cluster name and ARN, namespace, ServiceAccount, Pod name and UID, and node name. The container image is not included, so you cannot issue an identity only to a specific image.

### Granularity of the name

The default template path in the EKS console is per ServiceAccount.

```text
{aws:RequestedRegion}/eks/{ClusterName}/ns/{Namespace}/sa/{ServiceAccount}
```

Pods of one ServiceAccount get the same identity, so give each workload its own ServiceAccount. To split by Pod name, UID or node, create a custom template with keys such as `{aws:WorkloadAttestation/aws/eks/PodName}` via the IAM console, CLI or CloudFormation. A Deployment Pod changes name and UID on replacement, breaking policies that list a specific Pod, so Pod-**name** templates fit StatefulSets whose names persist (the UID still changes on recreation). For a provider shared across an organization, the account is [added at the front of the path](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-templates.html). If account, Region or cluster is missing from the name, different workloads share one name and its permissions. A template path cannot be changed after creation.

The trust domain is set when the provider is created (default or typed) and [cannot be changed](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-manage-providers.html#wi-mp-scheme-domain). The EKS example and the IAM getting-started example show different values, so use your provider's `WorkloadIdentityDomain` in policies.

```bash
aws iam get-workload-identity-provider \
  --workload-identity-provider-arn arn:aws:iam::111122223333:workload-identity-provider/payments-prod
```

## 3. Selecting workloads in a resource policy

| Condition key | Value |
|---|---|
| `aws:OriginIdentity/Subject` | The workload's SPIFFE ID |
| `aws:OriginIdentity/Issuer` | ARN of the issuing provider |

Names are unique only within a provider, so [check both keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html). A workload identity is not an IAM principal; put it in `Condition`, not `Principal`.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "AllowCheckoutWorkload",
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::amzn-s3-demo-bucket/*",
    "Condition": {
      "StringEquals": {
        "aws:PrincipalAccount": "111122223333",
        "aws:OriginIdentity/Subject": "spiffe://payments-prod.111122223333.aws.internal/us-west-2/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
        "aws:OriginIdentity/Issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
      }
    }
  }]
}
```

- Without `aws:PrincipalAccount`, S3 Block Public Access treats a `"Principal": "*"` policy as public and rejects it.
- This `Allow` alone does not restrict readers. Within one account, [either an identity policy or a resource policy allowing](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html) is enough. To limit reads to this ServiceAccount, remove other grants or add an explicit `Deny`.
- The documented [path-based Deny example](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html#wi-ca-rb-deny) uses `Null` conditions, so it does not apply to sessions without an identity, and its scope is a path rather than a ServiceAccount.

## 4. CloudTrail records

The name [appears](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-logging-monitoring.html) in `userIdentity.onBehalfOf` of the `AssumeRole` event and of events that session makes against AWS services.

The CloudTrail example below uses a different provider domain and Region from the policy in section 3. Your policy values must match the `subject` and `issuer` of your own events exactly.

```json
"onBehalfOf": {
  "workloadIdentityTemplateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
  "subject": "spiffe://111122223333.aws.internal/us-east-1/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
  "subjectType": "workload",
  "issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
}
```

- Data events such as S3 `GetObject` are not in Event history; you need a trail.
- Event history has no `onBehalfOf` filter; send the trail to CloudWatch Logs and query with Logs Insights.
- When several Pods share an identity, also look at the role session ARN (in EKS it includes the Pod name).
- Join events without `onBehalfOf` to the `AssumeRole` event by access key ID.

## 5. Authenticating to APIs outside AWS: JWT-SVID

| | API key in a Secret | JWT-SVID |
|---|---|---|
| The Pod receives | The key itself | A signed token issued on request |
| Stored in the cluster | Secret (readable by anyone who can create Pods in the [namespace](https://kubernetes.io/docs/concepts/configuration/secret/)) | No static key |
| Lifetime | Set by the issuing service | 60–3,600 seconds |
| The peer checks | Key match | `sub` (workload) and `aud` (audience) |

A JWT-SVID is a [bearer token](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/), reusable by whoever holds it. Keep the lifetime short, use one `aud` and send it over TLS.

### Two ways to obtain a token

| | AWS SDK (STS `GetWebIdentityToken`) | Pod Identity Agent (SPIFFE Workload API) |
|---|---|---|
| Repeated requests | New `jti` every time | Cached token per `aud` |
| Lifetime | 60–3,600s, [default 300s](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetWebIdentityToken.html) | Fixed 1 hour |
| Signature | RS256 or ES384 | RS256 |
| Suits | Services that accept a token once (EKS docs name Okta) | SPIFFE-aware targets |

The Agent cache cannot be disabled, so a service requiring a recent `iat` can reject a cached token.

```bash
aws sts get-web-identity-token \
  --token-type JWT_SVID \
  --signing-algorithm RS256 \
  --audience https://api.example.com \
  --duration-seconds 900
```

Requirements: one `aud`; `sts:GetTrustBundles` on the Pod role and node role; `sts:GetWebIdentityToken` on the Pod role; a **regional** STS endpoint; a requested lifetime no longer than the remaining role session. Example token:

```json
{
  "iss": "https://<provider-id>.workloads.tokens.sts.global.api.aws",
  "sub": "spiffe://acme.prod/111122223333/us-west-2/eks/cluster-1/ns/inference/sa/agent-worker",
  "aud": "https://api.example.com",
  "iat": 1790000000,
  "exp": 1790003600,
  "jti": "<unique id>"
}
```

Cluster and namespace are not separate claims; they are inside `sub`.

### Verifier checklist

The provider publishes an [OIDC discovery document and JWKS](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-signing-trust-bundle.html#wi-sign-trust-bundle); verification needs no AWS credentials. Check signature (`kid`), `iss`, `aud`, `exp` and `sub`. A signature only proves issuance; **authorization is the `sub` and `aud` decision**. During key rotation the JWKS holds two keys of one algorithm. The relying party must pre-register the issuer URL, allowed `sub`/`aud` and the account or role to map to. Direct federation into other clouds' identity systems is not supported yet.

If the peer only accepts OAuth client secrets or API keys, consider the [IAM Credential Broker](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker.html), also in preview. In API key mode the Pod receives the key, so it is not secretless. If the peer can accept AWS JWTs, the documentation points to [outbound identity federation](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_outbound_getting_started.html) instead of Credential Broker. It is a separate feature and is not needed for the JWT-SVIDs above.

X.509-SVIDs require an attached AWS Private CA and `sts:GetCertificate`. The [Private CA guide](https://docs.aws.amazon.com/privateca/latest/userguide/PcaWorkloadIdentity.html) says to create the IAM-for-agents CA in us-east-1 and replicate it to workload Regions. STS ignores a different name in the CSR and inserts the session's SPIFFE ID.

## 6. Stopping issuance and denying access

| Method | New Pods | Running Pods |
|---|---|---|
| Exclude in the attestation policy | No identity, AWS credentials, JWT or X.509 | Keep credentials until session renewal and keep getting JWTs |
| `Deny` all actions for this identity on the role | AWS calls fail; no JWT or X.509 | Same (no new issuance) |
| `Deny` only `sts:GetWebIdentityToken` | No new JWT | Only new JWTs blocked; AWS calls and certificates continue |
| Delete the template | Stops issuance for all its identities | Sessions cannot renew; no new JWT or X.509 |
| Disable identity on the association | AWS credentials yes, identity no | Unchanged until recreated |

- After an attestation change, running Pods keep the identity for up to 6 hours (59 minutes when the association has a target role). Restarting a Pod applies it immediately, but **a restarted Pod gets no AWS credentials either**. Renewal also re-evaluates the policy, so do not assume Pods you did not restart keep their AWS access after renewal. To block only JWTs and keep AWS calls, `Deny` `sts:GetWebIdentityToken`.
- **Issued credentials cannot be revoked.** JWT-SVIDs are valid up to 1 hour, EKS X.509-SVIDs 12 hours, so lifetime is exposure time. Cap it with the `sts:DurationSeconds` condition.
- Deleting the provider is not an emergency stop: public keys remain for 12 hours, it cannot be restored, and deletion fails while templates exist.
- The documentation says the first three methods usually take effect within a minute (for attestation changes, for new Pods).
- On a shared role, condition the `Deny` on `aws:OriginIdentity/Subject` and `aws:OriginIdentity/Issuer`. An unconditioned `Deny` blocks every workload using that role.

## 7. Enabling it and permissions

Prerequisites ([EKS guide](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-wi-enabling.html)):

- Pod Identity Agent add-on `v1.5.0-eksbuild.3` or later (Auto Mode: AMI from November 18, 2026)
- AL2023-based EKS optimized AMI or Bottlerocket (no Amazon Linux 2), `sts:GetTrustBundles` on the node role
- IMDS hop limit 1; restart Pods after changing associations
- Unsupported: Istio ambient, Nitro Sandbox, cross-account role through this path
- Supported Regions: commercial Regions except Bahrain and UAE
- No extra charge during preview (X.509 incurs Private CA charges)

```bash
aws eks update-pod-identity-association \
  --cluster-name prod-cluster-1 \
  --association-id <association-id> \
  --workload-identity-config '{
    "enabled": true,
    "templateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
    "providerArn": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
  }'
```

| When | Permissions required |
|---|---|
| Create or update the association | `eks:CreatePodIdentityAssociation`, `eks:UpdatePodIdentityAssociation`, `iam:PassRole`, `iam:GetRole` |
| Specify a template | `iam:PassWorkloadIdentityTemplate` (`iam:PassedToService`=`pods.eks.amazonaws.com`), read access to the template, its attestation policy and the provider |
| Issuance | Attestation policy allows `sts:IssueWorkloadIdentityContext` to `pods.eks.amazonaws.com` |

The documents disagree about the role trust policy: the [IAM guide](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html) says no change is needed, while the [EKS API reference](https://docs.aws.amazon.com/eks/latest/APIReference/API_UpdatePodIdentityAssociation.html) says `sts:SetContext` must be allowed. Verify on a test cluster first.

## 8. Limits of the boundary

Attestation **proves origin at the moment of issuance only**, not that nobody else holds the issued credentials. Whoever obtains the Pod's ServiceAccount token can obtain its identity too. Restrict `serviceaccounts/token` creation, node access and `hostNetwork` Pods together. Do not log raw tokens, which remain valid until expiry; trace with `jti`.

## References

- Source articles (Korean): [Per-Pod workload identity](https://blog.atomai.click/eks-pod-workload-identity/), [Calling external APIs without secrets](https://blog.atomai.click/eks-secretless-external-api/)
- [IAM: Agent and workload identity (Preview)](https://docs.aws.amazon.com/IAM/latest/UserGuide/agent-workload-identity.html) · [EKS guide](https://docs.aws.amazon.com/eks/latest/userguide/pod-identity-workload-identity.html) · [SPIFFE JWT-SVID](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/)
- [SPIFFE/SPIRE](./12-spiffe-spire.md) · [IRSA and Pod Identity migration](./17-eks-workload-identity-migration.md) · [Quiz](../quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
