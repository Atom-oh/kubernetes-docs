# AWS IPv6 and VPC Connectivity Part 4: EKS IPv6 Clusters

> **Last Updated**: December 30, 2026

This page connects VPC IPv6 to EKS Pod and Service addresses and egress. The cluster creation YAML and VPC CNI installation and upgrades are in [the IPv6 section of Amazon VPC CNI](01-vpc-cni.md#ipv6-cluster-configuration). CLI commands are **examples that were not run**. The reference is [EKS IPv6](https://docs.aws.amazon.com/eks/latest/userguide/cni-ipv6.html).

## 1. Prerequisites and limits

- The IP family is chosen **only when the cluster is created** and cannot change. You cannot upgrade an IPv4 cluster to IPv6.
- EKS does not support dual-stack Pods or Services. Only IPv6 addresses of Pods and Services are reported to Kubernetes.
- The VPC and subnets need both IPv4 and IPv6 CIDRs, and node subnets must auto-assign IPv6.
- Nodes are Nitro-based EC2 or Fargate. Windows, custom networking, Outposts and FSx for Lustre are not supported.
- Security groups for Pods work in IPv6 clusters with EC2 nodes on VPC CNI 1.16.0 or later ([Security groups for Pods](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)).
- The CNI IAM role (or node role) needs the [IPv6 IAM policy](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html). `AmazonEKS_CNI_Policy` grants IPv4 permissions.

## 2. Address allocation

| Object | Address |
|---|---|
| Node | Both IPv4 and IPv6 |
| Pod (EC2 node) | An address from a `/80` prefix attached to an ENI, taken from the subnet IPv6 CIDR (IPv4 prefix delegation uses `/28`) |
| Pod (Fargate) | An IPv6 address from the subnet CIDR. No new Pod can be scheduled if the subnet has no free IPv4 address |
| Service (ClusterIP) | A range EKS picks from `fc00::/7` (ULA); you cannot specify it |

On EC2 nodes in IPv6 clusters the VPC CNI uses only prefix assignment. A `/80` holds far more addresses than an ENI needs, so IP exhaustion no longer limits Pod count. Node CPU, memory and max Pods still do. Managed node groups compute the recommended value; with custom AMIs or self-managed nodes you set it ([IPv6 best practices](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)).

## 3. Pod egress

![A Pod on an EKS node has an IPv6 address and a host-local IPv4 address. IPv6 destinations leave through the egress-only internet gateway with the Pod address; IPv4 destinations are SNATed to the node primary ENI IPv4 address and leave through the NAT gateway.](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part4-0.svg)

- **IPv6 destinations**: the Pod IPv6 address is preserved, not translated to the node address. Outside the VPC it follows the subnet route to an internet gateway or egress-only internet gateway. Give private node subnets `::/0` → egress-only internet gateway.
- **IPv4 destinations**: a chained host-local CNI plugin gives the Pod a secondary IPv4 address. It is not reported to the control plane and is SNATed to the node primary ENI IPv4 address. An EKS IPv6 cluster therefore **does not need DNS64 or NAT64** to reach IPv4 destinations. IPv4 internet destinations still need the node subnet's IPv4 route (NAT gateway and so on).

If nodes sit in a subnet with DNS64 enabled, IPv4-only names resolve into `64:ff9b::/96` and take the NAT64 path instead of node SNAT. AWS states that the node SNAT pattern above requires DNS64 to be disabled on the subnets where EKS Pods run ([best practices](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)). Decide which path you intend and confirm it in Flow Logs.

### Security points

- **NetworkPolicy does not apply** to traffic on the IPv4 secondary interface; policy applies to the Pod's primary interface ([network policy](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)). Do not assume an IPv6 policy blocks external traffic.
- If you do not need IPv4 egress, set `ENABLE_V4_EGRESS` in the VPC CNI, or [`enableV4Egress` in the EKS Auto Mode NodeClass](https://docs.aws.amazon.com/eks/latest/userguide/create-node-class.html), to `false`. The default allows it. Check IPv4 dependencies first. `ENABLE_V4_EGRESS` needs VPC CNI v1.15.1 or later and affects **only newly created Pods**, so rebooting (or replacing) nodes to recreate Pods is recommended ([VPC CNI README](https://github.com/aws/amazon-vpc-cni-k8s/blob/master/README.md)).
- Pod traffic leaving over IPv4 appears with the node address in Flow Logs and external logs. IPv6 traffic keeps the Pod address, so record Pod lifetimes to trace it.

```yaml
# Example, not run: part of an EKS Auto Mode NodeClass
apiVersion: eks.amazonaws.com/v1
kind: NodeClass
metadata:
  name: ipv6-no-v4-egress
spec:
  advancedNetworking:
    enableV4Egress: false
  # required fields such as role and subnet selectors omitted
```

## 4. Load balancers

With [AWS Load Balancer Controller](03-aws-lb-controller.md) 2.3.1 or later, IPv6 Pods can be registered only in **IP target mode**, not instance mode. An internal ALB example:

```yaml
# Example, not run
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app
  annotations:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/ip-address-type: dualstack
spec:
  ingressClassName: alb
  rules:
  - http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: app
            port:
              number: 80
```

An NLB uses the `service.beta.kubernetes.io/aws-load-balancer-ip-address-type: dualstack` annotation. For public exposure, consider an internal load balancer behind a CloudFront VPC origin rather than an internet-facing load balancer.

## 5. Verification commands

```bash
# Example, not run
aws eks describe-cluster --name example \
  --query 'cluster.kubernetesNetworkConfig'        # ipFamily, serviceIpv6Cidr
kubectl get pods -o wide                             # Pod IPv6 addresses
kubectl get svc -o custom-columns=NAME:.metadata.name,IP:.spec.clusterIP
kubectl exec deploy/app -- ip address show           # eth0 IPv6 and the IPv4 secondary interface
```

An application bound only to `0.0.0.0` fails readiness probes and Service connections in an IPv6 cluster. Check that it binds to `::`.

## Not verified

- How security groups for Pods apply to the Pod's IPv4 secondary interface.
- IPv6 support of every EKS add-on and integrated service. Check each component you use.

## Review questions

[Part 4 quiz](../quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)

Previous: [Part 3](09-aws-ipv6-vpc-part3.md)
