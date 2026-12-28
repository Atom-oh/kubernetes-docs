# Blocking SNI Spoofing with Route 53 Resolved IP Validation Quiz

1. With an SNI-only allow list, what if SNI names an allowed domain but the IP is another server?
   - A) The firewall cannot see it
   - B) It passes
   - C) Always blocked
   - D) DNS rejects it

<details>
<summary>Show Answer</summary>

**Answer: B) It passes**

**Explanation:**
The client chooses SNI; it is not tied to the IP.

</details>

2. Gap with only the policy check?
   - A) All UDP passes
   - B) Logs disappear
   - C) Any IP resolved under any name passes
   - D) Never-resolved IPs pass

<details>
<summary>Show Answer</summary>

**Answer: C) Any IP resolved under any name passes**

**Explanation:**
Only the rule condition checks the name.

</details>

3. Why is a server in another AZ than the firewall blocked?
   - A) Route tables ignore AZ
   - B) SNI is per AZ
   - C) CloudWatch delay
   - D) Lookup records are per AZ

<details>
<summary>Show Answer</summary>

**Answer: D) Lookup records are per AZ**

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
   - A) A UDP 53 query to an external DNS IP that was never looked up
   - B) Access to another tenant's bucket via the allowed S3 endpoint
   - C) Direct IP connection without lookup
   - D) SNI spoofing with another name (with name condition)

<details>
<summary>Show Answer</summary>

**Answer: B) Access to another tenant's bucket via the allowed S3 endpoint**

**Explanation:**
Name and IP are genuine, so an endpoint policy is needed.

</details>

[Back to the document](../../security/27-sni-egress-control.md)
