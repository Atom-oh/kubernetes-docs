# Blocking and Detecting Data Exfiltration Through DNS Lookups Quiz

1. Does removing all outbound security group rules block VPC default DNS lookups?
   - A) Only adding a NACL blocks it
   - B) Use the route table
   - C) No, filter with DNS Firewall
   - D) Yes

<details>
<summary>Show Answer</summary>

**Answer: C) No, filter with DNS Firewall**

**Explanation:**
Security groups and NACLs do not filter Resolver traffic.

</details>

2. What happens with an `ALERT` rule ahead of a block rule?
   - A) The block is evaluated after the alert
   - B) Both block
   - C) The rule is rejected
   - D) Matching queries pass with only an alert

<details>
<summary>Show Answer</summary>

**Answer: D) Matching queries pass with only an alert**

**Explanation:**
Evaluation stops at the first match.

</details>

3. Risk of a wide `*.partner.example` entry?
   - A) Exfiltration via subnames can pass
   - B) All lookups fail
   - C) Cost becomes 0
   - D) CNAMEs are ignored

<details>
<summary>Show Answer</summary>

**Answer: A) Exfiltration via subnames can pass**

**Explanation:**
Names under an allowed domain pass.

</details>

4. With 0 LOW tunneling alerts, what is correct?
   - A) Detection is 100%
   - B) It does not show there is no exfiltration
   - C) There is none
   - D) The rule can be removed

<details>
<summary>Show Answer</summary>

**Answer: B) It does not show there is no exfiltration**

**Explanation:**
Detection misses some, and earlier rules can consume queries.

</details>

5. What does a top-ranked domain in log analysis mean?
   - A) Confirmed benign
   - B) Auto-block target
   - C) A candidate to check first
   - D) Confirmed exfiltration

<details>
<summary>Show Answer</summary>

**Answer: C) A candidate to check first**

**Explanation:**
Legitimate high-cardinality domains also rank high.

</details>

[Back to the document](../../security/26-dns-exfiltration-firewall.md)
