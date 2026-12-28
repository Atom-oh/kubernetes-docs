# Isolation Boundary Selection for Untrusted Code Execution Quiz

1. Ten MicroVMs showed only two boot IDs. What does that mean for design?
   - A) Secrets created at image build are shared, so create them in the `/run` hook
   - B) The VMs are not actually isolated
   - C) You must change regions
   - D) Suspend cannot be used

<details>
<summary>Show Answer</summary>

**Answer: A) Secrets created at image build are shared, so create them in the `/run` hook**

**Explanation:**
The VMs continue from the same snapshot.

</details>

2. A sandbox Pod is stuck at 0.11 Gbps. What do you check first?
   - A) The default throttle annotations (both bandwidth and packets/s)
   - B) CPU requests
   - C) `terminationGracePeriodSeconds`
   - D) Image digest

<details>
<summary>Show Answer</summary>

**Answer: A) The default throttle annotations (both bandwidth and packets/s)**

**Explanation:**
Separate 100 Mbps and 1,500 pps token buckets apply, and annotations are read only at Pod creation.

</details>

3. Three Pods share one Pod Identity role. Which `Decrypt` succeeded?
   - A) The confidential-sandbox request with attestation
   - B) The regular Pod request
   - C) The isolated-sandbox request with attestation
   - D) The confidential-sandbox request without attestation

<details>
<summary>Show Answer</summary>

**Answer: A) The confidential-sandbox request with attestation**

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
   - A) The version alone does not tell; check build, boot ID and uptime
   - B) It is certainly the same kernel
   - C) The sandbox was not applied
   - D) The node rebooted

<details>
<summary>Show Answer</summary>

**Answer: A) The version alone does not tell; check build, boot ID and uptime**

**Explanation:**
In the measurement the version matched while build and boot ID differed.

</details>

[Back to the document](../../security/20-code-execution-isolation.md)
