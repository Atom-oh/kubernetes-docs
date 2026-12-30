# AWS IPv6 and VPC Connectivity Part 4 Quiz: EKS IPv6 Clusters

> **Last Updated**: December 30, 2026

Back to the [chapter](../../networking/09-aws-ipv6-vpc-part4.md). Choose one answer per question.

1. How do you move an existing IPv4 EKS cluster to IPv6?
   - A) Change the VPC CNI settings
   - B) Upgrade the add-on
   - C) Create a new cluster with the IPv6 family and migrate
   - D) Add `ipFamilyPolicy` to Services

<details>
<summary>Show Answer</summary>

**Answer: C) Create a new cluster with the IPv6 family and migrate**

**Explanation:** The IP family is fixed at cluster creation.

</details>

2. Where do ClusterIP addresses come from in an IPv6 cluster?
   - A) EKS picks a range from `fc00::/7`
   - B) You choose a range from the subnet `/64`
   - C) From `serviceIpv4Cidr`
   - D) You specify `2001:db8::/32`

<details>
<summary>Show Answer</summary>

**Answer: A) EKS picks a range from `fc00::/7`**

**Explanation:** Services use a ULA range that you cannot specify.

</details>

3. A Pod in an IPv6 cluster calls an IPv4-only internet API. What path does it take?
   - A) DNS64 and NAT64 are mandatory
   - B) The egress-only internet gateway
   - C) A public IPv4 address on the Pod
   - D) Host-local IPv4, SNAT to the node primary ENI IPv4, then the subnet IPv4 route

<details>
<summary>Show Answer</summary>

**Answer: D) Host-local IPv4, SNAT to the node primary ENI IPv4, then the subnet IPv4 route**

**Explanation:** Node SNAT makes DNS64 and NAT64 unnecessary; the node subnet still needs an IPv4 route.

</details>

4. Which statement about NetworkPolicy in an IPv6 cluster is correct?
   - A) It also applies to the IPv4 secondary interface
   - B) It does not apply to traffic on the IPv4 secondary interface
   - C) Policies cannot be used in IPv6 clusters
   - D) It applies to the address after node SNAT

<details>
<summary>Show Answer</summary>

**Answer: B) It does not apply to traffic on the IPv4 secondary interface**

**Explanation:** If you do not need it, set `ENABLE_V4_EGRESS`, or `enableV4Egress` in Auto Mode, to `false`.

</details>

5. How does the AWS Load Balancer Controller register IPv6 Pods?
   - A) Instance target mode
   - B) A fixed NodePort
   - C) IP target mode
   - D) A Classic Load Balancer

<details>
<summary>Show Answer</summary>

**Answer: C) IP target mode**

**Explanation:** Only IP mode works for IPv6 Pods; controller 2.3.1 or later is required.

</details>

6. What size of Pod prefix does the VPC CNI attach to an ENI in an IPv6 cluster?
   - A) `/80`
   - B) `/64`
   - C) `/108`
   - D) `/28`

<details>
<summary>Show Answer</summary>

**Answer: A) `/80`**

**Explanation:** IPv6 uses `/80`; IPv4 prefix delegation uses `/28`.

</details>

7. Which of these is not supported in an IPv6 cluster?
   - A) Fargate
   - B) Security groups for Pods
   - C) Nitro-based Linux nodes
   - D) Custom networking

<details>
<summary>Show Answer</summary>

**Answer: D) Custom networking**

**Explanation:** Custom networking and Windows, among others, are not supported with IPv6.

</details>

8. Readiness probes fail after deployment in an IPv6 cluster. What do you check first?
   - A) The Service `externalName`
   - B) Whether the application listens on `::`
   - C) DNS64 on the node
   - D) A public IPv4 on the Pod

<details>
<summary>Show Answer</summary>

**Answer: B) Whether the application listens on `::`**

**Explanation:** An application bound only to `0.0.0.0` cannot answer probes sent to the IPv6 address.

</details>
