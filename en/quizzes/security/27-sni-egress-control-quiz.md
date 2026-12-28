# Blocking SNI Spoofing with Route 53 Resolved IP Validation Quiz

1. With an SNI-only allow list, what if SNI names an allowed domain but the IP is another server?
   - A) It passes
   - B) Always blocked
   - C) DNS rejects it
   - D) The firewall cannot see it

<details>
<summary>Show Answer</summary>

**Answer: A) It passes**

**Explanation:**
The client chooses SNI; it is not tied to the IP.

</details>

2. Gap with only the policy check?
   - A) Any IP resolved under any name passes
   - B) Never-resolved IPs pass
   - C) All UDP passes
   - D) Logs disappear

<details>
<summary>Show Answer</summary>

**Answer: A) Any IP resolved under any name passes**

**Explanation:**
Only the rule condition checks the name.

</details>

3. Why is a server in another AZ than the firewall blocked?
   - A) Lookup records are per AZ
   - B) Route tables ignore AZ
   - C) SNI is per AZ
   - D) CloudWatch delay

<details>
<summary>Show Answer</summary>

**Answer: A) Lookup records are per AZ**

**Explanation:**
Place an endpoint in each AZ.

</details>

4. Adding a name-condition rule while policy is `ALERT`?
   - A) Mismatched connections are blocked right away
   - B) Everything is only logged
   - C) Policy becomes REJECT
   - D) It has no effect

<details>
<summary>Show Answer</summary>

**Answer: A) Mismatched connections are blocked right away**

**Explanation:**
`ALERT` applies only to the policy check.

</details>

5. What does this not block?
   - A) Access to another tenant's bucket via the allowed S3 endpoint
   - B) Direct IP connection without lookup
   - C) SNI spoofing with another name (with name condition)
   - D) External DNS on UDP 53

<details>
<summary>Show Answer</summary>

**Answer: A) Access to another tenant's bucket via the allowed S3 endpoint**

**Explanation:**
Name and IP are genuine, so an endpoint policy is needed.

</details>

[Back to the document](../../security/27-sni-egress-control.md)
