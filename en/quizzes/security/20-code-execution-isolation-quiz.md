# Isolation Boundary Selection for Untrusted Code Execution Quiz

1. Ten MicroVMs showed only two boot IDs. What does that mean for design?
   - A) Suspend cannot be used
   - B) Secrets created at image build are shared, so create them in the `/run` hook
   - C) The VMs are not actually isolated
   - D) You must change regions

<details>
<summary>Show Answer</summary>

**Answer: B) Secrets created at image build are shared, so create them in the `/run` hook**

**Explanation:**
The VMs continue from the same snapshot.

</details>

2. A sandbox Pod is stuck at 0.11 Gbps. What do you check first?
   - A) `terminationGracePeriodSeconds`
   - B) Image digest
   - C) The default throttle annotations (both bandwidth and packets/s)
   - D) CPU requests

<details>
<summary>Show Answer</summary>

**Answer: C) The default throttle annotations (both bandwidth and packets/s)**

**Explanation:**
Separate 100 Mbps and 1,500 pps token buckets apply, and annotations are read only at Pod creation.

</details>

3. Three Pods share one Pod Identity role. Which `Decrypt` succeeded?
   - A) The regular Pod request
   - B) The isolated-sandbox request with attestation
   - C) The confidential-sandbox request without attestation
   - D) The confidential-sandbox request with attestation

<details>
<summary>Show Answer</summary>

**Answer: D) The confidential-sandbox request with attestation**

**Explanation:**
The key policy requires PCR17, and isolated Pods are measured to a fixed value.

</details>

4. Comparing container `docker pause` with MicroVM suspend, which is true?
   - A) Pause keeps occupying host memory
   - B) Pause frees compute and memory
   - C) Suspend loses memory
   - D) Both separate the kernel

<details>
<summary>Show Answer</summary>

**Answer: A) Pause keeps occupying host memory**

**Explanation:**
Unpause is fast, but memory remains on the host.

</details>

5. The kernel version number matches between a regular and a sandbox Pod. What follows?
   - A) The node rebooted
   - B) The version alone does not tell; check build, boot ID and uptime
   - C) It is certainly the same kernel
   - D) The sandbox was not applied

<details>
<summary>Show Answer</summary>

**Answer: B) The version alone does not tell; check build, boot ID and uptime**

**Explanation:**
In the measurement the version matched while build and boot ID differed.

</details>

[Back to the document](../../security/20-code-execution-isolation.md)
