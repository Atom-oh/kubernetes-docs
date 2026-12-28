# Blocking Pod Access to Node Credentials and Revoking Sessions Quiz

1. Which statement about the IMDS path of a Pod that uses Pod Identity is correct?
   - A) Pod Identity blocks the path automatically
   - B) The node role is deleted
   - C) Only IMDSv1 is blocked
   - D) It can still get node role credentials unless the path is blocked

<details>
<summary>Show Answer</summary>

**Answer: D) It can still get node role credentials unless the path is blocked**

**Explanation:**
The SDK merely uses the dedicated role first.

</details>

2. What does hop limit 1 not block?
   - A) A hostNetwork Pod
   - B) An IMDSv2 token request from a regular Pod
   - C) Regular Pods in every namespace
   - D) A regular Pod using IRSA

<details>
<summary>Show Answer</summary>

**Answer: A) A hostNetwork Pod**

**Explanation:**
hostNetwork uses the node network directly.

</details>

3. If you revoke first and leave IMDS open, what happens?
   - A) No credentials are issued
   - B) New credentials can be obtained again
   - C) Nodes turn NotReady
   - D) The role is disabled

<details>
<summary>Show Answer</summary>

**Answer: B) New credentials can be obtained again**

**Explanation:**
A new session is issued after the cutoff. Block first.

</details>

4. After revocation, all nodes show Ready. What follows?
   - A) Revocation failed
   - B) S3 access is normal
   - C) Start a new Pod and check image pull, IP and Pod Identity
   - D) Nothing is wrong

<details>
<summary>Show Answer</summary>

**Answer: C) Start a new Pod and check image pull, IP and Pod Identity**

**Explanation:**
GetCallerIdentity cannot be denied, so nodes stay Ready.

</details>

[Back to the document](../../security/30-node-credential-exposure-response.md)
