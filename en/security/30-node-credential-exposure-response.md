# Blocking Pod Access to Node Credentials and Revoking Sessions

> **re:Invent 2026 Series · Part 28**\
> **Test environment**: Seoul Region, EKS 1.37, AMI `1.37.4-20261220` (arm64), VPC CNI 1.23.3, EKS Pod Identity Agent add-on 1.4.1\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

A Pod that can reach IMDS (`169.254.169.254`) receives the temporary credentials of the node IAM role. Giving the application its own role through Pod Identity or IRSA only means the SDK uses that role first; the path has to be closed separately. This document covers checking, blocking, revoking and recovering on your own cluster.

```mermaid
flowchart LR
  P[Regular Pod] -->|2 hops| N[Node network]
  H[hostNetwork Pod] -->|1 hop| N
  N --> I[IMDS 169.254.169.254]
  I --> R[Node role temporary credentials]
```

## 1. Check

The command below creates a temporary Pod for the check and changes no settings. A node role ARN means the path is open; `Unable to locate credentials` means it is blocked on that node. The answer can differ by the node the Pod lands on.

```bash
kubectl run imds-check --rm -i --restart=Never --image=public.ecr.aws/aws-cli/aws-cli:2.35.11 \
  -- sts get-caller-identity --query Arn --output text
```

Check `MetadataOptions` of running nodes **and of future nodes**: the launch template and Karpenter `EC2NodeClass.spec.metadataOptions`. The post's [check script](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials) counts a node as blocked only with `HttpTokens=required` and `HttpPutResponseHopLimit=1` (or a disabled metadata endpoint). A missing value is "unknown", except that an AL2023 managed node group created without a launch template is counted as blocked from its documented default.

| How the node was created (AL2023) | Default hop limit | Evidence |
|---|---|---|
| EKS API managed node group (no launch template, or value omitted) | 1 | Measured (one node per method) |
| eksctl managed node group | 2 | Measured, eksctl source |
| Launch template with a custom AMI | 2 | AWS documentation |
| Karpenter | 1 | Karpenter documentation |
| EKS Auto Mode | 1 (cannot be changed) | AWS documentation |

Defaults differ by creation method and AMI, so do not rely on them: set both values explicitly in the launch template.

## 2. Block

### Hop limit 1

```bash
aws ec2 modify-instance-metadata-options --instance-id <instance-id> \
  --http-tokens required --http-put-response-hop-limit 1
```

For future nodes, put the same values in a new launch template version and replace nodes with `aws eks update-nodegroup-version`. A group created without a launch template has to be moved to a new group. For new eksctl groups, set `disablePodIMDS: true`. Set both values **together**. The hop limit restricts the IMDSv2 token response; in the test, the response to a GET without a token (401) still reached the Pod at hop limit 1. Behavior on a node that allows IMDSv1 was not measured. The hop limit does not block `hostNetwork` Pods.

| Setting (IMDSv2 required) | Regular Pod | hostNetwork Pod |
|---|---|---|
| hop limit 2 | Got credentials 30/30 | Got credentials 30/30 |
| hop limit 1 | Failed to get them 15/15 | **Got credentials 15/15 (not blocked)** |

Before changing it, find workloads that read the Region or VPC ID from metadata. AWS Load Balancer Controller, for example, asks for a hop limit of 2 or more, or explicit `--aws-region` and `--aws-vpc-id`.

### NetworkPolicy is a secondary control

```yaml
apiVersion: networking.k8s.aws/v1alpha1
kind: ClusterNetworkPolicy
metadata: {name: block-imds}
spec:
  tier: Admin
  priority: 10
  subject: {namespaces: {}}
  egress:
    - name: deny-imds
      action: Deny
      to:
        - networks: [169.254.169.254/32]
```

The VPC CNI network policy feature must be enabled, and `ClusterNetworkPolicy` needs VPC CNI 1.21.1 or later. Limits:

- In the default `standard` mode, 17 of 20 new Pods (18 with `ClusterNetworkPolicy`) reached IMDS for about 0.9 seconds after start. `strict` mode was not measured.
- Credentials already obtained kept working after the policy applied (135 of 135 S3 reads).
- Blocking all of `169.254.0.0/16` breaks Pod Identity, which uses `169.254.170.23` (9 of 9 failures).
- A standard `NetworkPolicy` is namespace-scoped, and allow rules are additive.

