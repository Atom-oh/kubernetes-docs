# Blocking and Detecting Data Exfiltration Through DNS Lookups Quiz

1. Does removing all outbound security group rules block VPC default DNS lookups?
   - A) No, filter with DNS Firewall
   - B) Yes
   - C) Only adding a NACL blocks it
   - D) Use the route table

<details>
<summary>Show Answer</summary>

**Answer: A) No, filter with DNS Firewall**

**Explanation:**
Security groups and NACLs do not filter Resolver traffic.

</details>

2. What happens with an `ALERT` rule ahead of a block rule?
   - A) Matching queries pass with only an alert
   - B) The block is evaluated after the alert
   - C) Both block
   - D) The rule is rejected

<details>
<summary>Show Answer</summary>

**Answer: A) Matching queries pass with only an alert**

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
   - A) It does not show there is no exfiltration
   - B) There is none
   - C) The rule can be removed
   - D) Detection is 100%

<details>
<summary>Show Answer</summary>

**Answer: A) It does not show there is no exfiltration**

**Explanation:**
Detection misses some, and earlier rules can consume queries.

</details>

5. What does a top-ranked domain in log analysis mean?
   - A) A candidate to check first
   - B) Confirmed exfiltration
   - C) Confirmed benign
   - D) Auto-block target

<details>
<summary>Show Answer</summary>

**Answer: A) A candidate to check first**

**Explanation:**
Legitimate high-cardinality domains also rank high.

</details>

[Back to the document](../../security/26-dns-exfiltration-firewall.md)
