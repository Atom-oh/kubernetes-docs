# Palo Alto and Fortinet NGFW Quiz

> **Last Updated**: December 19, 2026

[Read the chapter and primary sources](../../security/15-ngfw-paloalto-fortinet.md)

### 1. Does generic GENEVE support establish AWS GWLB compatibility?

- A) Yes, UDP 6081 is sufficient
- B) No; verify supported vendor integration and required AWS metadata
- C) Yes, with any management IP as peer
- D) Only the product logo matters

<details>
<summary>Show Answer</summary>

**Answer: B) No; verify supported vendor integration and required AWS metadata**

**Explanation:** Match release, interfaces, policy and metadata processing to the official deployment mode.

</details>

### 2. What does a successful appliance health check prove?

- A) All IPS signatures are active
- B) TLS decryption works for all clients
- C) The configured health endpoint responded, not complete inspection
- D) N-1 business capacity is sufficient

<details>
<summary>Show Answer</summary>

**Answer: C) The configured health endpoint responded, not complete inspection**

**Explanation:** Use inspection canaries, policy/license checks and application measurements alongside health.

</details>

### 3. How should vendor health-check examples be used?

- A) HTTP 80 is universal
- B) Any response port is interchangeable
- C) GENEVE data and health must use the same protocol
- D) Match the actual template, target group and appliance response

<details>
<summary>Show Answer</summary>

**Answer: D) Match the actual template, target group and appliance response**

**Explanation:** The manual guide contains conflicting HTTP prohibition/profile wording. Verify TCP/HTTPS support and actual responses in the selected version/template instead of automating the ambiguity.

</details>

### 4. What is necessary for encrypted payload inspection?

- A) Supported decryption/termination and a tested trust/compatibility policy
- B) GWLB deployment alone
- C) GENEVE VNI alone
- D) A healthy target alone

<details>
<summary>Show Answer</summary>

**Answer: A) Supported decryption/termination and a tested trust/compatibility policy**

**Explanation:** GENEVE is not encryption or TLS termination. Validate mTLS, pinning, CA trust, protocol support and exemptions.

</details>

### 5. Does an ALB HTTPS target group validate the backend certificate?

- A) Always
- B) No; AWS documents that ALB does not validate target certificates
- C) Only when GWLB is enabled
- D) Only when the WAF action is Block

<details>
<summary>Show Answer</summary>

**Answer: B) No; AWS documents that ALB does not validate target certificates**

**Explanation:** Transport encryption and required backend identity validation are separate design properties.

</details>

### 6. Which address can an appliance observe after node SNAT?

- A) An immutable workload identity
- B) Always the original Pod address
- C) The node address, requiring CNI/IPAM correlation for Pod attribution
- D) Always the user's browser address

<details>
<summary>Show Answer</summary>

**Answer: C) The node address, requiring CNI/IPAM correlation for Pod attribution**

**Explanation:** Record translation points and timestamps. Even preserved Pod addresses are not permanent identities.

</details>

### 7. Does adding independent GWLB targets replicate firewall session state?

- A) Always
- B) Only because GENEVE uses UDP
- C) Only because targets share an AZ
- D) No; state sharing requires a supported vendor design and testing

<details>
<summary>Show Answer</summary>

**Answer: D) No; state sharing requires a supported vendor design and testing**

**Explanation:** Flow reassignment and state replication differ. Test old/new sessions during failure, scaling and upgrades.

</details>

### 8. Which benchmark fairly compares appliance designs?

- A) Measured business traffic with actual security/decryption profiles, N-1 capacity and latency/errors
- B) Only maximum datasheet throughput
- C) Only EC2 instance price
- D) Only successful health checks

<details>
<summary>Show Answer</summary>

**Answer: A) Measured business traffic with actual security/decryption profiles, N-1 capacity and latency/errors**

**Explanation:** Control traffic mix, licensing, features, AZ paths and session conditions. No performance result was measured in this documentation update.

</details>

### 9. A new account must send VPC-to-VPC traffic through the central inspection firewall. Which connection supports that?

- A) VPC peering to the inspection VPC, with routes that point at the firewall
- B) A Transit Gateway attachment, with TGW route tables that send the flow through the inspection VPC
- C) A separate Direct Connect gateway associated with the new VPC's virtual private gateway
- D) AWS PrivateLink interface endpoints to an NLB endpoint service in each destination VPC

<details>
<summary>Show Answer</summary>

**Answer: B) A Transit Gateway attachment, with TGW route tables that send the flow through the inspection VPC**

**Explanation:** Peering is not transitive and does not support edge-to-edge routing, so traffic cannot hairpin through the inspection VPC. With a TGW, the TGW route tables decide whether the flow is inspected. PrivateLink (NLB endpoint service) exposes one service, and its endpoint-to-service hop does not pass central inspection.

</details>

### 10. A TGW is associated with a Direct Connect gateway. What does the data center learn about a newly attached VPC?

- A) The new VPC CIDR, which the TGW advertises automatically
- B) Nothing until a Site-to-Site VPN attachment is added
- C) Only the allowed prefixes configured on that association
- D) Every VPC CIDR attached to the shared TGW

<details>
<summary>Show Answer</summary>

**Answer: C) Only the allowed prefixes configured on that association**

**Explanation:** Route advertisement is separate from inspection: an existing `/8` or `/16` summary prefix can already cover the new range and make it routable from the first day, and the TGW route-table association and propagation decide whether the traffic arrives. Use a dedicated route table to keep the range separate.

</details>

### 11. A Direct Connect gateway is already associated with the shared TGW. The new VPC must reach the data center through its own virtual private gateway. What does it need?

- A) An association between its virtual private gateway and the existing Direct Connect gateway
- B) Only a change to the allowed prefixes on the existing TGW association
- C) Nothing more, as long as its CIDR does not overlap the other VPCs
- D) A separate Direct Connect gateway for its virtual private gateway

<details>
<summary>Show Answer</summary>

**Answer: D) A separate Direct Connect gateway for its virtual private gateway**

**Explanation:** A Direct Connect gateway that is already associated with a TGW cannot also take a virtual private gateway, and VPCs on one Direct Connect gateway cannot have overlapping CIDRs. On that path on-premises traffic enters the VPC directly over the private virtual interface and skips TGW-based inspection, so the data center firewall or controls inside the VPC must inspect the flow.

</details>

### 12. An account offers one internal API through AWS PrivateLink. Which hop never passes central inspection?

- A) The hop from the interface endpoint to the service
- B) The client's hop to the interface endpoint through the TGW
- C) No hop; every PrivateLink flow passes the inspection VPC
- D) Every hop, because PrivateLink traffic cannot cross the TGW

<details>
<summary>Show Answer</summary>

**Answer: A) The hop from the interface endpoint to the service**

**Explanation:** The endpoint-to-service hop does not pass central inspection, but clients that reach the interface endpoint through the TGW can still pass the inspection VPC on the way to it. Only the service's listener ports are exposed, connections start from the consumer side only, and CIDRs may overlap. Record in the PoC plan which hop the firewall logs cover.

</details>