## 3. Revoke: deny by token issue time

Blocking the path does not invalidate credentials already issued. **Block first, then revoke.** Without blocking, IMDS hands out new credentials (at hop limit 2, five of six nodes obtained them again within five minutes).

> **Impact**: This policy cuts the current session of **every node** that shares the role. Review section 4 first and run it under an approved incident response procedure.

```bash
cutoff=$(date -u +%Y-%m-%dT%H:%M:%SZ)
aws iam put-role-policy --role-name <node-role> --policy-name RevokeOlderSessions \
  --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Deny","Action":"*","Resource":"*",
    "Condition":{"DateLessThan":{"aws:TokenIssueTime":"'$cutoff'"}}}]}'
```

IAM is eventually consistent, so the cut is not immediate. Last successful call over four 12-minute observations on two nodes:

| Call | Median | Maximum |
|---|---:|---:|
| EC2 describe | 34 s | 1 min 27 s |
| ECR login | 35 s | 4 min 37 s |
| S3 read | 9 min 41 s | 9 min 46 s |

S3 mixed denials and successes, with no success after 10 minutes. Do not treat one `AccessDenied` as done; keep watching CloudTrail for about 20 minutes. S3 object reads appear only if data events are enabled. Handle these separately:

- A deny policy cannot block `sts:GetCallerIdentity`, and EKS authenticates nodes with that call. Cluster API access may remain until expiry (inferred from documentation, not measured), so check control plane audit logs. They are off by default and exist only if enabled beforehand.
- Revoke sessions of the IRSA or Pod Identity role the affected Pod used. Sessions of other roles assumed with the stolen node credentials, or with those Pod roles, must be revoked separately on each role.
- Remove the policy only after the old credentials, and ECR logins obtained with them (12 hours), have expired.

## 4. Failures on healthy nodes after revocation, and recovery

Nodes stay `Ready`; the failure shows when a new Pod starts (one observation on one or two nodes per condition).

| Function | Symptom | Recovery on an untouched node |
|---|---|---|
| New Pod IP | `failed to assign an IP address to container` | About 22 minutes |
| Pod Identity | Credential failures | About 60 minutes |
| Image pull | `403` | 4 h 18 min (same image; an image from another repository, not pulled before the revocation, still got `403` when observation ended at 4 h 22 min) |
| App using the node role | Denied | Not recovered by the end of observation (4 h 22 min) |

The kubelet and agents keep using cached credentials. **Rebooting a node (two nodes, 1–3 minutes) or adding a new node recovered at once.** Reattaching the same instance profile had no effect, and restarting system Pods made it worse: the agent with `imagePullPolicy: Always` went into `ImagePullBackOff`.

## 5. Response order

```mermaid
flowchart TD
  A[1. Hop limit 1 on all nodes + isolate the Pod] --> B[2. Deny by issue time, watch CloudTrail and audit logs]
  B --> C[3. Preserve nodes under investigation, replace with the new template]
  C --> D[4. Move app permissions from the node role to IRSA or Pod Identity]
```

A separate role per node group narrows the blast radius of revocation. For moving permissions, see [EKS workload identity migration](./17-eks-workload-identity-migration.md). GuardDuty instance credential exfiltration findings target use from outside AWS or from another account, not use by a Pod on the same node.

## 6. Limits

Not verified: nodes that allow IMDSv1, cluster API login after revocation, changing an existing eksctl node group, other Regions and versions, and large clusters. GuardDuty detection, `strict` mode and the custom AMI, Karpenter and Auto Mode defaults come from documentation. The test used its own cluster and fake data, and credentials were never moved off the nodes.

## References

- [Blocking and revoking node permissions taken by a Pod (Korean)](https://blog.atomai.click/pod-node-credentials/) · [scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials)
- [EC2 instance metadata options](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [EKS identity and access best practices](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)
- [VPC CNI network policy](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [Revoke IAM role temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)

[Quiz](../quizzes/security/30-node-credential-exposure-response-quiz.md)
